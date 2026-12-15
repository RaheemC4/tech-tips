"""Serve packaged UI assets without reusing a previous release's WebView cache."""
import hashlib
import re
import socket
import threading
from contextlib import contextmanager
from pathlib import Path
from socketserver import TCPServer, ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from bottle import Bottle, HTTPResponse, static_file


# Only the local, synchronous tags used by our packaged shell. Keep separate
# script elements for execution order, strict mode and relative asset paths.
_INLINE = re.compile(rb'<link rel="stylesheet" href="([\w.-]+\.css)">|<script src="([\w.-]+\.js)"></script>')


def _entry_page(parts):
    def embed(match):
        name = match[1] or match[2]
        tag = b'style' if match[1] else b'script'
        data = parts.get(name)
        if data is None or b'</' + tag in data.lower():
            return match[0]
        return b'<' + tag + b'>' + data + b'</' + tag + b'>'

    return _INLINE.sub(embed, parts[b'index.html'])


def create_ui_app(root):
    root = Path(root).resolve()
    # Include names and bytes, not timestamps: extracted releases can share mtimes.
    digest = hashlib.sha256()
    parts = {}
    for path in sorted(root.rglob('*')):
        if path.is_file():
            name = path.relative_to(root).as_posix().encode('utf-8')
            data = path.read_bytes()
            digest.update(name + b'\0')
            digest.update(hashlib.sha256(data).digest())
            if path.parent == root and path.suffix in ('.html', '.css', '.js'):
                parts[name] = data
    # Reuse bytes already read for versioning and save a round trip per asset.
    page = _entry_page(parts)
    prefix = '/ui/' + digest.hexdigest() + '/'
    app = Bottle()
    app.config['ui.entry'] = prefix + 'index.html'

    @app.get('/')
    def entry():
        return HTTPResponse(status=302, headers={
            'Location': app.config['ui.entry'], 'Cache-Control': 'no-store'})

    @app.get(prefix + '<file:path>')
    def asset(file):
        if file == 'index.html':
            return HTTPResponse(page, headers={'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store'})
        response = static_file(file, root=str(root))
        # Set headers on the returned response. Bottle replaces global response
        # headers when a route returns an HTTPResponse (as static_file does).
        response.set_header('Cache-Control', 'no-store')
        return response

    return app


class _DashboardServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # Only ever bound to numeric loopback. HTTPServer's reverse DNS
        # lookup can stall the entire dashboard on a disconnected network.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]
        self.setup_environ()


class _QuietRequest(WSGIRequestHandler):
    def log_message(self, *args):
        pass  # The packaged app has no console.


@contextmanager
def serve_ui(root, preferred_port):
    """Own the listener before navigation, even if another version is open."""
    app = create_ui_app(root)

    def bind(port):
        return make_server('127.0.0.1', port, app, _DashboardServer, _QuietRequest)

    try:
        server = bind(preferred_port)
    except OSError:
        # The OS selects and reserves the port in a single operation.
        server = bind(0)
    with server:
        threading.Thread(target=server.serve_forever, args=(0.1,), daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}{app.config['ui.entry']}"
        finally:
            server.shutdown()

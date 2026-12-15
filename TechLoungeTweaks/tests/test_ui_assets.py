"""Exercise HTTP upgrade behaviour with identical extraction timestamps."""
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener
from wsgiref.util import setup_testing_defaults

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from ui_assets import create_ui_app


def request(app, path):
    env = {}
    setup_testing_defaults(env)
    env.update(PATH_INFO=path, **{'wsgi.input': io.BytesIO()})
    result = {}

    def start(status, headers, exc_info=None):
        result.update(status=status, headers=dict(headers))

    response = app(env, start)
    try:
        result['body'] = b''.join(response)
    finally:
        if hasattr(response, 'close'):
            response.close()
    return result


class UIAssetsTests(unittest.TestCase):
    @patch('socket.getfqdn', side_effect=AssertionError('Unexpected DNS lookup'))
    def test_overlapping_dashboards_each_get_their_own_page_and_assets(self, _lookup):
        from ui_assets import serve_ui
        http = build_opener(ProxyHandler({}))
        with tempfile.TemporaryDirectory() as folder:
            old, new = Path(folder) / 'old', Path(folder) / 'new'
            for root in (old, new):
                root.mkdir()
                (root / 'index.html').write_text(root.name)
                (root / 'data.txt').write_text(root.name)
            with serve_ui(old, 0) as first:
                with serve_ui(new, urlsplit(first).port) as second:
                    self.assertNotEqual(urlsplit(first).port, urlsplit(second).port)
                    for url, root in [(first, old), (second, new), (first, old)]:
                        for name in ['index.html', 'data.txt']:
                            with http.open(url.replace('index.html', name), timeout=3) as result:
                                self.assertEqual(result.read().decode(), root.name)

    def test_upgrade_changes_asset_address_even_with_same_size_and_timestamp(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'index.html').write_text('<script src="app.js"></script>')
            script = root / 'app.js'
            script.write_bytes(b'old UI')
            os.utime(script, (1000000000, 1000000000))
            old = create_ui_app(root)
            old_url = request(old, '/')['headers']['Location']
            self.assertEqual(request(old, old_url.replace('index.html', 'app.js'))['body'], b'old UI')
            script.write_bytes(b'new UI')
            os.utime(script, (1000000000, 1000000000))
            new = create_ui_app(root)
            entry = request(new, '/')
            new_url = entry['headers']['Location']
            self.assertNotEqual(new_url, old_url)
            self.assertEqual(entry['headers']['Cache-Control'], 'no-store')
            asset = request(new, new_url.replace('index.html', 'app.js'))
            self.assertEqual(asset['body'], b'new UI')
            self.assertEqual(asset['headers']['Cache-Control'], 'no-store')
            self.assertTrue(request(new, old_url)['status'].startswith('404'))
            self.assertEqual(request(create_ui_app(root), '/')['headers']['Location'], new_url)

    def test_shell_combines_local_assets_and_preserves_script_boundaries(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'index.html').write_bytes(
                b'<link rel="stylesheet" href="a.css"><script src="one.js"></script>'
                b'<script src="two.js"></script><script src="raw.js"></script>'
                b'<script src="../private.js"></script><script src="missing.js"></script>')
            (root / 'a.css').write_bytes(b'body{background:url(photo.webp)}')
            (root / 'one.js').write_bytes(b'const x=1')
            (root / 'two.js').write_bytes(b'"use strict"; console.log(x)')
            (root / 'raw.js').write_bytes(b'"</ScRipt>"')
            app = create_ui_app(root)
            page = request(app, request(app, '/')['headers']['Location'])
            self.assertEqual(page['headers']['Cache-Control'], 'no-store')
            self.assertEqual(page['body'],
                b'<style>body{background:url(photo.webp)}</style><script>const x=1</script>'
                b'<script>"use strict"; console.log(x)</script><script src="raw.js"></script>'
                b'<script src="../private.js"></script><script src="missing.js"></script>')

    def test_assets_cannot_read_outside_web_root(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / 'web'
            root.mkdir()
            (root / 'index.html').write_text('interface')
            (base / 'private.txt').write_text('not a UI asset')
            app = create_ui_app(root)
            url = request(app, '/')['headers']['Location']
            result = request(app, url.replace('index.html', '../private.txt'))
            self.assertTrue(result['status'].startswith('403'))
            self.assertNotIn(b'not a UI asset', result['body'])

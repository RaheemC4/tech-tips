"""Bufferbloat / latency-under-load test.

Live and final throughput share a time-weighted estimate from received/sent
bytes after connection warm-up. Parallel transfers start together;
completion never switches to an earlier peak window.
"""

import functools
import os
import uuid
import socket
import http.client
from concurrent.futures import ThreadPoolExecutor
import ssl
import threading
import time
import urllib.request

DOWN_URL = "https://speed.cloudflare.com/__down?bytes={n}"
FALLBACK_DOWN_URL = "https://proof.ovh.net/files/100Mb.dat"
UP_URL = "https://speed.cloudflare.com/__up"
PING_HOST = "1.1.1.1"
PING_PORT = 443

UA = {"User-Agent": "TechLoungeTweaks/1.0"}

DOWN_THREADS = 8
UP_THREADS = 6
READ_CHUNK = 1 << 18          # Buffered reads avoid tiny TLS reads limiting gigabit throughput
WARMUP = 2.5                  # seconds of slow-start to discard
SAMPLE_INTERVAL = 0.2         # measured updates; UI interpolates between them


def tcp_ping(host=PING_HOST, port=PING_PORT, timeout=3.0):
    t0 = time.perf_counter()
    try:
        s = socket.create_connection((host, port), timeout)
        s.close()
        return (time.perf_counter() - t0) * 1000.0
    except Exception:
        return None


def median(vals):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    n = len(vals)
    m = n // 2
    return vals[m] if n % 2 else (vals[m - 1] + vals[m]) / 2.0


def percentile(vals, p):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    return vals[int(round((len(vals) - 1) * p))]


def jitter(vals):
    """Mean absolute difference between consecutive pings (RFC 3550 style).

    This is what people mean by jitter: not how high the ping is, but how
    much it jumps around from one packet to the next.
    """
    vals = [v for v in vals if v is not None]
    if len(vals) < 2:
        return None
    diffs = [abs(vals[i] - vals[i - 1]) for i in range(1, len(vals))]
    return sum(diffs) / len(diffs)


def stats(vals):
    raw = [v for v in vals if v is not None]
    vals = raw
    if not vals:
        return None
    return {
        "min": min(vals), "max": max(vals),
        "med": median(vals),
        "p25": percentile(vals, 0.25), "p75": percentile(vals, 0.75),
        "p95": percentile(vals, 0.95),
        "jitter": jitter(raw),
        "n": len(vals),
    }


class _Sampler(threading.Thread):
    def __init__(self, interval=0.2):
        super().__init__(daemon=True)
        self.interval = interval
        self.samples = []
        self._stopped = threading.Event()

    def run(self):
        while not self._stopped.is_set():
            v = tcp_ping()
            if v is not None:
                self.samples.append(v)
            self._stopped.wait(self.interval)

    def stop(self):
        self._stopped.set()


@functools.lru_cache(maxsize=1)
def _ctx():
    return ssl.create_default_context()


# Public LibreSpeed test nodes. Select by measured reachability, not IP geolocation.
DOWNLOAD_SERVERS = (
    ("lon", "London"), ("ams", "Amsterdam"), ("fra", "Frankfurt"),
    ("nyc", "New York"), ("atl", "Atlanta"), ("la", "Los Angeles"),
)

def _download_request(url):
    separator = "&" if "?" in url else "?"
    return urllib.request.Request(url + separator + "tl=" + uuid.uuid4().hex,
                                  headers={**UA, "Accept-Encoding": "identity", "Cache-Control": "no-cache"})


def _upload_request(url, data, size):
    return urllib.request.Request(url, data=data, headers={
        **UA, "Content-Length": str(size), "Content-Type": "application/octet-stream"})


def _check_response(response, request):
    # Redirects to login pages, error documents and compressed data are not speed samples.
    if (response.status not in (200, 204) or response.geturl() != request.full_url
            or response.headers.get("Content-Encoding", "identity").lower() != "identity"
            or (request.data is None and "text/html" in response.headers.get("Content-Type", "").lower())
            or (request.data is not None and response.read(1))):
        raise OSError("Unexpected speed test response")


def _probe(url, payload):
    """Short real transfers, excluded from both the meter and the loaded latency samples."""
    try:
        if payload is not None:
            req = _upload_request(url, payload, len(payload))
            start = time.perf_counter()
            with urllib.request.urlopen(req, timeout=1.5, context=_ctx()) as response:
                _check_response(response, req)
                count = len(payload)
        else:
            probe_url = url.replace("ckSize=1024", "ckSize=8").replace("bytes=25000000", "bytes=8000000")
            req = _download_request(probe_url)
            with urllib.request.urlopen(req, timeout=1.5, context=_ctx()) as response:
                _check_response(response, req)
                # Discard the handshake and the first block. Limit work on slow links.
                if not response.read(65536):
                    return 0
                start = time.perf_counter()
                count = 0
                while count < 8_000_000 and time.perf_counter() - start < 0.75:
                    block = response.read(65536)
                    if not block:
                        break
                    count += len(block)
                if count < 65536:
                    return 0
        return count / max(0.000001, time.perf_counter() - start)
    except (OSError, http.client.HTTPException, ValueError):
        return 0


def select_servers():
    """Rank each direction independently on every run. Retain working runners-up for failover."""
    def latency(server):
        host = server[0] + ".speedtest.clouvider.net"
        return median(tcp_ping(host, 443, timeout=0.75) for _ in range(2))

    def rank(pool, candidates, payload=None):
        scores = pool.map(lambda item: _probe(item[0], payload), candidates)
        measured = [(score, endpoint) for score, endpoint in zip(scores, candidates) if score > 0]
        # Stable order breaks throughput ties in favour of lower latency.
        return [endpoint for _, endpoint in sorted(measured, key=lambda item: item[0], reverse=True)]

    with ThreadPoolExecutor(max_workers=len(DOWNLOAD_SERVERS)) as pool:
        times = pool.map(latency, DOWNLOAD_SERVERS)
        reachable = [(ms, server) for ms, server in zip(times, DOWNLOAD_SERVERS) if ms is not None]
        downloads, uploads = [], []
        for _, (code, city) in sorted(reachable, key=lambda item: item[0])[:3]:
            base = "https://" + code + ".speedtest.clouvider.net/backend/"
            downloads.append((base + "garbage.php?ckSize=1024", "Clouvider " + city))
            uploads.append((base + "empty.php", "Clouvider " + city))
        downloads.append((DOWN_URL.format(n=25_000_000), "Cloudflare"))
        uploads.append((UP_URL, "Cloudflare"))
        _ctx()  # Share one verified TLS context across all streams.
        down = rank(pool, downloads)
        up = rank(pool, uploads, os.urandom(512 * 1024))
    # A very slow line may not finish any short probe. Let the full test try again.
    return (down or downloads) + [(FALLBACK_DOWN_URL, "OVHcloud")], up or uploads


def _failover(counter, url, exc):
    state = counter[1]
    # Several streams can fail together. Only the first one advances the group.
    if state.get("url", url) != url:
        return
    state["error"] = str(exc)
    if state.get("backups"):
        state["url"], state["server"] = state["backups"].pop(0)
        state["successful_uploads"] = 0
        counter[0] = 0


def _download_worker(stop_evt, counter, lock, size=25_000_000):
    context = _ctx()
    while not stop_evt.is_set():
        with lock:
            url = counter[1].get("url", DOWN_URL.format(n=size))
        try:
            req = _download_request(url)
            with urllib.request.urlopen(req, timeout=3, context=context) as resp:
                _check_response(resp, req)
                received = 0
                while not stop_evt.is_set():
                    try:
                        buf = resp.read(READ_CHUNK)
                    except http.client.IncompleteRead as incomplete:
                        received += len(incomplete.partial)
                        with lock:
                            if counter[1].get("url", url) == url:
                                counter[0] += len(incomplete.partial)
                        break
                    if not buf:
                        break
                    received += len(buf)
                    with lock:
                        if counter[1].get("url", url) != url:
                            break
                        counter[0] += len(buf)
                if not received and not stop_evt.is_set():
                    raise OSError("Download server returned no data")
        except Exception as exc:
            with lock:
                _failover(counter, url, exc)
            if stop_evt.wait(1.0):
                return


def _upload_worker(stop_evt, counter, lock, chunk=4_000_000):
    payload = os.urandom(chunk)
    context = _ctx()
    while not stop_evt.is_set():
        with lock:
            url = counter[1].get("url", UP_URL)
            # Even on a slow uplink, get an acknowledged POST before switching to large transfers.
            size = chunk if counter[1].get("successful_uploads") else min(chunk, 256 * 1024)
        sent = 0

        def blocks():
            nonlocal sent
            for offset in range(0, size, 64 * 1024):
                if stop_evt.is_set():
                    raise InterruptedError("Upload stopped")
                block = payload[offset:min(size, offset + 64 * 1024)]
                yield block
                with lock:
                    if counter[1].get("url", url) != url:
                        raise InterruptedError("Server changed")
                    sent += len(block)
                    counter[0] += len(block)
        try:
            req = _upload_request(url, blocks(), size)
            with urllib.request.urlopen(req, timeout=5, context=context) as response:
                _check_response(response, req)
                with lock:
                    if counter[1].get("url", url) == url:
                        counter[1]["successful_uploads"] = counter[1].get("successful_uploads", 0) + 1
        except Exception as exc:
            if stop_evt.is_set():
                return
            with lock:
                if counter[1].get("url", url) == url:
                    counter[0] -= sent
                    _failover(counter, url, exc)
            if stop_evt.wait(0.3):
                return


class _Throughput:
    """Time-weighted byte rate, shared by every live update and the final result."""
    def __init__(self, start):
        self.start = start
        self.origin = (start, 0)
        self.ready = False
        self.rate = 0.0
        self.first_data = False

    def sample(self, now, total):
        if not self.first_data:
            if total <= 0:
                return 0.0
            # DNS, TLS and failed-server delays are not transfer time. Begin
            # slow-start warm-up only when a stream actually delivers bytes.
            self.first_data = True
            self.start = now
            self.origin = (now, total)
            return 0.0
        if not self.ready and now - self.start >= WARMUP:
            self.origin = (now, total)
            self.ready = True
            return self.rate
        elapsed = now - self.origin[0]
        if elapsed > 0:
            self.rate = max(0, total - self.origin[1]) * 8 / elapsed / 1_000_000
        return self.rate


def _run_phase(worker, seconds, threads, progress=None, label="", diagnostics=None, servers=None, on_sample=None):
    stop_evt = threading.Event()
    counter = [0, {"server": "Cloudflare"}]
    if servers:
        counter[1].update(url=servers[0][0], server=servers[0][1], backups=list(servers[1:]))
    current = counter[1].get("url")
    lock = threading.Lock()
    sampler = _Sampler()
    workers = []
    def add_worker():
        thread = threading.Thread(target=worker, args=(stop_evt, counter, lock), daemon=True)
        workers.append(thread)
        thread.start()
    t0 = time.perf_counter()
    meter = _Throughput(t0)
    for _ in range(threads):
        add_worker()
    sampler_started = False
    last_live = t0
    try:
        while True:
            now = time.perf_counter()
            elapsed = now - t0
            with lock:
                total, server, url = counter[0], counter[1]["server"], counter[1].get("url")
                confirmed = worker is not _upload_worker or counter[1].get("successful_uploads")
            if current != url:
                current = url
                meter = _Throughput(now)
                if sampler_started:
                    sampler.stop()
                    sampler = _Sampler()
                    sampler_started = False
            if diagnostics is not None:
                diagnostics["server"] = server
            rate = meter.sample(now, total)
            if meter.ready and not sampler_started:
                sampler.start()
                sampler_started = True
            finished = elapsed >= seconds
            if on_sample and (now - last_live >= SAMPLE_INTERVAL or finished):
                on_sample(rate if confirmed else 0, list(sampler.samples) if rate > 0 and confirmed else [])
                last_live = now
            if progress:
                progress(label, min(1.0, elapsed / seconds))
            if finished:
                break
            time.sleep(0.05)
    finally:
        stop_evt.set()
        if sampler_started:
            sampler.stop()
    if diagnostics is not None:
        with lock:
            if "error" in counter[1]:
                diagnostics["error"] = counter[1]["error"]
            diagnostics["bytes"] = total
            diagnostics["streams"] = len(workers)
    # Failed POSTs can have written into a socket buffer. Do not call that success.
    if not confirmed or not meter.ready:
        return 0.0, sampler.samples
    return meter.rate, sampler.samples


def grade_for(increase_ms):
    if increase_ms is None:
        return "-", "Could not measure"
    for limit, letter, text in [
        (5,   "A+", "Excellent - no measurable lag under load"),
        (30,  "A",  "Great - stays responsive under load"),
        (60,  "B",  "Good - slight latency increase under load"),
        (200, "C",  "Fair - noticeable lag while downloading"),
        (400, "D",  "Poor - games will spike when the line is busy"),
    ]:
        if increase_ms < limit:
            return letter, text
    return "F", "Bad - heavy lag whenever anything downloads"


# What each activity needs: (max loaded latency ms, min Mbps down)
REQUIREMENTS = [
    ("Web browsing",       400, 5),
    ("Audio calls",        200, 1),
    ("4K video streaming", 500, 25),
    ("Video conferencing", 150, 5),
    ("Low latency gaming",  75, 5),
]


def verdicts(loaded_ms, down_mbps, up_mbps=0):
    """A measurement of 0 means the probe failed, not that the link is dead -
    fall back to whichever direction did report a figure."""
    speed = max(down_mbps or 0, 0)
    if speed <= 0:
        speed = max(up_mbps or 0, 0)
    out = []
    for name, max_ms, min_mbps in REQUIREMENTS:
        if loaded_ms is None or speed <= 0:
            out.append((name, None))     # unknown, not a failure
            continue
        out.append((name, loaded_ms <= max_ms and speed >= min_mbps))
    return out


def run_test(progress=None, duration=12, on_partial=None, on_live=None, use_ookla=False, server_id=None):
    """on_partial(stage, partial_result) fires as each stage completes."""
    result = {}
    if use_ookla:
        import speedtest_cli
        measured = speedtest_cli.run(progress, on_live, server_id)
        if measured is not None:
            if "error" not in measured:
                _finish(measured)
                if on_partial:
                    on_partial("grade", dict(measured))
            return measured
        result["fallback"] = True
        if progress:
            progress("Speedtest.net unavailable. Using built-in servers", 0)

    def emit(stage):
        if on_partial:
            try:
                on_partial(stage, dict(result))
            except Exception:
                pass

    def live(stage, rate, latency):
        if not on_live:
            return
        snapshot = dict(result)
        diagnostics = download if stage == "download" else upload
        snapshot[stage + "_server"] = diagnostics.get("server", result[stage + "_server"])
        field = "download_mbps" if stage == "download" else "upload_mbps"
        snapshot[field] = rate
        fields = [field]
        loaded = median(latency[-5:])
        if rate > 0 and loaded is not None:
            snapshot["down_ms" if stage == "download" else "up_ms"] = loaded
        complete_download = stage == "download" or (result.get("download_mbps") or 0) > 0
        if rate > 0 and complete_download and loaded is not None and result.get("idle_ms") is not None:
            worst = max(loaded, result.get("down_ms") or loaded)
            snapshot["grade"], _ = grade_for(max(0, worst - result["idle_ms"]))
            fields.append("grade")
        snapshot["live_fields"] = fields
        on_live(stage, snapshot)

    if progress:
        progress("Measuring idle latency", 0.0)
    idle = []
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < 4.0:
        v = tcp_ping()
        if v is not None:
            idle.append(v)
            if on_live:
                on_live("idle", {"idle_ms": median(idle[-8:]), "latency_phase": "Idle", "live_fields": ["idle_ms"]})
        if progress:
            progress("Measuring idle latency",
                     (time.perf_counter() - t0) / 4.0)
        time.sleep(0.15)

    if not idle:
        result["error"] = ("No connection, or the test host is blocked by "
                           "your firewall.")
        return result

    result["idle"] = stats(idle)
    result["idle_ms"] = result["idle"]["med"]
    emit("idle")

    if progress:
        progress("Comparing servers", 0.0)
    downloads, uploads = select_servers()
    result["download_server"] = downloads[0][1]
    download = {}
    down_mbps, down_lat = _run_phase(_download_worker, duration, DOWN_THREADS,
                                     progress, "Testing download", diagnostics=download, servers=downloads,
                                     on_sample=lambda rate, latency: live("download", rate, latency))
    result["download_mbps"] = down_mbps if down_mbps > 0 else None
    result["download_server"] = download.get("server", downloads[0][1])
    if down_mbps <= 0:
        result["download_error"] = "Download unavailable. " + download.get("error", "No sustained data received.")
    result["down"] = stats(down_lat)
    result["down_ms"] = result["down"]["med"] if result["down"] and down_mbps > 0 else None
    emit("download")

    result["upload_server"] = uploads[0][1]
    upload = {}
    up_mbps, up_lat = _run_phase(_upload_worker, duration, UP_THREADS,
                                 progress, "Testing upload", diagnostics=upload, servers=uploads,
                                 on_sample=lambda rate, latency: live("upload", rate, latency))
    result["upload_server"] = upload.get("server", uploads[0][1])
    result["upload_mbps"] = up_mbps if up_mbps > 0 else None
    if up_mbps <= 0:
        result["upload_error"] = "Upload unavailable. " + upload.get("error", "No successful transfer.")
    result["up"] = stats(up_lat)
    result["up_ms"] = result["up"]["med"] if result["up"] and up_mbps > 0 else None
    emit("upload")

    js = [x["jitter"] for x in (result.get("idle"), result.get("down"),
                                result.get("up")) if x and x["jitter"]]
    result["jitter_ms"] = max(js) if js else None
    result["idle_jitter"] = (result["idle"] or {}).get("jitter")

    _finish(result)
    emit("grade")
    return result


def _finish(result):
    """Apply the same loaded latency scale to either server network."""
    down_mbps = result.get("download_mbps") or 0
    up_mbps = result.get("upload_mbps") or 0
    loaded = [v for v in (result.get("down_ms"), result.get("up_ms")) if v is not None]
    worst = max(loaded, default=None)
    result["loaded_ms"] = worst
    complete = down_mbps > 0 and up_mbps > 0 and len(loaded) == 2
    result["increase_ms"] = (worst - result["idle_ms"]) if complete else None
    result["grade"], result["verdict"] = grade_for(result["increase_ms"])
    if not complete:
        result["verdict"] = "Incomplete test - retry to measure latency under load"
    result["activities"] = verdicts(worst, down_mbps, up_mbps)

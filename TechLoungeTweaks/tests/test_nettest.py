import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import nettest

SERVERS = ([("https://fixture.invalid", "London")], [("https://up.invalid", "Amsterdam")])
CLOUDFLARE = (nettest.DOWN_URL.format(n=25_000_000), "Cloudflare")
OVH = (nettest.FALLBACK_DOWN_URL, "OVHcloud")


def responses(*items):
    queue = iter(items)
    def serve(request, **kwargs):
        response = next(queue)
        if isinstance(response, Exception):
            raise response
        response.status, response.headers = 200, {}
        response.geturl = lambda: request.full_url
        return response
    return serve


class NetworkTest(unittest.TestCase):
    def test_short_first_response_with_data_does_not_abandon_a_working_server(self):
        stop = threading.Event()
        url = 'https://lon.speedtest.clouvider.net/backend/garbage.php?ckSize=1024'
        counter = [0, {'url': url, 'server': 'Clouvider London'}]
        class Response:
            def __init__(self, short): self.short = short
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, size):
                if self.short:
                    raise nettest.http.client.IncompleteRead(b'x' * 1234, 1000)
                stop.set()
                return b'y' * 321
        with patch.object(nettest.urllib.request, 'urlopen', side_effect=responses(Response(True), Response(False))) as opening, patch.object(nettest, '_ctx', return_value=None):
            nettest._download_worker(stop, counter, threading.Lock())
        self.assertEqual(counter[0], 1555)
        self.assertEqual(counter[1]['server'], 'Clouvider London')
        self.assertNotIn('error', counter[1])
        self.assertEqual(opening.call_count, 2)
        self.assertTrue(all(call.args[0].full_url.startswith(url) for call in opening.call_args_list))

    def test_timed_out_download_falls_back_and_counts_backup_bytes(self):
        stop = threading.Event()
        counter = [0, {"url": "https://lon.speedtest.clouvider.net/backend/garbage.php", "server": "Clouvider London", "backups": [CLOUDFLARE]}]
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, size):
                stop.set()
                return b"x" * 1234
        with patch.object(nettest.urllib.request, "urlopen", side_effect=responses(TimeoutError("stalled"), Response())) as open_url, patch.object(stop, "wait", return_value=False), patch.object(nettest, "_ctx", return_value=None):
            nettest._download_worker(stop, counter, threading.Lock())
        self.assertEqual(counter[0], 1234)
        self.assertEqual(counter[1]["server"], "Cloudflare")
        self.assertTrue(open_url.call_args_list[1].args[0].full_url.startswith(nettest.DOWN_URL.format(n=25_000_000)))

    def test_failed_direction_never_earns_a_bufferbloat_grade(self):
        for rates in ((0, 100), (100, 0)):
            live = []
            phases = iter(rates)
            def phase(*args, **kwargs):
                rate = next(phases)
                kwargs["on_sample"](0, [7])
                kwargs["on_sample"](rate, [7])
                return rate, [7]
            with self.subTest(rates=rates), patch.object(nettest.time, "perf_counter", side_effect=[0, 0, 5]), patch.object(nettest.time, "sleep"), patch.object(nettest, "tcp_ping", return_value=7), patch.object(nettest, "_run_phase", side_effect=phase), patch.object(nettest, "select_servers", return_value=SERVERS):
                result = nettest.run_test(on_live=lambda stage, data: live.append((stage, data)))
            self.assertEqual(result["grade"], "-")
            self.assertIsNone(result["increase_ms"])
            self.assertIn("Incomplete test", result["verdict"])
            self.assertNotIn("grade", live[1][1])
            if rates[0] == 0:
                self.assertNotIn("grade", live[-1][1])
                self.assertIsNone(result["down_ms"])
                self.assertIn("Download unavailable", result["download_error"])
            else:
                self.assertIsNone(result["upload_mbps"])
                self.assertIsNone(result["up_ms"])
                self.assertIn("Upload unavailable", result["upload_error"])

    def test_empty_primary_and_failed_cloudflare_recover_on_ovh(self):
        stop = threading.Event()
        counter = [0, {"url": "https://lon.speedtest.clouvider.net/backend/garbage.php", "backups": [CLOUDFLARE, OVH]}]
        class Response:
            def __init__(self, data): self.data = data
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, size):
                if self.data: stop.set()
                return self.data
        failure = HTTPError(nettest.DOWN_URL, 503, "Unavailable", {}, None)
        with patch.object(nettest.urllib.request, "urlopen", side_effect=responses(Response(b""), failure, Response(b"x" * 2048))) as open_url, patch.object(stop, "wait", return_value=False), patch.object(nettest, "_ctx", return_value=None):
            nettest._download_worker(stop, counter, threading.Lock())
        self.assertEqual(counter[0], 2048)
        self.assertEqual(counter[1]["server"], "OVHcloud")
        self.assertTrue(open_url.call_args_list[1].args[0].full_url.startswith(nettest.DOWN_URL.format(n=25_000_000)))
        self.assertTrue(open_url.call_args_list[2].args[0].full_url.startswith(nettest.FALLBACK_DOWN_URL))

    def test_rate_limit_switches_shared_server_and_counts_received_bytes(self):
        stop = threading.Event()
        counter = [0, {"server": "Cloudflare", "backups": [OVH]}]
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, size):
                stop.set()
                return b"x" * 321
        error = HTTPError(nettest.DOWN_URL, 429, "Too Many Requests", {}, None)
        # Do not wait in this unit test; production uses an interruptible backoff.
        def wait(_): return False
        with patch.object(nettest.urllib.request, "urlopen", side_effect=responses(error, Response())) as open_url, patch.object(stop, "wait", side_effect=wait), patch.object(nettest, "_ctx", return_value=None):
            nettest._download_worker(stop, counter, threading.Lock())
        self.assertEqual(counter[0], 321)
        self.assertEqual(counter[1]["server"], "OVHcloud")
        self.assertTrue(open_url.call_args_list[1].args[0].full_url.startswith(nettest.FALLBACK_DOWN_URL + "?tl="))
        self.assertEqual(open_url.call_count, 2)

    def test_no_retry_storm_when_backup_is_limited(self):
        stop = threading.Event()
        counter = [0, {"url": nettest.FALLBACK_DOWN_URL}]
        error = HTTPError(nettest.FALLBACK_DOWN_URL, 429, "Too Many Requests", {}, None)
        with patch.object(nettest.urllib.request, "urlopen", side_effect=error) as open_url, patch.object(stop, "wait", return_value=True) as wait, patch.object(nettest, "_ctx", return_value=None):
            nettest._download_worker(stop, counter, threading.Lock())
        self.assertEqual(open_url.call_count, 1)
        wait.assert_called_once_with(1.0)
        self.assertEqual(counter[0], 0)

    def test_each_phase_emits_its_own_results(self):
        events = []
        with patch.object(nettest.time, "perf_counter", side_effect=[0, 0, 5]), patch.object(nettest.time, "sleep"), patch.object(nettest, "tcp_ping", return_value=7), patch.object(nettest, "_run_phase", side_effect=[(850.4, [8]), (119.5, [11])]), patch.object(nettest, "select_servers", return_value=SERVERS):
            result = nettest.run_test(on_partial=lambda stage, data: events.append((stage, data)))
        self.assertEqual([stage for stage, _ in events], ["idle", "download", "upload", "grade"])
        self.assertEqual(events[0][1]["idle_ms"], 7)
        self.assertNotIn("download_mbps", events[0][1])
        self.assertEqual(events[1][1]["download_mbps"], 850.4)
        self.assertNotIn("upload_mbps", events[1][1])
        self.assertEqual(result["grade"], "A+")

    def test_fresh_directional_measurements_beat_lowest_latency(self):
        def ping(host, *args, **kwargs):
            return 7 if host.startswith("lon.") else 23
        def probe(url, payload):
            if "cloudflare" in url:
                return 0
            return 1000 if ("ams." in url) == (payload is None) else 400
        with patch.object(nettest, "DOWNLOAD_SERVERS", (("ams", "Amsterdam"), ("lon", "London"))), \
                patch.object(nettest, "tcp_ping", side_effect=ping), patch.object(nettest, "_probe", side_effect=probe) as measured:
            down, up = nettest.select_servers()
            self.assertEqual([name for _, name in down], ["Clouvider Amsterdam", "Clouvider London", "OVHcloud"])
            self.assertEqual(up[0][1], "Clouvider London")
            self.assertTrue(up[0][0].endswith("/empty.php"))
            measured.side_effect = lambda *args: 7
            down, up = nettest.select_servers()
            self.assertEqual(down[0][1], "Clouvider London")
            self.assertEqual(measured.call_count, 12)
        with patch.object(nettest, "tcp_ping", return_value=None), patch.object(nettest, "_probe", return_value=0):
            self.assertEqual(nettest.select_servers(), ([CLOUDFLARE, OVH], [(nettest.UP_URL, "Cloudflare")]))

    def test_old_stream_failure_cannot_skip_another_server(self):
        counter = [700, {"url":"one", "successful_uploads":3, "backups":[("two", "A"), ("three", "B")]}]
        for _ in range(4):
            nettest._failover(counter, "one", TimeoutError())
        self.assertEqual(counter[0], 0)
        self.assertEqual(counter[1]["url"], "two")
        self.assertEqual(counter[1]["successful_uploads"], 0)

    def test_login_pages_redirects_and_compressed_payloads_are_rejected(self):
        request = nettest._download_request("https://fixture.invalid/download")
        for headers, url in [({"Content-Type":"text/html"}, request.full_url),
                             ({"Content-Encoding":"br"}, request.full_url), ({}, "https://fixture.invalid/login")]:
            response = type("Response", (), {"headers":headers, "status":200, "geturl":lambda self: url})()
            with self.assertRaises(OSError):
                nettest._check_response(response, request)

    def test_live_samples_do_not_replace_final_measurements(self):
        live = []
        def phase(*args, **kwargs):
            kwargs["on_sample"](20, [9])
            kwargs["on_sample"](30, [11])
            return 25, [11]
        with patch.object(nettest.time, "perf_counter", side_effect=[0, 0, 5]), patch.object(nettest.time, "sleep"), patch.object(nettest, "tcp_ping", return_value=7), patch.object(nettest, "_run_phase", side_effect=phase), patch.object(nettest, "select_servers", return_value=SERVERS):
            result = nettest.run_test(on_live=lambda stage, data: live.append((stage, data)))
        self.assertEqual([stage for stage, _ in live], ["idle", "download", "download", "upload", "upload"])
        self.assertEqual(live[1][1]["download_mbps"], 20)
        self.assertEqual(live[1][1]["down_ms"], 9)
        self.assertEqual(live[-1][1]["up_ms"], 11)
        self.assertEqual(live[-1][1]["upload_server"], "Amsterdam")
        self.assertEqual(result["download_server"], "London")
        self.assertEqual(result["upload_server"], "Amsterdam")
        self.assertEqual(live[2][1]["download_mbps"], 30)
        self.assertEqual(live[-1][1]["upload_mbps"], 30)
        self.assertEqual(live[-1][1]["grade"], "A+")
        self.assertEqual(live[-1][1]["live_fields"], ["upload_mbps", "grade"])
        self.assertEqual(live[0][1]["idle_ms"], 7)
        self.assertNotIn("latency_live_ms", live[-1][1])
        self.assertNotIn("latency_phase", live[-1][1])
        self.assertEqual(live[-1][1]["idle_ms"], 7)
        self.assertEqual(result["idle_ms"], 7)
        self.assertNotIn("latency_live_ms", result)
        self.assertEqual(result["download_mbps"], 25)
        self.assertEqual(result["upload_mbps"], 25)
        self.assertNotIn("live_fields", result)

    def test_one_estimator_tracks_gigabit_bytes_and_does_not_reselect_an_old_peak(self):
        meter = nettest._Throughput(0)
        meter.sample(0, 1)
        # Warm-up is excluded. Then 1 second at 1600 Mbps and 3 at 200 Mbps.
        meter.sample(2.5, 50_000_000)
        self.assertEqual(meter.sample(3.5, 250_000_000), 1600)
        self.assertEqual(meter.sample(4.5, 275_000_000), 900)
        self.assertEqual(meter.sample(5.5, 300_000_000), 2000 / 3)
        self.assertEqual(meter.sample(6.5, 325_000_000), 550)
        self.assertEqual(meter.rate, 550)  # Final is the latest live estimate, not 1600.

    def test_server_setup_delay_does_not_reduce_a_1600_mbps_transfer(self):
        meter = nettest._Throughput(0)
        for now in (0, 2.5, 4):
            self.assertEqual(meter.sample(now, 0), 0)
            self.assertFalse(meter.ready)
        # Data starts at 4 seconds: 200 MB each second is exactly 1,600 Mbps.
        meter.sample(4.2, 40_000_000)
        meter.sample(5.2, 240_000_000)
        meter.sample(6.7, 540_000_000)
        self.assertTrue(meter.ready)
        self.assertAlmostEqual(meter.sample(12, 1_600_000_000), 1600)

    def test_all_streams_start_immediately_without_speed_thresholds(self):
        clock = [0.0]
        started = []
        def worker(stop, counter, lock): pass
        class Thread:
            def __init__(self, **kwargs): pass
            def start(self): started.append(clock[0])
        class Sampler:
            samples = [7]
            def start(self): pass
            def stop(self): pass
        class Meter(nettest._Throughput):
            def sample(self, now, total):
                return super().sample(now, round(max(0, now - 4) * 200_000_000))
        diagnostics = {}
        with patch.object(nettest.time, 'perf_counter', side_effect=lambda: clock[0]), patch.object(nettest.time, 'sleep', side_effect=lambda seconds: clock.__setitem__(0, clock[0]+seconds)), patch.object(nettest.threading, 'Thread', Thread), patch.object(nettest, '_Sampler', Sampler), patch.object(nettest, '_Throughput', Meter):
            rate, _ = nettest._run_phase(worker, 10, 8, diagnostics=diagnostics)
        self.assertEqual(diagnostics['streams'], 8)
        self.assertEqual(started, [0.0] * 8)
        self.assertAlmostEqual(rate, 1600)

    def test_phase_last_live_sample_equals_final_result(self):
        clock = [0.0]
        def sleep(seconds): clock[0] += seconds
        def worker(stop, counter, lock): pass
        class Thread:
            def __init__(self, **kwargs): pass
            def start(self): pass
        class Sampler:
            samples = [7]
            def start(self): pass
            def stop(self): pass
        # Drive the real phase loop with a deterministic 100 MB/s counter.
        class Meter(nettest._Throughput):
            def sample(self, now, total):
                return super().sample(now, round(now * 100_000_000))
        live = []
        with patch.object(nettest.time, "perf_counter", side_effect=lambda: clock[0]), patch.object(nettest.time, "sleep", side_effect=sleep), patch.object(nettest.threading, "Thread", Thread), patch.object(nettest, "_Sampler", Sampler), patch.object(nettest, "_Throughput", Meter):
            result, latency = nettest._run_phase(worker, 5, 4, on_sample=lambda rate, samples: live.append(rate))
        self.assertAlmostEqual(result, 800)
        self.assertEqual(live[-1], result)
        self.assertGreater(len(live), 10)
        self.assertEqual(latency, [7])

    def test_upload_rejects_login_page_and_does_not_count_its_bytes(self):
        stop = threading.Event()
        counter = [0, {"url":"https://one.invalid", "backups":[("https://two.invalid","backup")]}]
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, n):
                if "one.invalid" in self.geturl():
                    return b"<"
                stop.set()
                return b""
        def send(request, **kwargs):
            self.assertEqual(sum(map(len, request.data)), 262144)
            return responses(Response())(request)
        with patch.object(nettest.urllib.request, "urlopen", side_effect=send), patch.object(stop, "wait", return_value=False):
            nettest._upload_worker(stop, counter, threading.Lock(), chunk=300_000)
        self.assertEqual(counter[0], 262144)
        self.assertEqual(counter[1]["server"], "backup")
        self.assertEqual(counter[1]["successful_uploads"], 1)

    def test_upload_reports_blocks_before_post_finishes(self):
        stop = threading.Event(); counter = [0, {}]
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): stop.set()
            def read(self, n): return b""
        observations = []
        def send(request, **kwargs):
            for block in request.data:
                observations.append(counter[0])
                self.assertLessEqual(len(block), 64 * 1024)
            return responses(Response())(request)
        with patch.object(nettest.urllib.request, "urlopen", side_effect=send), patch.object(nettest, "_ctx", return_value=None):
            nettest._upload_worker(stop, counter, threading.Lock(), chunk=200_000)
        self.assertEqual(observations, [0, 65536, 131072, 196608])
        self.assertEqual(counter[0], 200_000)
        self.assertEqual(counter[1]["successful_uploads"], 1)


if __name__ == "__main__": unittest.main()

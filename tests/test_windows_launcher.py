import errno
import importlib.util
import json
import tempfile
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

LAUNCHER = Path(__file__).resolve().parent.parent / "packaging" / "windows" / "launch.py"
spec = importlib.util.spec_from_file_location("sprechly_windows_launch", LAUNCHER)
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)


class PortTests(unittest.TestCase):
    def test_last_port_is_tried_first(self):
        self.assertEqual(launch.port_order(8003, range(8000, 8005)), [8003, 8000, 8001, 8002, 8004])
        for previous in (None, 9999):
            self.assertEqual(launch.port_order(previous, range(8000, 8003)), [8000, 8001, 8002])

    def test_first_port_that_binds_is_used(self):
        def make(port):
            if port != 8002:
                raise OSError(errno.EADDRINUSE, "in use")
            return port

        self.assertEqual(launch.bind_server(make, [8001, 8002, 8000]), 8002)
        with self.assertRaisesRegex(RuntimeError, "Ports 8000 to 8009 are"):
            launch.bind_server(make, [8009, 8000, 8001])

    def test_other_errors_are_not_reported_as_a_taken_port(self):
        def out_of_files(_port):
            raise OSError(errno.EMFILE, "Too many open files")

        with self.assertRaisesRegex(OSError, "Too many open files"):
            launch.bind_server(out_of_files, [8000, 8001])

    def test_usual_port_comes_back_after_another_program_frees_it(self):
        busy = set()

        class Bound:
            def __init__(self, port):
                if port in busy:
                    raise OSError(errno.EADDRINUSE, "in use")
                self.server_address = ("127.0.0.1", port)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "browser-port"

            def usual():
                httpd, preferred = launch.bind_usual_port(Bound, path, range(8000, 8003))
                return httpd.server_address[1], preferred

            busy.add(8000)
            self.assertEqual(usual(), (8001, 8001))
            busy.update({8001})
            busy.discard(8000)
            self.assertEqual(usual(), (8000, 8001))
            busy.clear()
            self.assertEqual(usual(), (8001, 8001))
            self.assertEqual(path.read_text(), "8001")

    def test_running_copy_is_waited_for_even_when_slow(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "running-app.lock"
            path.write_bytes(b"8003")
            answers = iter([False, False, True])
            self.assertEqual(launch.running_port(path, seconds=5, is_ready=lambda port: next(answers)), 8003)
            self.assertIsNone(launch.running_port(path, seconds=1, is_ready=lambda port: False))


def serve(reply):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.wfile.write(reply)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    return server


class ServesLibraryTests(unittest.TestCase):
    LIBRARY = "C:/Users/A/Sprechly/library"
    STATS = "C:/Users/A/Sprechly/stats.json"

    def check(self, reply):
        server = serve(reply)
        try:
            return launch.serves_library(server.server_address[1], self.LIBRARY, self.STATS)
        finally:
            server.shutdown()
            server.server_close()

    def status(self, library_dir=LIBRARY, stats_path=STATS):
        body = json.dumps({"local_app_request": True, "library_dir": library_dir, "stats_path": stats_path}).encode()
        return b"HTTP/1.0 200 OK\r\nContent-Length: %d\r\n\r\n%s" % (len(body), body)

    def test_only_sprechly_with_the_same_library_counts(self):
        self.assertTrue(self.check(self.status()))
        self.assertTrue(self.check(self.status("c:\\users\\a\\sprechly\\library") if launch.os.name == "nt" else self.status()))
        self.assertFalse(self.check(self.status("C:/code/sprechly/library")))

    def test_same_library_with_other_data_is_another_sprechly(self):
        # A checkout whose SPRECHLY_DATA_DIR shares the library keeps its own cards and stats.
        self.assertFalse(self.check(self.status(stats_path="C:/code/sprechly/.data/stats.json")))
        self.assertFalse(self.check(self.status(stats_path=None)))

    def test_a_redirect_to_sprechly_is_not_sprechly(self):
        sprechly = serve(self.status())
        try:
            location = f"http://127.0.0.1:{sprechly.server_address[1]}/api/status"
            self.assertFalse(self.check(b"HTTP/1.0 302 Found\r\nLocation: %s\r\n\r\n" % location.encode()))
        finally:
            sprechly.shutdown()
            sprechly.server_close()

    def test_program_that_does_not_speak_http_is_not_sprechly(self):
        for reply in (b"SSH-2.0-Other\r\n", b"HTTP/1.1 200 OK\r\nContent-Length: 99\r\n\r\n{", b"HTTP/1.0 200 OK\r\n\r\n[]"):
            with self.subTest(reply=reply):
                self.assertFalse(self.check(reply))


if __name__ == "__main__":
    unittest.main()

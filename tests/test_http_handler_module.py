import io
import tempfile
import unittest
from http import HTTPStatus
from pathlib import Path
from unittest import mock

import server
from sprechly import library as library_service
from sprechly import http_handler


def fake_handler(path="/"):
    handler = http_handler.SprechlyHandler.__new__(http_handler.SprechlyHandler)
    handler.path = path
    calls = []

    def record(name):
        def _record(*args):
            calls.append((name, args))

        return _record

    for name in (
        "handle_status_request",
        "handle_stats_summary_request",
        "handle_voice_previews_request",
        "handle_local_provider_status_request",
        "handle_local_provider_install_request",
        "handle_grammar_status_request",
        "handle_library_list_request",
        "handle_text_create_progress_request",
        "handle_vocab_deck_request",
        "handle_vocab_review_queue_request",
        "handle_stats_log_request",
        "handle_stats_streak_goal_request",
        "handle_library_preview_lines_request",
        "handle_text_create_request",
        "handle_speech_text_create_request",
        "handle_description_create_request",
        "handle_library_load_request",
        "handle_library_update_request",
        "handle_library_line_note_request",
        "handle_library_transcript_word_request",
        "handle_library_speech_meaning_request",
        "handle_library_speech_mark_request",
        "handle_grammar_download_request",
        "handle_grammar_reinstall_request",
        "handle_grammar_lookup_request",
        "handle_library_add_samples_request",
        "handle_library_delete_request",
        "handle_library_practice_request",
        "handle_library_playback_progress_request",
        "handle_vocab_meaning_request",
        "handle_vocab_save_request",
        "handle_vocab_review_submit_request",
        "handle_vocab_delete_request",
    ):
        setattr(handler, name, record(name))

    handler.respond_json = lambda status, payload: calls.append(("respond_json", (status, payload)))
    handler.send_error = lambda status, message=None: calls.append(("send_error", (status, message)))
    return handler, calls


class HttpHandlerModuleTests(unittest.TestCase):
    def test_media_routes_use_directory_even_when_slug_is_audio_or_video(self):
        for slug in ("demo", "audio", "video"):
            for media_kind, filename in (("audio", "001.mp3"), ("video", "source.mp4")):
                with self.subTest(slug=slug, media_kind=media_kind):
                    route = f"/library/{slug}/{media_kind}/{filename}"
                    handler, _calls = fake_handler(f"{route}?v=1")
                    self.assertEqual(handler.static_library_audio_route(route), media_kind == "audio")
                    self.assertEqual(handler.static_library_video_route(route), media_kind == "video")
                    self.assertEqual(handler.static_library_audio_request(), media_kind == "audio")
                    self.assertTrue(handler.static_library_media_request())

    def test_parses_single_http_byte_ranges(self):
        self.assertEqual(http_handler.parse_single_byte_range("bytes=100-199", 1000), (100, 199))
        self.assertEqual(http_handler.parse_single_byte_range("bytes=900-", 1000), (900, 999))
        self.assertEqual(http_handler.parse_single_byte_range("bytes=-100", 1000), (900, 999))
        self.assertIsNone(http_handler.parse_single_byte_range("", 1000))
        with self.assertRaises(ValueError):
            http_handler.parse_single_byte_range("bytes=1000-", 1000)
        with self.assertRaises(ValueError):
            http_handler.parse_single_byte_range("bytes=0-1,3-4", 1000)

    def test_library_audio_send_head_streams_requested_byte_range(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            audio_path = Path(tmpdir) / "episode.mp3"
            audio_path.write_bytes(bytes(range(100)))
            handler = http_handler.SprechlyHandler.__new__(http_handler.SprechlyHandler)
            handler.path = "/library/demo/audio/episode.mp3"
            handler.directory = str(Path(tmpdir))
            handler.headers = {"Range": "bytes=40-49"}
            handler.static_library_audio_path = lambda _path: audio_path
            responses = []
            headers = []
            handler.send_response = lambda status: responses.append(status)
            handler.send_header = lambda name, value: headers.append((name, value))
            handler.end_headers = lambda: None

            source = handler.send_head()
            output = io.BytesIO()
            handler.copyfile(source, output)
            source.close()

            self.assertEqual(responses, [HTTPStatus.PARTIAL_CONTENT])
            self.assertIn(("Accept-Ranges", "bytes"), headers)
            self.assertIn(("Content-Range", "bytes 40-49/100"), headers)
            self.assertIn(("Content-Length", "10"), headers)
            self.assertEqual(output.getvalue(), bytes(range(40, 50)))

    def test_cancelled_media_transfer_closes_connection_but_read_errors_propagate(self):
        for remaining in (None, 3):
            handler, _ = fake_handler()
            handler._library_audio_bytes_remaining = remaining
            sink = mock.Mock()
            sink.write.side_effect = ConnectionResetError()
            handler.copyfile(io.BytesIO(b"abc"), sink)
            self.assertTrue(handler.close_connection)
            self.assertIsNone(handler._library_audio_bytes_remaining)
            source = mock.Mock()
            source.read.side_effect = OSError("disk failure")
            with self.assertRaisesRegex(OSError, "disk failure"):
                handler.copyfile(source, sink)

    def test_server_configures_extracted_handler_runtime(self):
        self.assertIs(server.SprechlyHandler, http_handler.SprechlyHandler)
        self.assertIs(http_handler.get_handler_runtime(), server)

    def test_video_paths_are_confined_to_library_and_reject_traversal_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            library_dir = root / "library"
            video_dir = library_dir / "demo" / "video"
            video_dir.mkdir(parents=True)
            path = video_dir / "source.mp4"
            path.write_bytes(b"video")
            outside = root / "outside.mp4"
            outside.write_bytes(b"outside")
            (video_dir / "escape.mp4").symlink_to(outside)
            handler = http_handler.SprechlyHandler.__new__(http_handler.SprechlyHandler)
            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                self.assertEqual(handler.static_library_video_path("/library/demo/video/source.mp4"), path.resolve())
                for route in (
                    "/library/demo/video/escape.mp4", "/library/demo/video/missing.mp4",
                    "/library/demo/video/%2e%2e/source.mp4", "/library/demo/video/..%2fsource.mp4",
                    "/library/de%5Cmo/video/source.mp4", "/library/demo/video/item.json",
                ):
                    self.assertIsNone(handler.static_library_video_path(route), route)

    def test_get_routes_dispatch_to_expected_handlers(self):
        route_expectations = {
            "/api/status": ("handle_status_request", ()),
            "/api/stats/summary?year=2026&month=04": (
                "handle_stats_summary_request",
                ({"year": ["2026"], "month": ["04"]},),
            ),
            "/api/voice-previews": ("handle_voice_previews_request", ()),
            "/api/local-provider/status": ("handle_local_provider_status_request", ()),
            "/api/grammar/status": ("handle_grammar_status_request", ()),
            "/api/library/list": ("handle_library_list_request", ()),
            "/api/library/from-text/progress?operation_id=create-1": (
                "handle_text_create_progress_request",
                ({"operation_id": ["create-1"]},),
            ),
            "/api/vocab/deck?q=haus&bucket=due": (
                "handle_vocab_deck_request",
                ({"q": ["haus"], "bucket": ["due"]},),
            ),
            "/api/vocab/review?limit=5": ("handle_vocab_review_queue_request", ({"limit": ["5"]},)),
        }

        for route, expected_call in route_expectations.items():
            with self.subTest(route=route):
                handler, calls = fake_handler(route)

                handler.do_GET()

                self.assertEqual(calls, [expected_call])

    def test_post_routes_dispatch_to_expected_handlers(self):
        route_expectations = {
            "/api/stats/streak-goal": "handle_stats_streak_goal_request",
            "/api/stats/log": "handle_stats_log_request",
            "/api/library/preview-lines": "handle_library_preview_lines_request",
            "/api/library/from-text": "handle_text_create_request",
            "/api/library/speech-text": "handle_speech_text_create_request",
            "/api/library/from-description": "handle_description_create_request",
            "/api/library/load": "handle_library_load_request",
            "/api/library/update": "handle_library_update_request",
            "/api/library/line-note": "handle_library_line_note_request",
            "/api/library/transcript-word": "handle_library_transcript_word_request",
            "/api/library/speech-meaning": "handle_library_speech_meaning_request",
            "/api/library/speech-mark": "handle_library_speech_mark_request",
            "/api/grammar/download": "handle_grammar_download_request",
            "/api/grammar/reinstall": "handle_grammar_reinstall_request",
            "/api/grammar/lookup": "handle_grammar_lookup_request",
            "/api/local-provider/install": "handle_local_provider_install_request",
            "/api/library/add-samples": "handle_library_add_samples_request",
            "/api/library/delete": "handle_library_delete_request",
            "/api/library/practice": "handle_library_practice_request",
            "/api/library/playback-progress": "handle_library_playback_progress_request",
            "/api/vocab/meaning": "handle_vocab_meaning_request",
            "/api/vocab/save": "handle_vocab_save_request",
            "/api/vocab/review": "handle_vocab_review_submit_request",
            "/api/vocab/delete": "handle_vocab_delete_request",
        }

        for route, expected_name in route_expectations.items():
            with self.subTest(route=route):
                handler, calls = fake_handler(route)

                handler.do_POST()

                self.assertEqual(calls, [(expected_name, ())])

    def test_unknown_api_routes_return_json_404(self):
        handler, calls = fake_handler("/api/missing")

        handler.do_GET()

        self.assertEqual(calls, [("respond_json", (HTTPStatus.NOT_FOUND, {"error": "Unknown endpoint."}))])

    def test_unknown_non_api_post_uses_send_error(self):
        handler, calls = fake_handler("/missing")

        handler.do_POST()

        self.assertEqual(calls, [("send_error", (HTTPStatus.NOT_FOUND, "Unknown endpoint"))])

    def test_library_audio_responses_disable_browser_cache(self):
        handler, _calls = fake_handler("/library/demo/audio/001.mp3?v=2026-05-19")
        handler.request_version = "HTTP/1.1"
        handler._headers_buffer = []
        sent_headers = []
        handler.send_header = lambda key, value: sent_headers.append((key, value))
        handler.flush_headers = lambda: None

        handler.end_headers()

        self.assertIn(("Cache-Control", "no-store, max-age=0"), sent_headers)
        self.assertIn(("Pragma", "no-cache"), sent_headers)
        self.assertIn(("Expires", "0"), sent_headers)

    def test_app_files_are_checked_for_updates_on_every_load(self):
        for path, checked in (
            ("/", True),
            ("/index.html", True),
            ("/static/js/app.js", True),
            ("/static/css/main.css?v=1", True),
            ("/assets/icon.png", False),
            ("/api/status", False),
        ):
            with self.subTest(path=path):
                handler, _calls = fake_handler(path)
                handler.request_version = "HTTP/1.1"
                handler._headers_buffer = []
                sent_headers = []
                handler.send_header = lambda key, value: sent_headers.append((key, value))
                handler.flush_headers = lambda: None

                handler.end_headers()

                cache_headers = [value for key, value in sent_headers if key == "Cache-Control"]
                self.assertEqual(cache_headers, ["no-cache"] if checked else [])

    def test_library_audio_static_paths_use_library_storage(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            audio_path = tmp_root / "library" / "demo" / "audio" / "001.mp3"
            audio_path.parent.mkdir(parents=True)
            audio_path.write_bytes(b"audio")

            class FakeRuntime:
                ASSET_ROOT = tmp_root / "assets"
                LIBRARY_DIR = tmp_root / "library"

                def audio_storage_path_from_url(self, audio_url):
                    self.audio_url = audio_url
                    return library_service.audio_storage_path_from_url(audio_url, library_dir=self.LIBRARY_DIR)

            runtime = FakeRuntime()
            handler = http_handler.SprechlyHandler.__new__(http_handler.SprechlyHandler)

            with mock.patch.object(http_handler, "_RUNTIME", runtime):
                translated = handler.translate_path("/library/demo/audio/001.mp3?v=2026-05-19")

            self.assertEqual(translated, str(audio_path.resolve()))
            self.assertEqual(runtime.audio_url, "/library/demo/audio/001.mp3")

    def test_library_audio_static_paths_reject_directories_and_escapes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            audio_dir = tmp_root / "library" / "demo" / "audio"
            audio_dir.mkdir(parents=True)
            escaped_file = tmp_root / "library" / "demo" / "001.mp3"
            escaped_file.write_bytes(b"not audio")

            class FakeRuntime:
                ASSET_ROOT = tmp_root / "assets"
                LIBRARY_DIR = tmp_root / "library"

                def audio_storage_path_from_url(self, audio_url):
                    return library_service.audio_storage_path_from_url(audio_url, library_dir=self.LIBRARY_DIR)

            handler = http_handler.SprechlyHandler.__new__(http_handler.SprechlyHandler)

            with mock.patch.object(http_handler, "_RUNTIME", FakeRuntime()):
                self.assertIsNone(handler.static_library_audio_path("/library/demo/audio/.."))
                self.assertIsNone(handler.static_library_audio_path("/library/de%5Cmo/audio/001.mp3"))
                self.assertIsNone(handler.static_library_audio_path("/library/demo/audio/..%5C001.mp3"))
                self.assertIsNone(handler.static_library_audio_path("/library/D%3Afoo/audio/001.mp3"))
                self.assertIsNone(handler.static_library_audio_path("/library/demo/audio/D%3A001.mp3"))

    def test_read_json_body_reports_valid_payload_or_parse_error(self):
        handler, _calls = fake_handler()
        handler.rfile = io.BytesIO(b'{"ok": true}')
        handler.headers = {"Content-Length": "12"}

        payload, error = handler.read_json_body()

        self.assertEqual(payload, {"ok": True})
        self.assertIsNone(error)

        handler.rfile = io.BytesIO(b"{")
        handler.headers = {"Content-Length": "1"}

        payload, error = handler.read_json_body()

        self.assertIsNone(payload)
        self.assertEqual(error, {"error": "Invalid JSON body."})

        for raw, length in [(b"{}", "3"), (b"{}", "-1"), (b"{}", "bad"), (b"\xff", "1"), (b"[]", "2")]:
            with self.subTest(raw=raw, length=length):
                handler.rfile = io.BytesIO(raw)
                handler.headers = {"Content-Length": length}
                payload, error = handler.read_json_body()
                self.assertIsNone(payload)
                self.assertIn("error", error)

    def test_read_multipart_form_returns_fields_and_files(self):
        boundary = "sprechly-test-boundary"
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="title"\r\n\r\n'
            "Episode 600\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="audio"; filename="episode.mp3"\r\n'
            "Content-Type: audio/mpeg\r\n\r\n"
        ).encode("utf-8") + b"ID3" + (b"a" * 2048) + b"\r\n" + f"--{boundary}--\r\n".encode("utf-8")
        handler, _calls = fake_handler()
        handler.rfile = io.BytesIO(body)
        handler.headers = {
            "Content-Length": str(len(body)),
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        }

        fields, files, error = handler.read_multipart_form(max_bytes=4096)

        self.assertIsNone(error)
        self.assertEqual(fields, {"title": "Episode 600"})
        self.assertEqual(files["audio"]["filename"], "episode.mp3")
        self.assertEqual(files["audio"]["content_type"], "audio/mpeg")
        self.assertNotIn("data", files["audio"])
        self.assertEqual(files["audio"]["size"], 2051)
        self.assertNotIsInstance(files["audio"]["file"], io.BytesIO)
        self.assertEqual(files["audio"]["file"].read(), b"ID3" + (b"a" * 2048))
        handler.close_multipart_files(files)
        self.assertTrue(files["audio"]["file"].closed)

        handler.rfile = io.BytesIO(body)
        _fields, _files, error = handler.read_multipart_form(max_bytes=10)
        self.assertEqual(error, {"error": "The Easy German import is too large."})

    def test_read_multipart_form_rejects_truncated_body(self):
        handler, _calls = fake_handler()
        handler.rfile = io.BytesIO(b"truncated")
        handler.headers = {
            "Content-Length": "20",
            "Content-Type": "multipart/form-data; boundary=test",
        }

        fields, files, error = handler.read_multipart_form()

        self.assertIsNone(fields)
        self.assertIsNone(files)
        self.assertEqual(error, {"error": "Invalid multipart form upload."})

    def test_read_multipart_form_streams_large_files_in_bounded_chunks(self):
        boundary = "streaming-boundary"
        payload = b"ID3" + (b"x" * (2 * 1024 * 1024))
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="audio"; filename="large.mp3"\r\n'
            "Content-Type: audio/mpeg\r\n\r\n"
        ).encode() + payload + f"\r\n--{boundary}--\r\n".encode()

        class BoundedReadStream(io.BytesIO):
            def read(self, size=-1):
                self.assert_bounded(size)
                return super().read(size)

            @staticmethod
            def assert_bounded(size):
                if size < 0 or size > 64 * 1024:
                    raise AssertionError(f"multipart parser requested an oversized read: {size}")

        handler, _calls = fake_handler()
        handler.rfile = BoundedReadStream(body)
        handler.headers = {
            "Content-Length": str(len(body)),
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        }

        fields, files, error = handler.read_multipart_form(max_bytes=len(body))

        self.assertIsNone(error)
        self.assertEqual(fields, {})
        self.assertEqual(files["audio"]["size"], len(payload))
        self.assertEqual(files["audio"]["file"].read(), payload)
        handler.close_multipart_files(files)


if __name__ == "__main__":
    unittest.main()

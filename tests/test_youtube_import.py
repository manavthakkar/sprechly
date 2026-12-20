import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from threading import Barrier, Thread
from unittest import mock

import server
from sprechly import youtube_import


class FakeTranscript:
    def __init__(
        self,
        language_code,
        snippets=None,
        *,
        is_generated=False,
        translation_languages=None,
        translated=None,
    ):
        self.language_code = language_code
        self.language = language_code
        self.is_generated = is_generated
        self.translation_languages = translation_languages or []
        self.snippets = snippets or []
        self.translated = translated

    def translate(self, language_code):
        if self.translated is None:
            raise RuntimeError("translation unavailable")
        return self.translated

    def fetch(self):
        return self.snippets


class YouTubeImportTests(unittest.TestCase):
    def test_audio_and_video_use_packaged_javascript_runtime(self):
        packaged_deno = mock.Mock(find_deno_bin=mock.Mock(return_value="/env/deno/deno"))
        for download, extension in (
            (youtube_import.download_youtube_audio, "m4a"),
            (youtube_import.download_youtube_video, "mp4"),
        ):
            with self.subTest(extension=extension), tempfile.TemporaryDirectory() as tmpdir:
                captured = {}

                class FakeYoutubeDL:
                    def __init__(self, options):
                        captured.update(options)

                    def __enter__(self):
                        return self

                    def __exit__(self, *_args):
                        return False

                    def download(self, _urls):
                        Path(captured["outtmpl"].replace("%(ext)s", extension)).write_bytes(b"media")

                with mock.patch.dict("sys.modules", {"deno": packaged_deno}):
                    path = download("https://youtu.be/sBK-YRFu9CI", tmpdir, ydl_factory=FakeYoutubeDL)

                self.assertEqual(path.suffix, f".{extension}")
                self.assertEqual(captured["js_runtimes"]["deno"]["path"], "/env/deno/deno")
                self.assertFalse(captured.get("no_warnings", False))

    def test_audio_and_video_report_real_error_without_signed_urls(self):
        error = RuntimeError(
            "\x1b[0;31mERROR:\x1b[0m unable to download video data: HTTP Error 403: Forbidden "
            "https://example.com/audio?token=private-token"
        )

        class FailingYoutubeDL:
            def __init__(self, _options):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def download(self, _urls):
                raise error

        for download, error_type in (
            (youtube_import.download_youtube_audio, youtube_import.YouTubeAudioImportError),
            (youtube_import.download_youtube_video, youtube_import.YouTubeVideoImportError),
        ):
            with self.subTest(download=download.__name__), tempfile.TemporaryDirectory() as tmpdir:
                with self.assertRaises(error_type) as raised:
                    download("https://youtu.be/sBK-YRFu9CI", tmpdir, ydl_factory=FailingYoutubeDL)
                message = str(raised.exception)
                self.assertIn("HTTP Error 403: Forbidden", message)
                self.assertNotIn("private-token", message)
                self.assertNotIn("\x1b", message)
                self.assertIs(raised.exception.__cause__, error)

    def test_download_errors_hide_technical_details(self):
        logger = youtube_import._YouTubeDownloadLogger()
        for error in (
            "\x1b[0;31mERROR:\x1b[0m \n[download] Got error: (<HTTPSConnection(host='rr5---sn.googlevideo.com', port=443) "
            "at 0x1d39f76da30>, 'Connection to rr5---sn.googlevideo.com timed out. (connect timeout=20.0)')",
            "ERROR: [youtube] sBK-YRFu9CI: Unable to download API page: [Errno 11001] getaddrinfo failed "
            "(caused by TransportError('[Errno 11001] getaddrinfo failed'))",
        ):
            with self.subTest(error=error):
                self.assertEqual(
                    youtube_import._youtube_download_error("audio", RuntimeError(error), logger),
                    "Could not download audio from YouTube because the connection was interrupted or too slow. "
                    "Check your internet connection and try again.",
                )
        self.assertEqual(
            youtube_import._youtube_download_error("audio", RuntimeError(
                "ERROR: [youtube] sBK-YRFu9CI: Unable to download webpage: HTTP Error 429: Too Many Requests "
                "(caused by <HTTPError 429: Too Many Requests>); please report this issue on  https://example.com"
            ), logger),
            "Could not download audio from YouTube. Unable to download webpage: HTTP Error 429: Too Many Requests",
        )

    def test_dropped_connection_is_retried(self):
        import yt_dlp

        options = youtube_import._youtube_download_options(
            Path("unused"), "source", youtube_import._YouTubeDownloadLogger(),
        )
        with mock.patch("time.sleep"), yt_dlp.YoutubeDL(options) as ydl:
            downloader = yt_dlp.downloader.http.HttpFD(ydl, ydl.params)
            with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(
                ydl, "urlopen", side_effect=yt_dlp.networking.exceptions.TransportError("timed out"),
            ) as urlopen, self.assertRaises(Exception):
                downloader.real_download(str(Path(tmpdir) / "source.m4a"), {"url": "https://example.com/a"})
        self.assertEqual(urlopen.call_count, 4)

    def test_missing_javascript_support_explains_environment_setup(self):
        for warning in ("No supported JavaScript runtime could be found", "JavaScript challenge solver unavailable"):
            with self.subTest(warning=warning), tempfile.TemporaryDirectory() as tmpdir:
                class FailingYoutubeDL:
                    def __init__(self, options):
                        self.logger = options["logger"]

                    def __enter__(self):
                        return self

                    def __exit__(self, *_args):
                        return False

                    def download(self, _urls):
                        self.logger.warning(warning)
                        raise RuntimeError("ERROR: Requested format is not available")

                with self.assertRaises(youtube_import.YouTubeAudioImportError) as raised:
                    youtube_import.download_youtube_audio(
                        "https://youtu.be/sBK-YRFu9CI", tmpdir, ydl_factory=FailingYoutubeDL,
                    )
                self.assertIn("Requested format is not available", str(raised.exception))
                self.assertIn("uv sync", str(raised.exception))
                self.assertIn("uv run python server.py", str(raised.exception))

    def test_optional_video_download_is_saved_preserved_or_falls_back(self):
        for choice, fails in ((False, False), (True, False), (True, True)):
            with self.subTest(choice=choice, fails=fails), tempfile.TemporaryDirectory() as tmpdir:
                root = Path(tmpdir)
                library_dir, cache_dir = root / "library", root / "cache"
                library_dir.mkdir()
                cache_dir.mkdir()

                def fake_download(_url, output_dir, filename_base="source", extension="mp3"):
                    path = Path(output_dir) / f"{filename_base}.{extension}"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b"test media")
                    return path

                def fake_video(*args, **kwargs):
                    if fails:
                        raise youtube_import.YouTubeVideoImportError("Video unavailable")
                    return fake_download(*args, **kwargs, extension="mp4")

                progress = []
                with (
                    mock.patch.object(server, "LIBRARY_DIR", library_dir),
                    mock.patch.object(server, "CACHE_DIR", cache_dir),
                    mock.patch.object(youtube_import, "fetch_german_transcript", return_value={
                        "snippets": [{"text": "Hallo Welt", "start": 4, "duration": 6}], "language_code": "de",
                    }),
                    mock.patch.object(youtube_import, "download_youtube_audio", side_effect=fake_download),
                    mock.patch.object(youtube_import, "download_youtube_video", side_effect=fake_video) as download,
                ):
                    item = server.create_youtube_library_item("Video demo", "https://youtu.be/nGFZAe2az9Q",
                                                              download_video=choice, progress_callback=progress.append)
                    self.assertEqual(download.call_count, int(choice))
                    self.assertEqual(progress[-1]["total"], 7 if choice else 6)
                    self.assertEqual("downloading_video" in [p["phase"] for p in progress], choice)
                    self.assertTrue((library_dir / item["slug"] / "audio" / "001.mp3").is_file())
                    if choice and not fails:
                        self.assertEqual(item["video_url"], f"/library/{item['slug']}/video/source.mp4")
                        path = library_dir / item["slug"] / "video" / "source.mp4"
                        self.assertEqual(path.read_bytes(), b"test media")
                        item["favorite"] = True
                        server.write_saved_item(item)
                        self.assertEqual(server.load_saved_item(item["slug"])["video_url"], item["video_url"])
                        self.assertTrue(path.is_file())
                        server.delete_saved_item(item["slug"])
                        self.assertFalse(path.exists())
                    else:
                        self.assertNotIn("video_url", item)
                        self.assertEqual("video_download_error" in item, fails)

    def test_video_import_job_forwards_choice_and_progress_total(self):
        class ImmediateThread:
            def __init__(self, target, **_kwargs):
                self.target = target

            def start(self):
                self.target()

        with (
            mock.patch.object(server, "Thread", ImmediateThread),
            mock.patch.object(server, "YOUTUBE_IMPORT_JOBS", {}),
            mock.patch.object(server, "create_youtube_library_item", return_value={"slug": "demo"}) as create,
        ):
            status = server.start_youtube_import_job("Demo", "https://youtu.be/nGFZAe2az9Q", download_video=True)
        self.assertTrue(create.call_args.kwargs["download_video"])
        self.assertEqual(status["phase"], "complete")
        self.assertEqual(status["current"], 7)
        self.assertEqual(status["total"], 7)

    def test_video_download_uses_single_browser_compatible_stream_and_ignores_partial_files(self):
        captured = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured.update(options)

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def download(self, _urls):
                Path(captured["outtmpl"].replace("%(ext)s", "mp4.part")).write_bytes(b"partial")

        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(youtube_import.YouTubeVideoImportError):
                youtube_import.download_youtube_video("https://youtu.be/nGFZAe2az9Q", tmpdir, ydl_factory=FakeYoutubeDL)
            (Path(tmpdir) / "source.mp4").write_bytes(b"video")
            path = youtube_import.download_youtube_video("https://youtu.be/nGFZAe2az9Q", tmpdir, ydl_factory=FakeYoutubeDL)
            self.assertEqual(path.name, "source.mp4")
        self.assertIn("[height<=480]", captured["format"])
        self.assertIn("[vcodec^=avc1]", captured["format"])
        self.assertNotIn("+", captured["format"])
        self.assertNotIn("postprocessors", captured)
        self.assertTrue(captured["noplaylist"])

    def test_video_download_reextracts_after_403_without_resuming_a_different_stream(self):
        attempts = []
        url = "https://www.youtube.com/watch?v=c4nE091F970"

        class FakeYoutubeDL:
            def __init__(self, options):
                self.options = options
                attempts.append(self)

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def download(self, urls):
                self.urls = urls
                target = Path(self.options["outtmpl"].replace("%(ext)s", "mp4"))
                partial = target.with_suffix(".mp4.part")
                if len(attempts) == 1:
                    partial.write_bytes(b"rejected stream")
                    raise RuntimeError("ERROR: unable to download video data: HTTP Error 403: Forbidden")
                previous = partial.read_bytes() if self.options.get("continuedl", True) else b""
                target.write_bytes(previous + b"fresh video")
                partial.unlink()

        with tempfile.TemporaryDirectory() as tmpdir:
            path = youtube_import.download_youtube_video(url, tmpdir, ydl_factory=FakeYoutubeDL)
            self.assertEqual(path.read_bytes(), b"fresh video")
            self.assertFalse(path.with_suffix(".mp4.part").exists())
        self.assertEqual(len(attempts), 2)
        self.assertEqual([attempt.urls for attempt in attempts], [[url], [url]])

    def test_video_download_retry_is_bounded_and_skips_permanent_errors(self):
        for reason, expected_attempts in (
            ("unable to download video data: HTTP Error 403: Forbidden", 2),
            ("unable to download video data: HTTP Error 404: Not Found", 1),
            ("Requested format is not available", 1),
            ("This video is private", 1),
        ):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as tmpdir:
                attempts = []
                error = RuntimeError(f"ERROR: {reason}")

                class FailingYoutubeDL:
                    def __init__(self, _options):
                        attempts.append(self)

                    def __enter__(self):
                        return self

                    def __exit__(self, *_args):
                        return False

                    def download(self, _urls):
                        raise error

                with self.assertRaises(youtube_import.YouTubeVideoImportError) as raised:
                    youtube_import.download_youtube_video(
                        "https://www.youtube.com/watch?v=c4nE091F970", tmpdir, ydl_factory=FailingYoutubeDL,
                    )
                self.assertEqual(len(attempts), expected_attempts)
                self.assertIn(reason, str(raised.exception))
                self.assertIs(raised.exception.__cause__, error)

    def test_extracts_video_id_from_common_urls(self):
        cases = {
            "https://www.youtube.com/watch?v=nGFZAe2az9Q": "nGFZAe2az9Q",
            "https://youtu.be/nGFZAe2az9Q?t=4": "nGFZAe2az9Q",
            "https://www.youtube.com/embed/nGFZAe2az9Q": "nGFZAe2az9Q",
            "https://www.youtube.com/shorts/nGFZAe2az9Q": "nGFZAe2az9Q",
            "music.youtube.com/watch?v=nGFZAe2az9Q": "nGFZAe2az9Q",
        }
        for url, expected in cases.items():
            with self.subTest(url=url):
                self.assertEqual(youtube_import.extract_youtube_video_id(url), expected)

    def test_invalid_youtube_url_raises_clear_error(self):
        with self.assertRaisesRegex(ValueError, "Could not find a YouTube video ID"):
            youtube_import.extract_youtube_video_id("https://example.com/watch?v=nGFZAe2az9Q")

    def test_missing_transcript_dependency_mentions_active_environment(self):
        original_import = __import__

        def blocked_import(name, *args, **kwargs):
            if name == "youtube_transcript_api":
                raise ImportError("missing")
            return original_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", side_effect=blocked_import):
            with self.assertRaisesRegex(
                youtube_import.YouTubeTranscriptImportError,
                "Python environment.*uv run python server.py.*virtual environment.*pip install -e",
            ):
                youtube_import.list_transcripts("nGFZAe2az9Q")

    def test_missing_audio_dependency_mentions_active_environment(self):
        original_import = __import__

        def blocked_import(name, *args, **kwargs):
            if name == "yt_dlp":
                raise ImportError("missing")
            return original_import(name, *args, **kwargs)

        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch("builtins.__import__", side_effect=blocked_import):
                with self.assertRaisesRegex(
                    youtube_import.YouTubeAudioImportError,
                    "Python environment.*uv run python server.py.*virtual environment.*pip install -e",
                ):
                    youtube_import.download_youtube_audio(
                        "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                        tmpdir,
                    )

    def test_selects_manual_german_before_generated_and_de_variant(self):
        manual_variant = FakeTranscript("de-DE")
        generated_de = FakeTranscript("de", is_generated=True)

        selected, translated = youtube_import.select_german_transcript([generated_de, manual_variant])

        self.assertIs(selected, manual_variant)
        self.assertFalse(translated)

    def test_uses_german_translation_fallback_when_available(self):
        translated_de = FakeTranscript("de")
        english = FakeTranscript(
            "en",
            translation_languages=[{"language_code": "de"}],
            translated=translated_de,
        )

        selected, translated = youtube_import.select_german_transcript([english])

        self.assertIs(selected, translated_de)
        self.assertTrue(translated)

    def test_fails_when_no_german_transcript_or_translation_available(self):
        with self.assertRaisesRegex(youtube_import.YouTubeTranscriptImportError, "German transcript"):
            youtube_import.select_german_transcript([FakeTranscript("en")])

    def test_transcript_text_and_interpolated_word_timings(self):
        snippets = [
            {"text": "Hallo schöne Welt", "start": 10.0, "duration": 6.0},
            {"text": "Noch ein Satz.", "start": 20.0, "duration": 3.0},
        ]

        payload = youtube_import.build_transcript_payload(snippets)

        self.assertEqual(payload["text"], "Hallo schöne Welt Noch ein Satz.")
        self.assertEqual([item["word"] for item in payload["word_timings"][:3]], ["Hallo", "schöne", "Welt"])
        self.assertEqual(
            [(item["start"], item["end"]) for item in payload["word_timings"][:3]],
            [(10.0, 12.0), (12.0, 14.0), (14.0, 16.0)],
        )

    def test_transcript_words_match_frontend_word_token_boundaries(self):
        self.assertEqual(
            youtube_import.transcript_words("E-Mail kostet 3,5 Euro um 10:30."),
            ["E-Mail", "kostet", "3,5", "Euro", "um", "10:30"],
        )

        payload = youtube_import.build_transcript_payload([
            {"text": "E-Mail kostet 3,5 Euro", "start": 1.0, "duration": 4.0},
        ])

        self.assertEqual(
            [item["word"] for item in payload["word_timings"]],
            ["E-Mail", "kostet", "3,5", "Euro"],
        )

    def test_overlapping_transcript_timings_are_spaced_for_playback(self):
        snippets = [
            {"text": "Deutsch lernen war gestern Deutsch", "start": 0.2, "duration": 5.2},
            {"text": "erleben ist heute es ist Zeit", "start": 2.3, "duration": 5.2},
        ]

        timings = youtube_import.build_transcript_payload(snippets)["word_timings"]
        starts = [item["start"] for item in timings]
        deltas = [round(next_start - start, 3) for start, next_start in zip(starts, starts[1:])]

        self.assertEqual([item["word"] for item in timings[:6]], [
            "Deutsch",
            "lernen",
            "war",
            "gestern",
            "Deutsch",
            "erleben",
        ])
        self.assertTrue(all(delta >= 0.26 for delta in deltas))
        self.assertGreater(timings[5]["start"], timings[4]["start"])
        self.assertLess(timings[4]["start"], 2.0)

    def test_create_youtube_library_item_saves_source_audio_provenance_timing_and_tags(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            cache_dir = Path(tmpdir) / "cache"
            library_dir.mkdir(parents=True)
            cache_dir.mkdir(parents=True)

            def fake_fetch(_video_id):
                return {
                    "snippets": [
                        {"text": "Hallo schöne Welt", "start": 4.0, "duration": 6.0},
                    ],
                    "language_code": "de",
                    "is_generated": False,
                    "is_translated": False,
                }

            def fake_download(_url, output_dir, filename_base="source"):
                path = Path(output_dir) / f"{filename_base}.mp3"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"audio")
                return path

            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
                mock.patch.object(server.youtube_import_service, "fetch_german_transcript", side_effect=fake_fetch),
                mock.patch.object(server.youtube_import_service, "download_youtube_audio", side_effect=fake_download),
            ):
                item = server.create_youtube_library_item(
                    "YouTube Demo",
                    "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                    tags=["Existing", "Neu"],
                )

            saved = json.loads((library_dir / item["slug"] / "item.json").read_text(encoding="utf-8"))
            self.assertEqual(item["source_type"], "speech")
            self.assertEqual(item["source_kind"], "youtube")
            self.assertEqual(item["youtube_video_id"], "nGFZAe2az9Q")
            self.assertEqual(item["tags"], ["Existing", "Neu"])
            self.assertEqual(item["lines"][0]["english"], "")
            self.assertEqual(item["lines"][0]["audio_url"], f"/library/{item['slug']}/audio/001.mp3")
            self.assertEqual(item["lines"][0]["word_timings"][1]["start"], 6.0)
            self.assertTrue((library_dir / item["slug"] / "audio" / "001.mp3").is_file())
            self.assertEqual(saved["source_kind"], "youtube")

    def test_concurrent_youtube_imports_with_same_title_reserve_distinct_slugs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            cache_dir = Path(tmpdir) / "cache"
            library_dir.mkdir(parents=True)
            cache_dir.mkdir(parents=True)
            barrier = Barrier(2)
            results = []
            errors = []

            def fake_fetch(_video_id):
                barrier.wait(timeout=5)
                return {
                    "snippets": [
                        {"text": "Hallo Welt", "start": 0.0, "duration": 2.0},
                    ],
                    "language_code": "de",
                    "is_generated": False,
                    "is_translated": False,
                }

            def fake_download(_url, output_dir, filename_base="source"):
                path = Path(output_dir) / f"{filename_base}.mp3"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"audio")
                return path

            def import_item():
                try:
                    results.append(server.create_youtube_library_item(
                        "Same Title",
                        "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                    ))
                except Exception as exc:
                    errors.append(exc)

            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
                mock.patch.object(server.youtube_import_service, "fetch_german_transcript", side_effect=fake_fetch),
                mock.patch.object(server.youtube_import_service, "download_youtube_audio", side_effect=fake_download),
            ):
                threads = [Thread(target=import_item), Thread(target=import_item)]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join(timeout=10)

            self.assertFalse(errors)
            self.assertEqual(len(results), 2)
            slugs = sorted(item["slug"] for item in results)
            self.assertEqual(slugs, ["same-title", "same-title-1"])
            for slug in slugs:
                self.assertTrue((library_dir / slug / "item.json").is_file())
                self.assertTrue((library_dir / slug / "audio" / "001.mp3").is_file())
                self.assertFalse((library_dir / slug / ".import-reservation").exists())

    def test_youtube_import_reuses_slug_after_stale_reservation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            cache_dir = Path(tmpdir) / "cache"
            stale_dir = library_dir / "stale-title"
            stale_dir.mkdir(parents=True)
            cache_dir.mkdir(parents=True)
            (stale_dir / ".import-reservation").write_text("2026-06-01T00:00:00+00:00", encoding="utf-8")

            def fake_fetch(_video_id):
                return {
                    "snippets": [
                        {"text": "Hallo Welt", "start": 0.0, "duration": 2.0},
                    ],
                    "language_code": "de",
                    "is_generated": False,
                    "is_translated": False,
                }

            def fake_download(_url, output_dir, filename_base="source"):
                path = Path(output_dir) / f"{filename_base}.mp3"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"audio")
                return path

            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
                mock.patch.object(server.youtube_import_service, "fetch_german_transcript", side_effect=fake_fetch),
                mock.patch.object(server.youtube_import_service, "download_youtube_audio", side_effect=fake_download),
            ):
                item = server.create_youtube_library_item(
                    "Stale Title",
                    "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                )

            self.assertEqual(item["slug"], "stale-title")
            self.assertTrue((library_dir / "stale-title" / "item.json").is_file())
            self.assertFalse((library_dir / "stale-title" / ".import-reservation").exists())

    def test_youtube_import_reuses_slug_after_expired_reservation_marker(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            cache_dir = Path(tmpdir) / "cache"
            stale_dir = library_dir / "expired-title"
            stale_dir.mkdir(parents=True)
            cache_dir.mkdir(parents=True)
            expired_at = server.utc_now() - timedelta(seconds=server.SAVED_ITEM_RESERVATION_TTL_SECONDS + 60)
            (stale_dir / ".import-reservation").write_text(
                json.dumps({
                    "pid": 123456,
                    "session_id": "previous-session",
                    "created_at": expired_at.isoformat(),
                }),
                encoding="utf-8",
            )

            def fake_fetch(_video_id):
                return {
                    "snippets": [
                        {"text": "Hallo Welt", "start": 0.0, "duration": 2.0},
                    ],
                    "language_code": "de",
                    "is_generated": False,
                    "is_translated": False,
                }

            def fake_download(_url, output_dir, filename_base="source"):
                path = Path(output_dir) / f"{filename_base}.mp3"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"audio")
                return path

            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
                mock.patch.object(server.youtube_import_service, "fetch_german_transcript", side_effect=fake_fetch),
                mock.patch.object(server.youtube_import_service, "download_youtube_audio", side_effect=fake_download),
            ):
                item = server.create_youtube_library_item(
                    "Expired Title",
                    "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                )

            self.assertEqual(item["slug"], "expired-title")
            self.assertTrue((library_dir / "expired-title" / "item.json").is_file())
            self.assertFalse((library_dir / "expired-title" / ".import-reservation").exists())

    def test_stale_reservation_cleanup_keeps_partial_item_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            partial_dir = library_dir / "partial-title"
            audio_path = partial_dir / "audio" / "001.mp3"
            audio_path.parent.mkdir(parents=True)
            audio_path.write_bytes(b"audio")
            expired_at = server.utc_now() - timedelta(seconds=server.SAVED_ITEM_RESERVATION_TTL_SECONDS + 60)
            marker = partial_dir / ".import-reservation"
            marker.write_text(
                json.dumps({
                    "pid": 123456,
                    "session_id": "previous-session",
                    "created_at": expired_at.isoformat(),
                }),
                encoding="utf-8",
            )

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                removed = server.discard_stale_saved_item_reservation("partial-title")

            self.assertFalse(removed)
            self.assertTrue(marker.exists())
            self.assertTrue(audio_path.is_file())

    def test_create_youtube_library_item_saves_canonical_clickable_source(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            cache_dir = Path(tmpdir) / "cache"
            library_dir.mkdir(parents=True)
            cache_dir.mkdir(parents=True)

            def fake_fetch(_video_id):
                return {
                    "snippets": [
                        {"text": "Hallo Welt", "start": 0.0, "duration": 2.0},
                    ],
                    "language_code": "de",
                    "is_generated": False,
                    "is_translated": False,
                }

            def fake_download(_url, output_dir, filename_base="source"):
                path = Path(output_dir) / f"{filename_base}.mp3"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"audio")
                return path

            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
                mock.patch.object(server.youtube_import_service, "fetch_german_transcript", side_effect=fake_fetch),
                mock.patch.object(server.youtube_import_service, "download_youtube_audio", side_effect=fake_download),
            ):
                item = server.create_youtube_library_item(
                    "Music Demo",
                    "music.youtube.com/watch?v=nGFZAe2az9Q",
                )

            saved = json.loads((library_dir / item["slug"] / "item.json").read_text(encoding="utf-8"))
            self.assertEqual(item["source"], "https://www.youtube.com/watch?v=nGFZAe2az9Q")
            self.assertEqual(item["youtube_url"], "https://www.youtube.com/watch?v=nGFZAe2az9Q")
            self.assertEqual(saved["source"], "https://www.youtube.com/watch?v=nGFZAe2az9Q")

    def test_create_youtube_library_item_preserves_native_audio_extension(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            cache_dir = Path(tmpdir) / "cache"
            library_dir.mkdir(parents=True)
            cache_dir.mkdir(parents=True)

            def fake_fetch(_video_id):
                return {
                    "snippets": [
                        {"text": "Hallo Welt", "start": 0.0, "duration": 2.0},
                    ],
                    "language_code": "de",
                    "is_generated": False,
                    "is_translated": False,
                }

            def fake_download(_url, output_dir, filename_base="source"):
                path = Path(output_dir) / f"{filename_base}.m4a"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"audio")
                return path

            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
                mock.patch.object(server.youtube_import_service, "fetch_german_transcript", side_effect=fake_fetch),
                mock.patch.object(server.youtube_import_service, "download_youtube_audio", side_effect=fake_download),
            ):
                item = server.create_youtube_library_item(
                    "Native Audio Demo",
                    "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                )

            self.assertEqual(item["lines"][0]["audio_filename"], "001.m4a")
            self.assertEqual(item["lines"][0]["audio_url"], f"/library/{item['slug']}/audio/001.m4a")
            self.assertTrue((library_dir / item["slug"] / "audio" / "001.m4a").is_file())
            self.assertFalse((library_dir / item["slug"] / "audio" / "001.mp3").exists())

    def test_download_youtube_audio_uses_native_audio_without_ffmpeg_postprocessing(self):
        captured_options = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured_options.update(options)

            def __enter__(self):
                return self

            def __exit__(self, _exc_type, _exc, _traceback):
                return False

            def download(self, _urls):
                Path(captured_options["outtmpl"].replace("%(ext)s", "m4a")).write_bytes(b"audio")

        with tempfile.TemporaryDirectory() as tmpdir:
            path = youtube_import.download_youtube_audio(
                "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                tmpdir,
                ydl_factory=FakeYoutubeDL,
            )

        self.assertEqual(path.name, "source.m4a")
        self.assertIn("bestaudio[ext=m4a]", captured_options["format"])
        self.assertNotIn("postprocessors", captured_options)


if __name__ == "__main__":
    unittest.main()

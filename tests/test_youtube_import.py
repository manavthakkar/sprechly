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

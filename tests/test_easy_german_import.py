import json
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import easy_german_import


SAMPLE_HTML = b"""<!doctype html>
<html><head><meta charset="utf-8"><title>Transcript</title></head><body>
<h1 id="title">600: Hier klicken</h1>
<h4>Intro</h4>
<p><b>Cari: </b><br><span class="timestamp">[0:14]</span>
<span title="0:14">Hallihallo,</span><span title="0:16"> Manuel.</span></p>
<p><b>Manuel: </b><br><span class="timestamp">[0:17]</span>
<span title="0:17">Sehr</span><span title="0:18"> gut.</span></p>
</body></html>"""


class EasyGermanImportTests(unittest.TestCase):
    def test_parses_title_turns_metadata_and_word_timings(self):
        parsed = easy_german_import.parse_easy_german_transcript(SAMPLE_HTML)

        self.assertEqual(parsed["title"], "600: Hier klicken")
        self.assertEqual(parsed["text"], "Hallihallo, Manuel.\n\nSehr gut.")
        self.assertEqual(parsed["speakers"], ["Cari", "Manuel"])
        self.assertEqual(parsed["chapters"], ["Intro"])
        self.assertEqual([turn["speaker"] for turn in parsed["turns"]], ["Cari", "Manuel"])
        self.assertEqual([turn["speaker_slot"] for turn in parsed["turns"]], [0, 1])
        self.assertEqual(parsed["turns"][0]["start_char_index"], 0)
        self.assertEqual(parsed["turns"][0]["end_char_index"], len("Hallihallo, Manuel."))
        self.assertEqual(parsed["turns"][1]["start_word_index"], 2)
        self.assertEqual(parsed["turns"][1]["end_word_index"], 4)
        self.assertEqual(
            [item["word"] for item in parsed["word_timings"]],
            ["Hallihallo", "Manuel", "Sehr", "gut"],
        )
        self.assertEqual(parsed["word_timings"][1]["start"], 16.0)
        self.assertEqual(parsed["audio_start"], 14.0)
        self.assertEqual(parsed["audio_end"], 19.0)

    def test_rejects_html_without_title_or_timed_words(self):
        with self.assertRaisesRegex(easy_german_import.EasyGermanImportError, "episode title"):
            easy_german_import.parse_easy_german_transcript(b'<span title="0:01">Hallo</span>')

        with self.assertRaisesRegex(easy_german_import.EasyGermanImportError, "timestamped words"):
            easy_german_import.parse_easy_german_transcript(b'<h1 id="title">Demo</h1><p>Hallo</p>')

    def test_void_elements_do_not_keep_labels_or_timed_spans_open(self):
        html = (
            b'<h1 id="title">Demo</h1>'
            b'<p><b>Cari:<br></b> <span title="0:01">Hallo <br>Welt </span> '
            b'<span title="0:03">Wie geht\'s<img src="x"></span></p>'
            b'<p><strong>Manuel</strong> <span title="0:05">Gut<br/></span></p>'
        )
        parsed = easy_german_import.parse_easy_german_transcript(html)

        self.assertEqual(parsed["speakers"], ["Cari", "Manuel"])
        self.assertEqual([turn["speaker"] for turn in parsed["turns"]], ["Cari", "Manuel"])
        self.assertEqual(parsed["text"], "Hallo Welt Wie geht's\n\nGut")
        self.assertEqual(parsed["word_timings"][0]["start"], 1.0)
        self.assertEqual(parsed["word_timings"][2]["word"], "Wie")
        self.assertEqual(parsed["word_timings"][2]["start"], 3.0)

    def test_single_speaker_metadata_does_not_enable_conversation_mode(self):
        single_speaker_html = b"""<h1 id="title">Solo</h1>
        <p><b>Cari: </b><span title="0:01">Hallo.</span></p>
        <p><b>Cari: </b><span title="0:02">Noch einmal.</span></p>"""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            library_dir = root / "library"
            cache_dir = root / "cache"
            library_dir.mkdir()
            cache_dir.mkdir()
            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
            ):
                item = server.create_easy_german_library_item(
                    title="",
                    audio_filename="solo.mp3",
                    audio_bytes=b"ID3\x04sample audio",
                    transcript_filename="solo.html",
                    transcript_bytes=single_speaker_html,
                )

        self.assertFalse(item["conversation_enabled"])
        self.assertEqual(item["speaker_voices"], [{"name": "Cari"}])
        self.assertEqual(
            {turn["speaker_slot"] for turn in item["lines"][0]["speech_conversation_turns"]},
            {0},
        )

    def test_validates_timestamp_and_mp3_headers(self):
        self.assertEqual(easy_german_import.parse_timestamp("1:02:03.5"), 3723.5)
        with self.assertRaises(ValueError):
            easy_german_import.parse_timestamp("1:75")
        self.assertTrue(easy_german_import.mp3_bytes_are_valid(b"ID3\x04demo"))
        self.assertTrue(easy_german_import.mp3_bytes_are_valid(b"\xff\xfb\x90d"))
        self.assertFalse(easy_german_import.mp3_bytes_are_valid(b"not mp3"))

    def test_final_span_uses_word_pacing_or_measured_audio_duration(self):
        final_phrase_html = b"""<h1 id="title">Final phrase</h1>
        <p><b>Cari: </b><span title="0:01">Hallo.</span>
        <span title="0:02">Noch drei Worte.</span></p>"""

        inferred = easy_german_import.parse_easy_german_transcript(final_phrase_html)
        measured = easy_german_import.parse_easy_german_transcript(
            final_phrase_html,
            audio_duration=8.25,
        )

        self.assertEqual(inferred["audio_end"], 5.0)
        self.assertEqual(measured["audio_end"], 8.25)

        repeated_timestamp_html = b"""<h1 id="title">Repeated timestamp</h1>
        <p><b>Cari: </b><span title="0:01">Gleich</span>
        <span title="0:01"> geht es</span><span title="0:02"> weiter.</span></p>"""
        repeated = easy_german_import.parse_easy_german_transcript(
            repeated_timestamp_html,
            audio_duration=3.5,
        )
        self.assertEqual(repeated["audio_end"], 3.5)
        self.assertTrue(all(timing["end"] <= 3.5 for timing in repeated["word_timings"]))

    def test_reads_cbr_mp3_duration_without_loading_the_file(self):
        mpeg1_layer3_128kbps_44100_header = b"\xff\xfb\x90\x64"
        audio = io.BytesIO(mpeg1_layer3_128kbps_44100_header + (b"\0" * (16000 - 4)))

        self.assertEqual(easy_german_import.mp3_duration_seconds(audio), 1.0)
        self.assertEqual(audio.tell(), 0)

    def test_create_item_copies_audio_and_saves_timed_provenance(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            library_dir = root / "library"
            cache_dir = root / "cache"
            library_dir.mkdir()
            cache_dir.mkdir()
            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
            ):
                item = server.create_easy_german_library_item(
                    title="",
                    audio_filename="episode.mp3",
                    audio_bytes=b"ID3\x04sample audio",
                    transcript_filename="episode.html",
                    transcript_bytes=SAMPLE_HTML,
                    tags=["Podcast", "Mitglied"],
                )
                corrected = server.update_saved_item_transcript_word(
                    slug=item["slug"],
                    line_id=1,
                    word_index=3,
                    replacement="prima",
                    expected_word="gut",
                )
                shifted = server.update_saved_item_transcript_word(
                    slug=item["slug"],
                    line_id=1,
                    word_index=1,
                    replacement="lieber Manuel",
                    expected_word="Manuel",
                )

            self.assertEqual(item["title"], "600: Hier klicken")
            self.assertEqual(item["source_type"], "speech")
            self.assertEqual(item["source_kind"], "easy_german_podcast")
            self.assertEqual(item["transcript_kind"], "member_html")
            self.assertTrue(item["conversation_enabled"])
            self.assertEqual(item["speaker_voices"], [{"name": "Cari"}, {"name": "Manuel"}])
            self.assertEqual(item["tags"], ["Podcast", "Mitglied"])
            self.assertEqual(item["lines"][0]["word_timings"][2]["word"], "Sehr")
            self.assertEqual(
                [turn["speaker_slot"] for turn in item["lines"][0]["speech_conversation_turns"]],
                [0, 1],
            )
            self.assertEqual(corrected["lines"][0]["german"], "Hallihallo, Manuel.\n\nSehr prima.")
            self.assertEqual(corrected["lines"][0]["word_timings"][3]["word"], "prima")
            shifted_turns = shifted["lines"][0]["speech_conversation_turns"]
            self.assertEqual(shifted["lines"][0]["german"], "Hallihallo, lieber Manuel.\n\nSehr prima.")
            self.assertEqual(shifted_turns[0]["end_char_index"], parsed_first_turn_end := len("Hallihallo, lieber Manuel."))
            self.assertEqual(shifted_turns[0]["end_word_index"], 3)
            self.assertEqual(shifted_turns[1]["start_char_index"], parsed_first_turn_end + 2)
            self.assertEqual(shifted_turns[1]["start_word_index"], 3)
            self.assertEqual(shifted_turns[1]["end_word_index"], 5)
            audio_path = library_dir / item["slug"] / "audio" / "001.mp3"
            self.assertEqual(audio_path.read_bytes(), b"ID3\x04sample audio")
            saved = json.loads((library_dir / item["slug"] / "item.json").read_text(encoding="utf-8"))
            self.assertNotIn("staged_audio_path", saved["lines"][0])

    def test_create_item_rejects_wrong_file_types(self):
        with self.assertRaisesRegex(ValueError, "must be an MP3"):
            server.create_easy_german_library_item(
                "Demo", "episode.wav", b"RIFF", "episode.html", SAMPLE_HTML,
            )
        with self.assertRaisesRegex(ValueError, "not a valid MP3"):
            server.create_easy_german_library_item(
                "Demo", "episode.mp3", b"not audio", "episode.html", SAMPLE_HTML,
            )
        with self.assertRaisesRegex(ValueError, "must be an HTML"):
            server.create_easy_german_library_item(
                "Demo", "episode.mp3", b"ID3audio", "episode.pdf", b"pdf",
            )

    def test_failed_save_removes_reserved_item_and_staged_audio(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            library_dir = root / "library"
            cache_dir = root / "cache"
            library_dir.mkdir()
            cache_dir.mkdir()
            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
                mock.patch.object(server, "write_saved_item", side_effect=RuntimeError("save failed")),
            ):
                with self.assertRaisesRegex(RuntimeError, "save failed"):
                    server.create_easy_german_library_item(
                        "Failed Episode",
                        "episode.mp3",
                        b"ID3audio",
                        "episode.html",
                        SAMPLE_HTML,
                    )

            self.assertFalse((library_dir / "failed-episode").exists())


if __name__ == "__main__":
    unittest.main()

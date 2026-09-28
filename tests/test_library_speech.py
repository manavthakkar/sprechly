import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import library


class LibrarySpeechTextTests(unittest.TestCase):
    def test_create_speech_text_item_saves_without_audio(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Rede ueben",
                    text="Ich habe heute viel gesagt.\n\nDas  bleibt als Absatz.",
                    tags=["Speech", "Perfekt"],
                    source="https://example.com/rede",
                )
                listed = server.list_saved_items()

            self.assertEqual(item["source_type"], "speech")
            self.assertFalse(item["has_audio"])
            self.assertEqual(item["source"], "https://example.com/rede")
            self.assertEqual(item["content"], "Ich habe heute viel gesagt.\n\nDas  bleibt als Absatz.")
            self.assertEqual(item["lines"][0]["german"], "Ich habe heute viel gesagt.\n\nDas  bleibt als Absatz.")
            self.assertEqual(item["lines"][0]["audio_url"], "")
            self.assertEqual(item["word_count"], 9)
            self.assertEqual(item["tags"], ["Speech", "Perfekt"])
            self.assertEqual(listed[0]["slug"], item["slug"])
            self.assertFalse(listed[0]["has_audio"])
            self.assertEqual(listed[0]["word_count"], 9)
            self.assertEqual(listed[0]["practice_seconds"], 0)

    def test_library_listing_cache_follows_item_file_changes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(title="Alpha", text="Ich spreche Deutsch.")
                first = server.list_saved_items()
                item_path = library_dir / item["slug"] / "item.json"
                payload = json.loads(item_path.read_text(encoding="utf-8"))
                payload["title"] = "Omega"
                # Same byte length as before, so only the content hash can tell.
                item_path.write_text(json.dumps(payload), encoding="utf-8")
                renamed = server.list_saved_items()
                renamed_title = renamed[0]["title"]
                renamed[0]["title"] = "mutated by caller"
                after_mutation = server.list_saved_items()
                item_path.unlink()
                removed = server.list_saved_items()

            self.assertEqual(first[0]["title"], "Alpha")
            self.assertEqual(renamed_title, "Omega")
            self.assertEqual(after_mutation[0]["title"], "Omega")
            self.assertEqual(removed, [])

    def test_create_speech_text_item_saves_conversation_lines_without_audio(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Dialog ohne Audio",
                    text=(
                        "Philipp:\n"
                        "Guten Tag.\n\n"
                        "Manav:\n"
                        "Guten Tag, Philipp.\n\n"
                        "Philipp:\n"
                        "Sehr gut.\n\n"
                        "Wie geht es Ihnen?\n\n"
                        "Manav:\n"
                        "Sehr gut, danke.\n\n"
                        "Ciao."
                    ),
                    conversation_enabled=True,
                    tags=["Conversation"],
                )
                listed = server.list_saved_items()

            self.assertEqual(item["source_type"], "speech")
            self.assertTrue(item["conversation_enabled"])
            self.assertFalse(item["has_audio"])
            self.assertEqual(item["line_count"], 4)
            self.assertEqual([line["german"] for line in item["lines"]], [
                "Guten Tag.",
                "Guten Tag, Philipp.",
                "Sehr gut.\n\nWie geht es Ihnen?",
                "Sehr gut, danke.\n\nCiao.",
            ])
            self.assertEqual([line["speaker_slot"] for line in item["lines"]], [0, 1, 0, 1])
            self.assertEqual(
                [line["speaker_name"] for line in item["lines"]],
                ["Philipp", "Manav", "Philipp", "Manav"],
            )
            self.assertTrue(all(not line["audio_url"] for line in item["lines"]))
            self.assertFalse(listed[0]["has_audio"])
            self.assertTrue(listed[0]["conversation_enabled"])

    def test_create_speech_text_item_saves_narration_without_speaker_slot(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Dialog mit Erzaehlung",
                    text=(
                        "Harry und Sara trafen sich im Park.\n"
                        "Harry: Hallo Sara.\n"
                        "Sara: Hallo Harry.\n"
                        "Ron: Guten Abend."
                    ),
                    conversation_enabled=True,
                )

            self.assertEqual([line["german"] for line in item["lines"]], [
                "Harry und Sara trafen sich im Park.",
                "Hallo Sara.",
                "Hallo Harry.",
                "Guten Abend.",
            ])
            self.assertNotIn("speaker_slot", item["lines"][0])
            self.assertEqual([line.get("speaker_slot") for line in item["lines"][1:]], [0, 1, 2])
            self.assertEqual(item["speaker_voices"], [
                {"name": "Harry"},
                {"name": "Sara"},
                {"name": "Ron"},
            ])

    def test_create_speech_text_item_validates_checked_conversation_format(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                with self.assertRaisesRegex(ValueError, "Conversation mode needs at least 2 speakers"):
                    server.create_speech_text_item(
                        title="Dialog",
                        text="Guten Morgen ohne Sprecher.",
                        conversation_enabled=True,
                    )

    def test_mark_saved_item_practiced_accumulates_duration(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Practice Time Demo",
                    text="Ich spreche jetzt.",
                )
                first = server.mark_saved_item_practiced(
                    item["slug"],
                    practice_seconds="56",
                    count_session=True,
                )
                second = server.mark_saved_item_practiced(
                    item["slug"],
                    practice_seconds=92,
                    count_session=False,
                )
                listed = server.list_saved_items()

            saved_payload = json.loads(
                (library_dir / item["slug"] / "item.json").read_text(encoding="utf-8")
            )
            self.assertEqual(first["practice_count"], 1)
            self.assertEqual(first["practice_seconds"], 56)
            self.assertEqual(first["word_count"], 3)
            self.assertEqual(second["practice_count"], 1)
            self.assertEqual(second["practice_seconds"], 148)
            self.assertEqual(listed[0]["practice_seconds"], 148)
            self.assertEqual(listed[0]["word_count"], 3)
            self.assertEqual(saved_payload["practice_seconds"], 148)
            self.assertEqual(saved_payload["word_count"], 3)

    def test_normalize_saved_item_reports_audio_presence(self):
        item = library.normalize_saved_item(
            {
                "slug": "audio-demo",
                "title": "Audio Demo",
                "lines": [
                    {
                        "id": 1,
                        "german": "Hallo.",
                        "audio_url": "/library/audio-demo/audio/001.mp3",
                    }
                ],
            }
        )

        self.assertTrue(item["has_audio"])

    def test_list_saved_items_exposes_conversation_audio_summary(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            item_dir = library_dir / "dialog-demo"
            item_dir.mkdir(parents=True, exist_ok=True)
            (item_dir / "item.json").write_text(
                json.dumps(
                    {
                        "slug": "dialog-demo",
                        "title": "Dialog Demo",
                        "voice": "alloy",
                        "lines": [
                            {
                                "id": 1,
                                "german": "Hallo.",
                                "audio_url": "/library/dialog-demo/audio/001.mp3",
                                "voice": "alloy",
                                "speaker_slot": 0,
                            },
                            {
                                "id": 2,
                                "german": "Guten Tag.",
                                "audio_url": "/library/dialog-demo/audio/002.mp3",
                                "voice": "echo",
                                "speaker_slot": 1,
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                listed = server.list_saved_items()

        self.assertEqual(listed[0]["slug"], "dialog-demo")
        self.assertTrue(listed[0]["has_audio"])
        self.assertTrue(listed[0]["conversation_enabled"])
        self.assertEqual(listed[0]["voice"], "alloy")
        self.assertEqual(listed[0]["audio_voices"], ["alloy", "echo"])

    def test_update_speech_meaning_upserts_and_removes_line_meaning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Meaning Demo",
                    text="Er hat nichts gesagt.",
                )
                updated = server.update_saved_item_speech_meaning(
                    slug=item["slug"],
                    line_id=1,
                    key='[1,"3","gesagt","Er hat nichts gesagt."]',
                    token_index="3",
                    occurrence_index="0",
                    word="gesagt",
                    surface_word="gesagt",
                    context="Er hat nichts gesagt.",
                    lemma="sagen",
                    meaning_markdown="**Dictionary form:** sagen\n\n## Meaning\nsaid",
                )

                self.assertEqual(updated["lines"][0]["speech_meanings"][0]["lemma"], "sagen")
                self.assertEqual(
                    updated["lines"][0]["speech_meanings"][0]["meaning_markdown"],
                    "**Dictionary form:** sagen\n\n## Meaning\nsaid",
                )

                saved_payload = json.loads(
                    (library_dir / item["slug"] / "item.json").read_text(encoding="utf-8")
                )
                self.assertEqual(saved_payload["lines"][0]["speech_meanings"][0]["word"], "gesagt")
                self.assertEqual(saved_payload["lines"][0]["speech_meanings"][0]["occurrence_index"], "0")

                cleared = server.update_saved_item_speech_meaning(
                    slug=item["slug"],
                    line_id=1,
                    key='[1,"3","gesagt","Er hat nichts gesagt."]',
                    meaning_markdown="",
                )

            self.assertNotIn("speech_meanings", cleared["lines"][0])


if __name__ == "__main__":
    unittest.main()

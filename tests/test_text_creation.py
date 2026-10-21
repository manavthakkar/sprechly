import unittest
import tempfile
from pathlib import Path
from unittest import mock

import server


class TranslationTests(unittest.TestCase):
    @mock.patch.object(
        server,
        "call_responses_json",
        return_value={
            "translations": [
                {
                    "id": 1,
                    "english": [
                        "The suitcase is new.",
                        "I am taking the suitcase.",
                    ],
                }
            ]
        },
    )
    def test_translate_sentences_joins_array_translation_value(self, call_mock):
        self.assertEqual(
            server.translate_sentences(["Der Koffer ist neu. Ich nehme den Koffer."]),
            ["The suitcase is new. I am taking the suitcase."],
        )
        call_mock.assert_called_once()

    @mock.patch.object(
        server,
        "call_responses_json",
        side_effect=[
            {
                "translations": [
                    {"id": 1, "english": "One."},
                    {"id": 2, "english": "Two."},
                ]
            },
            {
                "translations": [
                    {"id": 3, "english": "Three."},
                ]
            },
        ],
    )
    def test_translate_sentences_reports_batch_progress(self, call_mock):
        updates = []

        with mock.patch.object(server, "TRANSLATION_BATCH_SIZE", 2):
            result = server.translate_sentences(
                ["Eins.", "Zwei.", "Drei."],
                progress_callback=updates.append,
            )

        self.assertEqual(result, ["One.", "Two.", "Three."])
        self.assertEqual(
            updates,
            [
                {"active": True, "phase": "translating", "current": 2, "total": 3},
                {"active": True, "phase": "translating", "current": 3, "total": 3},
            ],
        )
        self.assertEqual(call_mock.call_count, 2)

    @mock.patch.object(
        server.local_provider_service,
        "translate_sentences_with_libretranslate",
        side_effect=[["Hello."], ["Goodbye."]],
    )
    def test_libretranslate_wrapper_translates_one_sentence_per_request(self, translate_mock):
        updates = []

        self.assertEqual(
            server.translate_sentences_with_libretranslate(
                ["Hallo.", "Tschuss."],
                progress_callback=updates.append,
            ),
            ["Hello.", "Goodbye."],
        )
        self.assertEqual(
            updates,
            [
                {"active": True, "phase": "translating", "current": 1, "total": 2},
                {"active": True, "phase": "translating", "current": 2, "total": 2},
            ],
        )
        self.assertEqual(translate_mock.call_count, 2)
        self.assertEqual(translate_mock.call_args_list[0].args[0], ["Hallo."])
        self.assertEqual(translate_mock.call_args_list[1].args[0], ["Tschuss."])


class TextCreationTests(unittest.TestCase):
    def test_build_line_blueprints_maps_multiple_speakers_and_narration_voice(self):
        result = server.build_line_blueprints_from_text(
            (
                "Harry und Sara trafen sich im Park.\n"
                "Harry: Hallo Sara.\n"
                "Sara: Hallo Harry.\n"
                "Ron: Guten Abend."
            ),
            "alloy",
            conversation_enabled=True,
            conversation_speakers=[
                {"name": "Sara", "voice": "nova"},
                {"name": "Harry", "voice": "echo"},
                {"name": "Ron", "voice": "onyx"},
            ],
        )

        self.assertTrue(result["conversation_enabled"])
        self.assertEqual(result["secondary_voice"], "nova")
        self.assertEqual(result["speaker_voices"], [
            {"name": "Harry", "voice": "echo"},
            {"name": "Sara", "voice": "nova"},
            {"name": "Ron", "voice": "onyx"},
        ])
        self.assertEqual(result["line_blueprints"], [
            {"german": "Harry und Sara trafen sich im Park.", "voice": "alloy"},
            {"german": "Hallo Sara.", "voice": "echo", "speaker_slot": 0, "speaker_name": "Harry"},
            {"german": "Hallo Harry.", "voice": "nova", "speaker_slot": 1, "speaker_name": "Sara"},
            {"german": "Guten Abend.", "voice": "onyx", "speaker_slot": 2, "speaker_name": "Ron"},
        ])

    def test_build_line_blueprints_uses_unnamed_rows_for_unmatched_speakers(self):
        result = server.build_line_blueprints_from_text(
            "Harry: Hallo Sara.\nSara: Hallo Harry.",
            "alloy",
            conversation_enabled=True,
            conversation_speakers=[
                {"name": "Sara", "voice": "nova"},
                {"name": "", "voice": "echo"},
            ],
        )

        self.assertEqual(result["speaker_voices"], [
            {"name": "Harry", "voice": "echo"},
            {"name": "Sara", "voice": "nova"},
        ])
        self.assertEqual(result["line_blueprints"], [
            {"german": "Hallo Sara.", "voice": "echo", "speaker_slot": 0, "speaker_name": "Harry"},
            {"german": "Hallo Harry.", "voice": "nova", "speaker_slot": 1, "speaker_name": "Sara"},
        ])

    @mock.patch.object(server, "save_practice_item", return_value={"slug": "demo"})
    @mock.patch.object(server, "build_lines_with_staged_audio", return_value=[])
    @mock.patch.object(server, "allocate_saved_item_identity", return_value=("Demo", "demo"))
    @mock.patch.object(server, "translate_sentences", return_value=["The dog sleeps."])
    def test_create_item_from_text_does_not_stage_legacy_grammar_payload(
        self,
        translate_mock,
        allocate_mock,
        build_lines_mock,
        save_item_mock,
    ):
        result = server.create_item_from_text(
            title="Demo",
            text="Der Hund schläft.",
            voice="alloy",
        )

        self.assertEqual(result, {"slug": "demo"})
        translate_mock.assert_called_once()
        allocate_mock.assert_called_once()
        build_lines_mock.assert_called_once()
        save_item_mock.assert_called_once()

        line_blueprints = build_lines_mock.call_args.args[0]
        self.assertEqual(
            line_blueprints[0],
            {
                "german": "Der Hund schläft.",
                "voice": "alloy",
                "english": "The dog sleeps.",
            },
        )

    @mock.patch.object(server, "request_tts_audio", return_value=b"fake audio")
    def test_build_lines_with_staged_audio_reports_line_progress(self, tts_mock):
        updates = []

        with tempfile.TemporaryDirectory() as tmpdir:
            lines = server.build_lines_with_staged_audio(
                [
                    {"german": "Hallo.", "english": "Hello.", "voice": "alloy"},
                    {"german": "Tschuss.", "english": "Bye.", "voice": "echo"},
                ],
                "demo",
                Path(tmpdir) / "audio",
                progress_callback=updates.append,
            )

        self.assertEqual([line["german"] for line in lines], ["Hallo.", "Tschuss."])
        self.assertEqual(
            updates,
            [
                {"active": True, "phase": "generating_audio", "current": 1, "total": 2},
                {"active": True, "phase": "generating_audio", "current": 2, "total": 2},
            ],
        )
        self.assertEqual(tts_mock.call_count, 2)

    @mock.patch.object(server, "save_practice_item", return_value={"slug": "demo"})
    @mock.patch.object(server, "allocate_saved_item_identity", return_value=("Demo", "demo"))
    @mock.patch.object(server, "translate_sentences")
    @mock.patch.object(
        server,
        "build_lines_with_staged_audio",
        return_value=[
            {"id": 1, "german": "Hallo.", "english": "Hello.", "voice": "alloy", "audio_url": "/1.mp3"},
            {"id": 2, "german": "Tschuss.", "english": "Bye.", "voice": "alloy", "audio_url": "/2.mp3"},
        ],
    )
    def test_create_item_from_text_reports_total_progress(
        self,
        build_lines_mock,
        translate_mock,
        allocate_mock,
        save_item_mock,
    ):
        updates = []
        progress_callback = updates.append

        def fake_translate(sentences, progress_callback=None):
            progress_callback({
                "active": True,
                "phase": "translating",
                "current": 1,
                "total": 2,
            })
            progress_callback({
                "active": True,
                "phase": "translating",
                "current": 2,
                "total": 2,
            })
            return ["Hello.", "Bye."]

        translate_mock.side_effect = fake_translate

        server.create_item_from_text(
            title="Demo",
            text="Hallo. Tschuss.",
            voice="alloy",
            line_texts=["Hallo.", "Tschuss."],
            progress_callback=progress_callback,
        )

        self.assertEqual(
            updates[:2],
            [
                {"active": True, "phase": "translating", "current": 0, "total": 2},
                {"active": True, "phase": "translating", "current": 1, "total": 2},
            ],
        )
        self.assertEqual(updates[2], {"active": True, "phase": "translating", "current": 2, "total": 2})
        self.assertEqual(updates[3], {"active": True, "phase": "generating_audio", "current": 0, "total": 2})
        self.assertEqual(updates[-1], {"active": True, "phase": "saving", "current": 2, "total": 2})
        self.assertIs(build_lines_mock.call_args.kwargs["progress_callback"], progress_callback)
        self.assertIs(translate_mock.call_args.kwargs["progress_callback"], progress_callback)
        allocate_mock.assert_called_once()
        save_item_mock.assert_called_once()

    def test_create_item_from_text_uses_thorsten_and_libretranslate_provider(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            library_dir = root / "library"
            cache_dir = root / "cache"
            cache_dir.mkdir()

            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
                mock.patch.object(
                    server,
                    "translate_sentences_with_libretranslate",
                    return_value=["Hello."],
                ) as translate_mock,
                mock.patch.object(server, "ensure_local_provider_ready") as ready_mock,
                mock.patch.object(server, "request_thorsten_audio", return_value=b"fake wav") as tts_mock,
            ):
                item = server.create_item_from_text(
                    title="Thorsten Demo",
                    text="Hallo.",
                    voice="alloy",
                    line_texts=["Hallo."],
                    conversation_enabled=True,
                    provider="thorsten_libretranslate",
                )

                self.assertEqual(item["voice"], "thorsten-high")
                self.assertEqual(item["audio_provider"], "thorsten_libretranslate")
                self.assertFalse(item["conversation_enabled"])
                self.assertEqual(item["lines"][0]["voice"], "thorsten-high")
                self.assertEqual(item["lines"][0]["english"], "Hello.")
                self.assertEqual(item["lines"][0]["audio_url"], "/library/thorsten-demo/audio/001.wav")
                self.assertTrue((library_dir / "thorsten-demo" / "audio" / "001.wav").exists())
                ready_mock.assert_called_once_with("thorsten-high")
                translate_mock.assert_called_once_with(["Hallo."])
                tts_mock.assert_called_once()
                self.assertEqual(tts_mock.call_args.kwargs["voice"], "thorsten-high")

    @mock.patch.object(server, "save_practice_item", return_value={"slug": "demo"})
    @mock.patch.object(server, "allocate_saved_item_identity", return_value=("Demo", "demo"))
    @mock.patch.object(server, "translate_sentences", return_value=["Hello."])
    def test_create_item_from_text_preserves_legacy_staged_audio_stub_signature(
        self,
        translate_mock,
        allocate_mock,
        save_item_mock,
    ):
        def fake_build_lines(line_blueprints, slug, staging_audio_dir, instructions=None):
            return []

        with mock.patch.object(server, "build_lines_with_staged_audio", side_effect=fake_build_lines):
            result = server.create_item_from_text(
                title="Demo",
                text="Hallo.",
                voice="alloy",
            )

        self.assertEqual(result, {"slug": "demo"})
        translate_mock.assert_called_once()
        allocate_mock.assert_called_once()
        save_item_mock.assert_called_once()

    def test_create_item_from_text_replaces_speech_text_with_audio(self):
        def fake_build_lines(line_blueprints, slug, staging_audio_dir, instructions=None, progress_callback=None):
            # A practice session finishes while the audio is being generated.
            server.mark_saved_item_practiced(slug, practice_seconds=30)
            staging_audio_dir.mkdir(parents=True, exist_ok=True)
            lines = []
            for index, blueprint in enumerate(line_blueprints, start=1):
                staged_audio_path = staging_audio_dir / f"{index:03d}.mp3"
                staged_audio_path.write_bytes(b"fake audio")
                lines.append(
                    {
                        "id": index,
                        "german": blueprint["german"],
                        "english": blueprint["english"],
                        "voice": blueprint["voice"],
                        "audio_url": server.saved_item_audio_url(slug, f"{index:03d}.mp3"),
                        "staged_audio_path": str(staged_audio_path),
                    }
                )
            return lines

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            library_dir = root / "library"
            cache_dir = root / "cache"
            cache_dir.mkdir()

            with (
                mock.patch.object(server, "LIBRARY_DIR", library_dir),
                mock.patch.object(server, "CACHE_DIR", cache_dir),
                mock.patch.object(server, "translate_sentences", return_value=["Hello world.", "Second line."]),
                mock.patch.object(server, "build_lines_with_staged_audio", side_effect=fake_build_lines),
            ):
                existing = server.write_saved_item(
                    {
                        "slug": "rede",
                        "title": "Rede",
                        "source_type": "speech",
                        "source": "notes",
                        "tags": ["Speech"],
                        "favorite": True,
                        "practice_count": 2,
                        "practice_seconds": 45,
                        "content": "Hallo Welt.\n\nZweite Zeile.",
                        "lines": [
                            {
                                "id": 1,
                                "german": "Hallo Welt.\n\nZweite Zeile.",
                                "english": "",
                                "audio_url": "",
                                "voice": "",
                                "note_markdown": "old note",
                                "speech_meanings": [
                                    {
                                        "key": "welt",
                                        "token_index": "1",
                                        "occurrence_index": "0",
                                        "word": "Welt",
                                        "surface_word": "Welt",
                                        "context": "Hallo Welt.",
                                        "lemma": "Welt",
                                        "meaning_markdown": "world",
                                    },
                                    {
                                        "key": "zweite",
                                        "token_index": "2",
                                        "occurrence_index": "0",
                                        "word": "Zweite",
                                        "surface_word": "Zweite",
                                        "context": "Zweite Zeile.",
                                        "lemma": "zweite",
                                        "meaning_markdown": "second",
                                    }
                                ],
                            }
                        ],
                    }
                )

                updated = server.create_item_from_text(
                    title="Rede",
                    text="Hallo Welt.\n\nZweite Zeile.",
                    voice="alloy",
                    tags=["Speech"],
                    source="notes",
                    line_texts=["Hallo Welt.", "Zweite Zeile."],
                    replace_slug=existing["slug"],
                )

                self.assertEqual(updated["slug"], existing["slug"])
                self.assertEqual(updated["source_type"], "manual")
                self.assertTrue(updated["has_audio"])
                self.assertTrue(updated["favorite"])
                self.assertEqual(updated["practice_count"], 3)
                self.assertEqual(updated["practice_seconds"], 75)
                self.assertEqual(updated["content"], "Hallo Welt.\n\nZweite Zeile.")
                self.assertEqual([line["german"] for line in updated["lines"]], ["Hallo Welt.", "Zweite Zeile."])
                self.assertNotIn("note_markdown", updated["lines"][0])
                self.assertEqual(updated["lines"][0]["speech_meanings"][0]["key"], "welt")
                self.assertEqual(updated["lines"][1]["speech_meanings"][0]["key"], "zweite")
                self.assertTrue((library_dir / "rede" / "audio" / "001.mp3").exists())

    def test_create_item_from_text_rejects_replacing_audio_backed_item(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                existing = server.write_saved_item(
                    {
                        "slug": "rede",
                        "title": "Rede",
                        "source_type": "speech",
                        "content": "Hallo.",
                        "lines": [
                            {
                                "id": 1,
                                "german": "Hallo.",
                                "english": "",
                                "audio_url": "/library/rede/audio/001.mp3",
                                "voice": "alloy",
                            }
                        ],
                    }
                )

                with self.assertRaisesRegex(ValueError, "Audio is already available"):
                    server.create_item_from_text(
                        title="Rede",
                        text="Hallo.",
                        voice="alloy",
                        replace_slug=existing["slug"],
                    )


if __name__ == "__main__":
    unittest.main()

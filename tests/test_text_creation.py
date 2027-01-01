import json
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
    def test_retired_voice_stops_creation_before_translation_or_audio(self):
        with mock.patch.object(server, "translate_sentences_for_provider", side_effect=AssertionError("unexpected translation")):
            for options in (
                {"voice": " Nova "},
                {"voice": "ash", "secondary_voice": "onyx"},
                {"voice": "ash", "conversation_speakers": [{"voice": "fable"}, {"voice": "echo"}]},
            ):
                with self.subTest(options=options), self.assertRaisesRegex(ValueError, "another voice"):
                    server.create_item_from_text("Test", "Anna: Hallo.\nBen: Hi.", conversation_enabled=True, **options)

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
                {"name": "Sara", "voice": "shimmer"},
                {"name": "Harry", "voice": "echo"},
                {"name": "Ron", "voice": "verse"},
            ],
        )

        self.assertTrue(result["conversation_enabled"])
        self.assertEqual(result["secondary_voice"], "shimmer")
        self.assertEqual(result["speaker_voices"], [
            {"name": "Harry", "voice": "echo"},
            {"name": "Sara", "voice": "shimmer"},
            {"name": "Ron", "voice": "verse"},
        ])
        self.assertEqual(result["line_blueprints"], [
            {"german": "Harry und Sara trafen sich im Park.", "voice": "alloy"},
            {"german": "Hallo Sara.", "voice": "echo", "speaker_slot": 0, "speaker_name": "Harry"},
            {"german": "Hallo Harry.", "voice": "shimmer", "speaker_slot": 1, "speaker_name": "Sara"},
            {"german": "Guten Abend.", "voice": "verse", "speaker_slot": 2, "speaker_name": "Ron"},
        ])

    def test_build_line_blueprints_uses_unnamed_rows_for_unmatched_speakers(self):
        result = server.build_line_blueprints_from_text(
            "Harry: Hallo Sara.\nSara: Hallo Harry.",
            "alloy",
            conversation_enabled=True,
            conversation_speakers=[
                {"name": "Sara", "voice": "shimmer"},
                {"name": "", "voice": "echo"},
            ],
        )

        self.assertEqual(result["speaker_voices"], [
            {"name": "Harry", "voice": "echo"},
            {"name": "Sara", "voice": "shimmer"},
        ])
        self.assertEqual(result["line_blueprints"], [
            {"german": "Hallo Sara.", "voice": "echo", "speaker_slot": 0, "speaker_name": "Harry"},
            {"german": "Hallo Harry.", "voice": "shimmer", "speaker_slot": 1, "speaker_name": "Sara"},
        ])

    @mock.patch.object(server, "save_practice_item", return_value={"slug": "demo"})
    @mock.patch.object(server, "build_lines_with_staged_audio", return_value=[])
    @mock.patch.object(server, "clear_saved_item_reservation", new=lambda slug: None)
    @mock.patch.object(server, "discard_saved_item_reservation", new=lambda slug: None)
    @mock.patch.object(server, "reserve_saved_item_identity", return_value=("Demo", "demo"))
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
    @mock.patch.object(server, "clear_saved_item_reservation", new=lambda slug: None)
    @mock.patch.object(server, "discard_saved_item_reservation", new=lambda slug: None)
    @mock.patch.object(server, "reserve_saved_item_identity", return_value=("Demo", "demo"))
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
                mock.patch.object(server, "supertonic_ready", return_value=False),
                mock.patch.object(server, "thorsten_model_status", return_value={"installed": True, "ready": True}),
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

    def test_the_german_interface_creates_audio_without_a_translation(self):
        steps = []
        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch.object(server, "LIBRARY_DIR", Path(folder) / "library"),
            mock.patch.object(server, "CACHE_DIR", Path(folder)),
            mock.patch.object(server, "local_voice_status", return_value={"ready": True}),
            mock.patch.object(server, "libretranslate_translation_status", side_effect=AssertionError("not needed")),
            mock.patch.object(server, "translate_sentences_for_provider", side_effect=AssertionError("not needed")),
            mock.patch.object(server, "request_local_audio", return_value=(b"fake wav", "wav")),
            mock.patch.object(server, "request_tts_audio", return_value=b"fake audio"),
            mock.patch.object(server, "generate_german_text_from_description", return_value={
                "title": "Regen", "text": "Es regnet.", "conversation": False, "speakers": [],
            }),
        ):
            for provider, voice in (("thorsten_libretranslate", "thorsten-high"), ("openai", "alloy")):
                item = server.create_item_from_text(
                    title="Der Garten", text="Die Rosen blühen. Es ist warm.", voice=voice, provider=provider,
                    translate=False, progress_callback=lambda step: steps.append(step["phase"]),
                )
                self.assertEqual([line["english"] for line in item["lines"]], ["", ""])
                self.assertTrue(all(line["audio_url"] for line in item["lines"]))
            described = server.create_item_from_description("Regenwetter", provider="local", translate=False)
        self.assertEqual([line["english"] for line in described["lines"]], [""])
        self.assertNotIn("translating", steps)
        with (
            mock.patch.object(server, "local_voice_status", return_value={"ready": False}),
            self.assertRaisesRegex(ValueError, "before generating local audio"),
        ):
            server.create_item_from_text(title="", text="Hallo.", voice="", provider="local", translate=False)

    @mock.patch.object(server, "save_practice_item", return_value={"slug": "demo"})
    @mock.patch.object(server, "clear_saved_item_reservation", new=lambda slug: None)
    @mock.patch.object(server, "discard_saved_item_reservation", new=lambda slug: None)
    @mock.patch.object(server, "reserve_saved_item_identity", return_value=("Demo", "demo"))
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
            server.update_saved_item_metadata(slug, title="Neue Rede", tags=["Neu"], source="Buch")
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
                self.assertEqual(updated["title"], "Neue Rede")
                self.assertEqual(updated["tags"], ["Neu"])
                self.assertEqual(updated["source"], "Buch")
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

    def test_legacy_replacement_keeps_practice_during_generation(self):
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir) / "library"),
            mock.patch.object(server, "CACHE_DIR", Path(tmpdir)),
            mock.patch.object(server, "translate_sentences", return_value=["Hello."]),
        ):
            item = server.create_speech_text_item("Rede", "Guten Tag.")
            path = server.saved_item_path(item["slug"])
            raw = json.loads(path.read_text())
            del raw["created_at"]
            path.write_text(json.dumps(raw))

            def practice(*args, **kwargs):
                server.mark_saved_item_practiced(item["slug"], 30)
                return b"audio"

            with mock.patch.object(server, "request_tts_audio", side_effect=practice):
                saved = server.create_item_from_text("Rede", "Guten Tag.", "alloy", replace_slug=item["slug"])
            self.assertTrue(saved["has_audio"])
            self.assertEqual(saved["practice_seconds"], 30)

    def test_replacement_does_not_overwrite_recreated_text(self):
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir) / "library"),
            mock.patch.object(server, "CACHE_DIR", Path(tmpdir)),
        ):
            original = server.create_speech_text_item("Rede", "Guten Tag.")

            def recreate(*args, **kwargs):
                server.delete_saved_item(original["slug"])
                server.create_speech_text_item("Rede", "Guten Tag.", tags=["Neu"])
                return b"old audio"

            with (
                mock.patch.object(server, "translate_sentences", return_value=["Hello."]),
                mock.patch.object(server, "request_tts_audio", side_effect=recreate),
                self.assertRaisesRegex(ValueError, "changed"),
            ):
                server.create_item_from_text("Rede", "Guten Tag.", "alloy", replace_slug=original["slug"])
            current = server.load_saved_item(original["slug"])
            self.assertEqual(current["tags"], ["Neu"])
            self.assertFalse(current["has_audio"])
            self.assertFalse(server.saved_item_audio_dir(original["slug"]).exists())

    def test_replacement_rejects_overlapping_generation_and_releases_after_failure(self):
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir) / "library"),
            mock.patch.object(server, "CACHE_DIR", Path(tmpdir)),
            mock.patch.object(server, "translate_sentences", return_value=["Hello."]) as translate,
            mock.patch.object(server, "request_tts_audio") as audio,
        ):
            item = server.create_speech_text_item("Rede", "Hallo.")

            def generate():
                return server.create_item_from_text("Reden", "Hallo.", "alloy", replace_slug=item["slug"])

            def overlap(*args, **kwargs):
                audio.return_value = b"audio"
                audio.side_effect = None
                with self.assertRaisesRegex(ValueError, "already"):
                    generate()
                raise RuntimeError("speech failed")

            audio.side_effect = overlap
            with self.assertRaisesRegex(RuntimeError, "speech failed"):
                generate()
            translate.assert_called_once()
            audio.assert_called_once()
            self.assertEqual(generate()["title"], "Reden")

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



CONVERSATION_REPLY = {
    "title": "Ein Geschenk für Frau Weber",
    "conversation": True,
    "speakers": [
        {"name": "Anna", "gender": "female"},
        {"name": "Ben", "gender": "male"},
        {"name": "Lea", "gender": "female"},
    ],
    "text": "Anna: Was schenken wir ihr?\nBen: Vielleicht ein Buch.\nLea: Oder Blumen!",
}


class CreateItemFromDescriptionTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        root = Path(self.tmpdir.name)
        self.library_dir = root / "library"
        cache_dir = root / "cache"
        cache_dir.mkdir()
        self.patches = [
            mock.patch.object(server, "LIBRARY_DIR", self.library_dir),
            mock.patch.object(server, "CACHE_DIR", cache_dir),
            mock.patch.object(server, "supertonic_ready", return_value=False),
        ]
        for patcher in self.patches:
            patcher.start()

    def tearDown(self):
        for patcher in reversed(self.patches):
            patcher.stop()
        self.tmpdir.cleanup()

    def test_no_audio_saves_a_speech_conversation(self):
        updates = []
        with mock.patch.object(server, "call_responses_json", return_value=CONVERSATION_REPLY):
            item = server.create_item_from_description(
                "Three friends choose a birthday gift for their teacher",
                provider="none",
                progress_callback=updates.append,
            )

        self.assertEqual(item["source_type"], "speech")
        self.assertEqual(item["title"], "Ein Geschenk für Frau Weber")
        self.assertEqual(item["source"], server.AI_TEXT_SOURCE)
        self.assertTrue(item["conversation_enabled"])
        self.assertEqual([line["speaker_name"] for line in item["lines"]], ["Anna", "Ben", "Lea"])
        self.assertEqual(updates[0]["phase"], "writing")

    def test_no_audio_plain_text_is_one_script(self):
        reply = {"title": "", "conversation": False, "speakers": [], "text": "Ich lerne Deutsch. Es macht Spaß."}
        with mock.patch.object(server, "call_responses_json", return_value=reply):
            item = server.create_item_from_description("A short text", provider="none")

        self.assertFalse(item["conversation_enabled"])
        self.assertEqual(len(item["lines"]), 1)
        self.assertTrue(item["title"])

    def test_openai_conversation_gets_a_distinct_voice_per_speaker(self):
        with (
            mock.patch.object(server, "call_responses_json", return_value=CONVERSATION_REPLY),
            mock.patch.object(server, "translate_sentences", side_effect=lambda lines, **_kwargs: ["x"] * len(lines)),
            mock.patch.object(server, "request_tts_audio", return_value=b"fake audio"),
            mock.patch.object(server, "require_api_key", return_value="sk-test"),
        ):
            item = server.create_item_from_description("three friends", provider="openai")

        self.assertEqual(item["source_type"], "manual")
        self.assertTrue(item["conversation_enabled"])
        self.assertEqual([line["voice"] for line in item["lines"]], ["coral", "ash", "shimmer"])
        self.assertEqual([line["speaker_name"] for line in item["lines"]], ["Anna", "Ben", "Lea"])
        # Only voices that speak are reported, not the unused default.
        self.assertEqual(item["voice"], "coral")
        self.assertNotIn("alloy", server.saved_item_audio_voices(item))

    def test_local_conversation_keeps_turns_in_one_thorsten_voice(self):
        with (
            mock.patch.object(server, "call_responses_json", return_value=CONVERSATION_REPLY),
            mock.patch.object(
                server,
                "thorsten_model_status",
                side_effect=lambda voice: dict.fromkeys(("installed", "ready"), voice == "thorsten-medium"),
            ),
            mock.patch.object(server, "ensure_local_provider_ready") as ready_mock,
            mock.patch.object(
                server,
                "translate_sentences_with_libretranslate",
                side_effect=lambda lines, **_kwargs: ["x"] * len(lines),
            ),
            mock.patch.object(server, "request_thorsten_audio", return_value=b"fake wav"),
        ):
            item = server.create_item_from_description("three friends", provider="thorsten_libretranslate")

        self.assertEqual(item["audio_provider"], "thorsten_libretranslate")
        self.assertTrue(item["conversation_enabled"])
        self.assertEqual({line["voice"] for line in item["lines"]}, {"thorsten-medium"})
        self.assertEqual([line["speaker_name"] for line in item["lines"]], ["Anna", "Ben", "Lea"])
        self.assertEqual({speaker["voice"] for speaker in item["speaker_voices"]}, {"thorsten-medium"})
        self.assertEqual(item["secondary_voice"], "thorsten-medium")
        # Checked before writing, and again before audio in case it stopped meanwhile.
        self.assertEqual(ready_mock.call_args_list, [mock.call("thorsten-medium")] * 2)
        reloaded = server.normalize_saved_item(item, slug_hint=item["slug"])
        self.assertEqual(reloaded["secondary_voice"], "thorsten-medium")

    def test_local_audio_that_stops_while_writing_fails_with_the_setup_error(self):
        checks = []

        def ready(voice):
            checks.append(voice)
            if len(checks) > 1:
                raise ValueError("Download the Thorsten voice first.")

        with (
            mock.patch.object(server, "call_responses_json", return_value=CONVERSATION_REPLY) as call_mock,
            mock.patch.object(server, "thorsten_model_status", return_value={"installed": True, "ready": True}),
            mock.patch.object(server, "ensure_local_provider_ready", side_effect=ready),
            mock.patch.object(server, "request_thorsten_audio") as audio_mock,
        ):
            with self.assertRaisesRegex(ValueError, "Download the Thorsten voice"):
                server.create_item_from_description("three friends", provider="local")
        call_mock.assert_called_once()
        audio_mock.assert_not_called()

    def test_local_audio_for_a_saved_conversation_keeps_its_turns(self):
        with (
            mock.patch.object(server, "ensure_local_provider_ready"),
            mock.patch.object(
                server,
                "translate_sentences_with_libretranslate",
                side_effect=lambda lines, **_kwargs: ["x"] * len(lines),
            ),
            mock.patch.object(server, "request_thorsten_audio", return_value=b"fake wav"),
        ):
            item = server.create_item_from_text(
                title="Gespräch",
                text="Anna: Hallo!\nBen: Hi!",
                voice="thorsten-high",
                conversation_enabled=True,
                conversation_speakers=[{"name": "Anna", "voice": "coral"}, {"name": "Ben", "voice": "ash"}],
                provider="thorsten_libretranslate",
                keep_local_conversation=True,
            )

        self.assertTrue(item["conversation_enabled"])
        self.assertEqual([line["speaker_name"] for line in item["lines"]], ["Anna", "Ben"])
        self.assertEqual({line["voice"] for line in item["lines"]}, {"thorsten-high"})

    def test_local_audio_for_a_saved_conversation_accepts_renamed_and_added_speakers(self):
        with (
            mock.patch.object(server, "ensure_local_provider_ready"),
            mock.patch.object(
                server,
                "translate_sentences_with_libretranslate",
                side_effect=lambda lines, **_kwargs: ["x"] * len(lines),
            ),
            mock.patch.object(server, "request_thorsten_audio", return_value=b"fake wav"),
        ):
            item = server.create_item_from_text(
                title="Gespräch",
                text="Anna: Hallo!\nClara: Hi!\nTom: Guten Tag!",
                voice="thorsten-high",
                conversation_enabled=True,
                conversation_speakers=[{"name": "Anna", "voice": "coral"}, {"name": "Ben", "voice": "ash"}],
                provider="thorsten_libretranslate",
                keep_local_conversation=True,
            )

        self.assertEqual([line["speaker_name"] for line in item["lines"]], ["Anna", "Clara", "Tom"])
        self.assertEqual([speaker["name"] for speaker in item["speaker_voices"]], ["Anna", "Clara", "Tom"])
        self.assertEqual({line["voice"] for line in item["lines"]}, {"thorsten-high"})

    def test_openai_conversation_still_needs_a_voice_for_each_speaker(self):
        with self.assertRaisesRegex(ValueError, "Add a voice for each speaker"):
            server.build_line_blueprints_from_text(
                "Anna: Hallo!\nClara: Hi!",
                "coral",
                conversation_enabled=True,
                conversation_speakers=[{"name": "Anna", "voice": "coral"}, {"name": "Ben", "voice": "ash"}],
            )

    def test_reading_a_local_item_keeps_its_stored_openai_second_voice(self):
        self.assertEqual(server.normalize_secondary_voice_name("echo", "thorsten-high"), "echo")
        self.assertEqual(server.normalize_secondary_voice_name("thorsten-high", "thorsten-high"), "thorsten-high")

    def test_local_provider_is_checked_before_writing(self):
        with (
            mock.patch.object(server, "ensure_local_provider_ready", side_effect=ValueError("not ready")),
            mock.patch.object(server, "call_responses_json") as call_mock,
        ):
            with self.assertRaises(ValueError):
                server.create_item_from_description("anything", provider="local")
        call_mock.assert_not_called()

    def test_concurrent_creates_with_the_same_title_keep_both_items(self):
        nested = {}

        def fake_tts(*_args, **_kwargs):
            # While the first item's audio is being made, a second create
            # with the same title finishes.
            if not nested:
                nested["started"] = True
                nested["item"] = server.create_item_from_text(title="Gleicher Titel", text="Zweiter Text.", voice="alloy")
            return b"fake audio"

        with (
            mock.patch.object(server, "translate_sentences", side_effect=lambda lines, **_kwargs: ["x"] * len(lines)),
            mock.patch.object(server, "request_tts_audio", side_effect=fake_tts),
        ):
            first = server.create_item_from_text(title="Gleicher Titel", text="Erster Text.", voice="alloy")

        second = nested["item"]
        self.assertNotEqual(first["slug"], second["slug"])
        self.assertEqual(server.load_saved_item(first["slug"])["lines"][0]["german"], "Erster Text.")
        self.assertEqual(server.load_saved_item(second["slug"])["lines"][0]["german"], "Zweiter Text.")
        self.assertFalse(server.saved_item_reservation_marker(first["slug"]).exists())
        self.assertFalse(server.saved_item_reservation_marker(second["slug"]).exists())

    def test_saved_item_is_reported_saved_when_marker_cleanup_fails(self):
        real_marker = server.saved_item_reservation_marker

        class StuckMarker:
            def __init__(self, path):
                self.path = path

            def unlink(self):
                raise PermissionError("marker is locked")

            def __getattr__(self, name):
                return getattr(self.path, name)

        with (
            mock.patch.object(server, "translate_sentences", side_effect=lambda lines, **_kwargs: ["x"] * len(lines)),
            mock.patch.object(server, "request_tts_audio", return_value=b"fake audio"),
            mock.patch.object(
                server,
                "clear_saved_item_reservation",
                wraps=server.clear_saved_item_reservation,
            ) as clear_mock,
            mock.patch.object(
                server,
                "saved_item_reservation_marker",
                side_effect=lambda slug: StuckMarker(real_marker(slug)),
            ),
        ):
            item = server.create_item_from_text(title="Gespeichert", text="Hallo.", voice="alloy")

        clear_mock.assert_called_once_with("gespeichert")
        self.assertEqual(server.load_saved_item("gespeichert")["title"], "Gespeichert")
        self.assertEqual(item["slug"], "gespeichert")

    def test_saved_item_is_reported_saved_when_staging_cleanup_fails(self):
        cache_dir = Path(server.CACHE_DIR)
        failed_cleanups = []
        real_rmtree = tempfile.TemporaryDirectory._rmtree

        def rmtree(cls, name, ignore_errors=False, **kwargs):
            # Removing the temporary audio folder fails, e.g. on Windows when
            # a file in it is still held open. Like the real cleanup, this
            # only raises when cleanup errors are not ignored.
            if Path(name).parent == cache_dir:
                failed_cleanups.append(name)
                if ignore_errors:
                    return
                raise PermissionError("staging folder is in use")
            return real_rmtree.__func__(cls, name, ignore_errors=ignore_errors, **kwargs)

        with (
            mock.patch.object(server, "translate_sentences", side_effect=lambda lines, **_kwargs: ["x"] * len(lines)),
            mock.patch.object(server, "request_tts_audio", return_value=b"fake audio"),
            mock.patch.object(tempfile.TemporaryDirectory, "_rmtree", classmethod(rmtree)),
        ):
            item = server.create_item_from_text(title="Staging Cleanup", text="Hallo.", voice="alloy")

        self.assertTrue(failed_cleanups)
        self.assertEqual(item["slug"], "staging-cleanup")
        saved = server.load_saved_item("staging-cleanup")
        self.assertTrue((self.library_dir / "staging-cleanup" / "audio" / "001.wav").exists())
        self.assertEqual(saved["lines"][0]["audio_url"], "/library/staging-cleanup/audio/001.wav")

    def test_failed_create_releases_its_slug(self):
        with (
            mock.patch.object(server, "translate_sentences", side_effect=lambda lines, **_kwargs: ["x"] * len(lines)),
            mock.patch.object(server, "request_tts_audio", side_effect=RuntimeError("TTS failed")),
        ):
            with self.assertRaises(RuntimeError):
                server.create_item_from_text(title="Freier Titel", text="Hallo.", voice="alloy")

        self.assertFalse((self.library_dir / "freier-titel").exists())
        with (
            mock.patch.object(server, "translate_sentences", side_effect=lambda lines, **_kwargs: ["x"] * len(lines)),
            mock.patch.object(server, "request_tts_audio", return_value=b"fake audio"),
        ):
            item = server.create_item_from_text(title="Freier Titel", text="Hallo.", voice="alloy")
        self.assertEqual(item["slug"], "freier-titel")

    def test_missing_or_unknown_provider_saves_without_audio(self):
        for provider in ("", "local_tts", "None", "elevenlabs"):
            with self.subTest(provider=provider):
                with (
                    mock.patch.object(server, "call_responses_json", return_value=CONVERSATION_REPLY),
                    mock.patch.object(server, "request_tts_audio") as tts_mock,
                ):
                    item = server.create_item_from_description("three friends", provider=provider)
                self.assertEqual(item["source_type"], "speech")
                tts_mock.assert_not_called()

    def test_openai_without_api_key_fails_before_writing(self):
        with (
            mock.patch.object(server, "require_api_key", side_effect=RuntimeError("OPENAI_API_KEY is not set.")),
            mock.patch.object(server, "call_responses_json") as call_mock,
        ):
            with self.assertRaisesRegex(ValueError, "needs an OpenAI API key"):
                server.create_item_from_description("anything", provider="openai")
        call_mock.assert_not_called()

    def test_empty_description_is_rejected_without_calling_chatgpt(self):
        with mock.patch.object(server, "call_responses_json") as call_mock:
            with self.assertRaises(ValueError):
                server.create_item_from_description("  ", provider="none")
        call_mock.assert_not_called()

if __name__ == "__main__":
    unittest.main()

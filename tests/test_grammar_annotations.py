import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import config, grammar


def noun_genders_by_index(annotations):
    if not annotations:
        return {}
    return {
        item["token_index"]: item["gender"]
        for item in annotations["highlights"]
        if item.get("type") == "noun_gender"
    }


class GrammarAnnotationResolutionTests(unittest.TestCase):
    def test_preserves_valid_noun_gender_annotations(self):
        sentence = "Der Hund und die Katze schlafen."
        annotations = {
            "tokens": grammar.tokenize_grammar_line(sentence),
            "highlights": [
                {
                    "type": "noun_gender",
                    "token_index": 0,
                    "surface": "Der",
                    "gender": "masculine",
                },
                {
                    "type": "noun_gender",
                    "token_index": 1,
                    "surface": "Hund",
                    "gender": "masculine",
                },
                {
                    "type": "noun_gender",
                    "token_index": 3,
                    "surface": "die",
                    "gender": "feminine",
                },
                {
                    "type": "noun_gender",
                    "token_index": 4,
                    "surface": "Katze",
                    "gender": "feminine",
                },
            ],
        }

        resolved = grammar.resolved_line_annotations(annotations, sentence)

        self.assertIsNotNone(resolved)
        self.assertEqual(
            noun_genders_by_index(resolved),
            {
                0: "masculine",
                1: "masculine",
                3: "feminine",
                4: "feminine",
            },
        )

    def test_accepts_plural_noun_gender_annotations(self):
        sentence = "Die Kinder spielen im Park."
        annotations = {
            "tokens": grammar.tokenize_grammar_line(sentence),
            "highlights": [
                {
                    "type": "noun_gender",
                    "token_index": 0,
                    "surface": "Die",
                    "gender": "plural",
                },
                {
                    "type": "noun_gender",
                    "token_index": 1,
                    "surface": "Kinder",
                    "gender": "plural",
                },
            ],
        }

        resolved = grammar.resolved_line_annotations(annotations, sentence)

        self.assertIsNotNone(resolved)
        self.assertEqual(noun_genders_by_index(resolved), {0: "plural", 1: "plural"})

    def test_does_not_infer_anything_when_annotations_are_missing(self):
        sentence = "Ich sehe den Baum im Garten."

        resolved = grammar.resolved_line_annotations(None, sentence)

        self.assertIsNone(resolved)

    def test_drops_legacy_adjective_highlights(self):
        sentence = "Der kleine Hund schläft."
        annotations = {
            "tokens": grammar.tokenize_grammar_line(sentence),
            "highlights": [
                {
                    "type": "adjective_ending",
                    "token_index": 1,
                    "surface": "kleine",
                    "suffix_start": 5,
                    "suffix_text": "e",
                }
            ],
        }

        resolved = grammar.resolved_line_annotations(annotations, sentence, preserve_empty=True)

        self.assertIsNotNone(resolved)
        self.assertEqual(resolved["highlights"], [])


class GrammarAnnotationImportTests(unittest.TestCase):
    def test_update_saved_item_annotations_from_import_persists_valid_json(self):
        item = {
            "slug": "demo",
            "title": "Demo",
            "source_type": "manual",
            "source": "",
            "tags": [],
            "favorite": False,
            "voice": "alloy",
            "secondary_voice": "",
            "conversation_enabled": False,
            "prompt": config.DEFAULT_VOICE_INSTRUCTIONS,
            "created_at": "2026-04-13T00:00:00+00:00",
            "updated_at": "2026-04-13T00:00:00+00:00",
            "last_practiced_at": "",
            "practice_count": 0,
            "line_count": 2,
            "content": "Der Hund schläft.\nDie Kinder spielen.",
            "lines": [
                {
                    "id": 1,
                    "german": "Der Hund schläft.",
                    "english": "The dog sleeps.",
                    "audio_url": "/library/demo/audio/001.mp3",
                    "voice": "alloy",
                },
                {
                    "id": 2,
                    "german": "Die Kinder spielen.",
                    "english": "The children play.",
                    "audio_url": "/library/demo/audio/002.mp3",
                    "voice": "alloy",
                },
            ],
        }

        annotation_text = json.dumps(
            {
                "annotations": [
                    {
                        "id": 1,
                        "highlights": [
                            {
                                "type": "noun_gender",
                                "token_index": 0,
                                "surface": "Der",
                                "gender": "masculine",
                            },
                            {
                                "type": "noun_gender",
                                "token_index": 1,
                                "surface": "Hund",
                                "gender": "masculine",
                            },
                        ],
                    },
                    {
                        "id": 2,
                        "highlights": [
                            {
                                "type": "noun_gender",
                                "token_index": 0,
                                "surface": "Die",
                                "gender": "plural",
                            },
                            {
                                "type": "noun_gender",
                                "token_index": 1,
                                "surface": "Kinder",
                                "gender": "plural",
                            },
                        ],
                    },
                ],
            }
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            item_dir = library_dir / "demo"
            item_dir.mkdir(parents=True, exist_ok=True)
            (item_dir / "item.json").write_text(json.dumps(item), encoding="utf-8")

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                updated = server.update_saved_item_annotations_from_import("demo", annotation_text)

            self.assertEqual(updated["slug"], "demo")
            self.assertEqual(
                noun_genders_by_index(updated["lines"][0]["annotations"]),
                {0: "masculine", 1: "masculine"},
            )
            self.assertEqual(
                noun_genders_by_index(updated["lines"][1]["annotations"]),
                {0: "plural", 1: "plural"},
            )

            saved = json.loads((item_dir / "item.json").read_text(encoding="utf-8"))
            self.assertIn("annotations", saved["lines"][0])
            self.assertIn("annotations", saved["lines"][1])

    def test_speech_mode_annotation_import_distributes_full_script_to_lines(self):
        item = {
            "slug": "speech-demo",
            "title": "Speech Demo",
            "source_type": "manual",
            "source": "",
            "tags": [],
            "favorite": False,
            "voice": "alloy",
            "secondary_voice": "",
            "conversation_enabled": False,
            "prompt": config.DEFAULT_VOICE_INSTRUCTIONS,
            "created_at": "2026-04-13T00:00:00+00:00",
            "updated_at": "2026-04-13T00:00:00+00:00",
            "last_practiced_at": "",
            "practice_count": 0,
            "line_count": 2,
            "content": "Der Hund schläft.\nDie Kinder spielen.",
            "lines": [
                {
                    "id": 1,
                    "german": "Der Hund schläft.",
                    "english": "The dog sleeps.",
                    "audio_url": "/library/speech-demo/audio/001.mp3",
                    "voice": "alloy",
                },
                {
                    "id": 2,
                    "german": "Die Kinder spielen.",
                    "english": "The children play.",
                    "audio_url": "/library/speech-demo/audio/002.mp3",
                    "voice": "alloy",
                },
            ],
        }

        annotation_text = json.dumps(
            {
                "annotations": [
                    {
                        "id": 1,
                        "highlights": [
                            {
                                "type": "noun_gender",
                                "token_index": 0,
                                "surface": "Der",
                                "gender": "masculine",
                            },
                            {
                                "type": "noun_gender",
                                "token_index": 1,
                                "surface": "Hund",
                                "gender": "masculine",
                            },
                            {
                                "type": "noun_gender",
                                "token_index": 4,
                                "surface": "Die",
                                "gender": "plural",
                            },
                            {
                                "type": "noun_gender",
                                "token_index": 5,
                                "surface": "Kinder",
                                "gender": "plural",
                            },
                        ],
                    },
                ],
            }
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            item_dir = library_dir / "speech-demo"
            item_dir.mkdir(parents=True, exist_ok=True)
            (item_dir / "item.json").write_text(json.dumps(item), encoding="utf-8")

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                updated = server.update_saved_item_annotations_from_import(
                    "speech-demo",
                    annotation_text,
                    speech_mode=True,
                )

        self.assertEqual(
            noun_genders_by_index(updated["lines"][0]["annotations"]),
            {0: "masculine", 1: "masculine"},
        )
        self.assertEqual(
            noun_genders_by_index(updated["lines"][1]["annotations"]),
            {0: "plural", 1: "plural"},
        )

    def test_update_saved_item_annotations_from_import_preserves_all_empty_lines(self):
        item = {
            "slug": "empty-demo",
            "title": "Empty Demo",
            "source_type": "manual",
            "source": "",
            "tags": [],
            "favorite": False,
            "voice": "alloy",
            "secondary_voice": "",
            "conversation_enabled": False,
            "prompt": config.DEFAULT_VOICE_INSTRUCTIONS,
            "created_at": "2026-04-13T00:00:00+00:00",
            "updated_at": "2026-04-13T00:00:00+00:00",
            "last_practiced_at": "",
            "practice_count": 0,
            "line_count": 2,
            "content": "Hallo.\nBitte komm morgen.",
            "lines": [
                {
                    "id": 1,
                    "german": "Hallo.",
                    "english": "Hello.",
                    "audio_url": "/library/empty-demo/audio/001.mp3",
                    "voice": "alloy",
                },
                {
                    "id": 2,
                    "german": "Bitte komm morgen.",
                    "english": "Please come tomorrow.",
                    "audio_url": "/library/empty-demo/audio/002.mp3",
                    "voice": "alloy",
                },
            ],
        }

        annotation_text = json.dumps(
            {
                "annotations": [
                    {"id": 1, "highlights": []},
                    {"id": 2, "highlights": []},
                ],
            }
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            item_dir = library_dir / "empty-demo"
            item_dir.mkdir(parents=True, exist_ok=True)
            (item_dir / "item.json").write_text(json.dumps(item), encoding="utf-8")

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                updated = server.update_saved_item_annotations_from_import("empty-demo", annotation_text)
                reloaded = server.load_saved_item("empty-demo")

            self.assertEqual(updated["lines"][0]["annotations"]["highlights"], [])
            self.assertEqual(updated["lines"][1]["annotations"]["highlights"], [])
            self.assertEqual(reloaded["lines"][0]["annotations"]["highlights"], [])
            self.assertEqual(reloaded["lines"][1]["annotations"]["highlights"], [])

    def test_update_saved_item_annotations_from_import_replaces_existing_annotations(self):
        item = {
            "slug": "replace-demo",
            "title": "Replace Demo",
            "source_type": "manual",
            "source": "",
            "tags": [],
            "favorite": False,
            "voice": "alloy",
            "secondary_voice": "",
            "conversation_enabled": False,
            "prompt": config.DEFAULT_VOICE_INSTRUCTIONS,
            "created_at": "2026-04-13T00:00:00+00:00",
            "updated_at": "2026-04-13T00:00:00+00:00",
            "last_practiced_at": "",
            "practice_count": 0,
            "line_count": 2,
            "content": "Der Hund schläft.\nDie Kinder spielen.",
            "lines": [
                {
                    "id": 1,
                    "german": "Der Hund schläft.",
                    "english": "The dog sleeps.",
                    "audio_url": "/library/replace-demo/audio/001.mp3",
                    "voice": "alloy",
                    "annotations": {
                        "tokens": grammar.tokenize_grammar_line("Der Hund schläft."),
                        "highlights": [
                            {
                                "type": "noun_gender",
                                "token_index": 0,
                                "surface": "Der",
                                "gender": "masculine",
                            },
                            {
                                "type": "noun_gender",
                                "token_index": 1,
                                "surface": "Hund",
                                "gender": "masculine",
                            },
                        ],
                    },
                },
                {
                    "id": 2,
                    "german": "Die Kinder spielen.",
                    "english": "The children play.",
                    "audio_url": "/library/replace-demo/audio/002.mp3",
                    "voice": "alloy",
                    "annotations": {
                        "tokens": grammar.tokenize_grammar_line("Die Kinder spielen."),
                        "highlights": [
                            {
                                "type": "noun_gender",
                                "token_index": 0,
                                "surface": "Die",
                                "gender": "plural",
                            },
                            {
                                "type": "noun_gender",
                                "token_index": 1,
                                "surface": "Kinder",
                                "gender": "plural",
                            },
                        ],
                    },
                },
            ],
        }

        annotation_text = json.dumps(
            {
                "annotations": [
                    {"id": 1, "highlights": []},
                    {
                        "id": 2,
                        "highlights": [
                            {
                                "type": "noun_gender",
                                "token_index": 0,
                                "surface": "Die",
                                "gender": "plural",
                            }
                        ],
                    },
                ],
            }
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            item_dir = library_dir / "replace-demo"
            item_dir.mkdir(parents=True, exist_ok=True)
            (item_dir / "item.json").write_text(json.dumps(item), encoding="utf-8")

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                updated = server.update_saved_item_annotations_from_import("replace-demo", annotation_text)
                reloaded = server.load_saved_item("replace-demo")

            self.assertEqual(updated["lines"][0]["annotations"]["highlights"], [])
            self.assertEqual(noun_genders_by_index(updated["lines"][1]["annotations"]), {0: "plural"})
            self.assertEqual(reloaded["lines"][0]["annotations"]["highlights"], [])
            self.assertEqual(noun_genders_by_index(reloaded["lines"][1]["annotations"]), {0: "plural"})

    def test_import_rejects_legacy_adjective_payloads(self):
        batch_items = grammar.annotation_batch_items(
            [
                {"id": 1, "german": "Der kleine Hund schläft."},
            ]
        )

        with self.assertRaisesRegex(RuntimeError, "line 1 were invalid"):
            grammar.normalized_annotation_payload(
                {
                    "annotations": [
                        {
                            "id": 1,
                            "highlights": [
                                {
                                    "type": "adjective_ending",
                                    "token_index": 1,
                                    "surface": "kleine",
                                    "suffix_start": 5,
                                    "suffix_text": "e",
                                }
                            ],
                        }
                    ]
                },
                batch_items,
            )

    def test_import_rejects_missing_line_ids(self):
        batch_items = grammar.annotation_batch_items(
            [
                {"id": 1, "german": "Der Hund schläft."},
                {"id": 2, "german": "Die Kinder spielen."},
            ]
        )

        with self.assertRaisesRegex(RuntimeError, "every line id exactly once"):
            grammar.normalized_annotation_payload(
                {
                    "annotations": [
                        {"id": 1, "highlights": []},
                    ]
                },
                batch_items,
            )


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


class TextCreationTests(unittest.TestCase):
    @mock.patch.object(server, "save_practice_item", return_value={"slug": "demo"})
    @mock.patch.object(server, "build_lines_with_staged_audio", return_value=[])
    @mock.patch.object(server, "allocate_saved_item_identity", return_value=("Demo", "demo"))
    @mock.patch.object(server, "translate_sentences", return_value=["The dog sleeps."])
    @mock.patch.object(server, "annotate_practice_lines", side_effect=AssertionError("should not be called"))
    def test_create_item_from_text_skips_annotation_generation(
        self,
        annotate_mock,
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
        annotate_mock.assert_not_called()
        translate_mock.assert_called_once()
        allocate_mock.assert_called_once()
        build_lines_mock.assert_called_once()
        save_item_mock.assert_called_once()

        line_blueprints = build_lines_mock.call_args.args[0]
        self.assertEqual(line_blueprints[0]["english"], "The dog sleeps.")
        self.assertNotIn("annotations", line_blueprints[0])


if __name__ == "__main__":
    unittest.main()

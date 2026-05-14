import unittest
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


class TextCreationTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()

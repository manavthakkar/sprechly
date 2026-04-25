import unittest

import server
from sprechly import grammar


class GrammarModuleTests(unittest.TestCase):
    def test_server_keeps_grammar_compatibility_imports(self):
        self.assertIs(server.tokenize_grammar_line, grammar.tokenize_grammar_line)
        self.assertIs(server.resolved_line_annotations, grammar.resolved_line_annotations)
        self.assertIs(server.normalized_annotation_payload, grammar.normalized_annotation_payload)

    def test_normalizes_noun_gender_highlight_directly(self):
        sentence = "Der Hund schläft."
        annotations = {
            "tokens": grammar.tokenize_grammar_line(sentence),
            "highlights": [
                {
                    "type": "noun_gender",
                    "token_index": 1,
                    "surface": "Hund",
                    "gender": "masculine",
                    "article": "der",
                }
            ],
        }

        self.assertEqual(
            grammar.resolved_line_annotations(annotations, sentence),
            {
                "tokens": ["Der", "Hund", "schläft", "."],
                "highlights": [
                    {
                        "type": "noun_gender",
                        "token_index": 1,
                        "surface": "Hund",
                        "gender": "masculine",
                        "article": "der",
                    }
                ],
            },
        )

    def test_batch_payload_requires_every_line_once(self):
        batch_items = grammar.annotation_batch_items(
            [
                {"id": 1, "german": "Der Hund schläft."},
                {"id": 2, "german": "Die Katze spielt."},
            ]
        )

        with self.assertRaisesRegex(RuntimeError, "every line id exactly once"):
            grammar.normalized_annotation_payload(
                {"annotations": [{"id": 1, "highlights": []}]},
                batch_items,
            )


if __name__ == "__main__":
    unittest.main()

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server


class VocabMeaningMarkdownTests(unittest.TestCase):
    def test_create_vocab_meaning_uses_prompt_for_ai_markdown(self):
        with mock.patch.object(
            server,
            "generate_vocab_meaning_markdown",
            return_value="**Dictionary form:** laufen\n\n## Meaning\nTo run.",
        ):
            payload = server.create_vocab_meaning(
                word="laufen",
                surface_word="läuft",
                context="Er läuft schnell.",
                prompt="Prompt copied from the UI",
            )

        self.assertEqual(payload["word"], "laufen")
        self.assertEqual(payload["surface_word"], "läuft")
        self.assertEqual(payload["lemma"], "laufen")
        self.assertEqual(payload["meaning_markdown"], "**Dictionary form:** laufen\n\n## Meaning\nTo run.")

    def test_save_vocab_card_uses_meaning_markdown_dictionary_form_as_word(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", cards_dir):
                payload = server.save_vocab_card(
                    word="gesagt",
                    surface_word="gesagt",
                    context="Er hat nichts gesagt.",
                    source_title="Demo",
                    meaning_markdown="**Dictionary form:** sagen\n\n## Meaning\nSaid in this sentence.",
                )

        card = payload["card"]
        self.assertEqual(card["word"], "sagen")
        self.assertEqual(card["surface_word"], "gesagt")
        self.assertEqual(card["contexts"][0]["surface_word"], "gesagt")

    def test_save_vocab_card_uses_usage_lemma_as_word(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", cards_dir):
                payload = server.save_vocab_card(
                    word="gesagt",
                    surface_word="gesagt",
                    context="Er hat nichts gesagt.",
                    source_title="Demo",
                    usage={
                        "lemma": "sagen",
                        "context_meaning": "said",
                        "examples": [
                            {
                                "german": "Ich sage die Wahrheit.",
                                "english": "I tell the truth.",
                                "tense": "Präsens",
                            }
                        ],
                    },
                )

        card = payload["card"]
        self.assertEqual(card["word"], "sagen")
        self.assertEqual(card["surface_word"], "gesagt")
        self.assertEqual(card["usage"]["lemma"], "sagen")

    def test_usage_lookup_payload_requires_examples(self):
        with self.assertRaises(RuntimeError):
            server.normalize_vocab_usage_detail(
                {
                    "lemma": "sagen",
                    "context_meaning": "said in this sentence",
                }
            )

    def test_saved_card_usage_normalizer_keeps_partial_lemma(self):
        usage = server.normalize_vocab_usage_detail(
            {
                "lemma": "sagen",
                "context_meaning": "said in this sentence",
            },
            allow_empty=True,
        )

        self.assertEqual(usage["lemma"], "sagen")
        self.assertEqual(usage["context_meaning"], "said in this sentence")

    def test_save_vocab_card_preserves_context_markdown_meaning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", cards_dir):
                payload = server.save_vocab_card(
                    word="Haus",
                    surface_word="Haus",
                    context="Das Haus ist alt.",
                    source_title="Demo",
                    meaning_markdown="## Meaning\nThe house in this sentence.",
                )

                card = payload["card"]

            self.assertEqual(card["contexts"][0]["meaning_markdown"], "## Meaning\nThe house in this sentence.")

            saved_files = list(cards_dir.glob("*.json"))
            self.assertEqual(len(saved_files), 1)
            saved_payload = json.loads(saved_files[0].read_text(encoding="utf-8"))
            self.assertEqual(
                saved_payload["contexts"][0]["meaning_markdown"],
                "## Meaning\nThe house in this sentence.",
            )

    def test_vocab_search_matches_context_markdown_meaning(self):
        card = server.normalize_vocab_card(
            {
                "word": "Haus",
                "surface_word": "Haus",
                "contexts": [
                    {
                        "context": "Das Haus ist alt.",
                        "meaning_markdown": "A building where people live.",
                    }
                ],
            }
        )

        self.assertTrue(server.vocab_card_matches_query(card, "building"))

    def test_export_vocab_cards_csv_includes_markdown_meaning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", cards_dir):
                server.save_vocab_card(
                    word="laufen",
                    surface_word="läuft",
                    context="Er läuft schnell.",
                    source_title="Demo",
                    meaning_markdown="## Meaning\nHe is running.",
                )
                body, _filename = server.export_vocab_cards_csv()

        rows = list(csv.DictReader(io.StringIO(body.decode("utf-8"))))

        self.assertEqual(rows[0]["meaning_markdown"], "## Meaning\nHe is running.")


if __name__ == "__main__":
    unittest.main()

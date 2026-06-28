import csv
import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import server
from sprechly import vocab


class VocabModuleTests(unittest.TestCase):
    def test_builds_vocab_paths_from_injected_root(self):
        root = Path("/tmp/sprechly-vocab-test")

        self.assertEqual(vocab.vocab_deck_card_filename("abc12345"), "abc12345.json")
        self.assertEqual(vocab.vocab_deck_card_path("abc12345", cards_dir=root), root / "abc12345.json")

    def test_normalizes_and_persists_vocab_card_with_explicit_dependencies(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            saved = vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                source_title="Demo",
                meaning_markdown="**Dictionary form:** sagen\n\n## Meaning\nSaid in this sentence.",
                cards_dir=cards_dir,
                now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
                utc_now_fn=lambda: datetime(2026, 1, 1, tzinfo=timezone.utc),
            )

            store = vocab.load_vocab_deck_store(
                cards_dir=cards_dir,
                now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
            )
            reviewed = vocab.schedule_reviewed_vocab_card(
                store["cards"][saved["card"]["key"]],
                "good",
                now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
                utc_now_fn=lambda: datetime(2026, 1, 2, tzinfo=timezone.utc),
            )

        self.assertEqual(saved["card"]["word"], "sagen")
        self.assertEqual(saved["card"]["surface_word"], "gesagt")
        self.assertEqual(saved["summary"]["total"], 1)
        self.assertEqual(store["version"], vocab.VOCAB_DECK_VERSION)
        self.assertEqual(reviewed["review_history"][0]["rating"], "good")
        self.assertEqual(reviewed["review_history"][0]["from_status"], "new")
        self.assertIn(reviewed["srs"]["status"], {"learning", "review"})

    def test_delete_vocab_card_removes_duplicate_files_for_same_key(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            older = vocab.default_vocab_card(
                "ziehen",
                "gezogen",
                card_id="aaaaaaaa",
                now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
            )
            older["updated_at"] = "2026-01-01T00:00:00+00:00"
            newer = vocab.default_vocab_card(
                "ziehen",
                "zieht",
                card_id="bbbbbbbb",
                now_iso_fn=lambda: "2026-01-02T00:00:00+00:00",
            )
            newer["updated_at"] = "2026-01-02T00:00:00+00:00"
            vocab.save_vocab_deck_card(older, cards_dir=cards_dir)
            vocab.save_vocab_deck_card(newer, cards_dir=cards_dir)

            result = vocab.delete_vocab_card(
                "ziehen",
                cards_dir=cards_dir,
                now_iso_fn=lambda: "2026-01-03T00:00:00+00:00",
                utc_now_fn=lambda: datetime(2026, 1, 3, tzinfo=timezone.utc),
            )
            store = vocab.load_vocab_deck_store(cards_dir=cards_dir)

        self.assertTrue(result["ok"])
        self.assertEqual(result["card"]["id"], "bbbbbbbb")
        self.assertEqual(result["summary"]["total"], 0)
        self.assertEqual(store["cards"], {})

    def test_delete_vocab_card_rejects_blank_key(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            with self.assertRaisesRegex(RuntimeError, "Choose a vocabulary card to delete."):
                vocab.delete_vocab_card("  ", cards_dir=cards_dir)

    def test_new_card_hard_and_good_reviews_use_distinct_learning_delays(self):
        now = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
        card = vocab.default_vocab_card(
            "bringen",
            "bringen",
            card_id="cccccccc",
            now_iso_fn=lambda: now.isoformat(),
        )

        hard = vocab.schedule_reviewed_vocab_card(
            card,
            "hard",
            now_iso_fn=lambda: now.isoformat(),
            utc_now_fn=lambda: now,
        )
        good = vocab.schedule_reviewed_vocab_card(
            card,
            "good",
            now_iso_fn=lambda: now.isoformat(),
            utc_now_fn=lambda: now,
        )

        self.assertEqual(hard["srs"]["due_at"], (now + timedelta(minutes=5)).isoformat())
        self.assertEqual(good["srs"]["due_at"], (now + timedelta(minutes=10)).isoformat())
        self.assertNotEqual(hard["srs"]["due_at"], good["srs"]["due_at"])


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

    def test_generate_vocab_meaning_markdown_uses_openai_wrapper(self):
        with mock.patch.object(
            server,
            "call_responses_text",
            return_value="## Meaning\nA response.",
        ) as call_responses_text:
            result = server.generate_vocab_meaning_markdown(" Meaning prompt ")

        self.assertEqual(result, "## Meaning\nA response.")
        call_responses_text.assert_called_once()

    def test_save_vocab_card_uses_meaning_markdown_dictionary_form_as_word(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                source_title="Demo",
                meaning_markdown="**Dictionary form:** sagen\n\n## Meaning\nSaid in this sentence.",
                cards_dir=cards_dir,
            )

        card = payload["card"]
        self.assertEqual(card["word"], "sagen")
        self.assertEqual(card["surface_word"], "gesagt")
        self.assertEqual(card["contexts"][0]["surface_word"], "gesagt")

    def test_save_vocab_card_keeps_noun_article_from_dictionary_form(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="zimmer",
                surface_word="Zimmer",
                context="Das Zimmer ist hell.",
                source_title="Demo",
                meaning_markdown="**Dictionary form:** das Zimmer\n\n## Meaning\nThe room in this sentence.",
                cards_dir=cards_dir,
            )

        card = payload["card"]
        self.assertEqual(card["word"], "das Zimmer")
        self.assertEqual(card["key"], "das Zimmer")
        self.assertEqual(card["surface_word"], "Zimmer")

    def test_dictionary_form_preserves_compact_article_pair(self):
        markdown = "**Dictionary form:** der / die Überlebende\n\n## Meaning\nSurvivor."

        self.assertEqual(
            vocab.lemma_from_meaning_markdown(markdown),
            "der / die Überlebende",
        )

    def test_dictionary_form_normalizes_tight_article_pair_spacing(self):
        markdown = "**Dictionary form:** der/die Überlebende\n\n## Meaning\nSurvivor."

        self.assertEqual(
            vocab.lemma_from_meaning_markdown(markdown),
            "der / die Überlebende",
        )

    def test_dictionary_form_still_uses_first_non_article_slash_alternative(self):
        markdown = "**Dictionary form:** sprechen / reden\n\n## Meaning\nTo speak."

        self.assertEqual(vocab.lemma_from_meaning_markdown(markdown), "sprechen")

    def test_dictionary_form_still_uses_first_article_slash_alternative(self):
        markdown = "**Dictionary form:** der Grund / die Ursache\n\n## Meaning\nReason."

        self.assertEqual(vocab.lemma_from_meaning_markdown(markdown), "der Grund")

    def test_save_vocab_card_keeps_paired_noun_articles_from_dictionary_form(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="Überlebenden",
                surface_word="Überlebenden",
                context="Nach den schweren Erdbeben suchen Rettungskräfte weiter nach Überlebenden.",
                source_title="Demo",
                meaning_markdown="**Dictionary form:** der / die Überlebende\n\n## Meaning\nSurvivors.",
                cards_dir=cards_dir,
            )

        card = payload["card"]
        self.assertEqual(card["word"], "der / die Überlebende")
        self.assertEqual(card["key"], "der / die Überlebende")
        self.assertEqual(card["surface_word"], "Überlebenden")

    def test_save_vocab_card_preserves_legacy_positional_source_and_meaning_order(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                "Haus",
                "Haus",
                "Das Haus ist alt.",
                "Lesson 3",
                "## Meaning\nThe house in this sentence.",
                cards_dir=cards_dir,
            )

        context = payload["card"]["contexts"][0]
        self.assertEqual(context["source_title"], "Lesson 3")
        self.assertEqual(context["meaning_markdown"], "## Meaning\nThe house in this sentence.")
        self.assertFalse(context["context_hidden"])

    def test_server_save_vocab_card_preserves_legacy_positional_source_and_meaning_order(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", cards_dir):
                payload = server.save_vocab_card(
                    "laufen",
                    "läuft",
                    "Er läuft schnell.",
                    "Lesson 4",
                    "## Meaning\nHe is running.",
                )

        context = payload["card"]["contexts"][0]
        self.assertEqual(context["source_title"], "Lesson 4")
        self.assertEqual(context["meaning_markdown"], "## Meaning\nHe is running.")
        self.assertFalse(context["context_hidden"])

    def test_save_vocab_card_preserves_positional_context_hidden_order(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                "Haus",
                "Haus",
                "Das Haus ist alt.",
                True,
                "Lesson 5",
                "## Meaning\nThe house in this sentence.",
                cards_dir=cards_dir,
            )

        context = payload["card"]["contexts"][0]
        self.assertEqual(context["source_title"], "Lesson 5")
        self.assertEqual(context["meaning_markdown"], "## Meaning\nThe house in this sentence.")
        self.assertTrue(context["context_hidden"])

    def test_server_save_vocab_card_preserves_positional_context_hidden_order(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", cards_dir):
                payload = server.save_vocab_card(
                    "laufen",
                    "läuft",
                    "Er läuft schnell.",
                    True,
                    "Lesson 6",
                    "## Meaning\nHe is running.",
                )

        context = payload["card"]["contexts"][0]
        self.assertEqual(context["source_title"], "Lesson 6")
        self.assertEqual(context["meaning_markdown"], "## Meaning\nHe is running.")
        self.assertTrue(context["context_hidden"])

    def test_save_vocab_card_without_dictionary_form_updates_existing_surface_context(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                source_title="Demo",
                meaning_markdown="**Dictionary form:** sagen\n\n## Meaning\nSaid in this sentence.",
                cards_dir=cards_dir,
            )
            payload = vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                source_title="Demo",
                meaning_markdown="## Meaning\nSaid in this sentence.",
                cards_dir=cards_dir,
            )
            saved_file_count = len(list(cards_dir.glob("*.json")))

        card = payload["card"]
        self.assertEqual(payload["summary"]["total"], 1)
        self.assertEqual(card["word"], "sagen")
        self.assertEqual(card["surface_word"], "gesagt")
        self.assertEqual(card["contexts"][0]["meaning_markdown"], "## Meaning\nSaid in this sentence.")
        self.assertEqual(saved_file_count, 1)

    def test_save_vocab_card_falls_back_to_selected_word_without_dictionary_form(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                source_title="Demo",
                meaning_markdown="## Meaning\nSaid in this sentence.",
                cards_dir=cards_dir,
            )

        card = payload["card"]
        self.assertEqual(card["word"], "gesagt")
        self.assertEqual(card["surface_word"], "gesagt")
        self.assertEqual(card["contexts"][0]["meaning_markdown"], "## Meaning\nSaid in this sentence.")

    def test_save_vocab_card_preserves_context_markdown_meaning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="Haus",
                surface_word="Haus",
                context="Das Haus ist alt.",
                source_title="Demo",
                meaning_markdown="## Meaning\nThe house in this sentence.",
                cards_dir=cards_dir,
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
        card = vocab.normalize_vocab_card(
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

        self.assertTrue(vocab.vocab_card_matches_query(card, "building"))

    def test_vocab_export_uses_markdown_only_columns(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            vocab.save_vocab_card(
                word="Haus",
                surface_word="Haus",
                context="Das Haus ist alt.",
                source_title="Demo",
                meaning_markdown="## Meaning\nThe house in this sentence.",
                cards_dir=cards_dir,
            )
            body, _filename = vocab.export_vocab_cards_csv(cards_dir=cards_dir)

        reader = csv.DictReader(io.StringIO(body.decode("utf-8")))
        self.assertEqual(
            reader.fieldnames,
            [
                "german",
                "display_word",
                "meaning_markdown",
                "source_contexts",
                "source_titles",
                "saved_count",
                "created_at",
                "updated_at",
            ],
        )

        rows = list(reader)
        self.assertEqual(rows[0]["meaning_markdown"], "## Meaning\nThe house in this sentence.")
        self.assertEqual(rows[0]["source_contexts"], "Das Haus ist alt.")

    def test_export_vocab_cards_csv_includes_markdown_meaning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            vocab.save_vocab_card(
                word="laufen",
                surface_word="läuft",
                context="Er läuft schnell.",
                source_title="Demo",
                meaning_markdown="## Meaning\nHe is running.",
                cards_dir=cards_dir,
            )
            body, _filename = vocab.export_vocab_cards_csv(cards_dir=cards_dir)

        rows = list(csv.DictReader(io.StringIO(body.decode("utf-8"))))

        self.assertEqual(rows[0]["meaning_markdown"], "## Meaning\nHe is running.")


if __name__ == "__main__":
    unittest.main()

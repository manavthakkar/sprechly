import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import vocab_basket


class VocabBasketStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.path = Path(self.tmpdir.name) / "vocab_deck" / "basket.json"
        self.ids = iter(f"id{index}" for index in range(100))

    def tearDown(self):
        self.tmpdir.cleanup()

    def add(self, words, sentence="", replace_ids=None, sentences=None):
        return vocab_basket.add_basket_items(
            words, sentence, replace_ids, path=self.path, now_iso_fn=lambda: "2026-10-21T10:00:00+00:00",
            id_fn=lambda: next(self.ids), sentences=sentences,
        )

    def test_missing_file_is_an_empty_basket(self):
        self.assertEqual(vocab_basket.read_basket_items(self.path), [])

    def test_adds_newest_first_and_keeps_the_sentence_for_a_single_word(self):
        self.add(["priorisieren"], "  das müssen wir   priorisieren ")
        items, added = self.add(["Feierabend", "Besprechung"], "ignored for several words")

        self.assertEqual(added, 2)
        self.assertEqual([(item["word"], item["sentence"]) for item in items], [
            ("Feierabend", ""), ("Besprechung", ""), ("priorisieren", "das müssen wir priorisieren"),
        ])
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(saved["version"], 1)
        self.assertEqual(saved["items"], items)

    def test_duplicates_are_merged_and_a_new_sentence_replaces_the_old(self):
        self.add(["Termin"], "Wir haben einen Termin.")
        items, added = self.add(["termin", "Termin", " "])
        self.assertEqual((added, len(items), items[0]["sentence"]), (0, 1, "Wir haben einen Termin."))
        items, added = self.add(["TERMIN"], "Der Termin ist morgen.")
        self.assertEqual((added, items[0]["word"], items[0]["sentence"]), (0, "Termin", "Der Termin ist morgen."))

    def test_replaced_items_whose_word_was_edited_away_go_in_the_same_write(self):
        self.add(["Strasse"], "Die Strasse ist lang.")
        self.add(["Termn"])
        self.add(["Feierabend"])
        # A spelling fix that only differs by case folding (ss/ß) keeps the item.
        items, added = self.add(["Straße"], "Die Straße ist lang.", replace_ids=["id0"])
        self.assertEqual(added, 0)
        self.assertEqual([(item["id"], item["word"], item["sentence"]) for item in items], [
            ("id2", "Feierabend", ""), ("id1", "Termn", ""), ("id0", "Strasse", "Die Straße ist lang."),
        ])
        # An edited word replaces its item; unrelated items stay.
        items, added = self.add(["Termin", "Feierabend"], replace_ids=["id1", "id2"])
        self.assertEqual(added, 1)
        self.assertEqual([item["word"] for item in items], ["Termin", "Feierabend", "Strasse"])
        self.assertEqual(vocab_basket.read_basket_items(self.path), items)

    def test_resaving_an_item_from_the_basket_can_clear_its_sentence(self):
        self.add(["Termin"], "Falscher Satz.")
        items, _added = self.add(["Termin"], "")
        self.assertEqual(items[0]["sentence"], "Falscher Satz.")
        items, _added = self.add(["Termin"], "", replace_ids=["id0"])
        self.assertEqual(items[0]["sentence"], "")

    def test_paired_sentences_follow_their_words_through_an_edit(self):
        self.add(["Haus"], "Das Haus ist alt.")
        self.add(["Feierabnd"], "Schönen Feierabend!")
        # A typo fixed while saving several basket words keeps that word's sentence.
        items, added = self.add(
            ["Feierabend", "Haus", "haus"], replace_ids=["id1", "id0"],
            sentences=["Schönen Feierabend!", "Das Haus ist alt.", "ignored duplicate"],
        )
        self.assertEqual(added, 1)
        self.assertEqual([(item["word"], item["sentence"]) for item in items], [
            ("Feierabend", "Schönen Feierabend!"), ("Haus", "Das Haus ist alt."),
        ])
        # Paired empty sentences clear only the replaced items.
        self.add(["Termin"], "Morgen.")
        items, _added = self.add(["Haus", "Termin"], replace_ids=["id0"], sentences=["", ""])
        self.assertEqual([(item["word"], item["sentence"]) for item in items], [
            ("Termin", "Morgen."), ("Feierabend", "Schönen Feierabend!"), ("Haus", ""),
        ])

    def test_rejects_an_empty_word_list(self):
        for words in ([], [" ", ""], None, "Wort"):
            with self.subTest(words=words), self.assertRaisesRegex(RuntimeError, "at least one"):
                self.add(words)
        self.assertFalse(self.path.exists())

    def test_delete_removes_items_in_one_write_and_tolerates_missing_ids(self):
        self.add(["eins"])
        self.add(["zwei"])
        self.add(["drei"])
        items, deleted = vocab_basket.delete_basket_items(["id0", "id2", "missing"], path=self.path)
        self.assertEqual((deleted, [item["word"] for item in items]), (2, ["zwei"]))
        items, deleted = vocab_basket.delete_basket_items(["id0"], path=self.path)
        self.assertEqual((deleted, len(items)), (0, 1))
        for ids in ([" "], [], "id1", None):
            with self.subTest(ids=ids), self.assertRaisesRegex(RuntimeError, "Choose"):
                vocab_basket.delete_basket_items(ids, path=self.path)

    def test_invalid_files_fail_loudly_and_bad_items_are_dropped(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "invalid"):
            vocab_basket.read_basket_items(self.path)
        self.path.write_text(json.dumps({"items": [
            {"id": "a", "word": "gut"}, {"id": "a", "word": "doppelt"}, {"id": "", "word": "x"},
            {"id": "b", "word": " "}, "junk",
        ]}), encoding="utf-8")
        self.assertEqual(vocab_basket.read_basket_items(self.path), [
            {"id": "a", "word": "gut", "sentence": "", "created_at": ""},
        ])

    def test_server_facade_uses_the_configured_path(self):
        with mock.patch.object(server, "VOCAB_BASKET_PATH", self.path):
            items, added = server.add_vocab_basket_items(["Kollege"])
            self.assertEqual((added, server.list_vocab_basket()), (1, items))
            self.assertEqual(server.delete_vocab_basket_items([items[0]["id"]]), ([], 1))


if __name__ == "__main__":
    unittest.main()

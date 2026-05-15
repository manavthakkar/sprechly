import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from sprechly import noun_dictionary


class FakeDownloadResponse:
    def __init__(self, content, chunk_size=4):
        self.content = io.BytesIO(content)
        self.chunk_size = chunk_size
        self.headers = {"Content-Length": str(len(content))}

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc, _traceback):
        return False

    def read(self, _size=-1):
        return self.content.read(self.chunk_size)


class NounDictionaryTests(unittest.TestCase):
    def write_fixture_csv(self, path):
        fieldnames = [
            "lemma",
            "pos",
            "genus",
            "nominativ singular",
            "genitiv singular",
            "nominativ plural",
            "dativ plural",
        ]
        rows = [
            {
                "lemma": "Haus",
                "pos": "Substantiv",
                "genus": "n",
                "nominativ singular": "Haus",
                "genitiv singular": "Hauses",
                "nominativ plural": "Häuser",
                "dativ plural": "Häusern",
            },
            {
                "lemma": "Hau",
                "pos": "Substantiv",
                "genus": "m",
                "nominativ singular": "Hau",
                "genitiv singular": "Haus",
                "nominativ plural": "",
                "dativ plural": "",
            },
            {
                "lemma": "Mann",
                "pos": "Substantiv",
                "genus": "m",
                "nominativ singular": "Mann",
                "genitiv singular": "Mannes",
                "nominativ plural": "Männer",
                "dativ plural": "Männern",
            },
        ]
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    def write_guardrail_fixture_csv(self, path):
        fieldnames = [
            "lemma",
            "pos",
            "genus",
            "nominativ singular",
            "genitiv singular",
            "nominativ plural",
            "dativ plural",
        ]
        rows = [
            {
                "lemma": "Du",
                "pos": "Substantiv",
                "genus": "n",
                "nominativ singular": "Du",
                "genitiv singular": "",
                "nominativ plural": "",
                "dativ plural": "",
            },
            {
                "lemma": "Schau",
                "pos": "Substantiv",
                "genus": "f",
                "nominativ singular": "Schau",
                "genitiv singular": "",
                "nominativ plural": "",
                "dativ plural": "",
            },
            {
                "lemma": "Die",
                "pos": "Substantiv",
                "genus": "n",
                "nominativ singular": "Die",
                "genitiv singular": "",
                "nominativ plural": "",
                "dativ plural": "",
            },
            {
                "lemma": "Haus",
                "pos": "Substantiv",
                "genus": "n",
                "nominativ singular": "Haus",
                "genitiv singular": "",
                "nominativ plural": "Häuser",
                "dativ plural": "Häusern",
            },
            {
                "lemma": "Mädchen",
                "pos": "Substantiv",
                "genus": "n",
                "nominativ singular": "Mädchen",
                "genitiv singular": "",
                "nominativ plural": "Mädchen",
                "dativ plural": "Mädchen",
            },
            {
                "lemma": "Heute",
                "pos": "Substantiv",
                "genus": "n",
                "nominativ singular": "Heute",
                "genitiv singular": "",
                "nominativ plural": "",
                "dativ plural": "",
            },
            {
                "lemma": "Nutz",
                "pos": "Substantiv",
                "genus": "m",
                "nominativ singular": "",
                "genitiv singular": "",
                "nominativ plural": "",
                "dativ plural": "Nutze",
            },
            {
                "lemma": "Suche",
                "pos": "Substantiv",
                "genus": "f",
                "nominativ singular": "Suche",
                "genitiv singular": "",
                "nominativ plural": "",
                "dativ plural": "",
            },
            {
                "lemma": "Video",
                "pos": "Substantiv",
                "genus": "n",
                "nominativ singular": "Video",
                "genitiv singular": "",
                "nominativ plural": "Videos",
                "dativ plural": "Videos",
            },
            {
                "lemma": "Warte",
                "pos": "Substantiv",
                "genus": "f",
                "nominativ singular": "Warte",
                "genitiv singular": "",
                "nominativ plural": "Warten",
                "dativ plural": "Warten",
            },
        ]
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    def write_many_ambiguous_fixture_csv(self, path):
        fieldnames = [
            "lemma",
            "pos",
            "genus",
            "nominativ singular",
            "genitiv singular",
            "nominativ plural",
            "dativ plural",
        ]
        rows = [
            {
                "lemma": f"FeminineProbe{index}",
                "pos": "Substantiv",
                "genus": "f",
                "nominativ singular": "Testform",
                "genitiv singular": "",
                "nominativ plural": "",
                "dativ plural": "",
            }
            for index in range(13)
        ]
        rows.append({
            "lemma": "MasculineProbe",
            "pos": "Substantiv",
            "genus": "m",
            "nominativ singular": "Testform",
            "genitiv singular": "",
            "nominativ plural": "",
            "dativ plural": "",
        })
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    def test_builds_sqlite_index_and_looks_up_singular_and_plural_forms(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            csv_path = root / "nouns.csv"
            db_path = root / "nouns.sqlite"
            self.write_fixture_csv(csv_path)

            counts = noun_dictionary.build_sqlite_index(csv_path, db_path)
            singular = noun_dictionary.lookup_line_hints("Das Haus ist alt.", db_path)
            plural = noun_dictionary.lookup_line_hints("Die Häuser sind alt.", db_path)

        self.assertEqual(counts["row_count"], 3)
        self.assertGreater(counts["form_count"], 0)
        self.assertEqual(singular["highlights"][0]["surface"], "Haus")
        self.assertEqual(singular["highlights"][0]["gender"], "neuter")
        self.assertEqual(singular["highlights"][0]["article"], "das")
        self.assertEqual(plural["highlights"][0]["surface"], "Häuser")
        self.assertEqual(plural["highlights"][0]["gender"], "plural")
        self.assertEqual(plural["highlights"][0]["article"], "die")

    def test_checks_all_genders_before_resolving_crowded_forms(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            csv_path = root / "nouns.csv"
            db_path = root / "nouns.sqlite"
            self.write_many_ambiguous_fixture_csv(csv_path)
            noun_dictionary.build_sqlite_index(csv_path, db_path)

            without_context = noun_dictionary.lookup_line_hints("Ich sehe Testform.", db_path)
            with_context = noun_dictionary.lookup_line_hints("Ein Testform ist da.", db_path)

        self.assertEqual(without_context["highlights"], [])
        self.assertEqual(len(with_context["highlights"]), 1)
        self.assertEqual(with_context["highlights"][0]["surface"], "Testform")
        self.assertEqual(with_context["highlights"][0]["gender"], "masculine")
        self.assertEqual(with_context["highlights"][0]["article"], "der")

    def test_missing_dictionary_lookup_returns_empty_hints(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            result = noun_dictionary.lookup_lines(
                [
                    {"id": 1, "german": "Das Haus ist alt."},
                    {"id": "bad", "german": "Dieser Eintrag wird ignoriert."},
                ],
                Path(tmpdir) / "missing.sqlite",
            )

        self.assertFalse(result["available"])
        self.assertEqual(len(result["lines"]), 1)
        self.assertEqual(result["lines"][0]["id"], 1)
        self.assertEqual(result["lines"][0]["hints"]["highlights"], [])

    def test_uses_left_article_context_to_resolve_ambiguous_forms(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            csv_path = root / "nouns.csv"
            db_path = root / "nouns.sqlite"
            self.write_guardrail_fixture_csv(csv_path)
            noun_dictionary.build_sqlite_index(csv_path, db_path)

            result = noun_dictionary.lookup_line_hints(
                "Das Haus ist alt. Das Mädchen ist alt. Die Mädchen sind alt.",
                db_path,
            )

        highlights = [
            (highlight["surface"], highlight["gender"], highlight["article"])
            for highlight in result["highlights"]
        ]
        self.assertEqual(highlights, [
            ("Haus", "neuter", "das"),
            ("Mädchen", "neuter", "das"),
            ("Mädchen", "plural", "die"),
        ])

    def test_download_csv_reports_byte_progress(self):
        updates = []
        content = b"lemma,pos,genus\nHaus,Substantiv,n\n"

        def fake_opener(_url, timeout=None):
            self.assertEqual(timeout, 120)
            return FakeDownloadResponse(content)

        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "nouns.csv"
            sha256 = noun_dictionary.download_csv(
                "https://example.com/nouns.csv",
                csv_path,
                opener=fake_opener,
                progress_callback=updates.append,
            )

        self.assertTrue(sha256)
        self.assertGreater(len(updates), 1)
        self.assertEqual(updates[0]["bytes_received"], 0)
        self.assertEqual(updates[0]["bytes_total"], len(content))
        self.assertEqual(updates[-1]["bytes_received"], len(content))
        self.assertEqual(updates[-1]["percent"], 100)

    def test_skips_common_pronouns_and_context_required_verb_forms(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            csv_path = root / "nouns.csv"
            db_path = root / "nouns.sqlite"
            self.write_guardrail_fixture_csv(csv_path)
            noun_dictionary.build_sqlite_index(csv_path, db_path)

            sentence = noun_dictionary.lookup_line_hints(
                "Heute lernst du Deutsch. Schau mal, das Haus ist alt.",
                db_path,
            )
            noun_context = noun_dictionary.lookup_line_hints(
                "Die Schau beginnt.",
                db_path,
            )
            imperative_context = noun_dictionary.lookup_line_hints(
                "Nutze die Schattentechnik.",
                db_path,
            )
            sentence_start_context = noun_dictionary.lookup_line_hints(
                "Suche dir ein Video.",
                db_path,
            )

        sentence_surfaces = {highlight["surface"] for highlight in sentence["highlights"]}
        imperative_surfaces = {highlight["surface"] for highlight in imperative_context["highlights"]}
        sentence_start_surfaces = {
            highlight["surface"]
            for highlight in sentence_start_context["highlights"]
        }
        self.assertNotIn("Heute", sentence_surfaces)
        self.assertNotIn("Schau", sentence_surfaces)
        self.assertNotIn("Nutze", imperative_surfaces)
        self.assertNotIn("Suche", sentence_start_surfaces)
        self.assertIn("Video", sentence_start_surfaces)
        self.assertIn("Haus", sentence_surfaces)
        self.assertEqual(len(noun_context["highlights"]), 1)
        self.assertEqual(noun_context["highlights"][0]["surface"], "Schau")
        self.assertEqual(noun_context["highlights"][0]["gender"], "feminine")

    def test_rejects_noun_lookup_when_left_context_cannot_match_gender(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            csv_path = root / "nouns.csv"
            db_path = root / "nouns.sqlite"
            self.write_guardrail_fixture_csv(csv_path)
            noun_dictionary.build_sqlite_index(csv_path, db_path)

            result = noun_dictionary.lookup_line_hints(
                "Beim Warten im Bus denke ich nach.",
                db_path,
            )

        surfaces = {highlight["surface"] for highlight in result["highlights"]}
        self.assertNotIn("Warten", surfaces)

    def test_status_reports_metadata_when_installed(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            csv_path = root / "nouns.csv"
            db_path = root / "nouns.sqlite"
            metadata_path = root / "metadata.json"
            self.write_fixture_csv(csv_path)
            counts = noun_dictionary.build_sqlite_index(csv_path, db_path)
            metadata_path.write_text(
                json.dumps({
                    "row_count": counts["row_count"],
                    "form_count": counts["form_count"],
                    "source_url": "https://example.com/nouns.csv",
                    "license": "CC BY-SA 4.0",
                }),
                encoding="utf-8",
            )

            status = noun_dictionary.dictionary_status(
                csv_path,
                db_path,
                metadata_path,
                commit_sha="fixture-sha",
            )

        self.assertTrue(status["installed"])
        self.assertEqual(status["row_count"], 3)
        self.assertEqual(status["license"], "CC BY-SA 4.0")
        self.assertEqual(status["commit_sha"], "fixture-sha")


if __name__ == "__main__":
    unittest.main()

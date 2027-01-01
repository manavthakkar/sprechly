import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendTextContextTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise frontend text context helpers")

        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")

            completed = subprocess.run(
                ["node", "--input-type=module", "-e", script],
                cwd=temp_root,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_sentence_context_keeps_compact_zb_abbreviation_inside_sentence(self):
        result = self.run_node_script(
            """
                const {
                  sentenceContextRangeForSegment,
                  tokenizePracticeGerman,
                } = await import("./static/js/practice/text-context.js");

                const text = "Ich z.B verbinde mit Französisch Kindheitserinnerung und Familie und natürlich löst dann Französisch bei mir ein anderes Gefühl aus, als Englisch.";
                const segment = tokenizePracticeGerman(text).segments
                  .find((item) => item.kind === "word" && item.text === "löst");
                const range = sentenceContextRangeForSegment(text, segment);

                console.log(JSON.stringify({
                  context: range.context,
                }));
            """
        )

        self.assertEqual(
            result["context"],
            "Ich z.B verbinde mit Französisch Kindheitserinnerung und Familie und natürlich löst dann Französisch bei mir ein anderes Gefühl aus, als Englisch.",
        )

    def test_numbers_ordinals_and_closing_quotes_stay_in_their_sentence(self):
        sentences = [
            "Die Stadt hat 10.000 Einwohner.",
            "Ich wohne im 2. Stock.",
            "Das Haus steht am 3. Mai leer.",
            "Er sagt: „Los!“",
            "Danach gehen wir.",
            "Es war 2020.",
            "Ich bin 20.",
            "Meine Schwester ist 18.",
            "Wie alt bist du?",
            "Nimm Bus 5.",
            "Steig am Markt aus.",
            "Heute ist der 3.",
            "Wir gehen.",
            "Der 13. ist ein Freitag.",
            "Am 4. Spieltag regnet es.",
            "Termin: 5. Juni.",
        ]
        result = self.run_node_script("""
            const { sentenceContextForSegment } = await import("./static/js/practice/text-context.js");
            const text = %s;
            const words = ["Einwohner", "Stock", "Haus", "Los", "Danach", "war", "bin",
              "Schwester", "Wie", "Bus", "Steig", "Heute", "Wir", "Freitag", "Spieltag", "Juni"];
            console.log(JSON.stringify(words.map(word => {
              const start = text.indexOf(word);
              return sentenceContextForSegment(text, { start, end: start + 1 });
            })));
        """ % json.dumps(" ".join(sentences)))
        self.assertEqual(result, sentences)

    def test_sentence_context_keeps_three_dot_ellipsis_inside_sentence(self):
        result = self.run_node_script(
            """
                const {
                  sentenceContextRangeForSegment,
                  tokenizePracticeGerman,
                } = await import("./static/js/practice/text-context.js");

                const text = "Durch Migrationsgeschichten, Umzüge in andere Länder, Bildung, ... ist es ganz normal geworden viele Sprachen oder mehrere Sprachen zu sprechen.";
                const segment = tokenizePracticeGerman(text).segments
                  .find((item) => item.kind === "word" && item.text === "Migrationsgeschichten");
                const range = sentenceContextRangeForSegment(text, segment);

                console.log(JSON.stringify({
                  context: range.context,
                }));
            """
        )

        self.assertEqual(
            result["context"],
            "Durch Migrationsgeschichten, Umzüge in andere Länder, Bildung, ... ist es ganz normal geworden viele Sprachen oder mehrere Sprachen zu sprechen.",
        )

    def test_sentence_context_keeps_unicode_ellipsis_before_lowercase_continuation(self):
        result = self.run_node_script(
            """
                const {
                  sentenceContextRangeForSegment,
                  tokenizePracticeGerman,
                } = await import("./static/js/practice/text-context.js");

                const text = "Durch Bildung … ist es normal.";
                const segment = tokenizePracticeGerman(text).segments
                  .find((item) => item.kind === "word" && item.text === "Bildung");
                const range = sentenceContextRangeForSegment(text, segment);

                console.log(JSON.stringify({
                  context: range.context,
                }));
            """
        )

        self.assertEqual(result["context"], "Durch Bildung … ist es normal.")

    def test_sentence_context_does_not_consume_quote_from_next_line(self):
        result = self.run_node_script(
            """
                const {
                  sentenceContextRangeForSegment,
                  tokenizePracticeGerman,
                } = await import("./static/js/practice/text-context.js");

                const text = "Hallo\\n'Welt'";
                const segment = tokenizePracticeGerman(text).segments
                  .find((item) => item.kind === "word" && item.text === "Hallo");
                const range = sentenceContextRangeForSegment(text, segment);

                console.log(JSON.stringify({
                  context: range.context,
                }));
            """
        )

        self.assertEqual(result["context"], "Hallo")

    def test_sentence_context_keeps_closing_quote_after_punctuation_boundary(self):
        result = self.run_node_script(
            """
                const {
                  sentenceContextRangeForSegment,
                  tokenizePracticeGerman,
                } = await import("./static/js/practice/text-context.js");

                const text = "'Hallo.' Welt";
                const segment = tokenizePracticeGerman(text).segments
                  .find((item) => item.kind === "word" && item.text === "Hallo");
                const range = sentenceContextRangeForSegment(text, segment);

                console.log(JSON.stringify({
                  context: range.context,
                }));
            """
        )

        self.assertEqual(result["context"], "'Hallo.'")

    def test_youtube_sentence_context_keeps_zb_abbreviation_inside_sentence(self):
        result = self.run_node_script(
            """
                const {
                  tokenizePracticeGerman,
                  youtubeTranscriptContextRangeForSegment,
                } = await import("./static/js/practice/text-context.js");

                const sentence = "Ich z.B. verbinde mit Französisch Kindheitserinnerung und Familie und natürlich löst dann Französisch bei mir ein anderes Gefühl aus, als Englisch.";
                const text = `Vorher endet hier. ${sentence} Danach geht es weiter.`;
                const segment = tokenizePracticeGerman(text).segments
                  .find((item) => item.kind === "word" && item.text === "löst");
                const range = youtubeTranscriptContextRangeForSegment(text, segment);

                console.log(JSON.stringify({
                  context: range.context,
                  hidden: range.hidden_context,
                }));
            """
        )

        self.assertEqual(
            result,
            {
                "context": "Ich z.B. verbinde mit Französisch Kindheitserinnerung und Familie und natürlich löst dann Französisch bei mir ein anderes Gefühl aus, als Englisch.",
                "hidden": False,
            },
        )

    def test_youtube_context_accepts_prepared_word_segments_for_long_transcripts(self):
        result = self.run_node_script(
            """
                const {
                  tokenizePracticeGerman,
                  youtubeTranscriptContextRangeForSegment,
                } = await import("./static/js/practice/text-context.js");

                const text = Array.from({ length: 1000 }, (_value, index) => (
                  index % 20 === 19 ? "Wort." : "Wort"
                )).join(" ");
                const tokenized = tokenizePracticeGerman(text);
                const words = tokenized.segments.filter((item) => item.kind === "word");
                const segment = words[919];
                const range = youtubeTranscriptContextRangeForSegment(text, segment, 30, words);
                console.log(JSON.stringify({
                  context: range.context,
                  startWordIndex: range.start_word_index,
                  endWordIndex: range.end_word_index,
                }));
            """
        )

        self.assertEqual(len(result["context"].split()), 20)
        self.assertTrue(result["context"].endswith("Wort."))
        self.assertEqual(result["startWordIndex"], 900)
        self.assertEqual(result["endWordIndex"], 920)

    def test_sentence_context_still_splits_after_sentence_final_abbreviation(self):
        result = self.run_node_script(
            """
                const {
                  sentenceContextRangeForSegment,
                  tokenizePracticeGerman,
                } = await import("./static/js/practice/text-context.js");

                const text = "Wir kaufen Brot usw. Danach gehen wir.";
                const segment = tokenizePracticeGerman(text).segments
                  .find((item) => item.kind === "word" && item.text === "Danach");
                const range = sentenceContextRangeForSegment(text, segment);

                console.log(JSON.stringify({
                  context: range.context,
                }));
            """
        )

        self.assertEqual(result["context"], "Danach gehen wir.")


if __name__ == "__main__":
    unittest.main()

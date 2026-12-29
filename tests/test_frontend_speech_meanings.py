import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from sprechly import library


ROOT = Path(__file__).resolve().parents[1]


class FrontendSpeechMeaningsTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise frontend speech meaning helpers")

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
                timeout=60,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_pending_indicator_uses_server_state_and_hides_after_reset(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers, createSpeechMeaningsController } =
                  await import('./static/js/speech/meanings.js');
                class HTMLButtonElement { setAttribute(name, value) { this[name] = value; } }
                const button = new HTMLButtonElement();
                const state = { currentItem: null };
                const controller = createSpeechMeaningsController({
                  state, helpers: createSpeechMeaningHelpers(),
                  refs: { pendingMeaningsButton: button },
                  windowRef: { HTMLButtonElement },
                });
                const snapshots = [];
                for (const count of [2, 1, 0, null]) {
                  state.currentItem = count === null ? null : {
                    speech_word_state: {
                      pending: Array.from({ length: count }),
                      stale_marks: count === 0 ? [{ key: 'old', surface_word: 'Haus' }] : [],
                    },
                    get lines() { throw Error('Counter must not scan item lines'); },
                  };
                  controller.renderPendingMeaningsIndicator();
                  snapshots.push({ hidden: button.hidden, label: button.textContent });
                  for (let render = 0; render < 1000; render++) controller.renderPendingMeaningsIndicator();
                }
                console.log(JSON.stringify(snapshots));
            """
        )
        self.assertEqual(result, [
            {"hidden": False, "label": "2 meanings pending"},
            {"hidden": False, "label": "1 meaning pending"},
            {"hidden": True, "label": "0 meanings pending"},
            {"hidden": True, "label": "0 meanings pending"},
        ])

    def test_pending_meanings_match_legacy_rendering_and_library_summaries(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers } = await import('./static/js/speech/meanings.js');
                const text = await import('./static/js/practice/text-context.js');
                const helpers = createSpeechMeaningHelpers({
                  tokenizePracticeGerman: text.tokenizePracticeGerman,
                  sentenceContextForSegment: text.sentenceContextForSegment,
                  sentenceContextRangeForSegment: text.sentenceContextRangeForSegment,
                });
                const word = (key, surface_word, context, token_index, occurrence_index) => ({
                  key, surface_word, context, token_index, occurrence_index,
                });
                const meaning = (...args) => ({ ...word(...args), meaning_markdown: 'saved meaning' });
                const line = (id, german, speech_marks = [], speech_meanings = []) => ({
                  id, german, speech_marks, speech_meanings,
                });
                const cases = [
                  {
                    name: 'meaning stored on earlier line with same key', expected: 0,
                    lines: [
                      line(1, 'Hallo Welt.', [], [meaning('zweite', 'Zweite', 'Zweite Zeile.', '0', '0')]),
                      line(2, 'Zweite Zeile.', [word('zweite', 'Zweite', 'Zweite Zeile.', '0', '0')]),
                    ],
                  },
                  {
                    name: 'meaning stored on later line with an older key', expected: 0,
                    lines: [
                      line(1, 'Zweite Zeile.', [word('new', 'Zweite', 'Zweite Zeile.', '0', '0')]),
                      line(2, 'Hallo Welt.', [], [meaning('old', 'Zweite', 'Zweite Zeile.', '9', '0')]),
                    ],
                  },
                  {
                    name: 'unique word with stale token and no occurrence index', expected: 0,
                    lines: [line(1, 'Er hat gesagt.',
                      [word('new', 'gesagt', 'Er hat gesagt.', '2', '0')],
                      [meaning('old', 'gesagt', 'Er hat gesagt.', '20')])],
                  },
                  {
                    name: 'unique word without old indices', expected: 0,
                    lines: [line(1, 'Wort.', [word('new', 'Wort', 'Wort.', '0', '0')],
                      [meaning('old', 'Wort', 'Wort.')])],
                  },
                  {
                    name: 'repeated word stays unresolved with stale token', expected: 1,
                    lines: [line(1, 'Wort und Wort.', [word('new', 'Wort', 'Wort und Wort.', '0', '0')],
                      [meaning('old', 'Wort', 'Wort und Wort.', '20')])],
                  },
                  {
                    name: 'multiple saved candidates stay ambiguous', expected: 1,
                    lines: [line(1, 'Wort.', [word('new', 'Wort', 'Wort.', '0', '0')],
                      [meaning('old-a', 'Wort', 'Wort.', '20'), meaning('old-b', 'Wort', 'Wort.', '21')])],
                  },
                  {
                    name: 'only matching repeated occurrence is resolved', expected: 1,
                    lines: [line(1, 'Wort und Wort.',
                      [word('first', 'Wort', 'Wort und Wort.', '0', '0'), word('second', 'Wort', 'Wort und Wort.', '2', '1')],
                      [meaning('old', 'Wort', 'Wort und Wort.', '20', '1')])],
                  },
                  {
                    name: 'empty saved meaning is still pending', expected: 1,
                    lines: [line(1, 'Wort.', [word('same', 'Wort', 'Wort.', '0', '0')],
                      [{ ...meaning('same', 'Wort', 'Wort.', '0', '0'), meaning_markdown: ' ' }])],
                  },
                  {
                    name: 'hyphenated unique word with stale token', expected: 0,
                    lines: [line(1, 'Eine E-Mail bleibt.', [word('new', 'E-Mail', 'Eine E-Mail bleibt.', '1', '0')],
                      [meaning('old', 'E-Mail', 'Eine E-Mail bleibt.', '20')])],
                  },
                  {
                    name: 'unrelated context does not resolve the mark', expected: 1,
                    lines: [line(1, 'Ein Wort.', [word('new', 'Wort', 'Ein Wort.', '1', '0')],
                      [meaning('old', 'Wort', 'Anderes Wort.', '1', '0')])],
                  },
                ];
                console.log(JSON.stringify(cases));
            """
        )
        result.extend([
            {"name": "canonical punctuation and casefold", "expected": 0, "lines": [{
                "id": 1, "german": "Die Straße bleibt.",
                "speech_marks": [{"key": "new", "token_index": "1", "surface_word": "Straße,", "context": "Die Straße bleibt."}],
                "speech_meanings": [{"key": "old", "token_index": "1", "surface_word": "STRASSE", "context": "Die Straße bleibt.", "meaning_markdown": "street"}],
            }]},
            {"name": "stale mark is excluded", "expected": 0, "lines": [{
                "id": 1, "german": "Er geht.",
                "speech_marks": [{"key": "removed", "token_index": "2", "surface_word": "gesagt", "context": "Er hat gesagt."}],
            }]},
        ])
        items = []
        for case in result:
            with self.subTest(case=case["name"]):
                item = library.normalize_saved_item({"slug": "test", "lines": case["lines"]})
                self.assertEqual(item["pending_meaning_count"], case["expected"])
                items.append(item)
        rendered = self.run_node_script(
            """
                const { createSpeechMeaningHelpers } = await import('./static/js/speech/meanings.js');
                const text = await import('./static/js/practice/text-context.js');
                const items = __ITEMS__;
                const helpers = createSpeechMeaningHelpers();
                const counts = items.map((item) => {
                  const tokens = text.tokenizePracticeGerman(item.content);
                  const line = { speech_word_state: item.speech_word_state };
                  const lookup = helpers.createSpeechMeaningRenderLookup(line, item.content, tokens);
                  return tokens.segments.filter((word) => word.kind === 'word'
                    && lookup.hasMarkForSegment(word) && !lookup.hasMeaningForSegment(word)).length;
                });
                console.log(JSON.stringify(counts));
            """.replace("__ITEMS__", json.dumps(items))
        )
        self.assertEqual(rendered, [case["expected"] for case in result])

    def test_server_meaning_keys_restore_canonical_and_audio_line_matches(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningsController, createSpeechMeaningHelpers } = await import('./static/js/speech/meanings.js');
                const meaning = { key: 'old', surface_word: 'STRASSE,', meaning_markdown: 'street' };
                const line = { speech_meanings: [meaning], speech_word_state: { meaning_keys: { '1': 'old' } } };
                const state = {
                  currentItem: { lines: [line], speech_word_state: { meaning_keys: { '4': 'old' } } },
                  vocab: { mode: 'vocab', word: 'Straße', context: 'Die Straße bleibt.', tokenIndex: '4' },
                };
                let speech = true;
                const controller = createSpeechMeaningsController({
                  state, helpers: createSpeechMeaningHelpers(), windowRef: {},
                  callbacks: { currentSessionIsSpeech: () => speech, currentLine: () => line },
                });
                const global = controller.persistedSpeechMeaningForActiveWord()?.meaning_markdown;
                speech = false; state.vocab.tokenIndex = '1';
                const local = controller.persistedSpeechMeaningForActiveWord()?.meaning_markdown;
                console.log(JSON.stringify({ global, local }));
            """
        )
        self.assertEqual(result, {"global": "street", "local": "street"})

    def test_speech_meaning_prompt_places_synonyms_after_word_details(self):
        result = self.run_node_script(
            """
                const { buildSpeechMeaningPrompt } = await import("./static/js/speech/meanings.js");
                const prompt = buildSpeechMeaningPrompt({
                  word: "laufen",
                  surfaceWord: "läuft",
                  context: "Er läuft schnell.",
                });

                console.log(JSON.stringify({ prompt }));
            """
        )
        prompt = result["prompt"]

        self.assertIn("## Synonyms", prompt)
        self.assertIn("only proper German synonyms", prompt)
        self.assertIn("omit this Synonyms section entirely", prompt)
        self.assertNotIn("Do not include near-synonyms", prompt)
        self.assertNotIn("loosely related words", prompt)
        self.assertNotIn("situational alternatives", prompt)
        self.assertNotIn("If none are natural or available, write", prompt)
        self.assertIn("Translate the sentence into natural English.", prompt)
        self.assertLess(prompt.index("**Dictionary form:**"), prompt.index("## Sentence translation"))
        self.assertLess(prompt.index("## Sentence translation"), prompt.index("## Meaning in this sentence"))
        self.assertLess(prompt.index("## Meaning in this sentence"), prompt.index("## Other common meanings"))
        self.assertLess(prompt.index("## Other common meanings"), prompt.index("## Word details"))
        self.assertLess(prompt.index("## Word details"), prompt.index("## Synonyms"))
        self.assertLess(prompt.index("## Synonyms"), prompt.index("## Useful notes"))

    def test_trimmed_context_feeds_prompt_but_keeps_full_context_for_keys(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers, createSpeechMeaningsController } =
                  await import('./static/js/speech/meanings.js');
                const text = await import('./static/js/practice/text-context.js');
                const helpers = createSpeechMeaningHelpers({
                  tokenizePracticeGerman: text.tokenizePracticeGerman,
                });
                const context = "Und dann bin ich über Easy German gestolpert und ähm genau das war, "
                  + "glaube ich, für mich der Vorteil beim Easy German war, dass da ein unter also dass ihr";
                const state = {
                  vocab: {
                    word: "stolpern",
                    surfaceWord: "gestolpert",
                    tokenIndex: "6",
                    context,
                    contextTrim: { start: 0, end: 23 },
                    contextTrims: new Map(),
                    meaning: {},
                    meaningDrafts: new Map(),
                    meaningRequests: new Map(),
                  },
                };
                const controller = createSpeechMeaningsController({ state, helpers, windowRef: {} });
                const trimmedPrompt = controller.currentSpeechMeaningPrompt();
                const trimmed = controller.effectiveVocabContext();
                const trimmedKey = controller.currentSpeechMeaningRequestKey();
                const middle = helpers.speechMeaningContextTrimRange(context, { start: 2, end: 9 }).context;
                const quoteText = "Er sagte „Ich komme morgen“ und ging dann nach Hause.";
                const quoted = helpers.speechMeaningContextTrimRange(quoteText, { start: 2, end: 5 }).context;
                const danglingOpener = helpers.speechMeaningContextTrimRange(quoteText, { start: 0, end: 2 }).context;
                const remembered = { start: 0, end: 23 };
                state.vocab.contextTrims.set(controller.currentSpeechMeaningPersistenceKey(), remembered);
                await controller.activateSpeechMeaningWord("Und", "0", "und", context);
                await controller.activateSpeechMeaningWord("gestolpert", "6", "stolpern", context);
                const restoredTrim = state.vocab.contextTrim;
                state.vocab.contextTrim = null;
                console.log(JSON.stringify({
                  trimmed,
                  middle,
                  quoted,
                  full: controller.effectiveVocabContext(),
                  trimmedPrompt,
                  keyFollowsTrim: trimmedKey !== controller.currentSpeechMeaningRequestKey(),
                  danglingOpener,
                  restoredTrim,
                  fullContextKept: state.vocab.context === context,
                }));
            """
        )

        self.assertEqual(
            result["trimmed"],
            "Und dann bin ich über Easy German gestolpert und ähm genau das war, "
            "glaube ich, für mich der Vorteil beim Easy German war",
        )
        self.assertEqual(result["middle"], "bin ich über Easy German gestolpert und")
        self.assertEqual(result["quoted"], "„Ich komme morgen“")
        self.assertEqual(result["danglingOpener"], "Er sagte")
        self.assertTrue(result["keyFollowsTrim"])
        self.assertEqual(result["restoredTrim"], {"start": 0, "end": 23})
        self.assertTrue(result["full"].endswith("also dass ihr"))
        self.assertIn('Sentence: "Und dann bin ich', result["trimmedPrompt"])
        self.assertNotIn("also dass ihr", result["trimmedPrompt"])
        self.assertTrue(result["fullContextKept"])

    def test_meaning_answer_corrects_transcript_errors_only_when_minor(self):
        result = self.run_node_script(
            """
                const {
                  buildSpeechMeaningPrompt, createSpeechMeaningHelpers, CORRECTED_SENTENCE_LINE_RE,
                  withoutCorrectedSentence,
                } = await import('./static/js/speech/meanings.js');
                const text = await import('./static/js/practice/text-context.js');
                const helpers = createSpeechMeaningHelpers({
                  tokenizePracticeGerman: text.tokenizePracticeGerman,
                });
                const source = "weil ich kann mich nicht so gut ausdrucken";
                const markdown = [
                  "**Corrected sentence:** weil ich kann mich nicht so gut ausdrücken",
                  "",
                  "**Dictionary form:** ausdrücken",
                ].join("\\n");
                const parsed = helpers.correctedSentenceFromMeaningMarkdown(markdown);
                const full = "Ähm, ich fühle mich manchmal frustriert, weil ich kann mich nicht so gut ausdrücken.";
                console.log(JSON.stringify({
                  parsed,
                  loose: helpers.correctedSentenceFromMeaningMarkdown("- Corrected sentence: Das ist gut."),
                  missing: helpers.correctedSentenceFromMeaningMarkdown("**Dictionary form:** gut"),
                  nextLine: helpers.correctedSentenceFromMeaningMarkdown(
                    "**Corrected sentence:**\\n\\nDas ist gut.\\n\\n**Dictionary form:** gut",
                  ),
                  emptyLabel: helpers.correctedSentenceFromMeaningMarkdown(
                    "**Corrected sentence:**\\n**Dictionary form:** gut",
                  ),
                  stripped: withoutCorrectedSentence(
                    "**Corrected sentence:**\\nDas ist gut.\\n\\n**Dictionary form:** gut",
                  ),
                  swapped: helpers.minorSentenceCorrection("Hallo Welt", "Tschüss Leute", 0),
                  split: helpers.minorSentenceCorrection(
                    "das ist garnicht schlimm", "das ist gar nicht schlimm", 2,
                  ),
                  innerQuotes: helpers.minorSentenceCorrection(
                    "Ja sagte er gut", '"Ja", sagte er, "gut".', 0,
                  ),
                  plainLabelAfterEmpty: helpers.correctedSentenceFromMeaningMarkdown(
                    "**Corrected sentence:**\\nDictionary form: gehen",
                  ),
                  sentenceWithColon: helpers.correctedSentenceFromMeaningMarkdown(
                    "**Corrected sentence:**\\nIch sage: gut.",
                  ),
                  filterMatchesLoose: CORRECTED_SENTENCE_LINE_RE.test("**Corrected sentence**: Das ist gut."),
                  umlaut: helpers.minorSentenceCorrection(source, parsed, 7),
                  shortSubstitution: helpers.minorSentenceCorrection("das er kommt", "dass er kommt", 0),
                  merged: helpers.minorSentenceCorrection(
                    "ich hab es auf geschrieben", "ich hab es aufgeschrieben", 4,
                  ),
                  unchanged: helpers.minorSentenceCorrection(source, source, 7),
                  rewrite: helpers.minorSentenceCorrection(
                    source, "Ich kann mich leider nicht gut auf Deutsch artikulieren.", 7,
                  ),
                  widerRange: helpers.minorSentenceCorrection(source, full, 7),
                  addedQuotes: helpers.minorSentenceCorrection("Ich komme morgen.", "„Ich komme morgen.“", 0),
                  keptQuotes: helpers.minorSentenceCorrection("„Ich komme morgen.“", "„Ich komme morgen.“", 0),
                  plainPrompt: buildSpeechMeaningPrompt({ word: "x", context: "Satz." }),
                  transcriptPrompt: buildSpeechMeaningPrompt({ word: "x", context: "Satz.", correctTranscript: true }),
                  examplePrompt: buildSpeechMeaningPrompt({
                    word: "x", generateExampleSentence: true, correctTranscript: true,
                  }),
                }));
            """
        )

        self.assertEqual(result["parsed"], "weil ich kann mich nicht so gut ausdrücken")
        self.assertEqual(result["loose"], "Das ist gut.")
        self.assertEqual(result["missing"], "")
        self.assertEqual(result["nextLine"], "Das ist gut.")
        self.assertEqual(result["emptyLabel"], "")
        self.assertEqual(result["stripped"], "**Dictionary form:** gut")
        self.assertEqual(result["swapped"], {"applied": False})
        self.assertTrue(result["split"]["applied"])
        self.assertEqual(result["split"]["surfaceWord"], "gar nicht")
        self.assertEqual(result["innerQuotes"]["sentence"], '"Ja", sagte er, "gut".')
        self.assertEqual(result["plainLabelAfterEmpty"], "")
        self.assertEqual(result["sentenceWithColon"], "Ich sage: gut.")
        self.assertTrue(result["filterMatchesLoose"])
        self.assertEqual(result["umlaut"], {
            "applied": True,
            "sentence": "weil ich kann mich nicht so gut ausdrücken",
            "surfaceWord": "ausdrücken",
            "changedWordIndexes": [7],
        })
        self.assertTrue(result["shortSubstitution"]["applied"])
        self.assertEqual(result["shortSubstitution"]["surfaceWord"], "dass")
        self.assertTrue(result["merged"]["applied"])
        self.assertEqual(result["merged"]["surfaceWord"], "aufgeschrieben")
        self.assertIsNone(result["unchanged"])
        self.assertEqual(result["rewrite"], {"applied": False})
        self.assertEqual(result["widerRange"], {"applied": False})
        self.assertIsNone(result["addedQuotes"])
        self.assertIsNone(result["keptQuotes"])
        self.assertNotIn("Corrected sentence", result["plainPrompt"])
        self.assertIn("**Corrected sentence:**", result["transcriptPrompt"])
        self.assertIn("Keep the speaker's own wording", result["transcriptPrompt"])
        self.assertLess(
            result["transcriptPrompt"].index("**Corrected sentence:**"),
            result["transcriptPrompt"].index("**Dictionary form:**"),
        )
        self.assertNotIn("Corrected sentence", result["examplePrompt"])

    def test_empty_sentence_translation_section_is_hidden(self):
        result = self.run_node_script(
            """
                const { withoutEmptySentenceTranslation, withoutSentenceTranslation } =
                  await import('./static/js/speech/meanings.js');
                console.log(JSON.stringify({
                  colon: withoutEmptySentenceTranslation("## Sentence translation:\\n\\n## Meaning in this sentence\\nGood."),
                  emptyLabel: withoutEmptySentenceTranslation(
                    "**Sentence translation:**\\n**Dictionary form:** gut\\n\\n## Meaning in this sentence\\nGood.",
                  ),
                  filledLabel: withoutEmptySentenceTranslation("**Sentence translation:** That is good.\\n\\n## Meaning\\nGood."),
                  secondEmpty: withoutEmptySentenceTranslation(
                    "## Sentence translation\\nThat is good.\\n\\n## Meaning\\nGood.\\n\\n## Sentence translation\\n",
                  ),
                  snippet: withoutSentenceTranslation(
                    "**Dictionary form:** gut\\n\\n## Sentence translation\\nThat is good.\\n\\n## Meaning in this sentence\\nGood.",
                  ),
                  empty: withoutEmptySentenceTranslation(
                    "**Dictionary form:** gut\\n\\n## Sentence translation\\n\\n## Meaning in this sentence\\nGood.",
                  ),
                  emptyAtEnd: withoutEmptySentenceTranslation("## Meaning in this sentence\\nGood.\\n\\n## Sentence translation\\n"),
                  filled: withoutEmptySentenceTranslation("## Sentence translation\\nThat is good.\\n\\n## Meaning in this sentence\\nGood."),
                  missing: withoutEmptySentenceTranslation("## Meaning in this sentence\\nGood."),
                }));
            """
        )

        self.assertEqual(result["empty"], "**Dictionary form:** gut\n\n## Meaning in this sentence\nGood.")
        self.assertEqual(result["emptyAtEnd"], "## Meaning in this sentence\nGood.")
        self.assertEqual(result["filled"], "## Sentence translation\nThat is good.\n\n## Meaning in this sentence\nGood.")
        self.assertEqual(result["missing"], "## Meaning in this sentence\nGood.")
        self.assertEqual(result["colon"], "## Meaning in this sentence\nGood.")
        self.assertEqual(result["emptyLabel"], "**Dictionary form:** gut\n\n## Meaning in this sentence\nGood.")
        self.assertEqual(result["filledLabel"], "**Sentence translation:** That is good.\n\n## Meaning\nGood.")
        self.assertEqual(result["secondEmpty"], "## Sentence translation\nThat is good.\n\n## Meaning\nGood.")
        self.assertEqual(result["snippet"], "**Dictionary form:** gut\n\n## Meaning in this sentence\nGood.")

    def test_long_transcript_render_lookup_reuses_prepared_tokens_without_meanings(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers } = await import("./static/js/speech/meanings.js");
                const segments = Array.from({ length: 7000 }, (_value, wordIndex) => ({
                  kind: "word",
                  wordIndex,
                  text: "Wort",
                  start: wordIndex * 5,
                  end: (wordIndex * 5) + 4,
                }));
                const tokenized = { segments };
                let contextCalls = 0;
                let reusedPreparedTokens = true;
                const helpers = createSpeechMeaningHelpers({
                  sentenceContextRangeForSegment: (_text, segment, prepared) => {
                    contextCalls += 1;
                    reusedPreparedTokens &&= prepared === tokenized;
                    const batch = Math.floor(segment.wordIndex / 100);
                    return {
                      start: batch * 500,
                      end: (batch + 1) * 500,
                      context: `Context ${batch}`,
                      hidden_context: false,
                    };
                  },
                });
                const lookup = helpers.createSpeechMeaningRenderLookup(
                  { id: 1, speech_meanings: [] },
                  "Wort ".repeat(7000),
                  tokenized,
                );
                let meaningMatches = 0;
                for (const segment of segments) {
                  lookup.contextRangeForSegment(segment);
                  if (lookup.hasMeaningForSegment(segment)) meaningMatches += 1;
                }
                console.log(JSON.stringify({ contextCalls, reusedPreparedTokens, meaningMatches }));
            """
        )

        self.assertEqual(result["contextCalls"], 70)
        self.assertTrue(result["reusedPreparedTokens"])
        self.assertEqual(result["meaningMatches"], 0)

    def test_random_long_transcript_word_skips_occurrence_scan_without_matching_meaning(self):
        result = self.run_node_script(
            """
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");
                const helpers = createSpeechMeaningHelpers();
                let occurrenceScans = 0;
                helpers.speechMeaningOccurrenceStatsForLine = () => {
                  occurrenceScans += 1;
                  return { occurrenceIndex: "", occurrenceCount: 0 };
                };
                const line = {
                  id: 1,
                  german: "Wort ".repeat(7000),
                  speech_meanings: [{
                    key: "other",
                    token_index: "1",
                    surface_word: "Haus",
                    context: "Ein anderes Haus.",
                    meaning_markdown: "House",
                  }],
                };
                const state = {
                  currentItem: { slug: "long", lines: [line] },
                  savedPreview: { item: null },
                  savedLibrary: { items: [] },
                  vocab: {
                    mode: "vocab",
                    word: "Wort",
                    surfaceWord: "Wort",
                    tokenIndex: "6500",
                    context: "Wort Wort Wort.",
                  },
                };
                class HTMLElement {}
                const controller = createSpeechMeaningsController({
                  state,
                  helpers,
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                  },
                  windowRef: {
                    document: {},
                    HTMLElement,
                    HTMLButtonElement: class extends HTMLElement {},
                    HTMLTextAreaElement: class extends HTMLElement {},
                  },
                });
                const match = controller.persistedSpeechMeaningForActiveWord();
                console.log(JSON.stringify({ occurrenceScans, match }));
            """
        )

        self.assertEqual(result["occurrenceScans"], 0)
        self.assertIsNone(result["match"])

    def test_speech_meaning_prompt_asks_for_noun_article_in_dictionary_form(self):
        result = self.run_node_script(
            """
                const { buildSpeechMeaningPrompt } = await import("./static/js/speech/meanings.js");
                const prompt = buildSpeechMeaningPrompt({
                  word: "zimmer",
                  surfaceWord: "Zimmer",
                  context: "Das Zimmer ist hell.",
                });

                console.log(JSON.stringify({ prompt }));
            """
        )
        prompt = result["prompt"]

        self.assertIn('write "das Zimmer"', prompt)
        self.assertIn("Include an article in the Dictionary form line only for nouns", prompt)
        self.assertNotIn("Do not include the article in the Dictionary form line", prompt)

    def test_speech_word_activation_copies_prompt_and_focuses_playback_without_scrolling(self):
        result = self.run_node_script(
            """
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");

                class HTMLElement {}
                class HTMLTextAreaElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.disabled = false;
                    this.focusCount = 0;
                  }
                  focus() {
                    this.focusCount += 1;
                  }
                }

                const playbackFocusOptions = [];
                const speechPlayPauseButton = {
                  focus(options) { playbackFocusOptions.push(options); },
                };
                const meaningInput = new HTMLTextAreaElement();
                const speechControlPanel = {
                  querySelector(selector) {
                    return selector === "textarea[data-action='speech-meaning-input']"
                      ? meaningInput
                      : null;
                  },
                };
                const copied = [];
                const timeouts = [];
                let renderCount = 0;
                const state = {
                  currentItem: null,
                  savedLibrary: { items: [] },
                  savedPreview: { item: null },
                  vocab: {
                    mode: "transcript",
                    word: "",
                    surfaceWord: "",
                    tokenIndex: "",
                    context: "",
                    contextHidden: false,
                    requestId: 0,
                    meaningRequests: new Map(),
                    meaningDrafts: new Map(),
                    savingCard: false,
                    transcriptCorrection: {},
                    saveState: "",
                    saveMessage: "",
                    meaning: {},
                  },
                };
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { speechControlPanel, speechPlayPauseButton },
                  callbacks: {
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState: () => ({
                      draftMarkdown: "",
                      lemma: "",
                      viewMode: "edit",
                      asking: false,
                      saving: false,
                      requestId: 0,
                      status: "",
                      error: false,
                    }),
                    renderContextPanel() {
                      renderCount += 1;
                    },
                    writeClipboardText: async (prompt) => {
                      copied.push(prompt);
                    },
                  },
                  windowRef: {
                    document: { querySelector: () => null },
                    HTMLElement,
                    HTMLButtonElement: class extends HTMLElement {},
                    HTMLTextAreaElement,
                    clearTimeout() {},
                    setTimeout(callback) {
                      timeouts.push(callback);
                      return timeouts.length;
                    },
                  },
                });

                await controller.activateSpeechMeaningWord(
                  "Häusern",
                  "2",
                  "häusern",
                  "Wir wohnen in alten Häusern.",
                  { autoCopyPrompt: true },
                );

                // Clicking the selected word again should keep the same focus behavior.
                await controller.activateSpeechMeaningWord(
                  "Häusern", "2", "häusern", "Wir wohnen in alten Häusern.",
                  { autoCopyPrompt: true },
                );
                console.log(JSON.stringify({
                  playbackFocusOptions,
                  copiedCount: copied.length,
                  prompt: copied[0],
                  focusCount: meaningInput.focusCount,
                  status: state.vocab.meaning.status,
                  promptCopied: state.vocab.meaning.promptCopied,
                  renderCount,
                  timeoutCount: timeouts.length,
                }));
            """
        )

        self.assertEqual(result["copiedCount"], 2)
        self.assertIn('Target word as shown: "Häusern"', result["prompt"])
        self.assertIn('Sentence: "Wir wohnen in alten Häusern."', result["prompt"])
        self.assertEqual(result["focusCount"], 0)
        self.assertEqual(result["playbackFocusOptions"], [{"preventScroll": True}] * 2)
        self.assertEqual(result["status"], "")
        self.assertTrue(result["promptCopied"])
        self.assertGreaterEqual(result["renderCount"], 2)
        # Only the in-place copied-tick reset is scheduled; it never rerenders.
        self.assertEqual(result["timeoutCount"], 2)

    def test_saving_meaning_focuses_flashcard_immediately_and_after_save(self):
        result = self.run_node_script(
            """
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");

                class HTMLElement {}
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super();
                    this.disabled = false;
                    this.focusCount = 0;
                    this.classes = new Set();
                    this.listeners = {};
                    this.classList = {
                      add: (name) => this.classes.add(name),
                      remove: (name) => this.classes.delete(name),
                    };
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  focus() {
                    this.focusCount += 1;
                  }
                }

                const flashcardButton = new HTMLButtonElement();
                const speechControlPanel = {
                  querySelector(selector) {
                    return selector === "button[data-action='save-vocab']"
                      ? flashcardButton
                      : null;
                  },
                };
                const line = {
                  id: 4,
                  german: "Das Haus ist alt.",
                  speech_meanings: [],
                };
                let persistedPayload = null;
                let renderCount = 0;
                const clearedTimeouts = [];
                const state = {
                  currentItem: { slug: "demo", lines: [line] },
                  savedLibrary: { items: [] },
                  savedPreview: { item: null },
                  vocab: {
                    mode: "vocab",
                    word: "haus",
                    surfaceWord: "Haus",
                    tokenIndex: "1",
                    context: "Das Haus ist alt.",
                    contextHidden: false,
                    requestId: 1,
                    meaningRequests: new Map(),
                    meaningDrafts: new Map(),
                    savingCard: false,
                    transcriptCorrection: {},
                    saveState: "",
                    saveMessage: "",
                    meaning: {
                      draftMarkdown: "**Dictionary form:** das Haus\\n\\n## Meaning in this sentence\\nHouse.",
                      lemma: "das Haus",
                      viewMode: "edit",
                      asking: false,
                      saving: false,
                      requestId: 0,
                      status: "",
                      error: false,
                    },
                  },
                };
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { speechControlPanel },
                  callbacks: {
                    applyUpdatedSavedItem() {
                      line.speech_meanings = [{ ...persistedPayload }];
                    },
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    getApi: () => ({
                      async saveLibrarySpeechMeaning(payload) {
                        persistedPayload = payload;
                        return { slug: "demo" };
                      },
                    }),
                    renderContextPanel() {
                      renderCount += 1;
                    },
                  },
                  windowRef: {
                    document: { querySelector: () => null },
                    HTMLElement,
                    HTMLButtonElement,
                    HTMLTextAreaElement: class extends HTMLElement {},
                    clearTimeout(id) {
                      clearedTimeouts.push(id);
                    },
                    setTimeout() {
                      return 37;
                    },
                  },
                });

                await controller.saveSpeechMeaningForActiveWord();

                console.log(JSON.stringify({
                  focusCount: flashcardButton.focusCount,
                  saving: state.vocab.meaning.saving,
                  viewMode: state.vocab.meaning.viewMode,
                  status: state.vocab.meaning.status,
                  renderCount,
                  clearedTimeouts,
                  hasFocusClass: flashcardButton.classes.has("is-save-focus-target"),
                }));
            """
        )

        # First focus is immediate while the API request is pending; the
        # second lands on the enabled button created by the success render.
        self.assertEqual(result["focusCount"], 2)
        self.assertFalse(result["saving"])
        self.assertEqual(result["viewMode"], "preview")
        self.assertEqual(result["status"], "")
        self.assertGreaterEqual(result["renderCount"], 3)
        self.assertEqual(result["clearedTimeouts"], [])
        self.assertTrue(result["hasFocusClass"])

    def test_clearing_meaning_does_not_focus_flashcard_control(self):
        result = self.run_node_script(
            """
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");

                class HTMLElement {}
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super();
                    // Keep this enabled in the harness so the test catches
                    // any attempted focus, independent of render details.
                    this.disabled = false;
                    this.focusCount = 0;
                    this.classList = { add() {}, remove() {} };
                  }
                  addEventListener() {}
                  focus() {
                    this.focusCount += 1;
                  }
                }

                const flashcardButton = new HTMLButtonElement();
                const speechControlPanel = {
                  querySelector(selector) {
                    return selector === "button[data-action='save-vocab']"
                      ? flashcardButton
                      : null;
                  },
                };
                const savedMarkdown = "**Dictionary form:** das Haus\\n\\n## Meaning in this sentence\\nHouse.";
                const context = "Das Haus ist alt.";
                const line = {
                  id: 4,
                  german: context,
                  speech_meanings: [{
                    key: JSON.stringify([4, "1", "Haus", context]),
                    token_index: "1",
                    word: "haus",
                    surface_word: "Haus",
                    context,
                    meaning_markdown: savedMarkdown,
                  }],
                };
                let persistedPayload = null;
                const clearedTimeouts = [];
                const state = {
                  currentItem: { slug: "demo", lines: [line] },
                  savedLibrary: { items: [] },
                  savedPreview: { item: null },
                  vocab: {
                    mode: "vocab",
                    word: "haus",
                    surfaceWord: "Haus",
                    tokenIndex: "1",
                    context,
                    contextHidden: false,
                    requestId: 1,
                    meaningRequests: new Map(),
                    meaningDrafts: new Map(),
                    savingCard: false,
                    transcriptCorrection: {},
                    saveState: "",
                    saveMessage: "",
                    meaning: {
                      draftMarkdown: "",
                      lemma: "",
                      viewMode: "edit",
                      asking: false,
                      saving: false,
                      requestId: 0,
                      status: "",
                      error: false,
                    },
                  },
                };
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { speechControlPanel },
                  callbacks: {
                    applyUpdatedSavedItem() {
                      line.speech_meanings = [];
                    },
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    getApi: () => ({
                      async saveLibrarySpeechMeaning(payload) {
                        persistedPayload = payload;
                        return { slug: "demo" };
                      },
                    }),
                    renderContextPanel() {},
                  },
                  windowRef: {
                    document: { querySelector: () => null },
                    HTMLElement,
                    HTMLButtonElement,
                    HTMLTextAreaElement: class extends HTMLElement {},
                    clearTimeout(id) {
                      clearedTimeouts.push(id);
                    },
                    setTimeout() {
                      return 91;
                    },
                  },
                });

                await controller.saveSpeechMeaningForActiveWord();

                console.log(JSON.stringify({
                  focusCount: flashcardButton.focusCount,
                  savedPayloadMeaning: persistedPayload?.meaning_markdown,
                  status: state.vocab.meaning.status,
                  clearedTimeouts,
                }));
            """
        )

        self.assertEqual(result["focusCount"], 0)
        self.assertEqual(result["savedPayloadMeaning"], "")
        self.assertEqual(result["status"], "Meaning cleared")
        self.assertEqual(result["clearedTimeouts"], [])

    def test_flashcard_requires_saved_matching_meaning(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers, createSpeechMeaningsController } = await import("./static/js/speech/meanings.js");
                const meaningMarkdown = "**Dictionary form:** das Haus\\n\\n## Meaning\\nHouse.";
                const line = {
                  id: 3,
                  german: "Das Haus ist alt.",
                  speech_meanings: [],
                };
                const state = {
                  currentItem: {},
                  savedLibrary: { items: [] },
                  savedPreview: { item: null },
                  vocab: {
                    mode: "vocab",
                    word: "haus",
                    surfaceWord: "Haus",
                    tokenIndex: "1",
                    context: "Das Haus ist alt.",
                    savingCard: false,
                    saveState: "",
                    meaning: {
                      asking: false,
                      saving: false,
                      viewMode: "edit",
                      draftMarkdown: meaningMarkdown,
                      status: "",
                      error: false,
                    },
                  },
                };
                const helpers = createSpeechMeaningHelpers();
                const controller = createSpeechMeaningsController({
                  state,
                  helpers,
                  callbacks: {
                    currentLine() {
                      return line;
                    },
                  },
                  windowRef: {},
                });

                const unsaved = controller.speechMeaningReadyForFlashcard();
                line.speech_meanings = [
                  {
                    key: JSON.stringify([3, "1", "Haus", "Das Haus ist alt."]),
                    token_index: "1",
                    word: "haus",
                    surface_word: "Haus",
                    context: "Das Haus ist alt.",
                    meaning_markdown: meaningMarkdown,
                  },
                ];
                const saved = controller.speechMeaningReadyForFlashcard();
                state.vocab.meaning.draftMarkdown = `${meaningMarkdown}\\n\\nExtra note.`;
                const dirty = controller.speechMeaningReadyForFlashcard();
                // The server saves this draft without its empty section.
                state.vocab.meaning.draftMarkdown =
                  "**Dictionary form:** das Haus\\n\\n## Sentence translation\\n\\n## Meaning\\nHouse.";
                const emptyTranslation = {
                  ready: controller.speechMeaningReadyForFlashcard(),
                  savable: controller.speechMeaningHasSavableChange(),
                };
                state.vocab.meaning.draftMarkdown =
                  "**Dictionary form:** das Haus\\n\\n## Sentence translation\\nThe house is old.\\n\\n## Meaning\\nHouse.";
                const filledTranslation = controller.speechMeaningReadyForFlashcard();

                console.log(JSON.stringify({ unsaved, saved, dirty, emptyTranslation, filledTranslation }));
            """
        )

        self.assertFalse(result["unsaved"])
        self.assertTrue(result["saved"])
        self.assertFalse(result["dirty"])
        self.assertEqual(result["emptyTranslation"], {"ready": True, "savable": False})
        self.assertFalse(result["filledTranslation"])

    def test_distributes_legacy_saved_meanings_to_matching_audio_lines(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers } = await import("./static/js/speech/meanings.js");
                const helpers = createSpeechMeaningHelpers();
                const lines = helpers.distributeSpeechMeaningsToMatchingLines([
                  {
                    id: 1,
                    german: "Hallo Welt.",
                    speech_meanings: [
                      {
                        key: "zweite",
                        token_index: "2",
                        occurrence_index: "0",
                        word: "Zweite",
                        surface_word: "Zweite",
                        context: "Zweite Zeile.",
                        meaning_markdown: "second",
                      },
                    ],
                  },
                  {
                    id: 2,
                    german: "Zweite Zeile.",
                  },
                ]);
                const tokenized = {
                  segments: [
                    { kind: "word", text: "Zweite", start: 0, end: 6, wordIndex: 0 },
                  ],
                };
                const lookup = helpers.createSpeechMeaningRenderLookup(lines[1], lines[1].german, tokenized);

                console.log(JSON.stringify({
                  firstLineKeys: (lines[0].speech_meanings || []).map((item) => item.key),
                  secondLineKeys: (lines[1].speech_meanings || []).map((item) => item.key),
                  secondLineHasMeaning: lookup.hasMeaningForSegment(tokenized.segments[0]),
                }));
            """
        )

        self.assertEqual(result["firstLineKeys"], ["zweite"])
        self.assertEqual(result["secondLineKeys"], ["zweite"])
        self.assertTrue(result["secondLineHasMeaning"])

    def test_speech_meaning_transport_shows_disabled_nav_without_saved_meanings(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor(tagName = "div") {
                    this.tagName = tagName.toUpperCase();
                    this.children = [];
                    this.parentNode = null;
                    this.dataset = {};
                    this.attributes = {};
                    this.className = "";
                    this.disabled = false;
                    this.innerHTML = "";
                    this.textContent = "";
                    this.title = "";
                    this.listeners = {};
                  }
                  get classList() {
                    const element = this;
                    return {
                      contains(className) {
                        return String(element.className || "").split(/\\s+/u).includes(className);
                      },
                    };
                  }
                  append(...nodes) {
                    for (const node of nodes) {
                      node.parentNode = this;
                      this.children.push(node);
                    }
                  }
                  after(...nodes) {
                    const siblings = this.parentNode?.children;
                    if (!siblings) {
                      return;
                    }
                    const index = siblings.indexOf(this);
                    siblings.splice(index + 1, 0, ...nodes);
                    for (const node of nodes) {
                      node.parentNode = this.parentNode;
                    }
                  }
                  remove() {
                    const siblings = this.parentNode?.children;
                    if (!siblings) {
                      return;
                    }
                    const index = siblings.indexOf(this);
                    if (index >= 0) {
                      siblings.splice(index, 1);
                    }
                    this.parentNode = null;
                  }
                  contains(node) {
                    if (node === this) {
                      return true;
                    }
                    return this.children.some((child) => typeof child !== "string" && child.contains(node));
                  }
                  querySelectorAll(selector) {
                    const matches = [];
                    const visit = (node) => {
                      const className = selector.startsWith(".") ? selector.slice(1) : "";
                      const dataControl = selector === "[data-speech-meaning-control='true']";
                      if (
                        (className && node.classList.contains(className))
                        || (dataControl && node.dataset.speechMeaningControl === "true")
                      ) {
                        matches.push(node);
                      }
                      for (const child of node.children || []) {
                        visit(child);
                      }
                    };
                    for (const child of this.children) {
                      visit(child);
                    }
                    return matches;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                }
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super("button");
                  }
                }
                class HTMLTextAreaElement extends HTMLElement {}

                const documentRef = {
                  createElement(tagName) {
                    if (tagName === "button") {
                      return new HTMLButtonElement();
                    }
                    return new HTMLElement(tagName);
                  },
                };
                const windowRef = {
                  document: documentRef,
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement,
                };

                const { createSpeechMeaningHelpers, createSpeechMeaningsController } = await import("./static/js/speech/meanings.js");
                const speechControlActions = new HTMLElement("div");
                const speechPlayPauseButton = new HTMLButtonElement();
                const endSpeechButton = new HTMLButtonElement();
                speechControlActions.append(speechPlayPauseButton, endSpeechButton);

                const sentenceCard = new HTMLElement("div");
                const word = new HTMLElement("span");
                word.className = "sentence-word";
                word.dataset.tokenIndex = "0";
                word.dataset.surfaceWord = "Haus";
                word.dataset.contextSentence = "Das Haus ist groß.";
                word.textContent = "Haus";
                sentenceCard.append(word);

                const controller = createSpeechMeaningsController({
                  state: {
                    vocab: {
                      mode: "vocab",
                      word: "haus",
                      surfaceWord: "Haus",
                      tokenIndex: "0",
                      context: "Das Haus ist groß.",
                      savingCard: false,
                      meaning: {
                        asking: false,
                        saving: false,
                      },
                    },
                  },
                  helpers: createSpeechMeaningHelpers(),
                  refs: {
                    endSpeechButton,
                    sentenceCard,
                    speechControlActions,
                    speechPlayPauseButton,
                  },
                  callbacks: {
                    currentSessionIsSpeech: () => true,
                  },
                  windowRef,
                });

                controller.renderSpeechMeaningTransportControls();
                const navButtons = speechControlActions
                  .querySelectorAll("[data-speech-meaning-control='true']")
                  .filter((node) => String(node.dataset.action || "").startsWith("navigate-speech-meaning-"));

                console.log(JSON.stringify({
                  navActions: navButtons.map((node) => node.dataset.action),
                  navDisabled: navButtons.map((node) => node.disabled),
                }));
            """
        )

        self.assertEqual(
            result["navActions"],
            ["navigate-speech-meaning-previous", "navigate-speech-meaning-next"],
        )
        self.assertEqual(result["navDisabled"], [True, True])

    def test_saved_meaning_navigation_moves_pending_playback_cursor(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.className = "";
                    this.dataset = {};
                    this.textContent = "";
                  }
                  get classList() {
                    const element = this;
                    return {
                      contains(className) {
                        return String(element.className || "").split(/\\s+/u).includes(className);
                      },
                    };
                  }
                }

                const sentenceCard = new HTMLElement();
                const createWord = (tokenIndex, surfaceWord, hasMeaning) => {
                  const word = new HTMLElement();
                  word.className = `sentence-word${hasMeaning ? " has-meaning" : ""}`;
                  word.dataset.tokenIndex = String(tokenIndex);
                  word.dataset.surfaceWord = surfaceWord;
                  word.dataset.contextSentence = "Eins zwei drei.";
                  word.textContent = surfaceWord;
                  return word;
                };
                const words = [
                  createWord(0, "Eins", true),
                  createWord(1, "zwei", false),
                  createWord(2, "drei", true),
                ];
                const line = { speech_meanings: [{ key: "saved-meanings-present" }] };
                const state = {
                  currentItem: {},
                  savedPreview: { item: null },
                  savedLibrary: { items: [] },
                  speech: {
                    wordIndex: 0,
                    pendingResumeWordIndex: 0,
                  },
                  speechTickStartedAt: 10,
                  vocab: {
                    requestId: 0,
                    mode: "vocab",
                    word: "eins",
                    surfaceWord: "Eins",
                    tokenIndex: "0",
                    context: "Eins zwei drei.",
                    contextHidden: false,
                    savingCard: false,
                    meaningDrafts: new Map(),
                    meaningRequests: new Map(),
                    meaning: {
                      asking: false,
                      saving: false,
                      draftMarkdown: "",
                      lemma: "",
                      viewMode: "edit",
                      status: "",
                      error: false,
                    },
                  },
                };
                const soughtWordIndexes = [];

                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { sentenceCard },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState: () => ({
                      asking: false,
                      saving: false,
                      draftMarkdown: "",
                      lemma: "",
                      viewMode: "edit",
                      status: "",
                      error: false,
                    }),
                    normalizeVocabWord: (word) => String(word || "").trim().toLocaleLowerCase(),
                    seekSpeechSourceAudioToWord(wordIndex) {
                      soughtWordIndexes.push(wordIndex);
                    },
                    speechWordElements: () => words,
                  },
                  windowRef: {
                    document: {},
                    HTMLElement,
                    HTMLButtonElement: class extends HTMLElement {},
                    HTMLTextAreaElement: class extends HTMLElement {},
                  },
                });

                await controller.navigateSpeechMeaning("next");
                const afterNext = {
                  wordIndex: state.speech.wordIndex,
                  pendingResumeWordIndex: state.speech.pendingResumeWordIndex,
                  selectedTokenIndex: state.vocab.tokenIndex,
                };
                await controller.navigateSpeechMeaning("previous");

                console.log(JSON.stringify({
                  afterNext,
                  afterPrevious: {
                    wordIndex: state.speech.wordIndex,
                    pendingResumeWordIndex: state.speech.pendingResumeWordIndex,
                    selectedTokenIndex: state.vocab.tokenIndex,
                  },
                  soughtWordIndexes,
                }));
            """
        )

        self.assertEqual(
            result["afterNext"],
            {"wordIndex": 2, "pendingResumeWordIndex": 2, "selectedTokenIndex": "2"},
        )
        self.assertEqual(
            result["afterPrevious"],
            {"wordIndex": 0, "pendingResumeWordIndex": 0, "selectedTokenIndex": "0"},
        )
        self.assertEqual(result["soughtWordIndexes"], [2, 0])

    def test_saved_meaning_navigation_also_stops_on_marked_words(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.className = "";
                    this.dataset = {};
                    this.textContent = "";
                    this.offsetWidth = 0;
                    this.attributes = {};
                  }
                  get classList() {
                    const element = this;
                    const names = () => String(element.className || "").split(/\\s+/u).filter(Boolean);
                    return {
                      contains: (name) => names().includes(name),
                      add: (name) => {
                        if (!names().includes(name)) element.className = [...names(), name].join(" ");
                      },
                      remove: (name) => {
                        element.className = names().filter((item) => item !== name).join(" ");
                      },
                    };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                const createWord = (tokenIndex, surfaceWord, marked) => {
                  const word = new HTMLElement();
                  word.className = `sentence-word${marked ? " is-marked" : ""}`;
                  word.dataset.tokenIndex = String(tokenIndex);
                  word.dataset.surfaceWord = surfaceWord;
                  word.dataset.contextSentence = "Eins zwei drei vier.";
                  word.textContent = surfaceWord;
                  return word;
                };
                const emptyMeaning = () => ({
                  asking: false,
                  saving: false,
                  draftMarkdown: "",
                  lemma: "",
                  viewMode: "edit",
                  status: "",
                  error: false,
                });
                const state = {
                  currentItem: { slug: "demo" },
                  savedPreview: { item: null },
                  savedLibrary: { items: [] },
                  speech: { wordIndex: 2, pendingResumeWordIndex: 2 },
                  speechTickStartedAt: 0,
                  vocab: {
                    requestId: 0,
                    mode: "",
                    word: "",
                    surfaceWord: "",
                    tokenIndex: "",
                    context: "",
                    savingCard: false,
                    meaningDrafts: new Map(),
                    meaningRequests: new Map(),
                    meaning: emptyMeaning(),
                  },
                };
                const windowRef = {
                  document: {},
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement: class extends HTMLElement {},
                  setTimeout: () => 0,
                  clearTimeout() {},
                };
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");

                const words = [
                  createWord(0, "Eins", false),
                  createWord(1, "zwei", true),
                  createWord(2, "drei", false),
                  createWord(3, "vier", true),
                ];
                words[2].className = "sentence-word has-meaning";
                const line = {
                  id: 1,
                  german: "Eins zwei drei vier.",
                  speech_meanings: [{ key: "meaning" }],
                  speech_marks: [{ key: "mark" }],
                };
                Object.assign(state.vocab, {
                  mode: "vocab",
                  word: "eins",
                  surfaceWord: "Eins",
                  tokenIndex: "0",
                  context: "Eins zwei drei vier.",
                });
                state.speech.wordIndex = 0;
                let speechMode = true, switchAllowed = false, switchChangesItem = false;
                let visibleWords = words, repairs = 0;
                const statuses = [];
                const copied = [];
                let playbackFocusCount = 0;
                const speechPlayPauseButton = new HTMLButtonElement();
                speechPlayPauseButton.focus = () => { playbackFocusCount += 1; };
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { sentenceCard: new HTMLElement(), speechPlayPauseButton },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => speechMode,
                    async ensureSpeechMode() {
                      if (!switchAllowed) return false;
                      await Promise.resolve();
                      speechMode = true;
                      if (switchChangesItem) state.currentItem = { slug: 'another' };
                      visibleWords = words.filter((word) => word.dataset.tokenIndex !== '1');
                      return true;
                    },
                    flashSpeechStatus: (message) => statuses.push(message),
                    setSentenceCardFromLine() { repairs++; visibleWords = words; },
                    emptyVocabMeaningState: emptyMeaning,
                    normalizeVocabWord: (word) => String(word || "").trim().toLocaleLowerCase(),
                    speechWordElements: () => visibleWords,
                    writeClipboardText: async (prompt) => { copied.push(prompt); },
                  },
                  windowRef,
                });

                const visited = [];
                for (const direction of ["next", "next", "next", "previous"]) {
                  await controller.navigateSpeechMeaning(direction);
                  visited.push(state.vocab.tokenIndex);
                }

                state.currentItem.speech_word_state = {
                  pending: [{ token_index: 1, surface_word: "zwei" }, { token_index: 3, surface_word: "vier" }],
                };
                // Navigation follows server targets even if DOM flags are stale.
                words[1].className = words[3].className = "sentence-word has-meaning";
                const savedNavigationCopies = copied.length;
                const pendingVisited = [];
                const pendingCopies = [];
                for (let index = 0; index < 3; index += 1) {
                  await controller.navigatePendingSpeechMeaning();
                  pendingVisited.push(state.vocab.tokenIndex);
                  pendingCopies.push(copied.at(-1) || "");
                }
                const pendingCopyStatus = state.vocab.meaning.promptCopied;
                state.vocab.meaning.draftMarkdown = "An unsaved meaning";
                await controller.navigatePendingSpeechMeaning();
                const wordIndex = state.speech.wordIndex, unsavedStatus = state.vocab.meaning.status;
                state.vocab.meaning.draftMarkdown = '';
                const unsetVisited = [];
                for (const position of [undefined, -1]) {
                  Object.assign(state.vocab, { mode: '', word: '', context: '', tokenIndex: '' });
                  state.speech.wordIndex = position;
                  await controller.navigatePendingSpeechMeaning();
                  unsetVisited.push(state.vocab.tokenIndex);
                }
                speechMode = false;
                const cancelled = await controller.navigatePendingSpeechMeaning();
                const afterCancelled = state.speech.wordIndex;
                switchAllowed = true;
                Object.assign(state.vocab, { mode: '', word: '', context: '', tokenIndex: '' });
                state.speech.wordIndex = -1;
                const accepted = await controller.navigatePendingSpeechMeaning();
                const afterAccepted = state.speech.wordIndex;
                speechMode = false; switchChangesItem = true;
                const changedItem = await controller.navigatePendingSpeechMeaning();
                console.log(JSON.stringify({
                  visited, pendingVisited, savedNavigationCopies, pendingCopyStatus, playbackFocusCount,
                  pendingCopyCount: pendingCopies.length,
                  pendingCopiedWords: pendingCopies.map((prompt) => prompt.match(/Target word as shown: "([^"]+)"/u)?.[1] || ""),
                  wordIndex, unsavedStatus, unsetVisited,
                  cancelled, afterCancelled, accepted, afterAccepted, repairs, statuses, changedItem,
                }));
            """
        )

        self.assertEqual(result["visited"], ["1", "2", "3", "2"])
        self.assertEqual(result["pendingVisited"], ["3", "1", "3"])
        self.assertEqual(result["savedNavigationCopies"], 0)
        self.assertEqual(result["pendingCopiedWords"], ["vier", "zwei", "vier"])
        self.assertTrue(result["pendingCopyStatus"])
        self.assertEqual(result["playbackFocusCount"], 0)
        self.assertEqual(result["wordIndex"], 3)
        self.assertEqual(result["unsavedStatus"], "Unsaved changes")
        self.assertEqual(result["unsetVisited"], ["1", "3"])
        self.assertFalse(result["cancelled"])
        self.assertEqual(result["afterCancelled"], 3)
        self.assertTrue(result["accepted"])
        self.assertEqual(result["afterAccepted"], 1)
        self.assertEqual(result["repairs"], 1)
        self.assertIn("cancelled", result["statuses"][0])
        self.assertFalse(result["changedItem"])

    def test_toggle_speech_mark_at_cursor_saves_and_unmarks(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.className = "";
                    this.dataset = {};
                    this.textContent = "";
                    this.offsetWidth = 0;
                    this.attributes = {};
                  }
                  get classList() {
                    const element = this;
                    const names = () => String(element.className || "").split(/\\s+/u).filter(Boolean);
                    return {
                      contains: (name) => names().includes(name),
                      add: (name) => {
                        if (!names().includes(name)) element.className = [...names(), name].join(" ");
                      },
                      remove: (name) => {
                        element.className = names().filter((item) => item !== name).join(" ");
                      },
                    };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                const createWord = (tokenIndex, surfaceWord, marked) => {
                  const word = new HTMLElement();
                  word.className = `sentence-word${marked ? " is-marked" : ""}`;
                  word.dataset.tokenIndex = String(tokenIndex);
                  word.dataset.surfaceWord = surfaceWord;
                  word.dataset.contextSentence = "Eins zwei drei vier.";
                  word.textContent = surfaceWord;
                  return word;
                };
                const emptyMeaning = () => ({
                  asking: false,
                  saving: false,
                  draftMarkdown: "",
                  lemma: "",
                  viewMode: "edit",
                  status: "",
                  error: false,
                });
                const state = {
                  currentItem: { slug: "demo" },
                  savedPreview: { item: null },
                  savedLibrary: { items: [] },
                  speech: { wordIndex: 2, pendingResumeWordIndex: 2 },
                  speechTickStartedAt: 0,
                  vocab: {
                    requestId: 0,
                    mode: "",
                    word: "",
                    surfaceWord: "",
                    tokenIndex: "",
                    context: "",
                    savingCard: false,
                    meaningDrafts: new Map(),
                    meaningRequests: new Map(),
                    meaning: emptyMeaning(),
                  },
                };
                const windowRef = {
                  document: {},
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement: class extends HTMLElement {},
                  setTimeout: () => 0,
                  clearTimeout() {},
                };
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");

                let words = [
                  createWord(0, "Eins", false),
                  createWord(1, "zwei", false),
                  createWord(2, "drei", false),
                  createWord(3, "vier", false),
                ];
                const line = { id: 1, german: "Eins zwei drei vier." };
                const apiCalls = [];
                const statuses = [];
                let paused = 0;
                let applied = 0;
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { sentenceCard: new HTMLElement() },
                  callbacks: {
                    applyUpdatedSavedItem() {
                      applied += 1;
                    },
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState: emptyMeaning,
                    flashSpeechStatus(text) {
                      statuses.push(text);
                    },
                    getApi: () => ({
                      async saveLibrarySpeechMark(payload) {
                        apiCalls.push(payload);
                        return { slug: "demo" };
                      },
                    }),
                    normalizeVocabWord: (word) => String(word || "").trim().toLocaleLowerCase(),
                    async pausePlaybackForVocabLookup() {
                      paused += 1;
                    },
                    setSentenceCardFromLine(renderedLine) {
                      const markedKeys = new Set((renderedLine.speech_marks || []).map((mark) => mark.token_index));
                      words = words.map((word) => createWord(
                        Number(word.dataset.tokenIndex),
                        word.dataset.surfaceWord,
                        markedKeys.has(word.dataset.tokenIndex),
                      ));
                    },
                    speechWordElements: () => words,
                  },
                  windowRef,
                });

                await controller.toggleSpeechMark();
                const afterMark = {
                  marks: line.speech_marks.map((mark) => [mark.token_index, mark.surface_word]),
                  wordMarked: words[2].classList.contains("is-marked"),
                };
                await controller.toggleSpeechMark();

                console.log(JSON.stringify({
                  afterMark,
                  apiCalls,
                  statuses,
                  paused,
                  applied,
                  marksAfterUnmark: line.speech_marks || null,
                }));
            """
        )

        first, second = result["apiCalls"]
        self.assertEqual(first["slug"], "demo")
        self.assertEqual(first["line_id"], 1)
        self.assertEqual(first["token_index"], "2")
        self.assertEqual(first["surface_word"], "drei")
        self.assertEqual(first["context"], "Eins zwei drei vier.")
        self.assertTrue(first["marked"])
        self.assertFalse(second["marked"])
        self.assertEqual(second["key"], first["key"])
        self.assertEqual(result["afterMark"], {"marks": [["2", "drei"]], "wordMarked": True})
        self.assertEqual(result["statuses"], ['Marked "drei" for later', 'Removed mark from "drei"'])
        self.assertEqual(result["paused"], 2)
        self.assertEqual(result["applied"], 2)
        self.assertIsNone(result["marksAfterUnmark"])

    def test_toggle_speech_mark_updates_word_before_save_and_reverts_on_failure(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.className = "";
                    this.dataset = {};
                    this.textContent = "";
                    this.offsetWidth = 0;
                    this.attributes = {};
                  }
                  get classList() {
                    const element = this;
                    const names = () => String(element.className || "").split(/\\s+/u).filter(Boolean);
                    return {
                      contains: (name) => names().includes(name),
                      add: (name) => {
                        if (!names().includes(name)) element.className = [...names(), name].join(" ");
                      },
                      remove: (name) => {
                        element.className = names().filter((item) => item !== name).join(" ");
                      },
                    };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                const createWord = (tokenIndex, surfaceWord, marked) => {
                  const word = new HTMLElement();
                  word.className = `sentence-word${marked ? " is-marked" : ""}`;
                  word.dataset.tokenIndex = String(tokenIndex);
                  word.dataset.surfaceWord = surfaceWord;
                  word.dataset.contextSentence = "Eins zwei drei vier.";
                  word.textContent = surfaceWord;
                  return word;
                };
                const emptyMeaning = () => ({
                  asking: false,
                  saving: false,
                  draftMarkdown: "",
                  lemma: "",
                  viewMode: "edit",
                  status: "",
                  error: false,
                });
                const state = {
                  currentItem: { slug: "demo" },
                  savedPreview: { item: null },
                  savedLibrary: { items: [] },
                  speech: { wordIndex: 2, pendingResumeWordIndex: 2 },
                  speechTickStartedAt: 0,
                  vocab: {
                    requestId: 0,
                    mode: "",
                    word: "",
                    surfaceWord: "",
                    tokenIndex: "",
                    context: "",
                    savingCard: false,
                    meaningDrafts: new Map(),
                    meaningRequests: new Map(),
                    meaning: emptyMeaning(),
                  },
                };
                const windowRef = {
                  document: {},
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement: class extends HTMLElement {},
                  setTimeout: () => 0,
                  clearTimeout() {},
                };
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");

                const words = [
                  createWord(0, "Eins", false),
                  createWord(1, "zwei", false),
                  createWord(2, "drei", false),
                ];
                const line = { id: 1, german: "Eins zwei drei." };
                const statuses = [];
                let rejectSave;
                let rerenders = 0;
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { sentenceCard: new HTMLElement() },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState: emptyMeaning,
                    flashSpeechStatus(text) {
                      statuses.push(text);
                    },
                    getApi: () => ({
                      saveLibrarySpeechMark: () => new Promise((_resolve, reject) => {
                        rejectSave = reject;
                      }),
                    }),
                    normalizeVocabWord: (word) => String(word || "").trim().toLocaleLowerCase(),
                    setSentenceCardFromLine() {
                      rerenders += 1;
                    },
                    speechWordElements: () => words,
                  },
                  windowRef,
                });

                const pending = controller.toggleSpeechMark();
                // Only the playback pause is awaited; no timer has run yet.
                await Promise.resolve();
                await Promise.resolve();
                const markedImmediately = words[2].classList.contains("is-marked");
                while (!rejectSave) {
                  await new Promise((resolve) => setTimeout(resolve, 0));
                }
                const beforeSave = {
                  marked: words[2].classList.contains("is-marked"),
                  marks: (line.speech_marks || []).length,
                };
                rejectSave(new Error("Server offline"));
                const saved = await pending;

                console.log(JSON.stringify({
                  markedImmediately,
                  beforeSave,
                  saved,
                  markedAfterFailure: words[2].classList.contains("is-marked"),
                  marksAfterFailure: line.speech_marks || null,
                  statuses,
                  rerenders,
                }));
            """
        )

        self.assertTrue(result["markedImmediately"])
        self.assertEqual(result["beforeSave"], {"marked": True, "marks": 1})
        self.assertFalse(result["saved"])
        self.assertFalse(result["markedAfterFailure"])
        self.assertIsNone(result["marksAfterFailure"])
        self.assertEqual(result["statuses"], ['Marked "drei" for later', "Server offline"])
        self.assertEqual(result["rerenders"], 0)

    def test_queued_marks_keep_origin_and_ignore_stale_failure_and_response(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.className = "";
                    this.dataset = {};
                    this.textContent = "";
                    this.offsetWidth = 0;
                    this.attributes = {};
                  }
                  get classList() {
                    const element = this;
                    const names = () => String(element.className || "").split(/\\s+/u).filter(Boolean);
                    return {
                      contains: (name) => names().includes(name),
                      add: (name) => {
                        if (!names().includes(name)) element.className = [...names(), name].join(" ");
                      },
                      remove: (name) => {
                        element.className = names().filter((item) => item !== name).join(" ");
                      },
                    };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                const createWord = (tokenIndex, surfaceWord, marked) => {
                  const word = new HTMLElement();
                  word.className = `sentence-word${marked ? " is-marked" : ""}`;
                  word.dataset.tokenIndex = String(tokenIndex);
                  word.dataset.surfaceWord = surfaceWord;
                  word.dataset.contextSentence = "Eins zwei drei vier.";
                  word.textContent = surfaceWord;
                  return word;
                };
                const emptyMeaning = () => ({
                  asking: false,
                  saving: false,
                  draftMarkdown: "",
                  lemma: "",
                  viewMode: "edit",
                  status: "",
                  error: false,
                });
                const state = {
                  currentItem: { slug: "demo" },
                  savedPreview: { item: null },
                  savedLibrary: { items: [] },
                  speech: { wordIndex: 2, pendingResumeWordIndex: 2 },
                  speechTickStartedAt: 0,
                  vocab: {
                    requestId: 0,
                    mode: "",
                    word: "",
                    surfaceWord: "",
                    tokenIndex: "",
                    context: "",
                    savingCard: false,
                    meaningDrafts: new Map(),
                    meaningRequests: new Map(),
                    meaning: emptyMeaning(),
                  },
                };
                const windowRef = {
                  document: {},
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement: class extends HTMLElement {},
                  setTimeout: () => 0,
                  clearTimeout() {},
                };
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");

                const words = [
                  createWord(0, "Eins", false),
                  createWord(1, "zwei", false),
                  createWord(2, "drei", false),
                ];
                let line = { id: 1, german: "Eins zwei drei." };
                const originLine = line;
                const calls = [];
                let applied = 0;
                const statuses = [];
                let rejectSave;
                let rerenders = 0;
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { sentenceCard: new HTMLElement() },
                  callbacks: {
                    currentLine: () => line,
                    applyUpdatedSavedItem() { applied += 1; },
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState: emptyMeaning,
                    flashSpeechStatus(text) {
                      statuses.push(text);
                    },
                    getApi: () => ({
                      saveLibrarySpeechMark: (payload) => {
                        calls.push(payload);
                        if (calls.length === 1) {
                          return new Promise((_resolve, reject) => { rejectSave = reject; });
                        }
                        return Promise.resolve({ slug: payload.slug });
                      },
                    }),
                    normalizeVocabWord: (word) => String(word || "").trim().toLocaleLowerCase(),
                    setSentenceCardFromLine() {
                      rerenders += 1;
                    },
                    speechWordElements: () => words,
                  },
                  windowRef,
                });

                const pending = controller.toggleSpeechMark();
                while (!rejectSave) {
                  await new Promise((resolve) => setTimeout(resolve, 0));
                }
                const queued = controller.toggleSpeechMark();
                await Promise.resolve();
                await Promise.resolve();
                // Open a different item before the queued save builds its payload.
                state.currentItem = { slug: "other" };
                line = { id: 99, german: "Ein anderer Satz." };
                words[2].classList.add("is-marked");
                rejectSave(new Error("Old item failed"));
                await pending;
                await queued;
                console.log(JSON.stringify({
                  calls: calls.map(({slug, line_id, marked}) => ({slug, line_id, marked})),
                  newMarks: line.speech_marks || null,
                  newWordMarked: words[2].classList.contains("is-marked"),
                  statuses,
                  applied,
                  rerenders,
                }));
            """
        )
        self.assertEqual(result["calls"], [
            {"slug": "demo", "line_id": 1, "marked": True},
            {"slug": "demo", "line_id": 1, "marked": False},
        ])
        self.assertIsNone(result["newMarks"])
        self.assertTrue(result["newWordMarked"])
        self.assertNotIn("Old item failed", result["statuses"])
        self.assertEqual(result["applied"], 0)
        self.assertEqual(result["rerenders"], 0)

    MARK_CONTROLLER_PREAMBLE = """
                class HTMLElement {
                  constructor() {
                    this.className = "";
                    this.dataset = {};
                    this.textContent = "";
                    this.offsetWidth = 0;
                    this.attributes = {};
                  }
                  get classList() {
                    const element = this;
                    const names = () => String(element.className || "").split(/\\s+/u).filter(Boolean);
                    return {
                      contains: (name) => names().includes(name),
                      add: (name) => {
                        if (!names().includes(name)) element.className = [...names(), name].join(" ");
                      },
                      remove: (name) => {
                        element.className = names().filter((item) => item !== name).join(" ");
                      },
                    };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                const context = "Eins zwei drei.";
                const createWord = (tokenIndex, surfaceWord) => {
                  const word = new HTMLElement();
                  word.className = "sentence-word";
                  word.dataset.tokenIndex = String(tokenIndex);
                  word.dataset.surfaceWord = surfaceWord;
                  word.dataset.contextSentence = context;
                  word.textContent = surfaceWord;
                  return word;
                };
                const emptyMeaning = () => ({
                  asking: false,
                  saving: false,
                  draftMarkdown: "",
                  lemma: "",
                  viewMode: "edit",
                  status: "",
                  error: false,
                });
                const state = {
                  currentItem: { slug: "demo" },
                  savedPreview: { item: null },
                  savedLibrary: { items: [] },
                  speech: { wordIndex: 2, pendingResumeWordIndex: 2 },
                  speechTickStartedAt: 0,
                  vocab: {
                    requestId: 0,
                    mode: "",
                    word: "",
                    surfaceWord: "",
                    tokenIndex: "",
                    context: "",
                    savingCard: false,
                    meaningDrafts: new Map(),
                    meaningRequests: new Map(),
                    meaning: emptyMeaning(),
                  },
                };
                // requestAnimationFrame never runs, like in a background tab.
                const windowRef = {
                  document: { hidden: false },
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement: class extends HTMLElement {},
                  requestAnimationFrame() {},
                  setTimeout: () => 0,
                  clearTimeout() {},
                };
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");
                const words = [createWord(0, "Eins"), createWord(1, "zwei"), createWord(2, "drei")];
                const line = { id: 1, german: context };
                const savedItemWithMark = (marked) => ({
                  slug: "demo",
                  lines: [{
                    id: 1,
                    german: context,
                    ...(marked
                      ? { speech_marks: [{ key: "k", token_index: "2", surface_word: "drei", context }] }
                      : {}),
                  }],
                });
                const statuses = [];
                const makeController = (api) => createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { sentenceCard: new HTMLElement() },
                  callbacks: {
                    applyUpdatedSavedItem() {},
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState: emptyMeaning,
                    flashSpeechStatus(text) {
                      statuses.push(text);
                    },
                    getApi: () => api,
                    normalizeVocabWord: (word) => String(word || "").trim().toLocaleLowerCase(),
                    speechWordElements: () => words,
                  },
                  windowRef,
                });
    """

    def test_failed_older_mark_save_does_not_undo_newer_toggles(self):
        result = self.run_node_script(
            self.MARK_CONTROLLER_PREAMBLE
            + """
                const calls = [];
                let rejectFirst;
                const controller = makeController({
                  saveLibrarySpeechMark(payload) {
                    calls.push(payload.marked);
                    if (calls.length === 1) {
                      return new Promise((_resolve, reject) => { rejectFirst = reject; });
                    }
                    return Promise.resolve(savedItemWithMark(payload.marked));
                  },
                });

                const first = controller.toggleSpeechMark();
                const second = controller.toggleSpeechMark();
                const third = controller.toggleSpeechMark();
                while (!rejectFirst) {
                  await new Promise((resolve) => setTimeout(resolve, 5));
                }
                rejectFirst(new Error("Slow save failed"));
                const results = await Promise.all([first, second, third]);
                console.log(JSON.stringify({
                  calls,
                  results,
                  wordMarked: words[2].classList.contains("is-marked"),
                  statuses,
                }));
            """
        )

        self.assertEqual(result["calls"], [True, False, True])
        self.assertEqual(result["results"], [False, True, True])
        self.assertTrue(result["wordMarked"])
        self.assertNotIn("Slow save failed", result["statuses"])

    def test_mark_response_reconciles_from_resolved_word_state(self):
        # A legacy mark saved at another line's index loosely matches token 2;
        # the server's resolved indices decide whether this word stays marked.
        result = self.run_node_script(
            self.MARK_CONTROLLER_PREAMBLE
            + """
                const results = [];
                for (const resolved of [[], [2]]) {
                  words[2].classList.remove("is-marked");
                  const controller = makeController({
                    async saveLibrarySpeechMark() {
                      return { ...savedItemWithMark(true), speech_word_state: { marked_token_indices: resolved } };
                    },
                  });
                  await controller.toggleSpeechMark();
                  results.push(words[2].classList.contains("is-marked"));
                }
                console.log(JSON.stringify(results));
            """
        )

        self.assertEqual(result, [False, True])

    def test_meaning_response_keeps_pending_mark_and_mark_response_reconciles(self):
        result = self.run_node_script(
            self.MARK_CONTROLLER_PREAMBLE
            + """
                let resolveMark;
                const controller = makeController({
                  saveLibrarySpeechMark() {
                    return new Promise((resolve) => { resolveMark = resolve; });
                  },
                  async saveLibrarySpeechMeaning() {
                    // Processed before the mark, so the server copy has no mark yet.
                    return savedItemWithMark(false);
                  },
                });

                const marking = controller.toggleSpeechMark();
                while (!resolveMark) {
                  await new Promise((resolve) => setTimeout(resolve, 5));
                }
                await controller.persistSpeechMeaningPayload({
                  slug: "demo",
                  line_id: 1,
                  key: "m",
                  token_index: "2",
                  word: "drei",
                  surface_word: "drei",
                  context,
                  meaning_markdown: "three",
                });
                const afterMeaning = words[2].classList.contains("is-marked");
                resolveMark(savedItemWithMark(true));
                await marking;
                console.log(JSON.stringify({
                  afterMeaning,
                  afterMark: words[2].classList.contains("is-marked"),
                }));
            """
        )

        self.assertEqual(result, {"afterMeaning": True, "afterMark": True})

    def test_render_lookup_flags_marked_words_separately_from_meanings(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers } = await import("./static/js/speech/meanings.js");
                const helpers = createSpeechMeaningHelpers();
                const german = "Er hat nichts gesagt";
                const tokenized = helpers.tokenizePracticeGerman(german);
                const line = {
                  id: 1,
                  german,
                  speech_marks: [{
                    key: helpers.speechMeaningPersistenceKey({
                      lineId: 1,
                      tokenIndex: 3,
                      surfaceWord: "gesagt",
                      context: german,
                    }),
                    token_index: "3",
                    surface_word: "gesagt",
                    context: german,
                  }],
                };
                const lookup = helpers.createSpeechMeaningRenderLookup(line, german, tokenized);
                const words = tokenized.segments.filter((segment) => segment.kind === "word");
                console.log(JSON.stringify({
                  marked: words.filter((segment) => lookup.hasMarkForSegment(segment)).map((segment) => segment.text),
                  withMeaning: words.filter((segment) => lookup.hasMeaningForSegment(segment)).length,
                }));
            """
        )

        self.assertEqual(result, {"marked": ["gesagt"], "withMeaning": 0})

    def test_marks_distribute_to_matching_lines_like_meanings(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers } = await import("./static/js/speech/meanings.js");
                const helpers = createSpeechMeaningHelpers();
                const lines = helpers.distributeSpeechMeaningsToMatchingLines([
                  {
                    id: 1,
                    german: "Hallo Welt.",
                    speech_marks: [{ key: "zweite", token_index: "0", surface_word: "Zweite", context: "Zweite Zeile." }],
                  },
                  { id: 2, german: "Zweite Zeile." },
                ]);
                console.log(JSON.stringify({
                  secondLineMarks: (lines[1].speech_marks || []).map((item) => item.key),
                }));
            """
        )

        self.assertEqual(result, {"secondLineMarks": ["zweite"]})

    def test_stored_speech_word_same_word_matches_older_key_by_context_and_index(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers } = await import("./static/js/speech/meanings.js");
                const helpers = createSpeechMeaningHelpers();
                const mark = { key: "old", token_index: "3", occurrence_index: "0", surface_word: "gesagt", context: "Er hat nichts gesagt." };
                const word = { key: "new", tokenIndex: "3", surfaceWord: "gesagt", context: "Er hat nichts gesagt." };
                console.log(JSON.stringify({
                  sameToken: helpers.storedSpeechWordIsSameWord(mark, word),
                  otherWord: helpers.storedSpeechWordIsSameWord(mark, { ...word, surfaceWord: "nichts" }),
                  otherToken: helpers.storedSpeechWordIsSameWord(mark, { ...word, tokenIndex: "5" }),
                }));
            """
        )

        self.assertEqual(result, {"sameToken": True, "otherWord": False, "otherToken": False})

    def test_youtube_speech_meaning_panel_saves_word_correction(self):
        result = self.run_node_script(
            """
                class ClassList {
                  constructor(element) {
                    this.element = element;
                  }
                  names() {
                    return String(this.element.className || "").split(/\\s+/u).filter(Boolean);
                  }
                  contains(className) {
                    return this.names().includes(className);
                  }
                  add(className) {
                    if (!this.contains(className)) {
                      this.element.className = [...this.names(), className].join(" ");
                    }
                  }
                  toggle(className, force) {
                    const shouldAdd = force === undefined ? !this.contains(className) : Boolean(force);
                    if (shouldAdd) {
                      this.add(className);
                    }
                    return shouldAdd;
                  }
                }

                class HTMLElement {
                  constructor(tagName = "div") {
                    this.tagName = tagName.toUpperCase();
                    this.children = [];
                    this.parentNode = null;
                    this.dataset = {};
                    this.attributes = {};
                    this.className = "";
                    this.disabled = false;
                    this.hidden = false;
                    this.innerHTML = "";
                    this.textContent = "";
                    this.title = "";
                    this.value = "";
                    this.listeners = {};
                    this.classList = new ClassList(this);
                  }
                  append(...nodes) {
                    for (const node of nodes.filter(Boolean)) {
                      if (typeof node !== "string") {
                        node.parentNode = this;
                      }
                      this.children.push(node);
                    }
                  }
                  remove() {
                    const siblings = this.parentNode?.children;
                    if (!siblings) {
                      return;
                    }
                    const index = siblings.indexOf(this);
                    if (index >= 0) {
                      siblings.splice(index, 1);
                    }
                    this.parentNode = null;
                  }
                  contains(node) {
                    if (node === this) {
                      return true;
                    }
                    return this.children.some((child) => typeof child !== "string" && child.contains(node));
                  }
                  matches(selector) {
                    const classAttribute = selector.match(/^\\.([\\w-]+)(?:\\[data-([\\w-]+)="([^"]*)"\\])?$/u);
                    if (classAttribute) {
                      const [, className, dataName, dataValue] = classAttribute;
                      if (!this.classList.contains(className)) {
                        return false;
                      }
                      if (!dataName) {
                        return true;
                      }
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    const dataAttribute = selector.match(/^\\[data-([\\w-]+)='([^']*)'\\]$/u);
                    if (dataAttribute) {
                      const [, dataName, dataValue] = dataAttribute;
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    if (selector.startsWith(".")) {
                      return this.classList.contains(selector.slice(1));
                    }
                    return this.tagName.toLowerCase() === selector.toLowerCase();
                  }
                  querySelectorAll(selector) {
                    const matches = [];
                    const visit = (node) => {
                      if (typeof node === "string") {
                        return;
                      }
                      if (node.matches(selector)) {
                        matches.push(node);
                      }
                      for (const child of node.children || []) {
                        visit(child);
                      }
                    };
                    for (const child of this.children) {
                      visit(child);
                    }
                    return matches;
                  }
                  querySelector(selector) {
                    return this.querySelectorAll(selector)[0] || null;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  focus() {}
                  select() {}
                }
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super("button");
                  }
                }
                class HTMLTextAreaElement extends HTMLElement {
                  constructor() {
                    super("textarea");
                  }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super("input");
                  }
                }

                const documentRef = {
                  createElement(tagName) {
                    if (tagName === "button") {
                      return new HTMLButtonElement();
                    }
                    if (tagName === "textarea") {
                      return new HTMLTextAreaElement();
                    }
                    if (tagName === "input") {
                      return new HTMLInputElement();
                    }
                    return new HTMLElement(tagName);
                  },
                };
                const timeouts = [];
                const windowRef = {
                  document: documentRef,
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement,
                  requestAnimationFrame(callback) {
                    callback();
                  },
                  setTimeout(callback, _delay) {
                    timeouts.push(callback);
                    return timeouts.length;
                  },
                  clearTimeout(_timerId) {},
                };

                const { createSpeechMeaningHelpers, createSpeechMeaningsController } = await import("./static/js/speech/meanings.js");
                const sentenceCard = new HTMLElement("div");
                const word = new HTMLElement("span");
                word.className = "sentence-word";
                word.dataset.tokenIndex = "4";
                word.dataset.surfaceWord = "berlin";
                word.dataset.contextSentence = "Ich liebe berlin.";
                word.textContent = "berlin";
                sentenceCard.append(word);

                const speechControlPanel = new HTMLElement("div");
                const apiCalls = [];
                const applied = [];
                let lineOverride = null;
                const state = {
                  vocab: {
                    mode: "vocab",
                    meaningDrafts: new Map(),
                    word: "berlin",
                    surfaceWord: "berlin",
                    tokenIndex: "4",
                    context: "Ich liebe berlin.",
                    contextHidden: false,
                    savingCard: false,
                    saveState: "",
                    transcriptCorrection: {
                      editing: false,
                      saving: false,
                      value: "",
                      status: "",
                      error: false,
                    },
                    meaning: {
                      asking: false,
                      saving: false,
                      viewMode: "edit",
                      draftMarkdown: "",
                      status: "",
                      error: false,
                    },
                  },
                };

                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers({
                    tokenizePracticeGerman(text) {
                      const segments = [];
                      let wordIndex = 0;
                      for (const match of String(text || "").matchAll(/\\s+|[\\p{L}\\p{N}]+|[^\\s\\p{L}\\p{N}]+/gu)) {
                        const textValue = match[0];
                        const isWhitespace = /^\\s+$/u.test(textValue);
                        const isWord = /[\\p{L}\\p{N}]/u.test(textValue);
                        segments.push({
                          kind: isWhitespace ? "whitespace" : (isWord ? "word" : "punctuation"),
                          text: textValue,
                          start: match.index,
                          end: match.index + textValue.length,
                          wordIndex: isWord ? wordIndex : null,
                        });
                        if (isWord) {
                          wordIndex += 1;
                        }
                      }
                      return { segments };
                    },
                  }),
                  refs: {
                    sentenceCard,
                    speechControlPanel,
                  },
                  callbacks: {
                    applyUpdatedSavedItem(item, options) {
                      applied.push({ item, options });
                    },
                    clearVocabSaveState() {},
                    currentLine() {
                      return lineOverride || {
                        id: 1,
                        german: "Erste Zeile. Ich liebe berlin, heute.",
                        speech_source_lines: [
                          { id: 1, german: "Erste Zeile." },
                          { id: 2, german: "Ich liebe berlin, heute." },
                        ],
                      };
                    },
                    currentPracticeSourceItem() {
                      return {
                        slug: "yt-demo",
                        source: "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                      };
                    },
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState() {
                      return {
                        asking: false,
                        saving: false,
                        viewMode: "edit",
                        draftMarkdown: "",
                        status: "",
                        error: false,
                      };
                    },
                    getApi() {
                      return {
                        async updateLibraryTranscriptWord(payload) {
                          apiCalls.push(payload);
                          return {
                            slug: "yt-demo",
                            title: "YouTube Demo",
                            source_kind: "youtube",
                            youtube_video_id: "nGFZAe2az9Q",
                            lines: [{ id: 2, german: "Ich liebe Berlin." }],
                          };
                        },
                      };
                    },
                    normalizePracticeLineNote(value) {
                      return String(value || "").trim();
                    },
                    normalizeVocabWord(value) {
                      return String(value || "").trim().toLowerCase();
                    },
                    practiceItemIsYouTubeSource(item) {
                      return String(item?.source || "").includes("youtube.com/watch");
                    },
                    renderContextPanel() {
                      controller.renderSpeechMeaningPanel();
                    },
                    renderMarkdownPreview(container, markdown) {
                      container.textContent = markdown;
                    },
                    saveVocabBookmarkIcon() {
                      return "bookmark";
                    },
                    syncSelectedSentenceWord() {},
                  },
                  windowRef,
                });

                controller.renderSpeechMeaningPanel();
                const highlightedSentence = () => {
                  const sentence = speechControlPanel.querySelector(".vocab-ask-sentence");
                  return sentence.children.length
                    ? sentence.children.map((child) => (child.tagName === "MARK" ? `[${child.textContent}]` : child)).join("")
                    : sentence.textContent;
                };
                // The context is not a substring of the line, so the unique surface match is used.
                const fallbackHighlight = highlightedSentence();
                const selectedVocab = { ...state.vocab };
                lineOverride = { id: 1, german: "Die Frau und die Kinder. Die Frau und die Kinder." };
                Object.assign(state.vocab, {
                  word: "die",
                  surfaceWord: "die",
                  tokenIndex: "8",
                  context: "Die Frau und die Kinder.",
                });
                controller.renderSpeechMeaningPanel();
                const repeatedHighlight = highlightedSentence();
                state.vocab.tokenIndex = "99";
                controller.renderSpeechMeaningPanel();
                const ambiguousHighlight = highlightedSentence();
                lineOverride = null;
                Object.assign(state.vocab, selectedVocab);
                controller.renderSpeechMeaningPanel();
                const correctionButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                const actionOrder = speechControlPanel
                  .querySelectorAll(".speech-meaning-card-action-button")
                  .map((button) => button.dataset.action || "");
                correctionButton.listeners.click();
                const input = speechControlPanel.querySelector("input");
                const initialInputValue = input.value;
                input.value = "Berlin Mitte!";
                input.listeners.input();
                const saveButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                saveButton.listeners.click();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const statusBeforeTimer = state.vocab.transcriptCorrection.status;
                const editingBeforeTimer = state.vocab.transcriptCorrection.editing;
                timeouts.forEach((callback) => callback());

                console.log(JSON.stringify({
                  fallbackHighlight,
                  repeatedHighlight,
                  ambiguousHighlight,
                  correctionButtonVisible: Boolean(correctionButton),
                  actionOrder,
                  inputClassName: input.className,
                  initialInputValue,
                  apiCalls,
                  appliedCount: applied.length,
                  rerenderPractice: applied[0]?.options?.rerenderPractice,
                  statusBeforeTimer,
                  editingBeforeTimer,
                  statusAfterTimer: state.vocab.transcriptCorrection.status,
                }));
            """
        )

        self.assertEqual(result["fallbackHighlight"], "Ich liebe [berlin].")
        self.assertEqual(result["repeatedHighlight"], "Die Frau und [die] Kinder.")
        self.assertEqual(result["ambiguousHighlight"], "Die Frau und die Kinder.")
        self.assertTrue(result["correctionButtonVisible"])
        self.assertEqual(
            result["actionOrder"][:3],
            ["correct-transcript-word", "ask-speech-meaning", "copy-speech-meaning-prompt"],
        )
        self.assertIn("speech-transcript-correction-input", result["inputClassName"])
        self.assertEqual(result["initialInputValue"], "berlin,")
        self.assertEqual(
            result["apiCalls"],
            [
                {
                    "slug": "yt-demo",
                    "line_id": 2,
                    "word_index": 2,
                    "replacement": "Berlin Mitte!",
                    "expected_word": "berlin",
                }
            ],
        )
        self.assertEqual(result["appliedCount"], 1)
        self.assertTrue(result["rerenderPractice"])
        self.assertEqual(result["statusBeforeTimer"], "Corrected transcript.")
        self.assertFalse(result["editingBeforeTimer"])
        self.assertEqual(result["statusAfterTimer"], "")

    def test_youtube_speech_meaning_panel_ignores_unchanged_word_correction(self):
        result = self.run_node_script(
            """
                class ClassList {
                  constructor(element) {
                    this.element = element;
                  }
                  names() {
                    return String(this.element.className || "").split(/\\s+/u).filter(Boolean);
                  }
                  contains(className) {
                    return this.names().includes(className);
                  }
                  add(className) {
                    if (!this.contains(className)) {
                      this.element.className = [...this.names(), className].join(" ");
                    }
                  }
                  toggle(className, force) {
                    const shouldAdd = force === undefined ? !this.contains(className) : Boolean(force);
                    if (shouldAdd) {
                      this.add(className);
                    }
                    return shouldAdd;
                  }
                }

                class HTMLElement {
                  constructor(tagName = "div") {
                    this.tagName = tagName.toUpperCase();
                    this.children = [];
                    this.parentNode = null;
                    this.dataset = {};
                    this.attributes = {};
                    this.className = "";
                    this.disabled = false;
                    this.hidden = false;
                    this.innerHTML = "";
                    this.textContent = "";
                    this.title = "";
                    this.value = "";
                    this.listeners = {};
                    this.classList = new ClassList(this);
                  }
                  append(...nodes) {
                    for (const node of nodes.filter(Boolean)) {
                      if (typeof node !== "string") {
                        node.parentNode = this;
                      }
                      this.children.push(node);
                    }
                  }
                  remove() {
                    const siblings = this.parentNode?.children;
                    if (!siblings) {
                      return;
                    }
                    const index = siblings.indexOf(this);
                    if (index >= 0) {
                      siblings.splice(index, 1);
                    }
                    this.parentNode = null;
                  }
                  contains(node) {
                    if (node === this) {
                      return true;
                    }
                    return this.children.some((child) => typeof child !== "string" && child.contains(node));
                  }
                  matches(selector) {
                    const classAttribute = selector.match(/^\\.([\\w-]+)(?:\\[data-([\\w-]+)="([^"]*)"\\])?$/u);
                    if (classAttribute) {
                      const [, className, dataName, dataValue] = classAttribute;
                      if (!this.classList.contains(className)) {
                        return false;
                      }
                      if (!dataName) {
                        return true;
                      }
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    const dataAttribute = selector.match(/^\\[data-([\\w-]+)='([^']*)'\\]$/u);
                    if (dataAttribute) {
                      const [, dataName, dataValue] = dataAttribute;
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    if (selector.startsWith(".")) {
                      return this.classList.contains(selector.slice(1));
                    }
                    return this.tagName.toLowerCase() === selector.toLowerCase();
                  }
                  querySelectorAll(selector) {
                    const matches = [];
                    const visit = (node) => {
                      if (typeof node === "string") {
                        return;
                      }
                      if (node.matches(selector)) {
                        matches.push(node);
                      }
                      for (const child of node.children || []) {
                        visit(child);
                      }
                    };
                    for (const child of this.children) {
                      visit(child);
                    }
                    return matches;
                  }
                  querySelector(selector) {
                    return this.querySelectorAll(selector)[0] || null;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  focus() {}
                  select() {}
                }
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super("button");
                  }
                }
                class HTMLTextAreaElement extends HTMLElement {
                  constructor() {
                    super("textarea");
                  }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super("input");
                  }
                }

                const documentRef = {
                  createElement(tagName) {
                    if (tagName === "button") {
                      return new HTMLButtonElement();
                    }
                    if (tagName === "textarea") {
                      return new HTMLTextAreaElement();
                    }
                    if (tagName === "input") {
                      return new HTMLInputElement();
                    }
                    return new HTMLElement(tagName);
                  },
                };
                const windowRef = {
                  document: documentRef,
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement,
                  requestAnimationFrame(callback) {
                    callback();
                  },
                  setTimeout() {
                    throw new Error("No status timer expected for unchanged correction");
                  },
                  clearTimeout() {},
                };

                const { createSpeechMeaningHelpers, createSpeechMeaningsController } = await import("./static/js/speech/meanings.js");
                const sentenceCard = new HTMLElement("div");
                const word = new HTMLElement("span");
                word.className = "sentence-word";
                word.dataset.tokenIndex = "1";
                word.dataset.surfaceWord = "Walt";
                word.dataset.contextSentence = "Hallo Walt.";
                word.textContent = "Walt";
                sentenceCard.append(word);

                const speechControlPanel = new HTMLElement("div");
                const apiCalls = [];
                const state = {
                  vocab: {
                    mode: "vocab",
                    meaningDrafts: new Map(),
                    word: "walt",
                    surfaceWord: "Walt",
                    tokenIndex: "1",
                    context: "Hallo Walt.",
                    contextHidden: false,
                    savingCard: false,
                    saveState: "",
                    transcriptCorrection: {
                      editing: false,
                      saving: false,
                      value: "",
                      status: "",
                      error: false,
                    },
                    meaning: {
                      asking: false,
                      saving: false,
                      viewMode: "edit",
                      draftMarkdown: "",
                      status: "",
                      error: false,
                    },
                  },
                };

                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers({
                    tokenizePracticeGerman(text) {
                      const segments = [];
                      let wordIndex = 0;
                      for (const match of String(text || "").matchAll(/[\\p{L}\\p{N}]+/gu)) {
                        segments.push({
                          kind: "word",
                          text: match[0],
                          start: match.index,
                          end: match.index + match[0].length,
                          wordIndex,
                        });
                        wordIndex += 1;
                      }
                      return { segments };
                    },
                  }),
                  refs: {
                    sentenceCard,
                    speechControlPanel,
                  },
                  callbacks: {
                    applyUpdatedSavedItem() {},
                    clearVocabSaveState() {},
                    currentLine() {
                      return {
                        id: 1,
                        german: "Hallo Walt.",
                        speech_source_lines: [
                          { id: 1, german: "Hallo Walt." },
                        ],
                      };
                    },
                    currentPracticeSourceItem() {
                      return {
                        slug: "yt-demo",
                        source: "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                      };
                    },
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState() {
                      return {
                        asking: false,
                        saving: false,
                        viewMode: "edit",
                        draftMarkdown: "",
                        status: "",
                        error: false,
                      };
                    },
                    getApi() {
                      return {
                        async updateLibraryTranscriptWord(payload) {
                          apiCalls.push(payload);
                          return {};
                        },
                      };
                    },
                    normalizePracticeLineNote(value) {
                      return String(value || "").trim();
                    },
                    normalizeVocabWord(value) {
                      return String(value || "").trim().toLowerCase();
                    },
                    practiceItemIsYouTubeSource(item) {
                      return String(item?.source || "").includes("youtube.com/watch");
                    },
                    renderContextPanel() {
                      controller.renderSpeechMeaningPanel();
                    },
                    renderMarkdownPreview(container, markdown) {
                      container.textContent = markdown;
                    },
                    saveVocabBookmarkIcon() {
                      return "bookmark";
                    },
                    syncSelectedSentenceWord() {},
                  },
                  windowRef,
                });

                controller.renderSpeechMeaningPanel();
                const correctionButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                correctionButton.listeners.click();
                const input = speechControlPanel.querySelector("input");
                input.value = "Walt";
                input.listeners.input();
                const saveButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                saveButton.listeners.click();

                console.log(JSON.stringify({
                  apiCallCount: apiCalls.length,
                  editing: state.vocab.transcriptCorrection.editing,
                  status: state.vocab.transcriptCorrection.status,
                }));
            """
        )

        self.assertEqual(result["apiCallCount"], 0)
        self.assertFalse(result["editing"])
        self.assertEqual(result["status"], "")

    def test_youtube_speech_meaning_panel_clears_deleted_selected_word(self):
        result = self.run_node_script(
            """
                class ClassList {
                  constructor(element) {
                    this.element = element;
                  }
                  names() {
                    return String(this.element.className || "").split(/\\s+/u).filter(Boolean);
                  }
                  contains(className) {
                    return this.names().includes(className);
                  }
                  add(className) {
                    if (!this.contains(className)) {
                      this.element.className = [...this.names(), className].join(" ");
                    }
                  }
                  toggle(className, force) {
                    const shouldAdd = force === undefined ? !this.contains(className) : Boolean(force);
                    if (shouldAdd) {
                      this.add(className);
                    }
                    return shouldAdd;
                  }
                }

                class HTMLElement {
                  constructor(tagName = "div") {
                    this.tagName = tagName.toUpperCase();
                    this.children = [];
                    this.parentNode = null;
                    this.dataset = {};
                    this.attributes = {};
                    this.className = "";
                    this.disabled = false;
                    this.hidden = false;
                    this.innerHTML = "";
                    this.textContent = "";
                    this.title = "";
                    this.value = "";
                    this.listeners = {};
                    this.classList = new ClassList(this);
                  }
                  append(...nodes) {
                    for (const node of nodes.filter(Boolean)) {
                      if (typeof node !== "string") {
                        node.parentNode = this;
                      }
                      this.children.push(node);
                    }
                  }
                  remove() {
                    const siblings = this.parentNode?.children;
                    if (!siblings) {
                      return;
                    }
                    const index = siblings.indexOf(this);
                    if (index >= 0) {
                      siblings.splice(index, 1);
                    }
                    this.parentNode = null;
                  }
                  contains(node) {
                    if (node === this) {
                      return true;
                    }
                    return this.children.some((child) => typeof child !== "string" && child.contains(node));
                  }
                  matches(selector) {
                    const classAttribute = selector.match(/^\\.([\\w-]+)(?:\\[data-([\\w-]+)="([^"]*)"\\])?$/u);
                    if (classAttribute) {
                      const [, className, dataName, dataValue] = classAttribute;
                      if (!this.classList.contains(className)) {
                        return false;
                      }
                      if (!dataName) {
                        return true;
                      }
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    const dataAttribute = selector.match(/^\\[data-([\\w-]+)='([^']*)'\\]$/u);
                    if (dataAttribute) {
                      const [, dataName, dataValue] = dataAttribute;
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    if (selector.startsWith(".")) {
                      return this.classList.contains(selector.slice(1));
                    }
                    return this.tagName.toLowerCase() === selector.toLowerCase();
                  }
                  querySelectorAll(selector) {
                    const matches = [];
                    const visit = (node) => {
                      if (typeof node === "string") {
                        return;
                      }
                      if (node.matches(selector)) {
                        matches.push(node);
                      }
                      for (const child of node.children || []) {
                        visit(child);
                      }
                    };
                    for (const child of this.children) {
                      visit(child);
                    }
                    return matches;
                  }
                  querySelector(selector) {
                    return this.querySelectorAll(selector)[0] || null;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  focus() {}
                  select() {}
                }
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super("button");
                  }
                }
                class HTMLTextAreaElement extends HTMLElement {
                  constructor() {
                    super("textarea");
                  }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super("input");
                  }
                }

                const documentRef = {
                  createElement(tagName) {
                    if (tagName === "button") {
                      return new HTMLButtonElement();
                    }
                    if (tagName === "textarea") {
                      return new HTMLTextAreaElement();
                    }
                    if (tagName === "input") {
                      return new HTMLInputElement();
                    }
                    return new HTMLElement(tagName);
                  },
                };
                const timeouts = [];
                const windowRef = {
                  document: documentRef,
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement,
                  requestAnimationFrame(callback) {
                    callback();
                  },
                  setTimeout(callback, _delay) {
                    timeouts.push(callback);
                    return timeouts.length;
                  },
                  clearTimeout(_timerId) {},
                };

                const { createSpeechMeaningHelpers, createSpeechMeaningsController } = await import("./static/js/speech/meanings.js");
                const sentenceCard = new HTMLElement("div");
                const word = new HTMLElement("span");
                word.className = "sentence-word";
                word.dataset.tokenIndex = "1";
                word.dataset.surfaceWord = "Walt";
                word.dataset.contextSentence = "Hallo Walt.";
                word.textContent = "Walt";
                sentenceCard.append(word);

                const speechControlPanel = new HTMLElement("div");
                const apiCalls = [];
                const state = {
                  vocab: {
                    mode: "vocab",
                    meaningDrafts: new Map(),
                    word: "walt",
                    surfaceWord: "Walt",
                    tokenIndex: "1",
                    context: "Hallo Walt.",
                    contextHidden: false,
                    savingCard: false,
                    saveState: "",
                    transcriptCorrection: {
                      editing: false,
                      saving: false,
                      value: "",
                      status: "",
                      error: false,
                    },
                    meaning: {
                      asking: false,
                      saving: false,
                      viewMode: "edit",
                      draftMarkdown: "",
                      status: "",
                      error: false,
                    },
                  },
                };

                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers({
                    tokenizePracticeGerman(text) {
                      const segments = [];
                      let wordIndex = 0;
                      for (const match of String(text || "").matchAll(/\\s+|[\\p{L}\\p{N}]+|[^\\s\\p{L}\\p{N}]+/gu)) {
                        const textValue = match[0];
                        const isWhitespace = /^\\s+$/u.test(textValue);
                        const isWord = /[\\p{L}\\p{N}]/u.test(textValue);
                        segments.push({
                          kind: isWhitespace ? "whitespace" : (isWord ? "word" : "punctuation"),
                          text: textValue,
                          start: match.index,
                          end: match.index + textValue.length,
                          wordIndex: isWord ? wordIndex : null,
                        });
                        if (isWord) {
                          wordIndex += 1;
                        }
                      }
                      return { segments };
                    },
                  }),
                  refs: {
                    sentenceCard,
                    speechControlPanel,
                  },
                  callbacks: {
                    applyUpdatedSavedItem() {
                      word.remove();
                    },
                    clearVocabSaveState() {},
                    currentLine() {
                      return {
                        id: 1,
                        german: "Hallo Walt.",
                        speech_source_lines: [
                          { id: 1, german: "Hallo Walt." },
                        ],
                      };
                    },
                    currentPracticeSourceItem() {
                      return {
                        slug: "yt-demo",
                        source: "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                      };
                    },
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState() {
                      return {
                        asking: false,
                        saving: false,
                        viewMode: "edit",
                        draftMarkdown: "",
                        status: "",
                        error: false,
                      };
                    },
                    getApi() {
                      return {
                        async updateLibraryTranscriptWord(payload) {
                          apiCalls.push(payload);
                          return {};
                        },
                      };
                    },
                    normalizePracticeLineNote(value) {
                      return String(value || "").trim();
                    },
                    normalizeVocabWord(value) {
                      return String(value || "").trim().toLowerCase();
                    },
                    practiceItemIsYouTubeSource(item) {
                      return String(item?.source || "").includes("youtube.com/watch");
                    },
                    renderContextPanel() {
                      controller.renderSpeechMeaningPanel();
                    },
                    renderMarkdownPreview(container, markdown) {
                      container.textContent = markdown;
                    },
                    saveVocabBookmarkIcon() {
                      return "bookmark";
                    },
                    syncSelectedSentenceWord() {},
                  },
                  windowRef,
                });

                controller.renderSpeechMeaningPanel();
                const correctionButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                correctionButton.listeners.click();
                const input = speechControlPanel.querySelector("input");
                const initialValue = input.value;
                input.value = "";
                input.listeners.input();
                const saveButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                saveButton.listeners.click();
                await new Promise((resolve) => setTimeout(resolve, 0));

                console.log(JSON.stringify({
                  initialValue,
                  apiCalls,
                  word: state.vocab.word,
                  surfaceWord: state.vocab.surfaceWord,
                  tokenIndex: state.vocab.tokenIndex,
                  context: state.vocab.context,
                  contextHidden: state.vocab.contextHidden,
                }));
            """
        )

        self.assertEqual(result["initialValue"], "Walt.")
        self.assertEqual(result["apiCalls"][0]["replacement"], "")
        self.assertEqual(result["word"], "")
        self.assertEqual(result["surfaceWord"], "")
        self.assertEqual(result["tokenIndex"], "")
        self.assertEqual(result["context"], "")
        self.assertFalse(result["contextHidden"])


if __name__ == "__main__":
    unittest.main()

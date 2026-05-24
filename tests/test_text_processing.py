import unittest

from sprechly import text_processing


class TextProcessingTests(unittest.TestCase):
    def test_split_sentences_handles_ordered_list_intro(self):
        text = "Plan: 1. Ich lese laut.\n2. Ich wiederhole den Satz."

        self.assertEqual(
            text_processing.split_sentences(text),
            ["Plan:", "Ich lese laut.", "Ich wiederhole den Satz."],
        )

    def test_parse_conversation_turns_assigns_stable_speaker_slots(self):
        parsed = text_processing.parse_conversation_turns(
            "Anna: Guten Morgen.\nBen: Hallo Anna.\nAnna: Wie geht es dir?"
        )

        self.assertEqual(parsed["speakers"], ["Anna", "Ben"])
        self.assertEqual(
            parsed["turns"],
            [
                {"german": "Guten Morgen.", "speaker_slot": 0},
                {"german": "Hallo Anna.", "speaker_slot": 1},
                {"german": "Wie geht es dir?", "speaker_slot": 0},
            ],
        )

    def test_parse_conversation_turns_rejects_lowercase_speaker_names(self):
        with self.assertRaisesRegex(ValueError, "speaker name that starts with a capital letter"):
            text_processing.parse_conversation_turns(
                "zara: Guten Morgen.\nben: Hallo Zara."
            )

    def test_parse_conversation_turns_rejects_lowercase_speaker_line_before_valid_speakers(self):
        with self.assertRaisesRegex(ValueError, "Conversation line 1 must use a speaker name"):
            text_processing.parse_conversation_turns(
                "anna: Hallo.\nBen: Hi.\nClara: Abend."
            )

    def test_parse_conversation_turns_keeps_narrated_time_prefixes(self):
        parsed = text_processing.parse_conversation_turns(
            "Morgens um 8:00 Uhr treffen sie sich.\n"
            "Anna: Hallo.\n"
            "Ben: Hi."
        )

        self.assertEqual(parsed["speakers"], ["Anna", "Ben"])
        self.assertEqual(
            parsed["turns"],
            [
                {"german": "Morgens um 8:00 Uhr treffen sie sich."},
                {"german": "Hallo.", "speaker_slot": 0},
                {"german": "Hi.", "speaker_slot": 1},
            ],
        )

    def test_parse_conversation_turns_keeps_source_url_prefixes_as_narration(self):
        parsed = text_processing.parse_conversation_turns(
            "Quelle: https://example.com/dialog\n"
            "Anna: Hallo.\n"
            "Ben: Hi."
        )

        self.assertEqual(parsed["speakers"], ["Anna", "Ben"])
        self.assertEqual(
            parsed["turns"],
            [
                {"german": "Quelle: https://example.com/dialog"},
                {"german": "Hallo.", "speaker_slot": 0},
                {"german": "Hi.", "speaker_slot": 1},
            ],
        )

    def test_parse_conversation_turns_keeps_url_lines_as_narration(self):
        parsed = text_processing.parse_conversation_turns(
            "https://example.com/dialog: weitere Infos\n"
            "Anna: Hallo.\n"
            "Ben: Hi."
        )

        self.assertEqual(parsed["speakers"], ["Anna", "Ben"])
        self.assertEqual(
            parsed["turns"],
            [
                {"german": "https://example.com/dialog: weitere Infos"},
                {"german": "Hallo.", "speaker_slot": 0},
                {"german": "Hi.", "speaker_slot": 1},
            ],
        )

    def test_parse_conversation_turns_keeps_headings_as_narration(self):
        parsed = text_processing.parse_conversation_turns(
            "Kapitel Eins: Im Park\n"
            "Anna: Hallo.\n"
            "Ben: Hi."
        )

        self.assertEqual(parsed["speakers"], ["Anna", "Ben"])
        self.assertEqual(
            parsed["turns"],
            [
                {"german": "Kapitel Eins: Im Park"},
                {"german": "Hallo.", "speaker_slot": 0},
                {"german": "Hi.", "speaker_slot": 1},
            ],
        )

    def test_parse_conversation_turns_keeps_german_sentence_prefixes_as_narration(self):
        parsed = text_processing.parse_conversation_turns(
            "Wichtig: Bitte hoer gut zu.\n"
            "Anna: Hallo.\n"
            "Ben: Hi."
        )

        self.assertEqual(parsed["speakers"], ["Anna", "Ben"])
        self.assertEqual(
            parsed["turns"],
            [
                {"german": "Wichtig: Bitte hoer gut zu."},
                {"german": "Hallo.", "speaker_slot": 0},
                {"german": "Hi.", "speaker_slot": 1},
            ],
        )

    def test_parse_conversation_turns_supports_narration_and_multiple_speakers(self):
        parsed = text_processing.parse_conversation_turns(
            "Harry and Sara met in the park.\n"
            "Harry: Hi Sara.\n"
            "Sara: Hello Harry.\n"
            "Ron: Guten Abend."
        )

        self.assertEqual(parsed["speakers"], ["Harry", "Sara", "Ron"])
        self.assertEqual(
            parsed["turns"],
            [
                {"german": "Harry and Sara met in the park."},
                {"german": "Hi Sara.", "speaker_slot": 0},
                {"german": "Hello Harry.", "speaker_slot": 1},
                {"german": "Guten Abend.", "speaker_slot": 2},
            ],
        )

    def test_parse_conversation_turns_keeps_inline_unprefixed_lines_as_narration(self):
        parsed = text_processing.parse_conversation_turns(
            "Anna: Hallo.\n"
            "Die Sonne ging auf.\n"
            "Ben: Guten Morgen."
        )

        self.assertEqual(
            parsed["turns"],
            [
                {"german": "Hallo.", "speaker_slot": 0},
                {"german": "Die Sonne ging auf."},
                {"german": "Guten Morgen.", "speaker_slot": 1},
            ],
        )

    def test_parse_conversation_turns_accepts_header_turn_after_inline_turn(self):
        parsed = text_processing.parse_conversation_turns(
            "Anna: Hallo.\n"
            "Ben:\n"
            "Guten Morgen.\n"
            "Wie geht es dir?"
        )

        self.assertEqual(parsed["speakers"], ["Anna", "Ben"])
        self.assertEqual(
            parsed["turns"],
            [
                {"german": "Hallo.", "speaker_slot": 0},
                {"german": "Guten Morgen.\nWie geht es dir?", "speaker_slot": 1},
            ],
        )

    def test_parse_conversation_turns_accepts_speaker_header_blocks(self):
        parsed = text_processing.parse_conversation_turns(
            "Philipp:\n"
            "Guten Tag.\n\n"
            "Manav:\n"
            "Guten Tag, Philipp.\n\n"
            "Philipp:\n"
            "Sehr gut.\n\n"
            "Wie geht es Ihnen?\n\n"
            "Manav:\n"
            "Sehr gut, danke.\n\n"
            "Ciao."
        )

        self.assertEqual(parsed["speakers"], ["Philipp", "Manav"])
        self.assertEqual(
            parsed["turns"],
            [
                {"german": "Guten Tag.", "speaker_slot": 0},
                {"german": "Guten Tag, Philipp.", "speaker_slot": 1},
                {"german": "Sehr gut.\n\nWie geht es Ihnen?", "speaker_slot": 0},
                {"german": "Sehr gut, danke.\n\nCiao.", "speaker_slot": 1},
            ],
        )

    def test_parse_conversation_turns_keeps_body_colons_inside_current_turn(self):
        parsed = text_processing.parse_conversation_turns(
            "Anna:\n"
            "Ich arbeite an mehreren Bereichen: Planung, Simulation und Tests.\n\n"
            "Ben:\n"
            "Danke fuer die Erklaerung."
        )

        self.assertEqual(parsed["speakers"], ["Anna", "Ben"])
        self.assertEqual(
            parsed["turns"],
            [
                {
                    "german": "Ich arbeite an mehreren Bereichen: Planung, Simulation und Tests.",
                    "speaker_slot": 0,
                },
                {"german": "Danke fuer die Erklaerung.", "speaker_slot": 1},
            ],
        )

    def test_parse_conversation_turns_keeps_capitalized_body_labels_in_header_blocks(self):
        parsed = text_processing.parse_conversation_turns(
            "Anna:\n"
            "Hinweis: Bitte langsam sprechen.\n\n"
            "Ben:\n"
            "Okay."
        )

        self.assertEqual(parsed["speakers"], ["Anna", "Ben"])
        self.assertEqual(
            parsed["turns"],
            [
                {"german": "Hinweis: Bitte langsam sprechen.", "speaker_slot": 0},
                {"german": "Okay.", "speaker_slot": 1},
            ],
        )

    def test_slugify_title_falls_back_for_empty_title(self):
        self.assertEqual(text_processing.slugify_title(" Morgen in Berlin! "), "morgen-in-berlin")
        self.assertEqual(text_processing.slugify_title(""), "practice")

    def test_normalize_translation_text_joins_array_values(self):
        self.assertEqual(
            text_processing.normalize_translation_text([
                "The suitcase is new.",
                "I am taking the suitcase.",
            ]),
            "The suitcase is new. I am taking the suitcase.",
        )

    def test_normalize_translation_text_repairs_stringified_python_list(self):
        self.assertEqual(
            text_processing.normalize_translation_text(
                "['The suitcase is new.', 'I am taking the suitcase.']"
            ),
            "The suitcase is new. I am taking the suitcase.",
        )


if __name__ == "__main__":
    unittest.main()

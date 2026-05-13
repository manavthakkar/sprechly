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

import unittest

from sprechly import grammar


class GrammarModuleTests(unittest.TestCase):
    def test_tokenizes_german_text_for_dictionary_lookup(self):
        sentence = "Der Hund schläft um 12:30."

        self.assertEqual(
            grammar.tokenize_grammar_line(sentence),
            ["Der", "Hund", "schläft", "um", "12:30", "."],
        )

    def test_identifies_word_tokens_for_dictionary_lookup(self):
        self.assertTrue(grammar.is_grammar_word_token("Schattentechnik"))
        self.assertTrue(grammar.is_grammar_word_token("E-Mail"))
        self.assertFalse(grammar.is_grammar_word_token("12:30"))
        self.assertFalse(grammar.is_grammar_word_token("."))


if __name__ == "__main__":
    unittest.main()

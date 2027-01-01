import unittest

from sprechly.speech_compare import comparable_words, compare_speech, missed_words


class SpeechCompareTests(unittest.TestCase):
    def test_different_words_are_reported_with_their_punctuation(self):
        self.assertEqual(
            missed_words("Am Samstag koche ich eine grosse Suppe.", "Am Samstag koche ich eine kleine Suppe."),
            ["grosse"],
        )
        self.assertEqual(missed_words("Kommst du mit, Lena?", "Kommst du mit?"), ["Lena?"])
        self.assertEqual(missed_words("Ich trinke Tee.", ""), ["Ich", "trinke", "Tee."])
        self.assertEqual([word["text"] for word in compare_speech("Ja – gern!", "ja gern")], ["Ja", "–", "gern!"])
        self.assertTrue(all(word["understood"] for word in compare_speech("Ja – gern!", "ja gern")))

    def test_the_same_sentence_in_another_spelling_is_understood(self):
        for expected, heard in (
            ("Die Strasse ist gross.", "Die Straße ist groß."),
            ("Der Zoo-Besuch war schön.", "Der Zoobesuch war schön."),
            ("Der Zoobesuch war schön.", "der Zoo Besuch war schön"),
            ("Ich fahre mit dem E-Bike.", "Ich fahre mit dem Ebike"),
            ("Ich möchte ein Fünf-Minuten-Ei.", "Ich möchte ein Fünfminutenei."),
            ("Unsere zwölfjährige Katze schläft.", "Unsere 12-jährige Katze schläft."),
            ("Unser 1-jähriger Hund bellt.", "Unser einjähriger Hund bellt."),
            ("Ich war zweimal im Zoo.", "Ich war 2 Mal im Zoo."),
            ("Der Bus kommt um sieben Uhr.", "Der Bus kommt um 7 Uhr."),
            ("Der Zug fährt um 7:30 Uhr ab.", "Der Zug fährt um sieben Uhr dreißig ab."),
            ("Der Zug fährt um 7:30 Uhr ab.", "Der Zug fährt um 7.30 Uhr ab."),
            ("Das kostet 15 % mehr.", "Das kostet fünfzehn Prozent mehr."),
            ("Das kostet fünfzehn Prozent mehr.", "Das kostet 15% mehr."),
            ("Das kostet 2,5 Franken.", "Das kostet zwei Komma fünf Franken."),
            ("Hier wohnen 10'000 Leute.", "Hier wohnen zehntausend Leute."),
            ("Hier wohnen 10.000 Leute.", "Hier wohnen zehntausend Leute."),
            ("Ich bin 1995 geboren.", "Ich bin neunzehnhundertfünfundneunzig geboren."),
            ("Das war zweitausendvierundzwanzig.", "Das war 2024."),
            ("Das war 2024.", "Das war zwanzig vierundzwanzig."),
            ("Am 3. Mai habe ich frei.", "Am dritten Mai habe ich frei."),
            ("Heute ist der einundzwanzigste.", "Heute ist der 21."),
            ("Ich mag Obst, z. B. Äpfel.", "Ich mag Obst, zum Beispiel Äpfel."),
            ("Ich mag Obst, zum Beispiel Äpfel.", "Ich mag Obst, z.B. Äpfel."),
            ("Das heisst, wir gehen.", "d. h. wir gehen"),
            ("Ich koche heute.", "Ich koch' heute."),
            ("Ich nehme eine Suppe.", "Ich nehme 1 Suppe."),
            ("Im Café gibt es Brot.", "Im Cafe gibt es Brot."),
            ("Er wiegt 80 kg.", "Er wiegt achtzig Kilogramm."),
            ("Ich nehme einen Bund Karotten.", "Ich nehme einen bunt Karotten."),
        ):
            with self.subTest(expected=expected, heard=heard):
                self.assertEqual(missed_words(expected, heard), [])

    def test_small_grammar_differences_stay_visible(self):
        self.assertEqual(missed_words("Ich esse eine Suppe.", "Ich esse ein Suppe."), ["eine"])
        self.assertEqual(missed_words("Ich habe einen Hund.", "Ich habe eine Hund."), ["einen"])
        self.assertEqual(missed_words("Der Bus kommt um sieben Uhr.", "Der Bus kommt um acht Uhr."), ["sieben"])
        self.assertEqual(missed_words("Unsere zwölfjährige Katze schläft.", "Unsere 11-jährige Katze schläft."), ["zwölfjährige"])
        self.assertEqual(missed_words("Er hat Räder und Hunde.", "Er hat Räte und Hunte."), ["Räder", "Hunde."])

    def test_extra_and_repeated_words_do_not_hide_understood_ones(self):
        self.assertEqual(missed_words("Ich gehe nach Hause.", "Ich äh ich gehe nach nach Hause."), [])
        self.assertEqual(missed_words("Ich gehe jetzt nach Hause.", "Ich gehe nach Hause jetzt."), ["jetzt"])

    def test_words_keep_the_place_of_the_written_word(self):
        self.assertEqual(comparable_words("Um 7:30 Uhr, z. B."), [
            (0, "um"), (1, "7"), (2, "uhr"), (2, "30"), (3, "zum"), (4, "beispiel"),
        ])
        self.assertEqual([word["understood"] for word in compare_speech("Um 7:30 Uhr los", "um 7 Uhr los")],
                         [True, True, False, True])


if __name__ == "__main__":
    unittest.main()

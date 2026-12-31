import time
import unittest

from sprechly.german_numbers import number_word, ordinal_stem
from sprechly.spoken_text import pronounceable, spoken_parts, standard_spelling, written_out


class SpokenTextTests(unittest.TestCase):
    def check(self, function, pairs):
        for written, spoken in pairs:
            with self.subTest(written=written):
                self.assertEqual(function(written), spoken)

    def test_number_words(self):
        self.check(number_word, (
            (0, "null"), (1, "eins"), (16, "sechzehn"), (21, "einundzwanzig"), (100, "hundert"),
            (101, "hunderteins"), (250, "zweihundertfünfzig"), (1100, "elfhundert"),
            (1974, "neunzehnhundertvierundsiebzig"), (2026, "zweitausendsechsundzwanzig"), (21_000, "einundzwanzigtausend"),
            (1_000_000, "eine Million"), (2_500_000, "zwei Millionen fünfhunderttausend"),
        ))
        self.check(ordinal_stem, (
            (1, "erst"), (3, "dritt"), (7, "siebt"), (8, "acht"), (12, "zwölft"), (20, "zwanzigst"), (101, "hunderterst"),
        ))

    def test_numbers_units_and_money_are_written_out(self):
        self.check(written_out, (
            ("Der Kurs kostet 85 Franken.", "Der Kurs kostet fünfundachtzig Franken."),
            ("Die Karte kostet Fr. 12.50, für Kinder Fr. 6.–.",
             "Die Karte kostet zwölf Franken fünfzig, für Kinder sechs Franken."),
            ("Das macht CHF 2'500 oder 3.20 €.", "Das macht zweitausendfünfhundert Franken oder drei Euro zwanzig."),
            ("Hier wohnen 12 500 Leute.", "Hier wohnen zwölftausendfünfhundert Leute."),
            ("Ich brauche 1,5 l Milch und 250 g Mehl.",
             "Ich brauche eins komma fünf Liter Milch und zweihundertfünfzig Gramm Mehl."),
            ("Heute sind es -5 °C, 40 % Schnee.", "Heute sind es minus fünf Grad, vierzig Prozent Schnee."),
            ("Ruf an: 079 555 12 34.", "Ruf an: null sieben neun fünfhundertfünfundfünfzig zwölf vierunddreissig."),
            ("Mein Niveau ist B2.", "Mein Niveau ist B zwei."), ("Es steht 3:1.", "Es steht drei zu eins."),
            ("1 Katze, 1 Hund, 1 h.", "eine Katze, ein Hund, eine Stunde."),
        ))

    def test_times_and_dates_are_written_out(self):
        self.check(written_out, (
            ("Der Zug fährt um 7:42 Uhr.", "Der Zug fährt um sieben Uhr zweiundvierzig."),
            ("Von 14.30 bis 16 Uhr.", "Von vierzehn Uhr dreissig bis sechzehn Uhr."),
            ("Offen 8 – 12 Uhr.", "Offen acht bis zwölf Uhr."),
            ("Am 3. Mai um 9:00 Uhr.", "Am dritten Mai um neun Uhr."),
            ("Am 21.10. oder 5.3.2026.",
             "Am einundzwanzigsten zehnten oder fünften dritten zweitausendsechsundzwanzig."),
        ))

    def test_a_number_with_a_dot_is_an_ordinal_only_where_one_fits(self):
        self.check(written_out, (
            ("Heute ist der 21. Wir feiern.", "Heute ist der einundzwanzigste. Wir feiern."),
            ("Sie ist 21. Kommst du?", "Sie ist einundzwanzig. Kommst du?"),
            ("Das ist die 2. Frage, im 2. oder 3. Stock.", "Das ist die zweite Frage, im zweiten oder dritten Stock."),
            ("Mein 2. Versuch.", "Mein zweiter Versuch."), ("In der 3. Klasse.", "In der dritten Klasse."),
            ("Im 1., 2.  und 3. Stock.", "Im ersten, zweiten und dritten Stock."),
        ))

    def test_a_long_list_of_numbers_takes_no_time(self):
        begun = time.perf_counter()
        written_out("1.  " * 23 + "Hund am 3. Mai.")
        self.assertLess(time.perf_counter() - begun, 1)

    def test_abbreviations_are_written_out_and_can_end_a_sentence(self):
        self.check(written_out, (
            ("Ich mag Obst, z. B. Äpfel, d.h. viel.", "Ich mag Obst, zum Beispiel Äpfel, das heisst viel."),
            ("Fr. Keller und Dr. Meier (die Ärztin) kommen.",
             "Frau Keller und Doktor Meier, die Ärztin, kommen."),
            ("Bahnhofstr. 5 in St. Gallen", "Bahnhofstrasse fünf in Sankt Gallen"),
            ("Brot & Käse", "Brot und Käse"),
        ))
        self.assertEqual(spoken_parts("Wir kaufen Äpfel, Birnen usw. Magst du etwas davon?"),
                         ["Wir kaufen Äpfel, Birnen und so weiter.", "Magst du etwas davon?"])

    def test_a_very_short_sentence_joins_its_neighbour(self):
        self.check(spoken_parts, (
            ("Ja. Ich komme gern mit euch.", ["Ja. Ich komme gern mit euch."]),
            ("Ich komme gern mit euch. Und du?", ["Ich komme gern mit euch. Und du?"]),
            ("Heute regnet es den ganzen Tag. Wir bleiben lieber zu Hause.",
             ["Heute regnet es den ganzen Tag.", "Wir bleiben lieber zu Hause."]),
            ("Genau.", ["Genau."]), ("Ja. Genau.", ["Ja.", "Genau."]),
            ("«Na und?», sagte sie.", ["Na und? sagte sie."]),
            ("…", []), ("?!", []), ("🙂", []), ("", []),
        ))

    def test_swiss_words_get_their_standard_spelling(self):
        for word in (
            "Straße", "Straßenbahn", "Hauptstraße", "groß", "größer", "Größe", "Großmutter", "heißt", "heiß", "weiß",
            "weißt", "draußen", "außerdem", "äußern", "Fuß", "Füße", "Fußball", "Gruß", "Grüße", "süß", "Süßigkeiten",
            "Spaß", "fleißig", "beißen", "reißen", "schließen", "schließlich", "gießen", "genießen", "fließen",
            "fließend", "ließ", "hieß", "stieß", "stoßen", "bloß", "Maß", "Maßnahme", "regelmäßig", "mäßig", "gemäß",
            "dreißig", "Strauß", "Soße", "Kloß", "Gefäß", "ich aß", "wir aßen", "er saß", "sie saßen", "vergaß",
            "einigermaßen", "gewissermaßen", "Schweiß", "Geldbuße", "eine Buße", "Bußgeld", "das Floß", "auf dem Schoß",
        ):
            with self.subTest(word=word):
                self.assertEqual(standard_spelling(word.replace("ß", "ss")), word)

    def test_real_ss_words_stay(self):
        for word in (
            "Masse", "Massen", "massiv", "Massage", "Busse", "Bussen", "Wasser", "essen", "gegessen", "lassen", "lässt",
            "müssen", "muss", "wissen", "gewusst", "dass", "Klasse", "Kasse", "Schluss", "Fluss", "Flüsse", "Kuss",
            "nass", "Pass", "Reisepass", "Schloss", "Schlüssel", "besser", "Interesse", "Adresse", "Professor", "Messer",
            "interessant", "Presse", "passieren", "verpassen", "Wissenschaft", "Gewissen", "hassen", "Tasse", "Terrasse",
            "Kissen", "Kompromiss", "Grossist", "es floss", "das Ass", "Insassen", "Tagespass", "Weissagung",
            "Kassel", "Hessen", "russisch", "Russland", "bisschen", "Riss", "gerissen", "gebissen", "geschlossen",
            "Fussel", "Passage", "Fitness", "Business", "Stress", "Boss", "Prozess", "Kongress",
        ):
            with self.subTest(word=word):
                self.assertEqual(standard_spelling(word), word)

    def test_words_the_voice_misreads_get_a_spelling_it_understands(self):
        self.check(pronounceable, (
            ("Der Bus ist voll.", "Der Bus ist foll."), ("Vier Leute", "fier Leute"), ("vierzehn", "vierzehn"),
            ("Jemand wohnt in der Strasse.", "jehmand wohnt in der Straße."),
            ("Ich schlafe auf dem Boot.", "Ich schlahfe auf dem Boht."), ("Tee im Theater", "Teh im Teahter"),
            ("Teenager schlafen lange.", "Teenager schlafen lange."),
        ))


if __name__ == "__main__":
    unittest.main()

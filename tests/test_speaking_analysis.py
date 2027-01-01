import re
import unittest

from sprechly import speaking_analysis as analysis

TALK = """Guten Tag. In meinem Vortrag geht es um das Thema Brot selber backen. Es gibt verschiedene Möglichkeiten. Man
kann einen Teig mit Hefe machen, oder man nimmt Sauerteig. Ein grosser Vorteil ist, dass man genau weiss, was im Brot
ist. Ein Nachteil ist die Arbeit. Man muss kneten, warten und danach die Küche putzen. Im Vergleich zum Bäcker ist das
eigene Brot günstiger. Zum Beispiel backt meine Schwester jeden Samstag mit ihren Kindern. Die Kinder kneten den Teig und
lernen dabei, woher das Essen kommt. Meiner Meinung nach lohnt sich das Backen vor allem am Wochenende. Zusammenfassend
kann man sagen, dass selber backen mehr Arbeit macht, aber besser schmeckt. Vielen Dank fürs Zuhören."""
DETOUR = """Letztes Jahr war ich in den Bergen. Wir sind mit dem Zug gefahren und dann drei Stunden gewandert. Das Wetter
war schlecht, es hat geregnet, und meine Schuhe waren ganz nass. Am Abend haben wir im Hotel Karten gespielt, und mein
Freund hat fast immer gewonnen. Am nächsten Morgen schien die Sonne wieder, und wir haben viele Fotos gemacht. Auf dem
Rückweg haben wir noch einen kleinen See besucht und sind dort geschwommen."""
POINTS = ["Hefe oder Sauerteig", "Kinder helfen beim Kneten", "billiger als beim Bäcker"]


def spoken(text, words_per_minute=90):
    step = 60 / words_per_minute
    return [{"word": word, "start": round(index * step, 2), "end": round((index + 0.8) * step, 2)}
            for index, word in enumerate(text.split())]


def recording(text, **changes):
    words = spoken(text)
    return {"mode": "talk", "title": "Brot selber backen", "points": POINTS, "turns": [], "words": words,
            "duration_seconds": words[-1]["end"] if words else 5, **changes}


class SpeakingAnalysisTests(unittest.TestCase):
    def test_stems_join_forms_and_compounds_of_a_word(self):
        for first, second in (("Brot", "Brote"), ("backen", "gebacken"), ("Haus", "Häuser"), ("Kind", "Kindern"),
                              ("kneten", "geknetet"), ("Strasse", "Straßen")):
            with self.subTest(first=first):
                self.assertEqual(analysis.stem(first), analysis.stem(second))
        self.assertTrue(analysis.related(analysis.stem("Sauerteig"), analysis.stem("Teig")))
        for first, second in (("Zeit", "Zeitung"), ("Auto", "Autor"), ("Brot", "Boot"), ("Tee", "Teer")):
            with self.subTest(first=first):
                self.assertFalse(analysis.related(analysis.stem(first), analysis.stem(second)))

    def test_a_talk_with_every_part_and_its_numbers(self):
        result = analysis.evaluate(recording(TALK))
        self.assertEqual([part["part"] for part in result["structure"] if part["found"]], [
            "introduction", "options", "advantage", "disadvantage", "comparison", "example", "opinion", "conclusion",
        ])
        example = next(part for part in result["structure"] if part["part"] == "example")
        self.assertEqual(example["phrase"], "Zum Beispiel")
        self.assertGreater(example["start"], 40)
        self.assertEqual(result["word_count"], len(TALK.split()))
        self.assertEqual(result["words_per_minute"], 90)
        self.assertEqual(result["sentences"][0]["text"], "Guten Tag.")

    def test_missing_parts_and_parts_in_the_wrong_place(self):
        plain = "Mein Garten ist klein. " + "Dort wachsen Tomaten und Bohnen. " * 40
        found = {part["part"] for part in analysis.structure(spoken(plain), "talk") if part["found"]}
        self.assertEqual(found, set())
        # The closing words count only at the end, the opening ones only at the start.
        swapped = "Zusammenfassend ist alles gesagt. " + plain + "In meinem Vortrag geht es um Tomaten."
        found = {part["part"] for part in analysis.structure(spoken(swapped), "talk") if part["found"]}
        self.assertEqual(found, set())

    def test_the_example_for_a_missing_part_would_be_found(self):
        for mode, count in (("talk", 8), ("discussion", 6)):
            missing = analysis.structure(spoken("Hallo."), mode)
            self.assertEqual(len(missing), count)
            for part in missing:
                with self.subTest(mode=mode, part=part["part"]):
                    self.assertFalse(part["found"])
                    found = {entry["part"] for entry in analysis.structure(spoken(part["example"]), mode) if entry["found"]}
                    self.assertIn(part["part"], found)

    def test_own_points_are_found_by_their_words(self):
        points = analysis.evaluate(recording(TALK))["points"]
        self.assertEqual([point["found"] for point in points], [True, True, False])
        self.assertEqual(points[1]["words"], ["kneten", "Kindern"])
        # "Guten Tag" is no good taste, and the time is up to the learner.
        points = analysis.points_mentioned(spoken("Guten Tag. Ich habe keine Zeit."), ["guter Geschmack", "Zeit"], "Brot")
        self.assertEqual([point["found"] for point in points], [False, False])
        points = analysis.evaluate(recording(TALK))["points"]
        # "backt" belongs to the title, so it does not prove that the baker came up.
        self.assertEqual((points[2]["words"], points[2]["start"]), ([], None))

    def test_a_long_detour_is_shown_with_its_time_and_text(self):
        self.assertEqual(analysis.evaluate(recording(TALK))["topic"]["gaps"], [])
        start, end = TALK.split("Im Vergleich")
        topic = analysis.evaluate(recording(f"{start}{DETOUR} Im Vergleich{end}"))["topic"]
        self.assertEqual(len(topic["gaps"]), 1)
        gap = topic["gaps"][0]
        # It starts and ends with a whole sentence, so it can be read on its own.
        self.assertTrue(gap["text"].startswith("Letztes Jahr war ich in den Bergen."), gap["text"])
        self.assertTrue(gap["text"].endswith("sind dort geschwommen."), gap["text"])
        self.assertEqual(gap["start"], round(len(start.split()) * 60 / 90, 1))
        # Without full stops the whole stretch is shown.
        plain = re.sub(r"[.,]", "", f"{start}{DETOUR} Im Vergleich{end}")
        self.assertIn("Letztes Jahr", analysis.evaluate(recording(plain))["topic"]["gaps"][0]["text"])
        # The end of a talk can lose the topic too.
        self.assertEqual(len(analysis.evaluate(recording(f"{TALK} {DETOUR}"))["topic"]["gaps"]), 1)

    def test_too_few_topic_words_give_no_verdict(self):
        result = analysis.evaluate(recording(DETOUR, title="Brot", points=[]))
        self.assertEqual(result["topic"], {"checked": False, "hits": [], "gaps": []})
        self.assertEqual(result["points"], [])

    def test_repeated_words_leave_out_the_topic_and_small_words(self):
        text = "Also das Brot ist gut. " * 5 + "Der Ofen ist heiss, und die Öfen sind alt. " * 3
        self.assertEqual(analysis.repeated_words(spoken(text), "Brot backen"), [
            {"word": "Ofen", "count": 6}, {"word": "also", "count": 5}, {"word": "gut", "count": 5},
        ])

    def test_answers_of_a_discussion_belong_to_their_argument(self):
        words = spoken("Ich finde das gut, weil man mehr vom Tag hat. Nein. Zusammenfassend bin ich dafür.", 60)
        result = analysis.evaluate(recording("x", mode="discussion", title="Soll man am Sonntag früh aufstehen?",
                                             points=["Am Sonntag will man ausschlafen."], words=words, duration_seconds=16,
                                             turns=[{"prompt": "Soll man am Sonntag früh aufstehen?", "start": 0},
                                                    {"prompt": "Am Sonntag will man ausschlafen.", "start": 10},
                                                    {"prompt": "Fass zusammen.", "start": 11}]))
        self.assertEqual([(answer["words"], answer["short"]) for answer in result["answers"]],
                         [(10, False), (1, True), (4, True)])
        self.assertEqual(result["answers"][1]["sentences"][0]["text"], "Nein.")
        self.assertEqual({part["part"] for part in result["structure"] if part["found"]},
                         {"opinion", "reason", "conclusion"})

    def test_an_empty_recording_is_no_problem(self):
        result = analysis.evaluate(recording("", words=[]))
        self.assertEqual((result["word_count"], result["structure"], result["topic"]["checked"]), (0, [], False))

    def test_the_request_for_an_ai_holds_topic_points_and_text(self):
        prompt = analysis.feedback_prompt(recording(TALK))
        for part in ("Thema: Brot selber backen", "- Hefe oder Sauerteig", "### Grammatik", "Vielen Dank fürs Zuhören."):
            self.assertIn(part, prompt)
        self.assertNotIn("ß", prompt)
        talk = recording("Ja, das stimmt.", mode="discussion", title="Soll man früh aufstehen?", points=[],
                         turns=[{"prompt": "Schlafen ist gesund.", "start": 0}, {"prompt": "Und jetzt?", "start": 90}])
        prompt = analysis.feedback_prompt(talk)
        self.assertIn("Gegenseite: Schlafen ist gesund.\nIch: Ja, das stimmt.", prompt)
        self.assertIn("Gegenseite: Und jetzt?\nIch: (keine Antwort)", prompt)


if __name__ == "__main__":
    unittest.main()

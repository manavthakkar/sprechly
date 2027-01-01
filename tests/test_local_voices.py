import io
import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

import server
from sprechly import local_voices
from sprechly.speech_engine import SpeechEngineError

WOMAN, MAN, *_OTHERS = local_voices.SUPERTONIC_VOICES
NEXT = f" {local_voices.NEXT_SENTENCE}"
SPEAKERS = [speaker for speaker, _speed in local_voices.SUPERTONIC_VOICES.values()]


class FakeEngine:
    """Speaks each attempt as its own number. `heard` holds what the recogniser understands, attempt by attempt."""

    def __init__(self, *heard):
        self.heard = list(heard)
        self.requests = []

    def request(self, request, audio=b""):
        self.requests.append(request)
        heard = self.heard.pop(0) if self.heard else request["text"].removesuffix(NEXT)
        if isinstance(heard, Exception):
            raise heard
        words = {"words": [{"word": word, "start": 0, "end": 1} for word in heard.split()]} if request["check"] else {}
        return {"rate": 1000, **words}, bytes([len(self.requests), 0]) * 10


def frames(audio):
    with wave.open(io.BytesIO(audio)) as file:
        return file.getframerate(), file.readframes(file.getnframes())


class SpeakTests(unittest.TestCase):
    def speak(self, text, *heard, check=True, voice=WOMAN):
        self.engine = FakeEngine(*heard)
        audio = local_voices.speak(self.engine, text, voice, folder="voices", check={"folder": "x"} if check else None)
        return frames(audio)

    def test_a_sentence_is_prepared_for_the_voice_but_compared_as_written(self):
        with mock.patch.dict(local_voices.SUPERTONIC_VOICES, {MAN: (5, 0.9)}):
            rate, sound = self.speak("Die Strasse ist 3 km lang.", "Die Straße ist drei Kilometer lang.", voice=MAN)
        self.assertEqual((rate, sound), (1000, b"\x01\x00" * 10))
        self.assertEqual(self.engine.requests, [{
            "task": "speak", "folder": "voices", "speaker": 5, "speed": 0.9,
            "text": "Die Straße ist drei Kilometer lang.", "check": {"folder": "x"},
        }])

    def test_a_misunderstood_sentence_is_said_again_and_the_best_attempt_stays(self):
        text = "Ich trinke heute Abend Saft."
        for heard, attempts, kept in (
            (["Ich trinke heute Abend", "Ich trinke heute Abend Saft"], 2, 2),
            (["Ich Saft", "Ich trinke heute Saft", "Ich trinke Saft", "Ich trinke heute Abend Saft"], 3, 2),
            (["Ich", "Ich", "Ich"], 3, 1),
        ):
            with self.subTest(heard=heard):
                self.assertEqual(self.speak(text, *heard)[1][0], kept)
                # It sounds better when the text goes on, but that takes longer.
                self.assertEqual([request["text"] for request in self.engine.requests],
                                 [text, text + NEXT, text + NEXT][:attempts])

    def test_without_a_recogniser_the_first_attempt_is_taken(self):
        self.assertEqual(self.speak("Ich trinke heute Abend Saft.", check=False)[1][0], 1)
        self.assertEqual([request["check"] for request in self.engine.requests], [None])

    def test_a_failing_check_never_keeps_a_sentence_from_being_spoken(self):
        problem = SpeechEngineError("The speech program stopped unexpectedly.")
        self.assertEqual(self.speak("Ich trinke heute Abend Saft.", problem)[1][0], 2)
        self.assertEqual([request["check"] for request in self.engine.requests], [{"folder": "x"}, None])
        # A later problem keeps the best attempt so far.
        self.assertEqual(self.speak("Ich trinke heute Abend Saft.", "Ich trinke", problem)[1][0], 1)
        for check, problems in ((True, [problem, problem]), (False, [problem])):
            with self.subTest(check=check), self.assertRaises(SpeechEngineError):
                self.speak("Ich trinke heute Abend Saft.", *problems, check=check)

    def test_sentences_are_spoken_one_by_one_with_a_pause_between_them(self):
        _rate, sound = self.speak("Heute regnet es den ganzen Tag. Wir bleiben lieber zu Hause.")
        self.assertEqual([request["text"] for request in self.engine.requests],
                         ["Heute regnet es den ganzen Tag.", "Wir bleiben lieber zu Hause."])
        pause = bytes(int(local_voices.PAUSE_SECONDS * 1000) * 2)
        self.assertEqual(sound, b"\x01\x00" * 10 + pause + b"\x02\x00" * 10)

    def test_a_short_line_is_said_before_another_sentence_that_is_cut_away(self):
        for text, said in (("Wirklich?", "Wirklich?"), ("Im Laden", "Im Laden."), ("Grosser Spass:", "Großer Spaß."),
                           ("Das ist sehr schön.", "Das ist sehr schön.")):
            with self.subTest(text=text):
                self.assertEqual(self.speak(text)[1][0], 1)
                self.assertEqual([(request["text"], request["first_sentence"]) for request in self.engine.requests],
                                 [(said + NEXT, True)])
        self.speak("Das ist wirklich sehr schön.")
        self.assertEqual([request["text"] for request in self.engine.requests], ["Das ist wirklich sehr schön."])

    def test_only_a_clean_cut_is_used(self):
        for text, heard, attempts, kept in (
            ("Ja.", ["Ja, wir gehen jetzt los"], 2, 2), ("Ja.", [""], 2, 2),
            ("Ja.", ["", "Ja, wir"], 3, 3), ("Ja.", ["", "Tja", "Tja"], 3, 3),
            # A misheard word in the middle says nothing about the cut.
            ("Kein Problem.", ["Ein Problem", "Ein Problem", "Ein Problem"], 3, 1),
            ("Wir kommen am Freitag, oder?", ["Wir kommen am Montag, oder", "Wir kommen am Freitag",
                                              "Wir kommen am Freitag, oder wir"], 3, 1),
        ):
            with self.subTest(text=text, heard=heard):
                self.assertEqual(self.speak(text, *heard)[1][0], kept)
                self.assertEqual(len(self.engine.requests), attempts)

    def test_a_short_line_is_said_alone_when_no_cut_was_clean(self):
        self.speak("Ja.", "", "")
        self.assertEqual([(request["text"], request.get("first_sentence")) for request in self.engine.requests],
                         [("Ja." + NEXT, True), ("Ja." + NEXT, True), ("Ja.", None)])

    def test_without_a_check_nothing_is_cut(self):
        self.speak("Ja.", check=False)
        self.assertEqual([request["text"] for request in self.engine.requests], ["Ja."])
        self.speak("Ja.", SpeechEngineError("The speech program stopped unexpectedly."))
        self.assertEqual([(request["text"], request["check"]) for request in self.engine.requests],
                         [("Ja." + NEXT, {"folder": "x"}), ("Ja.", None)])

    def test_a_line_without_words_is_a_short_silence(self):
        rate, sound = self.speak("…")
        self.assertEqual(self.engine.requests, [])
        self.assertEqual((len(sound) / 2 / rate, set(sound)), (0.5, {0}))


class SpeakerVoicesTests(unittest.TestCase):
    def voices(self, names, asked=(), main=WOMAN, ready=(*local_voices.SUPERTONIC_VOICES, "thorsten-high")):
        return local_voices.speaker_voices(names, list(asked), main, list(ready))

    def test_everyone_gets_an_own_voice(self):
        self.assertEqual(self.voices(["Anna", "Ben"]), [WOMAN, MAN])
        self.assertEqual(self.voices(["Anna", "Ben"], main=MAN), [MAN, WOMAN])
        self.assertEqual(self.voices(["Anna", "Ben"], main="thorsten-high"), ["thorsten-high", WOMAN])
        everyone = self.voices([f"Gast {number}" for number in range(len(SPEAKERS))])
        self.assertEqual(everyone, list(local_voices.SUPERTONIC_VOICES))
        # With more people than voices they start again.
        self.assertEqual(self.voices([str(number) for number in range(len(SPEAKERS) + 1)]), [*everyone, WOMAN])

    def test_voices_follow_the_name_and_then_the_row(self):
        rows = [{"name": "ben", "voice": WOMAN}, {"name": "", "voice": "thorsten-high"}, {"name": "Lea", "voice": MAN}]
        self.assertEqual(self.voices(["Anna", "Ben"], rows), ["thorsten-high", WOMAN])
        self.assertEqual(self.voices(["Lea", "Tom", "Ben"], rows), [MAN, "thorsten-high", WOMAN])

    def test_a_voice_that_is_not_there_is_replaced_by_a_free_one(self):
        rows = [{"name": "Anna", "voice": "coral"}, {"name": "Ben", "voice": WOMAN}, {"name": "Lea"}, "broken"]
        voices = self.voices(["Anna", "Ben", "Lea"], rows)
        self.assertEqual(voices[1], WOMAN)
        self.assertEqual(len(set(voices)), 3)
        self.assertEqual(self.voices(["Anna", "Ben"], [{"voice": "thorsten-low"}, {"voice": MAN}]), [WOMAN, MAN])


class LocalVoiceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.supertonic, self.recogniser, self.thorsten = True, "parakeet-v3", {"thorsten-medium", "thorsten-high"}
        self.engine = FakeEngine()
        self.thorsten_requests = []
        for name in ("cache", "library", "tagebuch"):
            (self.root / name).mkdir()
        for name, value in (
            ("CACHE_DIR", self.root / "cache"), ("LIBRARY_DIR", self.root / "library"),
            ("TAGEBUCH_ENTRIES_DIR", self.root / "tagebuch"), ("THORSTEN_TTS_URL", ""),
            ("SPEECH_ENGINE", self.engine), ("supertonic_ready", lambda: self.supertonic),
            ("recognition_status", lambda: {"installed": [], "model": self.recogniser}),
            ("thorsten_model_status", self.thorsten_status), ("request_thorsten_audio", self.thorsten_audio),
            ("libretranslate_translation_status", lambda: {"ready": True, "libretranslate_ready": True}),
            ("ensure_libretranslate_running", mock.Mock()),
            ("translate_sentences_with_libretranslate", lambda lines, **_options: ["x"] * len(lines)),
        ):
            patcher = mock.patch.object(server, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def thorsten_status(self, voice):
        ready = voice in self.thorsten
        return {"voice": voice, "installed": ready, "piper_available": True, "ready": ready}

    def thorsten_audio(self, text, voice=None, instructions=None):
        self.thorsten_requests.append((text, voice))
        return b"RIFF-thorsten"

    def create(self, text, *, voice=WOMAN, speakers=(), conversation=True, keep=True):
        return server.create_item_from_text(
            title="Gespräch", text=text, voice=voice, conversation_enabled=conversation,
            conversation_speakers=list(speakers), provider="thorsten_libretranslate", keep_local_conversation=keep,
        )

    def test_supertonic_is_the_default_voice_except_for_who_has_only_thorsten(self):
        supertonic = list(local_voices.SUPERTONIC_VOICES)
        for installed, thorsten, offered, used, ready in (
            (True, {"thorsten-medium"}, WOMAN, WOMAN, [*supertonic, "thorsten-medium"]),
            (True, set(), WOMAN, WOMAN, supertonic),
            (False, {"thorsten-medium"}, "thorsten-high", "thorsten-medium", ["thorsten-medium"]),
            (False, set(), WOMAN, WOMAN, []),
        ):
            self.supertonic, self.thorsten = installed, thorsten
            status = server.local_provider_status()
            with self.subTest(supertonic=installed, thorsten=thorsten):
                self.assertEqual((status["default_voice"], server.default_local_voice()), (offered, used))
                self.assertEqual(status["voice_options"], [*supertonic, *server.THORSTEN_VOICE_OPTIONS])
                self.assertEqual([voice["voice"] for voice in status["voices"] if voice["ready"]], ready)
                self.assertEqual(server.ready_local_voices(), ready)
                self.assertEqual(status["downloads"],
                                 {"voice": bool(thorsten), "translation": True, "supertonic-3": installed})
                self.assertEqual(status["ready"], bool(ready))

    def test_an_own_voice_server_stays_the_default(self):
        with mock.patch.object(server, "THORSTEN_TTS_URL", "http://127.0.0.1:5000/speak"):
            for self.supertonic in (True, False):
                self.assertEqual(server.local_provider_status()["default_voice"], "thorsten-high")
                self.assertEqual(server.default_local_voice(), "thorsten-high")
            server.say_speaking_prompt("Das ist zu teuer.")
        self.assertEqual((self.thorsten_requests, self.engine.requests), ([("Das ist zu teuer.", "thorsten-high")], []))

    def test_each_sentence_is_checked_by_the_recogniser_in_use(self):
        lead_in = {"lead_in": str(server.SPEECH_LEAD_IN_PATH), "lead_in_words": ["wir", "sprechen", "jetzt", "deutsch"]}
        folder = server.SPEECH_MODELS_DIR
        for recogniser, check in (
            ("parakeet-v3", {"folder": str(folder / "parakeet-v3"), **lead_in}),
            ("german-small", {"folder": str(folder / "german-small")}), ("", None),
        ):
            self.recogniser = recogniser
            audio, audio_format = server.request_local_audio("Heute scheint wieder einmal die Sonne.", WOMAN)
            with self.subTest(recogniser=recogniser):
                self.assertEqual((audio[:4], audio_format), (b"RIFF", "wav"))
                self.assertEqual(self.engine.requests[-1], {
                    "task": "speak", "folder": str(folder / "supertonic-3"), "speaker": SPEAKERS[0], "speed": 1.0,
                    "text": "Heute scheint wieder einmal die Sonne.", "check": check,
                })
        self.supertonic = False
        with self.assertRaisesRegex(RuntimeError, "Set up Supertonic in Settings"):
            server.request_local_audio("Guten Tag.", WOMAN)

    def test_every_person_in_a_conversation_gets_an_own_voice(self):
        item = self.create("Es ist acht Uhr.\nAnna: Guten Morgen!\nBen: Hallo Anna!\nLea: Kaffee ist fertig.\nAnna: Danke!")
        voices = list(local_voices.SUPERTONIC_VOICES)
        self.assertEqual([line["voice"] for line in item["lines"]], [WOMAN, WOMAN, MAN, voices[2], WOMAN])
        self.assertEqual([request["speaker"] for request in self.engine.requests],
                         [SPEAKERS[0], SPEAKERS[0], SPEAKERS[1], SPEAKERS[2], SPEAKERS[0]])
        self.assertEqual(item["speaker_voices"], [
            {"name": "Anna", "voice": WOMAN}, {"name": "Ben", "voice": MAN}, {"name": "Lea", "voice": voices[2]},
        ])
        self.assertEqual((item["voice"], item["secondary_voice"], item["audio_provider"]),
                         (WOMAN, MAN, "thorsten_libretranslate"))
        # The voices survive reading and writing the saved file.
        self.assertEqual(server.load_saved_item(item["slug"])["speaker_voices"], item["speaker_voices"])
        self.assertEqual(server.load_saved_item(item["slug"])["secondary_voice"], MAN)

    def test_the_learner_chooses_the_voices(self):
        item = self.create("Anna: Hallo!\nBen: Hi!", voice=MAN, speakers=[
            {"name": "Ben", "voice": WOMAN}, {"name": "Anna", "voice": "thorsten-high"},
        ])
        self.assertEqual([line["voice"] for line in item["lines"]], ["thorsten-high", WOMAN])
        self.assertEqual(self.thorsten_requests, [("Hallo!", "thorsten-high")])

    def test_thorsten_alone_reads_every_role(self):
        self.supertonic = False
        item = self.create("Anna: Hallo!\nBen: Hi!", voice="thorsten-high", speakers=[
            {"name": "Anna", "voice": WOMAN}, {"name": "Ben", "voice": MAN},
        ])
        self.assertEqual({line["voice"] for line in item["lines"]}, {"thorsten-high"})
        self.assertEqual(item["secondary_voice"], "thorsten-high")

    def test_a_text_without_a_conversation_has_one_voice(self):
        # The default local voice stands in for one that is not local.
        for asked, voice in ((MAN, MAN), ("thorsten-medium", "thorsten-medium"), ("thorsten", "thorsten-high"), ("alloy", WOMAN)):
            item = self.create("Heute scheint die Sonne. Wir gehen an den See.", voice=asked, conversation=False, keep=False)
            self.assertEqual({line["voice"] for line in item["lines"]}, {voice})
            self.assertEqual((item["conversation_enabled"], item.get("speaker_voices")), (False, None))

    def test_a_missing_voice_is_reported_before_anything_is_made(self):
        self.supertonic = False
        with self.assertRaisesRegex(ValueError, "Download Supertonic before generating local audio"):
            self.create("Anna: Hallo!\nBen: Hi!")
        self.assertEqual(list((self.root / "library").iterdir()), [])

    def test_ai_texts_match_voices_to_women_and_men(self):
        reply = {
            "title": "Im Laden", "conversation": True, "text": "Tom: Guten Tag!\nEva: Hallo!\nMia: Kommt ihr?",
            "speakers": [{"name": "Tom", "gender": "male"}, {"name": "Eva", "gender": "female"},
                         {"name": "Mia", "gender": "female"}],
        }
        with mock.patch.object(server, "call_responses_json", return_value=reply):
            item = server.create_item_from_description("Ein Gespräch im Laden", provider="thorsten_libretranslate")
        voices = [line["voice"] for line in item["lines"]]
        self.assertEqual((voices[:2], item["voice"]), ([MAN, WOMAN], MAN))
        self.assertRegex(voices[2], "^supertonic-woman-")

    def test_ai_texts_need_no_thorsten_voice(self):
        self.thorsten = set()
        reply = {"title": "Am See", "conversation": False, "text": "Das Wasser ist noch kalt.", "speakers": []}
        with mock.patch.object(server, "call_responses_json", return_value=reply):
            item = server.create_item_from_description("Ein Tag am See", provider="thorsten_libretranslate")
        self.assertEqual([line["voice"] for line in item["lines"]], [WOMAN])

    def test_vocab_cards_use_the_default_or_the_chosen_voice(self):
        for voice, speaker in ((None, SPEAKERS[0]), (MAN, SPEAKERS[1])):
            audio, audio_format = server.request_vocab_sentence_audio("Der Hund schläft.", voice=voice)
            self.assertEqual((audio[:4], audio_format), (b"RIFF", "wav"))
            self.assertEqual(self.engine.requests[-1]["speaker"], speaker)
        # The same sentence comes from the cache.
        server.request_vocab_sentence_audio("Der Hund schläft.", voice=MAN)
        self.assertEqual(len(self.engine.requests), 2)
        self.assertEqual(server.request_vocab_sentence_audio("Der Hund schläft.", voice="thorsten-high")[0], b"RIFF-thorsten")

    def test_the_speaking_partner_uses_the_default_voice(self):
        self.assertEqual(server.say_speaking_prompt("Das ist zu teuer.")[:4], b"RIFF")
        self.assertEqual(self.engine.requests[0]["speaker"], SPEAKERS[0])

    def test_writing_can_be_spoken_by_each_installed_voice(self):
        item = server.create_tagebuch_speech_item("2026-09-26", "Heute war es schön.")
        self.assertEqual(item["lines"][0]["voice"], WOMAN)
        item = server.create_tagebuch_speech_item("2026-09-26", "Heute war es schön.", voice=MAN)
        self.assertEqual(item["lines"][0]["voice"], MAN)
        item = server.create_tagebuch_speech_item("2026-09-26", "Heute war es schön.", voice="thorsten-high")
        self.assertEqual(item["lines"][0]["voice"], "thorsten-high")
        self.supertonic = False
        with self.assertRaisesRegex(ValueError, "Supertonic is not installed"):
            server.create_tagebuch_speech_item("2026-09-26", "Heute war es schön.", voice=MAN)

    def test_saved_voices_stay_when_supertonic_is_removed(self):
        item = self.create("Anna: Hallo!\nBen: Hi!")
        self.supertonic = False
        saved = json.loads(server.saved_item_path(item["slug"]).read_text(encoding="utf-8"))
        self.assertEqual(server.normalize_saved_item(saved)["voice"], WOMAN)
        self.assertEqual([line["voice"] for line in server.load_saved_item(item["slug"])["lines"]], [WOMAN, MAN])

    def test_the_create_form_downloads_the_chosen_voice_and_then_the_translation(self):
        steps = []

        def step(name):
            return lambda *names: steps.append((name, *names, server.local_provider_progress()["part"]))

        def download(name):
            step("download")(name)
            self.supertonic = True

        supertonic = [("tool", "sherpa-onnx", "supertonic-3"), ("download", "supertonic-3", "supertonic-3")]
        translation = [("translation", "translation")]
        for voice, part, thorsten, expected in (
            (WOMAN, "", set(), supertonic + translation),
            # Every Supertonic voice is in the same download.
            (MAN, "", {"thorsten-high"}, supertonic + translation),
            # Without a voice it is the one that the form offers first.
            ("", "", set(), supertonic + translation),
            ("", "", {"thorsten-high"}, [("piper", "voice"), ("download", "thorsten-high", "voice")] + translation),
            # The Thorsten row in Settings > Downloads.
            (WOMAN, "voice", set(), [("piper", "voice"), ("download", "thorsten-high", "voice")]),
            (WOMAN, "translation", set(), translation),
        ):
            steps.clear()
            self.supertonic, self.thorsten = False, thorsten
            with (
                self.subTest(voice=voice, part=part, thorsten=thorsten),
                mock.patch.object(server, "LOCAL_PROVIDER_PROGRESS", dict(server.LOCAL_PROVIDER_PROGRESS)),
                mock.patch.object(server, "LIBRETRANSLATE_MANAGED", False),
                mock.patch.object(server, "install_local_tool", step("tool")),
                mock.patch.object(server, "speech_model_ready", lambda _name: self.supertonic),
                mock.patch.object(server, "install_speech_model", download),
                mock.patch.object(server, "ensure_piper", step("piper")),
                mock.patch.object(server, "download_thorsten_voice", step("download")),
                mock.patch.object(server, "install_libretranslate_translation_package", step("translation")),
            ):
                status = server.install_local_provider_voice(voice, part)
                self.assertEqual(steps, expected)
                self.assertEqual(status["downloads"]["supertonic-3"], expected[:2] == supertonic)
                if status["downloads"]["supertonic-3"]:
                    # A second time, the voice files are there already.
                    server.install_local_provider_voice(MAN)
                    self.assertEqual(steps[len(expected):], [supertonic[0], *translation])


if __name__ == "__main__":
    unittest.main()

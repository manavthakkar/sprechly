import importlib.util
import io
import sys
import tempfile
import time
import types
import unittest
import wave
from pathlib import Path
from unittest import mock

from sprechly import speech_engine

# Speaks the worker's protocol without any model.
FAKE_WORKER = """
import json, sys, time
requests, replies = sys.stdin.buffer, sys.stdout.buffer
while line := requests.readline():
    request = json.loads(line)
    audio = requests.read(request.pop("bytes"))
    if request.get("crash"):
        sys.exit(3)
    if request.get("hang"):
        time.sleep(60)
    if request.get("fail"):
        reply, sound = {"error": "ValueError: no model"}, b""
    else:
        reply, sound = {"got": request, "words": [{"word": "Hallo", "start": 0.1, "end": 0.4}]}, audio[::-1]
    replies.write(json.dumps({**reply, "bytes": len(sound)}).encode() + b"\\n" + sound)
    replies.flush()
"""


def recording(seconds=1.0, rate=16000, channels=1, width=2):
    output = io.BytesIO()
    with wave.open(output, "wb") as file:
        file.setnchannels(channels)
        file.setsampwidth(width)
        file.setframerate(rate)
        file.writeframes(b"\x01\x00" * int(seconds * rate) * channels)
    output.seek(0)
    return output


class SpeechEngineTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        script = Path(folder.name) / "worker.py"
        script.write_text(FAKE_WORKER, encoding="utf-8")
        self.command = [sys.executable, "-I", str(script)]

    def engine(self, **options):
        engine = speech_engine.SpeechEngine(lambda: self.command, **options)
        self.addCleanup(engine.close)
        return engine

    def test_one_worker_answers_several_requests(self):
        engine = self.engine()
        reply, sound = engine.request({"task": "x"}, b"abc")
        self.assertEqual((reply["got"], sound), ({"task": "x"}, b"cba"))
        process = engine._process
        self.assertEqual(engine.request({"task": "y"})[1], b"")
        self.assertIs(engine._process, process)

    def test_a_crash_is_reported_and_the_next_request_starts_a_new_worker(self):
        engine = self.engine()
        with self.assertRaisesRegex(RuntimeError, "stopped unexpectedly"):
            engine.request({"crash": True}, b"abc")
        self.assertEqual(engine.request({"task": "x"}, b"ab")[1], b"ba")

    def test_a_worker_that_hangs_is_stopped(self):
        engine = self.engine()
        started = time.monotonic()
        with self.assertRaisesRegex(RuntimeError, "stopped unexpectedly"):
            engine.request({"hang": True}, timeout_seconds=0.5)
        self.assertLess(time.monotonic() - started, 10)

    def test_problems_inside_the_worker_keep_it_running(self):
        engine = self.engine()
        with self.assertRaisesRegex(RuntimeError, "no model"):
            engine.request({"fail": True})
        process = engine._process
        engine.request({"task": "x"})
        self.assertIs(engine._process, process)

    def test_an_idle_worker_is_stopped_and_started_again(self):
        engine = self.engine(idle_seconds=0.2)
        engine.request({"task": "x"})
        process = engine._process
        self.assertIsNotNone(process.wait(timeout=10))
        deadline = time.monotonic() + 10
        while engine._process is not None and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertIsNone(engine._process)
        self.assertEqual(engine.request({"task": "x"}, b"ab")[1], b"ba")

    def test_a_missing_program_is_reported(self):
        self.command = [str(Path(tempfile.gettempdir()) / "sprechly-no-such-python")]
        with self.assertRaisesRegex(RuntimeError, "could not be started"):
            self.engine().request({"task": "x"})

    def test_recognise_returns_text_words_and_length(self):
        engine = self.engine()
        with mock.patch.object(engine, "request", wraps=engine.request) as request:
            result = speech_engine.recognise(engine, recording(1.5), folder="models", lead_in="lead-in.wav")
        self.assertEqual(result, {
            "text": "Hallo", "words": [{"word": "Hallo", "start": 0.1, "end": 0.4}], "duration_seconds": 1.5,
        })
        self.assertEqual(request.call_args.args[0], {
            "task": "recognise", "folder": "models", "lead_in": "lead-in.wav",
            "lead_in_words": ["wir", "sprechen", "jetzt", "deutsch"],
        })
        self.assertEqual(len(request.call_args.args[1]), 48000)

    def test_missing_words_are_listened_for_a_second_time(self):
        def recognise(*heard, expected="Ich koche Suppe.", lead_in="lead-in.wav"):
            engine = mock.Mock()
            engine.request.side_effect = [
                ({"words": [{"word": word, "start": 0, "end": 1} for word in text.split()]}, b"") for text in heard
            ]
            result = speech_engine.recognise(engine, recording(1.5), folder="models", lead_in=lead_in, expected=expected)
            return result["text"], [call.args[0].get("again", False) for call in engine.request.call_args_list]

        self.assertEqual(recognise("Ich koche Suppe."), ("Ich koche Suppe.", [False]))
        self.assertEqual(recognise("Ich koche.", "ich koche Suppe"), ("ich koche Suppe", [False, True]))
        # The better one counts, and the first one of two equal ones.
        self.assertEqual(recognise("Ich koche.", "Ich."), ("Ich koche.", [False, True]))
        self.assertEqual(recognise("Ich koche.", "Ich Suppe."), ("Ich koche.", [False, True]))
        # Not after silence, without a sentence to compare with or with the small model.
        self.assertEqual(recognise(""), ("", [False]))
        self.assertEqual(recognise("Ich koche.", expected=""), ("Ich koche.", [False]))
        self.assertEqual(recognise("Ich koche.", lead_in=None), ("Ich koche.", [False]))

    def test_only_short_16_khz_mono_recordings_are_accepted(self):
        for file, message in (
            (recording(rate=44100), "16 kHz"), (recording(channels=2), "16 kHz"), (io.BytesIO(b"no sound"), "16 kHz"),
            (io.BytesIO(b""), "16 kHz"), (recording(0.01), "empty"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                speech_engine.read_recording(file)
        with mock.patch.object(speech_engine, "MAX_RECORDING_SECONDS", 1), \
                self.assertRaisesRegex(ValueError, "too long"):
            speech_engine.read_recording(recording(1.2))

    def test_threads_follow_the_usable_cores(self):
        for cores, threads in ((1, "2"), (2, "2"), (6, "3"), (32, "4")):
            with self.subTest(cores=cores), mock.patch.object(speech_engine, "usable_cores", return_value=cores):
                self.assertEqual(speech_engine.worker_command("python")[-1], threads)


class SpeechWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The real packages are only in the tool's own Python.
        with mock.patch.dict(sys.modules, {name: types.ModuleType(name) for name in ("numpy", "sherpa_onnx")}):
            spec = importlib.util.spec_from_file_location("speech_worker", speech_engine.WORKER_PATH)
            cls.worker = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.worker)

    def words(self, tokens, durations=()):
        result = types.SimpleNamespace(
            tokens=tokens, timestamps=[index / 2 for index in range(len(tokens))], durations=list(durations),
        )
        return [(word["word"], word["start"], round(word["end"], 2)) for word in self.worker.words_with_times(result)]

    def test_word_pieces_are_joined_with_their_times(self):
        self.assertEqual(self.words([" De", "ut", "sch", ".", " Am"], [0.1] * 5),
                         [("Deutsch.", 0, 1.1), ("Am", 2.0, 2.1)])

    def test_a_word_ends_with_its_last_letter(self):
        self.assertEqual(self.words([" trin", "ken", "?"]), [("trinken?", 0, 0.58)])
        self.assertEqual(self.words([" –", " Ja"]), [("–", 0, 0.08), ("Ja", 0.5, 0.58)])

    def test_spaces_of_their_own_and_before_punctuation(self):
        self.assertEqual(self.words([" Wir", " ", "sprech", "en", " .", " Ja"]),
                         [("Wir", 0, 0.08), ("sprechen.", 1.0, 1.58), ("Ja", 2.5, 2.58)])
        self.assertEqual(self.words([]), [])

    def listen(self, *attempts, parts=((0, [1] * 16000),), lead_in=(2,) * 16000, again=False):
        """`attempts` holds what the recogniser hears each time. Returns the words and the seconds of every piece."""
        recogniser, heard, asked = object.__new__(self.worker.Recogniser), iter(attempts), []

        def decode(pieces):
            asked.append([round(len(piece) / 16000, 2) for piece in pieces])
            return [{"word": word, "start": start, "end": start + 0.2} for word, start in next(heard)]

        recogniser.decode = decode
        with mock.patch.multiple(
            self.worker, quiet_parts=lambda samples: parts, silence=lambda seconds: [0] * round(seconds * 16000),
        ):
            words = recogniser.words("samples", lead_in, ["wir", "üben"], again)
        return [(word["word"], word["start"], word["end"]) for word in words], asked

    def test_the_lead_in_is_left_out(self):
        for first in ((("Wir", 0.2), ("üben.", 0.6)), (("We", 0.2),), ()):
            with self.subTest(first=first):
                self.assertEqual(self.listen([*first, ("Ja.", 1.6)]), ([("Ja.", 0.1, 0.3)], [[0.2, 1, 0.3, 1, 0.3]]))
        self.assertEqual(self.listen([("Ja.", 0.3)], lead_in=None), ([("Ja.", 0.1, 0.3)], [[0.2, 1, 0.3]]))

    def test_another_pause_is_tried_when_nothing_was_heard(self):
        only_lead_in = [("Wir", 0.2), ("üben.", 0.6)]
        words, asked = self.listen(only_lead_in, [*only_lead_in, ("Ja.", 1.8)])
        self.assertEqual((words, [pieces[2] for pieces in asked]), ([("Ja.", 0.1, 0.3)], [0.3, 0.5]))
        # Silence stays silent.
        words, asked = self.listen(only_lead_in, [], only_lead_in)
        self.assertEqual((words, [pieces[2] for pieces in asked]), ([], [0.3, 0.5, 1]))
        self.assertEqual(self.listen([], lead_in=None), ([], [[0.2, 1, 0.3]]))
        # The second listen begins with the other pause.
        self.assertEqual(self.listen([("Ja.", 1.8)], again=True), ([("Ja.", 0.1, 0.3)], [[0.2, 1, 0.5, 1, 0.3]]))

    def test_each_part_of_a_long_recording_is_heard_on_its_own(self):
        parts = ((0, [1] * 16000), (20 * 16000, [1] * 32000))
        words, asked = self.listen([("Ja.", 1.6)], [], [("Gern.", 1.8)], parts=parts)
        self.assertEqual(words, [("Ja.", 0.1, 0.3), ("Gern.", 20.1, 20.3)])
        self.assertEqual([pieces[2:4] for pieces in asked], [[0.3, 1], [0.3, 2], [0.5, 2]])

    def test_silence_around_the_spoken_part_is_cut(self):
        silence, breath = [0.001] * 50, [0.01] * 3
        peaks = [*silence, *breath, 0.3, 0.002, 0.8, 0.1, *silence]
        self.assertEqual(self.worker.spoken_frames(peaks, False), (53 - 8, 57 + 16))
        self.assertEqual(self.worker.spoken_frames([0.5, 0.4], False), (0, 2))

    def test_the_first_sentence_ends_at_the_longest_pause_near_the_end(self):
        for pause, end in ((12, 5 + 12), (40, 5 + 16)):
            peaks = [0.5, 0.001, 0.001, 0.4, 0.3, *[0.001] * pause, 0.6, 0.001, 0.5]
            with self.subTest(pause=pause):
                self.assertEqual(self.worker.spoken_frames(peaks, True), (0, end))
        # A long pause at a comma is not the end of the sentence.
        comma, end = [*[0.5] * 50, *[0.001] * 40], [*[0.5] * 80, *[0.001] * 20]
        self.assertEqual(self.worker.spoken_frames([*comma, *end, *[0.5] * 100], True), (0, 90 + 80 + 16))

    def test_a_sentence_is_spoken_and_listened_to_only_on_request(self):
        worker, said = self.worker.Worker(2), []

        class Voice:
            def __init__(self, folder, threads):
                said.append((folder, threads))

            def say(self, text, speaker, speed):
                said.append((text, speaker, speed))
                return [text], 44100

        recogniser = mock.Mock()
        recogniser.return_value.words.return_value = [{"word": "Hallo", "start": 0, "end": 1}]
        with mock.patch.multiple(
            self.worker, Voice=Voice, Recogniser=recogniser, read_lead_in=lambda path: f"sound of {path}",
            without_silent_ends=lambda samples, rate, first: [*samples, "first" if first else "all"],
            for_recogniser=lambda samples, rate: "16 kHz",
            to_audio=lambda samples: " ".join(samples).encode(),
        ):
            request = {"task": "speak", "folder": "voices", "speaker": 5, "speed": 0.9, "text": "Hallo!"}
            self.assertEqual(worker.answer({**request, "check": None}, b""), ({"rate": 44100}, b"Hallo! all"))
            recogniser.assert_not_called()
            check = {"folder": "model", "lead_in": "lead-in.wav", "lead_in_words": ["wir"]}
            self.assertEqual(worker.answer({**request, "check": check, "first_sentence": True}, b""), (
                {"rate": 44100, "words": [{"word": "Hallo", "start": 0, "end": 1}]}, b"Hallo! first",
            ))
        recogniser.return_value.words.assert_called_once_with("16 kHz", "sound of lead-in.wav", ["wir"], False)
        # The voice is loaded only once.
        self.assertEqual(said, [("voices", 2), ("Hallo!", 5, 0.9), ("Hallo!", 5, 0.9)])


if __name__ == "__main__":
    unittest.main()

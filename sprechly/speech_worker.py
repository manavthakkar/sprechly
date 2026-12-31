"""Runs in the sherpa-onnx tool's own Python, so it may import only sherpa_onnx, numpy and the standard library."""
import json
import os
import re
import sys
import wave

import numpy as np
import sherpa_onnx

RATE = 16000
FRAME = RATE // 100
# One long piece would need far too much memory.
LONGEST_PART_SECONDS = 25
SHORTEST_PART_SECONDS = 8
SILENCE_BEFORE, SILENCE_AFTER = 0.2, 0.3
# Now and then Parakeet stops after the lead-in and hears nothing more. Another pause brings the words back.
PAUSES_AFTER_LEAD_IN = 0.3, 0.5, 1


def silence(seconds):
    return np.zeros(int(seconds * RATE), dtype=np.float32)


def quiet_parts(samples):
    frames = len(samples) // FRAME
    loudness = np.sqrt((samples[:frames * FRAME].reshape(frames, FRAME) ** 2).mean(axis=1) + 1e-12)
    loudness = np.convolve(loudness, np.ones(20) / 20, "same")
    start = 0
    while frames - start > LONGEST_PART_SECONDS * 100:
        first, last = start + SHORTEST_PART_SECONDS * 100, start + LONGEST_PART_SECONDS * 100
        cut = first + int(np.argmin(loudness[first:last]))
        yield start * FRAME, samples[start * FRAME:cut * FRAME]
        start = cut
    yield start * FRAME, samples[start * FRAME:]


def words_with_times(result):
    text, times = "", []
    for index, (piece, start) in enumerate(zip(result.tokens, result.timestamps)):
        length = result.durations[index] if index < len(result.durations) else 0.08
        text += piece
        times += [(start, start + length)] * len(piece)
    words = []
    for match in re.finditer(r"\S+", text):
        if words and not re.search(r"\w", match[0]):
            # The small model puts a space before punctuation.
            words[-1]["word"] += match[0]
        else:
            # A final "?" gets the time of the silence after it, so the last letter ends the word.
            letters = len(re.sub(r"\W+$", "", match[0])) or len(match[0])
            words.append({
                "word": match[0], "start": times[match.start()][0], "end": times[match.start() + letters - 1][1],
            })
    return words


def spoken(word):
    return re.sub(r"\W", "", word["word"]).lower()


class Recogniser:
    def __init__(self, folder, threads):
        self.recogniser = sherpa_onnx.OfflineRecognizer.from_transducer(
            *(os.path.join(folder, name) for name in (
                "encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt",
            )),
            num_threads=threads, provider="cpu", decoding_method="greedy_search", model_type="nemo_transducer",
        )

    def decode(self, pieces):
        stream = self.recogniser.create_stream()
        stream.accept_waveform(RATE, np.concatenate(pieces))
        self.recogniser.decode_stream(stream)
        return words_with_times(stream.result)

    def words_after_lead_in(self, part, lead_in, lead_in_words, pause):
        before = [silence(SILENCE_BEFORE), lead_in, silence(pause)]
        offset = sum(map(len, before)) / RATE
        found = self.decode([*before, part, silence(SILENCE_AFTER)])
        if [spoken(word) for word in found[:len(lead_in_words)]] == lead_in_words:
            return offset, found[len(lead_in_words):]
        return offset, [word for word in found if word["start"] >= offset - pause / 2]

    def words(self, samples, lead_in, lead_in_words, again=False):
        words = []
        for start, part in quiet_parts(samples):
            if lead_in is None:
                offset, found = SILENCE_BEFORE, self.decode([silence(SILENCE_BEFORE), part, silence(SILENCE_AFTER)])
            else:
                for pause in PAUSES_AFTER_LEAD_IN[1 if again else 0:]:
                    offset, found = self.words_after_lead_in(part, lead_in, lead_in_words, pause)
                    if found:
                        break
            shift = start / RATE - offset
            words += [{
                "word": word["word"],
                "start": round(max(0, word["start"] + shift), 2),
                "end": round(max(0, word["end"] + shift), 2),
            } for word in found]
        return words


def read_lead_in(path):
    with wave.open(path, "rb") as file:
        return to_samples(file.readframes(file.getnframes()))


def to_samples(audio):
    return np.frombuffer(audio, dtype="<i2").astype(np.float32) / 32768


class Worker:
    def __init__(self, threads):
        self.threads = threads
        self.loaded = {}

    def load(self, kind, key, build):
        if self.loaded.get(kind, (None,))[0] != key:
            self.loaded.pop(kind, None)
            self.loaded[kind] = (key, build())
        return self.loaded[kind][1]

    def recognise(self, request, audio):
        folder = request["folder"]
        recogniser = self.load("recogniser", folder, lambda: Recogniser(folder, self.threads))
        path = request.get("lead_in")
        lead_in = self.load("lead_in", path, lambda: read_lead_in(path)) if path else None
        return {"words": recogniser.words(to_samples(audio), lead_in, request.get("lead_in_words", []), request.get("again", False))}, b""

    def answer(self, request, audio):
        return {"recognise": self.recognise}[request["task"]](request, audio)


def main():
    # Only replies may reach the pipe: native code also prints to stdout.
    replies = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    if hasattr(os, "nice"):
        os.nice(10)
    worker = Worker(int(sys.argv[1]))
    requests = sys.stdin.buffer
    while line := requests.readline():
        request = json.loads(line)
        audio = requests.read(request["bytes"])
        try:
            reply, sound = worker.answer(request, audio)
        except Exception as exc:
            reply, sound = {"error": f"{type(exc).__name__}: {exc}"}, b""
        replies.write(json.dumps({**reply, "bytes": len(sound)}).encode("utf-8") + b"\n" + sound)
        replies.flush()


if __name__ == "__main__":
    main()

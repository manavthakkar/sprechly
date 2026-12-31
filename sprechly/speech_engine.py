"""Runs speech_worker.py with the Python of the sherpa-onnx tool, through a pipe and only while it is needed."""
import io
import json
import os
import subprocess
import time
import wave
from pathlib import Path
from threading import Lock, Timer

from sprechly.speech_compare import compare_speech

SPEECH_RATE = 16000
MAX_RECORDING_SECONDS = 30 * 60
# The large recogniser holds about 600 MB of memory.
IDLE_SECONDS = 300
REQUEST_SECONDS = 600
WORKER_PATH = Path(__file__).with_name("speech_worker.py")
# Spoken before each recording, because short German sentences can pass for English or Dutch.
LEAD_IN_WORDS = ["wir", "sprechen", "jetzt", "deutsch"]


class SpeechEngineError(RuntimeError):
    """A message safe to display to the learner."""


def usable_cores():
    affinity = getattr(os, "sched_getaffinity", None)
    return len(affinity(0)) if affinity else os.cpu_count() or 2


def worker_command(python):
    # Isolated mode keeps PYTHONPATH and the current folder out of the tool's Python.
    return [str(python), "-I", str(WORKER_PATH), str(max(2, min(4, usable_cores() // 2)))]


class SpeechEngine:
    def __init__(self, command, *, idle_seconds=IDLE_SECONDS):
        self._command = command
        self._idle_seconds = idle_seconds
        self._lock = Lock()
        self._process = None
        self._last_used = 0.0
        self._idle_timer = None

    def request(self, request, audio=b"", *, timeout_seconds=REQUEST_SECONDS):
        with self._lock:
            process = self._running_process()
            watchdog = Timer(timeout_seconds, process.kill)
            watchdog.daemon = True
            watchdog.start()
            try:
                process.stdin.write(json.dumps({**request, "bytes": len(audio)}).encode("utf-8") + b"\n")
                process.stdin.write(audio)
                process.stdin.flush()
                reply = json.loads(process.stdout.readline())
                sound = process.stdout.read(reply.pop("bytes"))
            except (OSError, ValueError) as exc:
                self._stop()
                raise SpeechEngineError("The speech program stopped unexpectedly. Try again.") from exc
            finally:
                watchdog.cancel()
                self._last_used = time.monotonic()
                self._stop_later()
        if "error" in reply:
            raise SpeechEngineError(f"The speech program reported a problem: {reply['error']}")
        return reply, sound

    def _running_process(self):
        if self._process is None or self._process.poll() is not None:
            self._stop()
            try:
                self._process = subprocess.Popen(
                    self._command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),
                )
            except OSError as exc:
                raise SpeechEngineError("The speech program could not be started.") from exc
        return self._process

    def _stop_later(self):
        if self._idle_timer:
            self._idle_timer.cancel()
        self._idle_timer = Timer(self._idle_seconds, self._stop_if_idle)
        self._idle_timer.daemon = True
        self._idle_timer.start()

    def _stop_if_idle(self):
        with self._lock:
            if time.monotonic() - self._last_used >= self._idle_seconds:
                self._stop()

    def _stop(self):
        process, self._process = self._process, None
        if process is None:
            return
        process.kill()
        for stream in (process.stdin, process.stdout):
            try:
                stream.close()
            except OSError:
                pass  # The rest of a request the worker never read.
        process.wait()

    def close(self):
        with self._lock:
            self._stop()


def read_recording(file):
    try:
        with wave.open(file, "rb") as recording:
            if (recording.getnchannels(), recording.getsampwidth(), recording.getframerate()) != (1, 2, SPEECH_RATE):
                raise ValueError
            frames = recording.getnframes()
            if frames > MAX_RECORDING_SECONDS * SPEECH_RATE:
                raise ValueError("The recording is too long.")
            audio = recording.readframes(frames)
    except (wave.Error, EOFError, ValueError) as exc:
        raise ValueError(str(exc) if str(exc).startswith("The recording") else
                         "Expected a mono WAV recording with 16 kHz and 16 bits.") from exc
    seconds = len(audio) / 2 / SPEECH_RATE
    if seconds < 0.1:
        raise ValueError("The recording is empty.")
    return audio, seconds


def recogniser_request(folder, lead_in=None):
    request = {"folder": str(folder)}
    if lead_in:
        request.update(lead_in=str(lead_in), lead_in_words=LEAD_IN_WORDS)
    return request


def recognise(engine, file, *, folder, lead_in=None, expected=""):
    audio, seconds = read_recording(file)
    request = {"task": "recognise", **recogniser_request(folder, lead_in)}

    def listen(**options):
        words = engine.request({**request, **options}, audio)[0]["words"]
        text = " ".join(word["word"] for word in words)
        result = {"text": text, "words": words, "duration_seconds": round(seconds, 2)}
        return {**result, "expected_words": compare_speech(expected, text)} if expected else result

    def missed(result):
        return sum(not word["understood"] for word in result.get("expected_words", ()))

    result = listen()
    if lead_in and result["text"] and missed(result):
        # Parakeet loses some words by chance. The second try almost halves the false alarms.
        result = min(result, listen(again=True), key=missed)
    return result


def wav_bytes(audio, rate=SPEECH_RATE):
    output = io.BytesIO()
    with wave.open(output, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(audio)
    return output.getvalue()

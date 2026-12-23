import base64
import io
import json
import unittest
import wave
from unittest import mock

from websockets.exceptions import ConnectionClosedError
from websockets.frames import Close

from sprechly import openai_client

PAYLOAD = {"model": "voice-model", "input": "Haben Sie auch Fieber?", "voice": "coral", "instructions": "Read."}


class FakeConnection:
    """Replies with one spoken answer, or fails like OpenAI does."""

    def __init__(self, spoken=None, events=None, closed=None):
        self.sent, self.closed = [], closed
        self.events = events or [
            {"type": "response.output_audio.delta", "delta": base64.b64encode(b"\1\0\2").decode()},
            {"type": "response.output_audio.delta", "delta": base64.b64encode(b"\0\3\0").decode()},
            {"type": "response.output_audio_transcript.done", "transcript": spoken},
            {"type": "response.done", "response": {"status": "completed"}},
        ]

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def send(self, message):
        self.sent.append(json.loads(message))

    def recv(self, timeout=None):
        if self.closed is not None:
            raise ConnectionClosedError(Close(3000, self.closed), None)
        return json.dumps(self.events.pop(0))


def speak(connection):
    connect = mock.Mock(return_value=connection)
    audio = openai_client.request_speech(
        "wss://example.invalid/v1/realtime", PAYLOAD,
        require_api_key_fn=lambda: "sk-test", connect_fn=connect,
    )
    return audio, connect


class RequestSpeechTests(unittest.TestCase):
    def test_returns_a_wav_file_of_the_spoken_text(self):
        connection = FakeConnection("Haben Sie auch Fieber?")
        audio, connect = speak(connection)

        with wave.open(io.BytesIO(audio)) as wav:
            self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes()),
                             (1, 2, 24000, 3))
            self.assertEqual(wav.readframes(3), b"\1\0\2\0\3\0")
        connect.assert_called_once()
        self.assertNotIn("max_size", connect.call_args.kwargs)
        self.assertEqual(connect.call_args.args, ("wss://example.invalid/v1/realtime?model=voice-model",))
        self.assertEqual(connect.call_args.kwargs["additional_headers"], {"Authorization": "Bearer sk-test"})
        event, = connection.sent
        self.assertEqual(event["type"], "response.create")
        response = event["response"]
        self.assertEqual(response["instructions"], "Read.")
        self.assertEqual(response["output_modalities"], ["audio"])
        self.assertEqual(response["audio"]["output"], {"voice": "coral", "format": {"type": "audio/pcm", "rate": 24000}})
        self.assertEqual(response["input"], [{
            "type": "message", "role": "user",
            "content": [{"type": "input_text", "text": "<text>Haben Sie auch Fieber?</text>"}],
        }])

    def test_queued_audio_cannot_extend_the_deadline(self):
        connection = FakeConnection()
        with (
            mock.patch.object(openai_client, "time") as clock,
            self.assertRaisesRegex(RuntimeError, "timed out"),
        ):
            clock.monotonic.side_effect = [0, 1, 120, 121, 122]
            speak(connection)
        self.assertEqual(len(connection.sent), 1)
        self.assertEqual(len(connection.events), 3)

    def test_transcript_differences_never_trigger_another_paid_request(self):
        _audio, connect = speak(FakeConnection("Andere Formulierung."))
        connect.assert_called_once()

    def test_errors_tell_the_learner_what_to_do(self):
        def failed(error):
            return FakeConnection(events=[{"type": "response.done", "response": {
                "status": "failed", "status_details": {"error": error}}}])

        for connection, message in (
            (FakeConnection(events=[None]), "invalid response"),
            (FakeConnection(events=[{"type": "response.done", "response": {
                "status": "failed", "status_details": "invalid"}}]), "invalid response"),
            (FakeConnection(closed="invalid_request_error.invalid_api_key"), "did not accept"),
            (FakeConnection(closed="insufficient_quota"), "no credit left"),
            (FakeConnection(closed=""), "interrupted"),
            (FakeConnection(events=[{"type": "error", "error": {"message": "Unknown voice"}}]), "Unknown voice"),
            (failed({"code": "insufficient_quota"}), "no credit left"),
            (failed(None), "did not complete"),
            (FakeConnection(events=[{"type": "response.done", "response": {"status": "completed"}}]), "no audio"),
        ):
            with (
                self.subTest(message=message),
                mock.patch.object(openai_client.openai_key, "mark_rejected") as rejected,
                self.assertRaisesRegex(RuntimeError, message),
            ):
                speak(connection)
            self.assertEqual(rejected.called, message == "did not accept")


if __name__ == "__main__":
    unittest.main()

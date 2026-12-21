import json
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import URLError
from urllib.parse import parse_qs

from sprechly import local_providers


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


class LocalProviderTests(unittest.TestCase):
    def test_libretranslate_request_posts_batch_form_data(self):
        requests = []

        def fake_urlopen(request, timeout):
            requests.append((request, timeout))
            body = json.dumps({"translatedText": ["Hello.", "Goodbye."]}).encode("utf-8")
            return FakeResponse(body)

        result = local_providers.translate_sentences_with_libretranslate(
            ["Hallo.", "Tschuss."],
            api_url="http://127.0.0.1:5000",
            api_key="secret",
            timeout_seconds=12,
            urlopen_fn=fake_urlopen,
        )

        self.assertEqual(result, ["Hello.", "Goodbye."])
        request, timeout = requests[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:5000/translate")
        self.assertEqual(timeout, 12)
        fields = parse_qs(request.data.decode("utf-8"))
        self.assertEqual(fields["q"], ["Hallo.", "Tschuss."])
        self.assertEqual(fields["source"], ["de"])
        self.assertEqual(fields["target"], ["en"])
        self.assertEqual(fields["api_key"], ["secret"])

    def test_libretranslate_batch_count_mismatch_recovers_one_sentence_at_a_time(self):
        requests = []
        responses = [
            {"translatedText": "Hello."},
            {"translatedText": "Hello."},
            {"translatedText": "Goodbye."},
        ]

        def fake_urlopen(request, timeout):
            requests.append(request)
            return FakeResponse(json.dumps(responses.pop(0)).encode("utf-8"))

        result = local_providers.translate_sentences_with_libretranslate(
            ["Hallo.", "Tschuss."],
            api_url="http://127.0.0.1:5000",
            timeout_seconds=12,
            urlopen_fn=fake_urlopen,
        )

        self.assertEqual(result, ["Hello.", "Goodbye."])
        self.assertEqual(len(requests), 3)
        self.assertEqual(parse_qs(requests[0].data.decode("utf-8"))["q"], ["Hallo.", "Tschuss."])
        self.assertEqual(parse_qs(requests[1].data.decode("utf-8"))["q"], ["Hallo."])
        self.assertEqual(parse_qs(requests[2].data.decode("utf-8"))["q"], ["Tschuss."])

    def test_thorsten_http_request_returns_audio_bytes(self):
        requests = []

        def fake_urlopen(request, timeout):
            requests.append((request, timeout))
            return FakeResponse(b"RIFF fake wav")

        result = local_providers.request_thorsten_audio(
            "Hallo.",
            voice="thorsten-high",
            tts_url="http://127.0.0.1:5500/tts",
            piper_model="",
            timeout_seconds=15,
            urlopen_fn=fake_urlopen,
        )

        self.assertEqual(result, b"RIFF fake wav")
        request, timeout = requests[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:5500/tts")
        self.assertEqual(timeout, 15)
        body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(body["text"], "Hallo.")
        self.assertEqual(body["voice"], "thorsten-high")

    def test_piper_gets_utf8_text_whatever_the_system_encoding(self):
        def fake_run(command, input, env, encoding=None, **_kwargs):
            # Without an encoding, a Western European Windows uses cp1252.
            self.assertEqual(input.encode(encoding or "cp1252").decode("utf-8"), "Dvořák → Köln\n")
            self.assertEqual(env["PYTHONUTF8"], "1")
            self.assertIn("PATH", env)
            Path(command[command.index("--output_file") + 1]).write_bytes(b"RIFF")
            return mock.Mock(returncode=0)

        audio = local_providers.thorsten_audio_from_piper("Dvořák → Köln", piper_model="voice.onnx", run_fn=fake_run)
        self.assertEqual(audio, b"RIFF")

    def test_libretranslate_connection_error_names_provider_and_url(self):
        def fake_urlopen(_request, timeout=None):
            raise URLError("offline")

        with self.assertRaisesRegex(
            RuntimeError,
            r"Could not reach LibreTranslate at http://127\.0\.0\.1:5000/translate",
        ):
            local_providers.translate_sentences_with_libretranslate(
                ["Hallo."],
                api_url="http://127.0.0.1:5000",
                urlopen_fn=fake_urlopen,
            )


if __name__ == "__main__":
    unittest.main()

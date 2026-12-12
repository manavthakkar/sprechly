import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import tts


class TtsModuleTests(unittest.TestCase):
    def test_builds_voice_preview_paths_from_injected_root(self):
        root = Path("/tmp/sprechly-voice-previews")

        self.assertEqual(tts.normalize_voice_name("ECHO"), "echo")
        self.assertEqual(tts.voice_preview_asset_filename("ECHO"), "echo.mp3")
        self.assertEqual(
            tts.voice_preview_asset_path("ECHO", voice_preview_dir=root),
            root / "echo.mp3",
        )
        self.assertEqual(
            tts.voice_preview_asset_url("ECHO"),
            "/assets/voice-previews/echo.mp3",
        )

    def test_builds_voice_preview_urls_and_tts_payload_with_explicit_dependencies(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            preview_dir = Path(tmpdir) / "preview"
            preview_dir.mkdir(parents=True, exist_ok=True)
            for voice in ["alloy", "echo"]:
                (preview_dir / f"{voice}.mp3").write_bytes(b"preview")

            preview_urls = tts.build_voice_preview_urls(
                supported_voice_options=["alloy", "echo"],
                voice_preview_dir=preview_dir,
                normalize_voice_name_fn=lambda voice, **_kwargs: voice.lower(),
            )
            payload = tts.request_tts_audio(
                "Hallo",
                voice="Echo",
                instructions="  Sag langsam  ",
                post_json_fn=lambda url, body, timeout_seconds: {"url": url, "body": body, "timeout": timeout_seconds},
                normalize_voice_name_fn=lambda voice, **_kwargs: voice.lower(),
                resolve_voice_instructions_fn=lambda instructions, **_kwargs: instructions.strip(),
                supported_voice_options=["alloy", "echo"],
                default_voice="alloy",
                default_instructions="Default",
                speech_api_url="https://example.invalid/speech",
                voice_model="tts-model",
                speech_format="mp3",
            )

        self.assertEqual(preview_urls, {"alloy": "/assets/voice-previews/alloy.mp3", "echo": "/assets/voice-previews/echo.mp3"})
        self.assertEqual(payload["url"], "https://example.invalid/speech")
        self.assertEqual(payload["timeout"], 120)
        self.assertEqual(payload["body"]["model"], "tts-model")
        self.assertEqual(payload["body"]["input"], "Hallo")
        self.assertEqual(payload["body"]["voice"], "echo")
        self.assertEqual(payload["body"]["response_format"], "mp3")
        self.assertIn("Sag langsam", payload["body"]["instructions"])
        self.assertIn("Read the input text exactly as written", payload["body"]["instructions"])
        self.assertIn("Do not omit", payload["body"]["instructions"])

    def test_stalled_paid_speech_times_out_without_a_second_request(self):
        with (
            mock.patch.object(server, "require_api_key", return_value="test"),
            mock.patch.object(server, "SPEECH_API_TIMEOUT_SECONDS", 15),
            mock.patch.object(server, "urlopen", side_effect=TimeoutError) as opener,
            self.assertRaisesRegex(RuntimeError, "timed out"),
        ):
            server.request_tts_audio("Hallo")
        opener.assert_called_once()
        self.assertEqual(opener.call_args.kwargs["timeout"], 15)

    def test_tts_payload_always_enforces_verbatim_reading(self):
        payload = tts.speech_request_payload(
            "Das Würstchen ist lecker. Ich esse das Würstchen. Ich kaufe das Würstchen.",
            voice="alloy",
            instructions="Use a warm tone.",
            supported_voice_options=["alloy"],
        )

        self.assertIn("Use a warm tone.", payload["instructions"])
        self.assertIn("Speak every sentence once, in order.", payload["instructions"])
        self.assertIn("Do not omit", payload["instructions"])

    def test_server_keeps_voice_wrapper_patch_points(self):
        with (
            mock.patch.object(server, "SUPPORTED_VOICE_OPTIONS", ["alpha", "beta"]),
            mock.patch.object(server, "DEFAULT_VOICE_NAME", "alpha"),
            mock.patch.object(server, "DEFAULT_VOICE_INSTRUCTIONS", "Default"),
            mock.patch.object(server, "VOICE_PREVIEW_DIR", Path("/tmp/preview")),
        ):
            self.assertEqual(server.normalize_voice_name("beta"), "beta")
            self.assertEqual(server.resolve_voice_instructions("  Keep  "), "Keep")
            self.assertEqual(server.voice_preview_asset_filename("beta"), "beta.mp3")


if __name__ == "__main__":
    unittest.main()

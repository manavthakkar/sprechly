import tempfile
import unittest
import json
from pathlib import Path
from unittest import mock

import server


class TruncatedResponse:
    headers = {"Content-Length": "12"}

    def __init__(self):
        self.reads = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self, _size=-1):
        self.reads += 1
        if self.reads == 1:
            return b"partial"
        return b""


class LocalProviderRuntimeTests(unittest.TestCase):
    def test_on_demand_libretranslate_start_never_leaves_setup_busy(self):
        for failure in (None, "spawn", "wait"):
            with (
                self.subTest(failure=failure),
                mock.patch.object(server, "LOCAL_PROVIDER_PROGRESS", {"active": False}),
                mock.patch.object(server, "LOCAL_LIBRETRANSLATE_PROCESS", None),
                mock.patch.object(server, "LIBRETRANSLATE_MANAGED", True),
                mock.patch.object(server, "local_provider_libretranslate_ready", return_value=False),
                mock.patch.object(server, "libretranslate_translation_status", return_value={"installed": True}),
                mock.patch.object(server, "require_uv_binary", return_value="uv"),
                mock.patch.object(server, "local_provider_tool_env", return_value={}),
                mock.patch.object(server.subprocess, "Popen") as spawn,
                mock.patch.object(server, "wait_for_local_libretranslate") as wait,
            ):
                if failure:
                    (spawn if failure == "spawn" else wait).side_effect = RuntimeError(failure)
                    with self.assertRaisesRegex(RuntimeError, failure):
                        server.ensure_libretranslate_running()
                else:
                    server.ensure_libretranslate_running()
                    wait.assert_called_once()
                self.assertFalse(server.local_provider_progress()["active"])

    def test_local_provider_status_reports_installed_voice_ready(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            piper = root / "bin" / "piper"
            piper.parent.mkdir()
            piper.write_text("#!/bin/sh\n", encoding="utf-8")
            piper.chmod(0o755)
            models = {}
            for voice in server.DEFAULT_THORSTEN_VOICE_OPTIONS:
                model = root / "thorsten" / f"{voice}.onnx"
                models[voice] = str(model)
            medium_model = Path(models["thorsten-medium"])
            medium_model.parent.mkdir()
            medium_model.write_bytes(b"model")
            Path(f"{medium_model}.json").write_bytes(b"config")

            with (
                mock.patch.object(server, "THORSTEN_PIPER_MODELS", models),
                mock.patch.object(server, "THORSTEN_PIPER_BIN", str(piper)),
                mock.patch.object(server, "THORSTEN_TTS_URL", ""),
                mock.patch.object(server, "THORSTEN_PIPER_CONFIG", ""),
                mock.patch.object(server, "libretranslate_translation_status", return_value={
                    "ready": True,
                    "libretranslate_ready": False,
                }),
            ):
                status = server.local_provider_status()

        voices = {voice["voice"]: voice for voice in status["voices"]}
        self.assertTrue(voices["thorsten-medium"]["ready"])
        self.assertFalse(voices["thorsten-high"]["ready"])
        self.assertTrue(status["ready"])

    def test_local_provider_status_honors_configured_voice_options(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            piper = root / "bin" / "piper"
            piper.parent.mkdir()
            piper.write_text("#!/bin/sh\n", encoding="utf-8")
            piper.chmod(0o755)
            medium_model = root / "thorsten" / "thorsten-medium.onnx"
            medium_model.parent.mkdir()
            medium_model.write_bytes(b"model")
            Path(f"{medium_model}.json").write_bytes(b"config")
            models = {
                "thorsten-low": str(root / "thorsten" / "thorsten-low.onnx"),
                "thorsten-medium": str(medium_model),
                "thorsten-high": str(root / "thorsten" / "thorsten-high.onnx"),
            }

            with (
                mock.patch.object(server, "THORSTEN_VOICE_OPTIONS", ["thorsten-medium"]),
                mock.patch.object(server, "DEFAULT_THORSTEN_VOICE_NAME", "thorsten-medium"),
                mock.patch.object(server, "THORSTEN_PIPER_MODELS", models),
                mock.patch.object(server, "THORSTEN_PIPER_BIN", str(piper)),
                mock.patch.object(server, "THORSTEN_TTS_URL", ""),
                mock.patch.object(server, "THORSTEN_PIPER_CONFIG", ""),
                mock.patch.object(server, "libretranslate_translation_status", return_value={
                    "ready": True,
                    "libretranslate_ready": False,
                }),
            ):
                status = server.local_provider_status()
                normalized = server.normalize_thorsten_voice_name("thorsten-high")

        self.assertEqual(status["voice_options"], ["thorsten-medium"])
        self.assertEqual([voice["voice"] for voice in status["voices"]], ["thorsten-medium"])
        self.assertEqual(normalized, "thorsten-medium")

    def test_local_provider_status_requires_executable_piper(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            piper = root / "bin" / "piper"
            piper.parent.mkdir()
            piper.write_text("#!/bin/sh\n", encoding="utf-8")
            piper.chmod(0o644)
            model = root / "thorsten" / "thorsten-medium.onnx"
            model.parent.mkdir()
            model.write_bytes(b"model")
            Path(f"{model}.json").write_bytes(b"config")

            with (
                mock.patch.object(server, "THORSTEN_PIPER_MODELS", {"thorsten-medium": str(model)}),
                mock.patch.object(server, "THORSTEN_PIPER_BIN", str(piper)),
                mock.patch.object(server, "THORSTEN_TTS_URL", ""),
                mock.patch.object(server, "THORSTEN_PIPER_CONFIG", ""),
            ):
                status = server.thorsten_model_status("thorsten-medium")

        self.assertFalse(status["piper_available"])
        self.assertFalse(status["ready"])

    def test_install_local_provider_voice_downloads_model_and_config(self):
        model_path = Path("/tmp/sprechly-test-thorsten-high.onnx")
        status_payload = {"ready": True}

        with (
            mock.patch.object(server, "ensure_piper_wrapper") as piper_mock,
            mock.patch.object(server, "THORSTEN_TTS_URL", ""),
            mock.patch.object(server, "THORSTEN_PIPER_CONFIG", ""),
            mock.patch.object(server, "THORSTEN_PIPER_MODELS", {
                **server.THORSTEN_PIPER_MODELS,
                "thorsten-high": str(model_path),
            }),
            mock.patch.object(server, "download_provider_file") as download_mock,
            mock.patch.object(server, "install_libretranslate_translation_package") as translation_mock,
            mock.patch.object(server, "ensure_libretranslate_running") as libre_mock,
            mock.patch.object(server, "local_provider_status", return_value=status_payload),
        ):
            result = server.install_local_provider_voice("thorsten-high", force=True)

        self.assertEqual(result, status_payload)
        piper_mock.assert_called_once()
        self.assertEqual(download_mock.call_count, 2)
        self.assertEqual(download_mock.call_args_list[0].args[1], model_path)
        self.assertEqual(download_mock.call_args_list[1].args[1], Path(f"{model_path}.json"))
        self.assertTrue(download_mock.call_args_list[0].kwargs["force"])
        self.assertTrue(download_mock.call_args_list[1].kwargs["force"])
        translation_mock.assert_called_once()
        libre_mock.assert_called_once()

    def test_download_provider_file_rejects_cleanly_truncated_download(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "voice.onnx"

            with mock.patch.object(server, "urlopen", return_value=TruncatedResponse()):
                with self.assertRaises(server.ContentTooShortError):
                    server.download_provider_file(
                        "https://example.test/voice.onnx",
                        target,
                        "downloading_model",
                        "thorsten-medium",
                    )

            self.assertFalse(target.exists())
            self.assertEqual(list(target.parent.glob("voice.onnx.*.download")), [])

    def test_ensure_piper_wrapper_quotes_paths_with_spaces(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "provider dir"
            piper = root / "bin" / "piper"
            uv = str(root / "uv bin" / "uv")
            tool_env = {
                "UV_CACHE_DIR": str(root / "uv cache"),
                "UV_TOOL_DIR": str(root / "uv tools"),
            }

            with (
                mock.patch.object(server, "THORSTEN_PIPER_BIN", str(piper)),
                mock.patch.object(server, "require_uv_binary", return_value=uv),
                mock.patch.object(server, "local_provider_tool_env", return_value=tool_env),
                mock.patch.object(server.shutil, "which", return_value=None),
                mock.patch.object(server.subprocess, "run"),
            ):
                result = server.ensure_piper_wrapper()

            content = Path(result).read_text(encoding="utf-8")
        self.assertIn(f"export UV_CACHE_DIR='{tool_env['UV_CACHE_DIR']}'", content)
        self.assertIn(f"export UV_TOOL_DIR='{tool_env['UV_TOOL_DIR']}'", content)
        self.assertIn(f"exec '{uv}' tool run --from piper-tts piper \"$@\"", content)

    def test_thorsten_status_respects_configured_piper_config_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            piper = root / "bin" / "piper"
            piper.parent.mkdir()
            piper.write_text("#!/bin/sh\n", encoding="utf-8")
            piper.chmod(0o755)
            model = root / "models" / "thorsten.onnx"
            config = root / "configs" / "custom.json"
            model.parent.mkdir()
            config.parent.mkdir()
            model.write_bytes(b"model")
            config.write_bytes(b"config")

            with (
                mock.patch.object(server, "THORSTEN_PIPER_MODELS", {"thorsten-medium": str(model)}),
                mock.patch.object(server, "THORSTEN_PIPER_BIN", str(piper)),
                mock.patch.object(server, "THORSTEN_TTS_URL", ""),
                mock.patch.object(server, "THORSTEN_PIPER_CONFIG", str(config)),
            ):
                status = server.thorsten_model_status("thorsten-medium")

        self.assertEqual(status["config_path"], str(config))
        self.assertTrue(status["config_installed"])
        self.assertTrue(status["ready"])

    def test_install_local_provider_skips_piper_setup_for_http_thorsten(self):
        status_payload = {"ready": True}

        with (
            mock.patch.object(server, "THORSTEN_TTS_URL", "http://127.0.0.1:8765/tts"),
            mock.patch.object(server, "ensure_piper_wrapper") as piper_mock,
            mock.patch.object(server, "download_provider_file") as download_mock,
            mock.patch.object(server, "install_libretranslate_translation_package") as translation_mock,
            mock.patch.object(server, "ensure_libretranslate_running") as libre_mock,
            mock.patch.object(server, "local_provider_status", return_value=status_payload),
        ):
            result = server.install_local_provider_voice("thorsten-high")

        self.assertEqual(result, status_payload)
        piper_mock.assert_not_called()
        download_mock.assert_not_called()
        translation_mock.assert_called_once()
        libre_mock.assert_called_once()

    def test_translation_status_uses_app_data_argos_package(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            package_dir = Path(tmpdir) / "packages"
            metadata_dir = package_dir / "translate-de_en"
            metadata_dir.mkdir(parents=True)
            (metadata_dir / "metadata.json").write_text(
                json.dumps({
                    "from_code": "de",
                    "to_code": "en",
                    "package_version": "1.2",
                }),
                encoding="utf-8",
            )
            (metadata_dir / "model.bin").write_bytes(b"model")

            with (
                mock.patch.object(server, "LIBRETRANSLATE_MODELS_DIR", package_dir),
                mock.patch.object(server, "LIBRETRANSLATE_MANAGED", True),
                mock.patch.object(server, "local_provider_libretranslate_ready", return_value=False),
            ):
                status = server.libretranslate_translation_status()

        self.assertTrue(status["installed"])
        self.assertTrue(status["ready"])
        self.assertEqual(status["package"]["version"], "1.2")
        self.assertGreater(status["size_bytes"], 0)


if __name__ == "__main__":
    unittest.main()

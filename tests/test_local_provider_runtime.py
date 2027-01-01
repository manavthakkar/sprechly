import errno
import os
import ssl
import tempfile
import unittest
import hashlib
import io
import json
import zipfile
from contextlib import redirect_stdout
from http.client import IncompleteRead
from pathlib import Path
from unittest import mock

from tests.test_local_thorsten_runner import load_runner_module

import server
from sprechly import local_voices


def write_fake_command(path):
    """A command shutil.which finds at path, as uv installs it: piper.exe on Windows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    command = path.with_suffix(".exe") if os.name == "nt" else path
    command.write_text("#!/bin/sh\n", encoding="utf-8")
    command.chmod(0o755)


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
    def setUp(self):
        patcher = mock.patch.object(server, "supertonic_ready", return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_on_demand_libretranslate_start_never_leaves_setup_busy(self):
        for failure in (None, "spawn", "wait"):
            with (
                self.subTest(failure=failure),
                mock.patch.object(server, "LOCAL_PROVIDER_PROGRESS", {"active": False}),
                mock.patch.object(server, "LOCAL_LIBRETRANSLATE_PROCESS", None),
                mock.patch.object(server, "LIBRETRANSLATE_MANAGED", True),
                mock.patch.object(server, "local_provider_libretranslate_ready", return_value=False),
                mock.patch.object(server, "libretranslate_translation_status", return_value={"installed": True, "ready": True}),
                mock.patch.object(server.local_downloads, "write_empty_model_list"),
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
            write_fake_command(piper)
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
            write_fake_command(piper)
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

        self.assertEqual(status["voice_options"], [*local_voices.SUPERTONIC_VOICES, "thorsten-medium"])
        self.assertEqual([voice["voice"] for voice in status["voices"]], status["voice_options"])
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
            mock.patch.object(server, "ensure_piper") as piper_mock,
            mock.patch.object(server, "THORSTEN_TTS_URL", ""),
            mock.patch.object(server, "THORSTEN_PIPER_CONFIG", ""),
            mock.patch.object(server, "THORSTEN_PIPER_MODELS", {
                **server.THORSTEN_PIPER_MODELS,
                "thorsten-high": str(model_path),
            }),
            mock.patch.object(server, "download_provider_file") as download_mock,
            mock.patch.object(server, "install_libretranslate_translation_package") as translation_mock,
            mock.patch.object(server, "install_local_tool"),
            mock.patch.object(server, "ensure_libretranslate_running") as libre_mock,
            mock.patch.object(server, "local_provider_status", return_value=status_payload),
        ):
            result = server.install_local_provider_voice("thorsten-high")

        self.assertEqual(result, status_payload)
        piper_mock.assert_called_once()
        self.assertEqual(download_mock.call_count, 2)
        self.assertEqual(download_mock.call_args_list[0].args[1], model_path)
        self.assertEqual(download_mock.call_args_list[1].args[1], Path(f"{model_path}.json"))
        translation_mock.assert_called_once()
        libre_mock.assert_called_once()

    def test_each_part_installs_alone_and_without_starting_libretranslate(self):
        for part, calls in (("voice", ["ensure_piper"]), ("translation", ["package", "libretranslate"])):
            done = []
            with (
                self.subTest(part=part),
                mock.patch.object(server, "THORSTEN_TTS_URL", ""),
                mock.patch.object(server, "LIBRETRANSLATE_MANAGED", True),
                mock.patch.object(server, "ensure_piper", side_effect=lambda: done.append("ensure_piper")),
                mock.patch.object(server, "download_provider_file"),
                mock.patch.object(server, "install_libretranslate_translation_package",
                                  side_effect=lambda: done.append("package")),
                mock.patch.object(server, "install_local_tool", side_effect=done.append),
                mock.patch.object(server, "ensure_libretranslate_running") as start,
                mock.patch.object(server, "local_provider_status", return_value={}),
            ):
                server.install_local_provider_voice("thorsten-high", part=part)
                self.assertEqual(done, calls)
                start.assert_not_called()
                self.assertEqual(server.local_provider_progress()["part"], part)

    def test_old_piper_cannot_trigger_installation_from_audio_or_ai_generation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            command = root / "bin" / "piper"
            write_fake_command(command)
            model = root / "voice.onnx"
            model.write_bytes(b"voice")
            Path(f"{model}.json").write_bytes(b"config")
            with (
                mock.patch.object(server, "LOCAL_PROVIDERS_DIR", root),
                mock.patch.object(server, "CACHE_DIR", root / "cache"),
                mock.patch.object(server, "THORSTEN_PIPER_BIN", str(command)),
                mock.patch.object(server, "THORSTEN_PIPER_MODELS", dict.fromkeys(server.THORSTEN_VOICE_OPTIONS, str(model))),
                mock.patch.object(server, "THORSTEN_PIPER_CONFIG", ""),
                mock.patch.object(server, "THORSTEN_TTS_URL", ""),
                mock.patch.object(server, "libretranslate_translation_status", return_value={
                    "ready": True, "libretranslate_ready": True,
                }),
                mock.patch.object(server, "install_local_tool") as install,
                mock.patch.object(server, "call_responses_json") as ai,
                mock.patch.object(server.local_provider_service, "request_thorsten_audio") as speak,
            ):
                status = server.local_provider_status()
                self.assertFalse(status["downloads"]["voice"])
                self.assertEqual({(voice["installed"], voice["ready"]) for voice in status["voices"]
                                  if voice["voice"] in server.THORSTEN_VOICE_OPTIONS}, {(True, False)})
                self.assertEqual(status["default_voice"], server.DEFAULT_THORSTEN_VOICE_NAME)
                with self.assertRaisesRegex(RuntimeError, "Download"):
                    server.request_vocab_sentence_audio("Das Haus ist alt.")
                with self.assertRaisesRegex(RuntimeError, "Downloads"):
                    server.request_thorsten_audio("Hallo.")
                with self.assertRaisesRegex(ValueError, "Download"):
                    server.create_item_from_description("anything", provider="local")
                install.assert_not_called()
                speak.assert_not_called()
                ai.assert_not_called()

    def test_on_demand_translation_never_installs_a_missing_program(self):
        with (
            mock.patch.object(server, "LOCAL_LIBRETRANSLATE_PROCESS", None),
            mock.patch.object(server, "LIBRETRANSLATE_MANAGED", True),
            mock.patch.object(server, "local_provider_libretranslate_ready", return_value=False),
            mock.patch.object(server, "libretranslate_translation_status", return_value={"installed": True, "ready": False}),
            mock.patch.object(server, "install_local_tool") as install,
        ):
            with self.assertRaisesRegex(RuntimeError, "Downloads"):
                server.ensure_libretranslate_running()
            install.assert_not_called()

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

    def test_failed_downloads_report_a_readable_error(self):
        hint = "Check your internet connection and free disk space, then try again."
        progress = {}
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            mock.patch.object(server, "LIBRETRANSLATE_DATA_DIR", Path(tmpdir)),
            mock.patch.object(server, "LIBRETRANSLATE_MANAGED", True),
            mock.patch.object(server, "LIBRETRANSLATE_MODELS_DIR", Path(tmpdir)),
            mock.patch.object(server, "ensure_piper"),
            mock.patch.object(server, "update_local_provider_progress", side_effect=progress.update),
            mock.patch.object(server, "urlopen", side_effect=server.URLError("refused")),
            mock.patch.object(server, "THORSTEN_PIPER_MODELS", {"thorsten-high": f"{tmpdir}/voice.onnx"}),
            mock.patch.object(server.sys, "stderr", io.StringIO()) as log,
        ):
            for tts_url, what in (
                ("http://127.0.0.1:8765/tts", "the German to English translation model"),
                ("", "Thorsten High"),
            ):
                with self.subTest(what=what), mock.patch.object(server, "THORSTEN_TTS_URL", tts_url):
                    with self.assertRaises(RuntimeError) as raised:
                        server.install_local_provider_voice("thorsten-high")
                    self.assertEqual(str(raised.exception), f"Could not download {what}. {hint}")
                    self.assertEqual(progress["error"], str(raised.exception))
            # The technical cause stays in the terminal.
            self.assertIn("refused", log.getvalue())

    def test_backups_are_used_only_when_the_original_fails(self):
        files = {"original": b"changed", "backup": b"voice"}
        wanted = hashlib.sha256(b"voice").hexdigest()

        def answer(request, **_kwargs):
            opened.append(request.full_url.rsplit("/", 1)[-1])
            if files[opened[-1]] is None:
                response = mock.MagicMock(headers={})
                response.__enter__.return_value = response
                response.__exit__.return_value = False
                response.read.side_effect = IncompleteRead(b"half")
                return response
            response = io.BytesIO(files[opened[-1]])
            response.headers = {}
            return response

        runner = load_runner_module()
        for original, expected in (
            (b"voice", ["original"]),
            (b"changed", ["original", "backup"]),
            (None, ["original", "backup"]),
        ):
            opened = []
            files["original"] = original
            with (
                self.subTest(expected=expected),
                tempfile.TemporaryDirectory() as tmpdir,
                mock.patch.object(server, "urlopen", side_effect=answer),
                mock.patch.object(server, "update_local_provider_progress"),
                mock.patch.object(server.sys, "stderr", io.StringIO()),
            ):
                target = Path(tmpdir) / "voice.onnx"
                server.download_provider_file("https://example.test/original", target, "downloading_model", "",
                                              sha256=wanted, backup_url="https://example.test/backup")
                self.assertEqual(target.read_bytes(), b"voice")
                self.assertEqual(opened, expected)
                opened.clear()
                target.unlink()
                with mock.patch.object(runner, "urlopen", side_effect=answer), redirect_stdout(io.StringIO()):
                    runner.download_if_missing("https://example.test/original", target, wanted,
                                               "https://example.test/backup")
                self.assertEqual(target.read_bytes(), b"voice")
            self.assertEqual(opened, expected)

    def test_network_errors_try_the_backup_but_disk_errors_do_not(self):
        for exc, expected in (
            (ssl.SSLError(1, "record layer failure"), ["original", "backup"]),
            (OSError(errno.ENETUNREACH, "Network is unreachable"), ["original", "backup"]),
            (OSError(errno.ENOSPC, "No space left on device"), ["original"]),
        ):
            opened = []

            def answer(request, **_kwargs):
                opened.append(request.full_url.rsplit("/", 1)[-1])
                response = io.BytesIO(b"voice")
                response.headers = {}
                if opened[-1] == "original":
                    response.read = mock.Mock(side_effect=exc)
                return response

            with (
                self.subTest(exc=exc),
                tempfile.TemporaryDirectory() as tmpdir,
                mock.patch.object(server, "urlopen", side_effect=answer),
                mock.patch.object(server, "update_local_provider_progress"),
                mock.patch.object(server.sys, "stderr", io.StringIO()),
            ):
                target = Path(tmpdir) / "voice.onnx"
                args = ("https://example.test/original", target, "downloading_model", "")
                if len(expected) == 1:
                    with self.assertRaises(OSError):
                        server.download_provider_file(*args, backup_url="https://example.test/backup")
                    self.assertEqual(list(Path(tmpdir).iterdir()), [])
                else:
                    server.download_provider_file(*args, backup_url="https://example.test/backup")
                    self.assertEqual(target.read_bytes(), b"voice")
                self.assertEqual(opened, expected)

    def test_disk_io_failure_during_replace_does_not_try_backup(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "voice"
            target.write_bytes(b"previous")
            response = io.BytesIO(b"voice")
            response.headers = {}
            with (
                mock.patch.object(server, "urlopen", return_value=response) as opened,
                mock.patch.object(server, "update_local_provider_progress"),
                mock.patch.object(Path, "replace", side_effect=OSError(errno.EIO, "disk error")),
                self.assertRaisesRegex(OSError, "disk error"),
            ):
                server.download_provider_file("https://example.test/voice", target, "downloading_model", "",
                                              backup_url="https://example.test/backup",
                                              sha256=hashlib.sha256(b"voice").hexdigest())
            opened.assert_called_once()
            self.assertEqual(target.read_bytes(), b"previous")
            self.assertEqual(list(target.parent.iterdir()), [target])

    def test_both_installers_replace_a_wrong_cached_archive_and_reuse_a_valid_one_offline(self):
        runner = load_runner_module()
        expected = hashlib.sha256(b"model").hexdigest()
        url = "https://example.test/translation.argosmodel"
        for module in (server, runner):
            with self.subTest(module=module.__name__), tempfile.TemporaryDirectory() as tmpdir:
                target = Path(tmpdir) / "translation-model.argosmodel"
                target.write_bytes(b"stale")
                response = io.BytesIO(b"model")
                response.headers = {"Content-Length": "5"}
                with (
                    mock.patch.object(module, "urlopen", return_value=response) as opened,
                    mock.patch.object(server, "update_local_provider_progress") as progress,
                    redirect_stdout(io.StringIO()),
                ):
                    for _ in range(2):
                        if module is server:
                            server.download_provider_file(url, target, "downloading_translation_model", "", sha256=expected)
                        else:
                            runner.download_if_missing(url, target, expected)
                        self.assertEqual(target.read_bytes(), b"model")
                    opened.assert_called_once()
                    if module is server:
                        self.assertEqual(progress.call_args.kwargs["percent"], 100)

    def test_voice_status_rechecks_replaced_managed_files_and_preserves_custom_models(self):
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            mock.patch.object(server, "LOCAL_PROVIDERS_DIR", Path(tmpdir)),
            mock.patch.object(server, "THORSTEN_TTS_URL", ""),
            mock.patch.object(server, "THORSTEN_PIPER_CONFIG", ""),
            mock.patch.object(server, "update_local_provider_progress"),
            mock.patch.object(server, "urlopen", side_effect=server.URLError("offline")) as opened,
        ):
            voice = "thorsten-high"
            model = Path(tmpdir) / "thorsten" / "de_DE-thorsten-high.onnx"
            model.parent.mkdir()
            config = Path(f"{model}.json")
            model.write_bytes(b"model")
            config.write_bytes(b"config")
            files = server.THORSTEN_PIPER_DOWNLOADS[voice]
            with (
                mock.patch.dict(server.THORSTEN_PIPER_MODELS, {voice: str(model)}),
                mock.patch.dict(files["model"], sha256=hashlib.sha256(b"model").hexdigest()),
                mock.patch.dict(files["config"], sha256=hashlib.sha256(b"config").hexdigest()),
            ):
                self.assertTrue(server.thorsten_model_status(voice)["installed"])
                replacement = model.with_suffix(".tmp")
                replacement.write_bytes(b"wrong")
                replacement.replace(model)
                self.assertFalse(server.thorsten_model_status(voice)["installed"])
                with self.assertRaises(server.URLError):
                    server.download_thorsten_voice(voice)
                self.assertEqual(model.read_bytes(), b"wrong")
                self.assertEqual(config.read_bytes(), b"config")
            custom = model.rename(Path(tmpdir) / "custom.onnx")
            custom_config = config.rename(Path(tmpdir) / "custom.json")
            with (
                mock.patch.dict(server.THORSTEN_PIPER_MODELS, {voice: str(custom)}),
                mock.patch.object(server, "THORSTEN_PIPER_CONFIG", str(custom_config)),
            ):
                server.download_thorsten_voice(voice)
                self.assertTrue(server.thorsten_model_status(voice)["installed"])
            opened.assert_called_once()

    def test_downloads_falls_back_to_medium_but_a_picked_voice_is_never_swapped(self):
        half, disk_full = IncompleteRead(b"half"), OSError(errno.ENOSPC, "No space left on device")

        def download(voice):
            tried.append(voice)
            if voice in broken:
                raise failure

        own = {"thorsten-high": "high.onnx", "thorsten-medium": "medium.onnx"}
        shared = dict.fromkeys(own, "custom.onnx")
        for part, broken, models, voices, works, failure in (
            ("voice", {"thorsten-high"}, own, ["thorsten-high", "thorsten-medium"], True, half),
            ("voice", {"thorsten-high"}, own, ["thorsten-high"], False, disk_full),
            ("voice", {"thorsten-high"}, own, ["thorsten-high"], False, OSError(errno.EIO, "disk error")),
            ("voice", {"thorsten-high", "thorsten-medium"}, own, ["thorsten-high", "thorsten-medium"], False, half),
            ("", {"thorsten-high"}, own, ["thorsten-high"], False, half),
            # Medium's config must not land next to a High model.
            ("voice", {"thorsten-high"}, shared, ["thorsten-high"], False, half),
        ):
            tried = []
            with (
                self.subTest(part=part, broken=broken, models=models, failure=failure),
                mock.patch.object(server, "THORSTEN_PIPER_MODELS", models),
                mock.patch.object(server, "THORSTEN_TTS_URL", ""),
                mock.patch.object(server, "THORSTEN_PIPER_CONFIG", ""),
                mock.patch.object(server, "ensure_piper"),
                mock.patch.object(server, "download_thorsten_voice", side_effect=download),
                mock.patch.object(server, "local_provider_status", return_value={}),
                mock.patch.object(server.sys, "stderr", io.StringIO()),
            ):
                if works:
                    server.install_local_provider_voice("thorsten-high", part=part)
                else:
                    with self.assertRaisesRegex(RuntimeError, "^Could not download Thorsten High"):
                        server.install_local_provider_voice("thorsten-high", part=part)
            self.assertEqual(tried, voices)

    def test_card_audio_uses_the_installed_voice_when_the_default_is_missing(self):
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            mock.patch.object(server, "CACHE_DIR", Path(tmpdir)),
            mock.patch.object(server, "thorsten_model_status",
                              side_effect=lambda voice: dict.fromkeys(("installed", "ready"), voice == "thorsten-medium")),
            mock.patch.object(server, "request_thorsten_audio", return_value=b"wav") as audio,
        ):
            self.assertEqual(server.request_vocab_review_audio("Das Haus ist alt."), b"wav")
        self.assertEqual(audio.call_args.kwargs["voice"], "thorsten-medium")

    def test_changed_download_is_refused(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "voice.onnx"
            for sha256, accepted in ((hashlib.sha256(b"voice").hexdigest(), True), ("0" * 64, False)):
                response = io.BytesIO(b"voice")
                response.headers = {}
                with self.subTest(accepted=accepted), mock.patch.object(server, "urlopen", return_value=response) as opened:
                    arguments = ("https://example.test/voice.onnx", target, "downloading_model", "thorsten-high")
                    if accepted:
                        server.download_provider_file(*arguments, sha256=sha256)
                        self.assertEqual(target.read_bytes(), b"voice")
                        # Argos answers 403 to Python's default client name.
                        self.assertTrue(opened.call_args.args[0].get_header("User-agent"))
                        target.unlink()
                    else:
                        with self.assertRaises(server.URLError):
                            server.download_provider_file(*arguments, sha256=sha256)
                        self.assertEqual(list(Path(tmpdir).iterdir()), [])

    def test_tool_is_installed_once_at_the_pinned_version(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            receipt = root / "uv-tools" / "piper-tts" / "uv-receipt.toml"
            # The launcher of an earlier version asked PyPI on every start.
            command = root / "bin" / "piper"
            write_fake_command(command)

            def install(arguments, **_kwargs):
                self.assertEqual(arguments[-1], "piper-tts==1.9.2")
                self.assertIn("--exclude-newer", arguments)
                receipt.parent.mkdir(parents=True)
                receipt.write_text('requirements = [{ name = "piper-tts", specifier = "==1.9.2" }]', encoding="utf-8")
                return mock.Mock(returncode=0)

            with (
                mock.patch.object(server, "LOCAL_PROVIDERS_DIR", root),
                mock.patch.object(server, "THORSTEN_PIPER_BIN", str(command)),
                mock.patch.object(server, "require_uv_binary", return_value="uv"),
                mock.patch.object(server, "local_provider_tool_env", return_value={}),
                mock.patch.object(server.sys, "stderr", io.StringIO()),
                mock.patch.object(server.subprocess, "run") as run,
            ):
                run.return_value = mock.Mock(returncode=2, stderr="no connection")
                with self.assertRaisesRegex(RuntimeError, "^Could not download the local voice program"):
                    server.ensure_piper()
                run.side_effect = install
                self.assertEqual(server.ensure_piper(), str(command))
                self.assertEqual(server.ensure_piper(), str(command))
                self.assertEqual(run.call_count, 2)

    def test_both_installers_repair_incomplete_translation_packages(self):
        runner = load_runner_module()
        archive = io.BytesIO()
        folder = "translate-de_en-1_3"
        with zipfile.ZipFile(archive, "w") as model:
            model.writestr(f"{folder}/metadata.json", json.dumps({"from_code": "de", "to_code": "en"}))
            for filename in ("model/model.bin", "model/config.json", "model/shared_vocabulary.json", "sentencepiece.model"):
                model.writestr(f"{folder}/{filename}", b"content")
        data = archive.getvalue()
        for module in (server, runner):
            with self.subTest(module=module.__name__), tempfile.TemporaryDirectory() as tmpdir:
                root = Path(tmpdir) / "libretranslate"
                packages = root / "packages"
                sentence = server.local_downloads.sentence_model_path(root)
                sentence.parent.mkdir(parents=True)
                sentence.write_bytes(b"sentence")
                with zipfile.ZipFile(archive) as model:
                    model.extractall(packages)
                with (
                    mock.patch.object(server, "LIBRETRANSLATE_MODELS_DIR", packages),
                    mock.patch.object(server, "LIBRETRANSLATE_DATA_DIR", root),
                    mock.patch.object(server, "LIBRETRANSLATE_MANAGED", True),
                    mock.patch.object(server, "local_provider_libretranslate_ready", return_value=False),
                    mock.patch.object(server, "local_tool_installed", return_value=True),
                    mock.patch.object(server, "update_local_provider_progress"),
                    mock.patch.dict(server.local_downloads.SENTENCE_MODEL, sha256=hashlib.sha256(b"sentence").hexdigest()),
                    mock.patch.dict(server.local_downloads.TRANSLATION_MODEL, sha256=hashlib.sha256(data).hexdigest()),
                    mock.patch.object(module, "urlopen") as opened,
                    redirect_stdout(io.StringIO()),
                ):
                    for filename in ("model/model.bin", "sentencepiece.model"):
                        damaged = packages / folder / filename
                        if filename == "model/model.bin":
                            damaged.unlink()
                        else:
                            damaged.write_bytes(b"")
                        self.assertFalse(server.libretranslate_translation_status()["ready"])
                        opened.return_value = io.BytesIO(data)
                        opened.return_value.headers = {}
                        for _ in range(2):
                            if module is server:
                                server.install_libretranslate_translation_package()
                            else:
                                runner.install_translation_model(root.parent)
                        opened.assert_called_once()
                        opened.reset_mock()
                        self.assertTrue(server.libretranslate_translation_status()["ready"])
                        self.assertEqual(damaged.read_bytes(), b"content")
                        self.assertEqual((root / "argos-translate" / "index.json").read_text(), "[]")

    def test_thorsten_status_respects_configured_piper_config_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            piper = root / "bin" / "piper"
            write_fake_command(piper)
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
            mock.patch.object(server, "ensure_piper") as piper_mock,
            mock.patch.object(server, "download_provider_file") as download_mock,
            mock.patch.object(server, "install_libretranslate_translation_package") as translation_mock,
            mock.patch.object(server, "install_local_tool"),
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
            (metadata_dir / "model").mkdir()
            for name in ("model/model.bin", "model/config.json", "model/shared_vocabulary.json", "sentencepiece.model"):
                (metadata_dir / name).write_bytes(b"model")

            with (
                mock.patch.object(server, "LIBRETRANSLATE_MODELS_DIR", package_dir),
                mock.patch.object(server, "LIBRETRANSLATE_DATA_DIR", Path(tmpdir)),
                mock.patch.object(server, "LIBRETRANSLATE_MANAGED", True),
                mock.patch.object(server, "local_provider_libretranslate_ready", return_value=False),
                mock.patch.object(server, "local_tool_installed", return_value=False) as tool,
                mock.patch.dict(server.local_downloads.SENTENCE_MODEL, sha256=hashlib.sha256(b"model").hexdigest()),
                mock.patch.object(server, "urlopen") as download,
                mock.patch.object(server, "update_local_provider_progress"),
            ):
                # Without the sentence model, translating would still need the internet.
                self.assertFalse(server.libretranslate_translation_status()["ready"])
                sentence = server.local_downloads.sentence_model_path(tmpdir)
                sentence.parent.mkdir(parents=True)
                for damaged in (b"", b"wrong"):
                    sentence.write_bytes(damaged)
                    self.assertFalse(server.libretranslate_translation_status()["ready"])
                download.return_value = io.BytesIO(b"model")
                download.return_value.headers = {}
                server.install_libretranslate_translation_package()
                # Only the missing file is downloaded.
                self.assertEqual(download.call_count, 1)
                self.assertFalse(server.libretranslate_translation_status()["ready"])
                tool.return_value = True
                status = server.libretranslate_translation_status()

        self.assertTrue(status["installed"])
        self.assertTrue(status["ready"])
        self.assertEqual(status["package"]["version"], "1.2")
        self.assertGreater(status["size_bytes"], 0)


if __name__ == "__main__":
    unittest.main()

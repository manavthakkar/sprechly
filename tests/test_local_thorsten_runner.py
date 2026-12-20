import io
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]


def load_runner_module():
    spec = importlib.util.spec_from_file_location(
        "run_local_thorsten",
        ROOT / "scripts" / "run_local_thorsten.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeProcess:
    def __init__(self, wait_error=None):
        self.returncode = None
        self.terminated = 0
        self.killed = 0
        self.wait_error = wait_error

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated += 1
        if self.wait_error is None:
            self.returncode = -15

    def kill(self):
        self.killed += 1
        self.returncode = -9

    def wait(self, timeout=None):
        if self.wait_error is not None and not self.killed:
            raise self.wait_error
        return self.returncode


class InterruptingResponse:
    def __init__(self):
        self.reads = 0
        self.headers = {}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self, _size=-1):
        self.reads += 1
        if self.reads == 1:
            return b"partial"
        raise OSError("download interrupted")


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


class LocalThorstenRunnerTests(unittest.TestCase):
    def test_download_if_missing_replaces_target_only_after_complete_download(self):
        runner = load_runner_module()

        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "voice.onnx"

            with mock.patch.object(runner, "urlopen", return_value=InterruptingResponse()):
                with self.assertRaisesRegex(OSError, "download interrupted"):
                    runner.download_if_missing("https://example.test/voice.onnx", target)

            self.assertFalse(target.exists())
            self.assertEqual(list(target.parent.glob("voice.onnx.*.download")), [])

    def test_download_if_missing_rejects_cleanly_truncated_download(self):
        runner = load_runner_module()

        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "voice.onnx"

            with mock.patch.object(runner, "urlopen", return_value=TruncatedResponse()):
                with self.assertRaises(runner.ContentTooShortError):
                    runner.download_if_missing("https://example.test/voice.onnx", target)

            self.assertFalse(target.exists())
            self.assertEqual(list(target.parent.glob("voice.onnx.*.download")), [])

    def test_download_if_missing_refuses_a_changed_file(self):
        runner = load_runner_module()

        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "voice.onnx"
            response = io.BytesIO(b"voice")
            response.headers = {}
            with mock.patch.object(runner, "urlopen", return_value=response):
                with self.assertRaisesRegex(runner.URLError, "not the expected file"):
                    runner.download_if_missing("https://example.test/voice.onnx", target, "0" * 64)
            self.assertEqual(list(Path(tmpdir).iterdir()), [])

    def test_installed_windows_tool_is_not_installed_again(self):
        runner = load_runner_module()
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            mock.patch.object(runner.local_downloads, "tool_is_current", return_value=True),
            mock.patch.object(runner.shutil, "which", side_effect=lambda command: f"{command}.exe"),
            mock.patch.object(runner.subprocess, "run") as run,
        ):
            runner.install_tool("piper-tts", Path(tmpdir), "uv")
        run.assert_not_called()

    def test_start_libretranslate_terminates_process_when_readiness_fails(self):
        runner = load_runner_module()
        process = FakeProcess()

        with (
            tempfile.TemporaryDirectory() as tmpdir,
            mock.patch.object(runner.subprocess, "Popen", return_value=process),
            mock.patch.object(runner, "wait_for_libretranslate", side_effect=RuntimeError("not ready")),
        ):
            with self.assertRaisesRegex(RuntimeError, "not ready"):
                runner.start_libretranslate(Path(tmpdir), "uv", 5035)

        self.assertEqual(process.terminated, 1)
        self.assertEqual(process.killed, 0)

    def test_wait_stops_when_libretranslate_exits_early(self):
        runner = load_runner_module()
        process = mock.Mock(**{"poll.return_value": 1})
        with (
            mock.patch.object(runner, "urlopen", side_effect=runner.URLError("refused")) as urlopen,
            mock.patch.object(runner.time, "sleep"),
        ):
            with self.assertRaisesRegex(RuntimeError, "did not become ready"):
                runner.wait_for_libretranslate(5035, process)
        self.assertEqual(urlopen.call_count, 1)

    def test_wait_keeps_polling_while_a_slow_first_start_does_not_answer(self):
        runner = load_runner_module()
        process = mock.Mock(**{"poll.return_value": None})
        ready = mock.MagicMock(status=200)
        ready.__enter__.return_value = ready
        with (
            mock.patch.object(runner, "urlopen", side_effect=[TimeoutError("timed out"), ConnectionResetError(), ready]) as urlopen,
            mock.patch.object(runner.time, "sleep"),
        ):
            runner.wait_for_libretranslate(5035, process)
        self.assertEqual(urlopen.call_count, 3)

    def test_start_libretranslate_keeps_models_under_provider_dir(self):
        runner = load_runner_module()
        process = FakeProcess()

        with tempfile.TemporaryDirectory() as tmpdir:
            provider_dir = Path(tmpdir) / "provider dir"
            with (
                mock.patch.object(runner.subprocess, "Popen", return_value=process) as popen_mock,
                mock.patch.object(runner, "wait_for_libretranslate"),
            ):
                runner.start_libretranslate(provider_dir, "uv", 5035)

            env = popen_mock.call_args.kwargs["env"]

        self.assertEqual(env["UV_CACHE_DIR"], str(provider_dir / "uv-cache"))
        self.assertEqual(env["UV_TOOL_DIR"], str(provider_dir / "uv-tools"))
        self.assertEqual(env["ARGOS_PACKAGES_DIR"], str(provider_dir / "libretranslate" / "packages"))
        self.assertEqual(env["XDG_DATA_HOME"], str(provider_dir / "libretranslate"))
        self.assertEqual(env["XDG_CACHE_HOME"], str(provider_dir / "libretranslate" / "cache"))
        self.assertEqual(env["XDG_CONFIG_HOME"], str(provider_dir / "libretranslate" / "config"))

    def test_terminate_process_kills_when_process_does_not_exit(self):
        runner = load_runner_module()
        process = FakeProcess(wait_error=subprocess.TimeoutExpired("libretranslate", 1))

        runner.terminate_process(process, timeout_seconds=1)

        self.assertEqual(process.terminated, 1)
        self.assertEqual(process.killed, 1)


if __name__ == "__main__":
    unittest.main()

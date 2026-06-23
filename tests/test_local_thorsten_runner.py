import importlib.util
import subprocess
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


class LocalThorstenRunnerTests(unittest.TestCase):
    def test_start_libretranslate_terminates_process_when_readiness_fails(self):
        runner = load_runner_module()
        process = FakeProcess()

        with (
            mock.patch.object(runner.subprocess, "Popen", return_value=process),
            mock.patch.object(runner, "wait_for_libretranslate", side_effect=RuntimeError("not ready")),
        ):
            with self.assertRaisesRegex(RuntimeError, "not ready"):
                runner.start_libretranslate(Path("/tmp/sprechly-provider"), "uv", 5035)

        self.assertEqual(process.terminated, 1)
        self.assertEqual(process.killed, 0)

    def test_terminate_process_kills_when_process_does_not_exit(self):
        runner = load_runner_module()
        process = FakeProcess(wait_error=subprocess.TimeoutExpired("libretranslate", 1))

        runner.terminate_process(process, timeout_seconds=1)

        self.assertEqual(process.terminated, 1)
        self.assertEqual(process.killed, 1)


if __name__ == "__main__":
    unittest.main()

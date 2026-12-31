import hashlib
import io
import json
import tarfile
import tempfile
import threading
import unittest
import uuid
import wave
from contextlib import redirect_stderr
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import server
from sprechly import local_downloads

SMALL = "german-small"


def archive_bytes(files):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w:bz2") as archive:
        for name, data in files.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
        link = tarfile.TarInfo("model/README.md")
        link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
        archive.addfile(link)
    return output.getvalue()


def recording(seconds=0.5):
    output = io.BytesIO()
    with wave.open(output, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(16000)
        file.writeframes(b"\x01\x00" * int(seconds * 16000))
    return output.getvalue()


class SpeechRecognitionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.models = self.root / "speech"
        self.downloads = []
        self.archives = {name: archive_bytes({
            **{f"model/{file}": f"{name} {file}".encode() for file in local_downloads.SPEECH_MODELS[name]["files"]},
            "model/test_wavs/de.wav": b"not needed",
            "../../outside.txt": b"not needed",
        }) for name in local_downloads.SPEECH_MODELS}
        pinned = {
            name: {**local_downloads.SPEECH_MODELS[name], "sha256": hashlib.sha256(data).hexdigest()}
            for name, data in self.archives.items()
        }
        self.tool = mock.Mock(return_value=True)
        for target, name, value in (
            (server, "LOCAL_PROVIDERS_DIR", self.root),
            (server, "SPEECH_MODELS_DIR", self.models),
            (server, "LOCAL_PROVIDER_PROGRESS", dict(server.LOCAL_PROVIDER_PROGRESS)),
            (server, "urlopen", self.download),
            (server, "install_local_tool", mock.Mock()),
            (server, "libretranslate_translation_status", mock.Mock(return_value={
                "ready": False, "libretranslate_ready": False,
            })),
            (server, "SPEECH_ENGINE", mock.Mock()),
            (local_downloads, "SPEECH_MODELS", pinned),
            (local_downloads, "tool_is_current", self.tool),
        ):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def download(self, request, timeout=None):
        url = getattr(request, "full_url", request)
        name = next(name for name, model in local_downloads.SPEECH_MODELS.items() if model["url"] == url)
        self.downloads.append(name)
        response = io.BytesIO(self.archives[name])
        response.headers = {"Content-Length": str(len(self.archives[name]))}
        return response

    def test_each_model_is_unpacked_and_the_last_one_set_up_is_used(self):
        self.assertEqual(server.recognition_status(), {"installed": [], "model": ""})
        status = server.install_speech_part("parakeet-v3")
        self.assertEqual(status["recognition"], {"installed": ["parakeet-v3"], "model": "parakeet-v3"})
        self.assertEqual(status["operation"]["phase"], "complete")
        server.install_local_tool.assert_called_with("sherpa-onnx")
        files = {path.name for path in (self.models / "parakeet-v3").iterdir()}
        self.assertEqual(files, {*local_downloads.SPEECH_MODELS["parakeet-v3"]["files"], "installed.json"})
        self.assertEqual((self.models / "parakeet-v3" / "encoder.int8.weights").read_bytes(),
                         b"parakeet-v3 encoder.int8.weights")

        self.assertEqual(server.install_speech_part(SMALL)["recognition"]["model"], SMALL)
        # Choosing an installed model again only switches.
        status = server.install_speech_part("parakeet-v3")
        self.assertEqual(status["recognition"], {"installed": ["parakeet-v3", SMALL], "model": "parakeet-v3"})
        self.assertEqual(self.downloads, ["parakeet-v3", SMALL])
        # No archive, staging folder or odd path is left behind.
        self.assertEqual({path.name for path in self.models.iterdir()}, {"parakeet-v3", SMALL, "recognition.txt"})
        self.assertFalse(list(self.root.parent.glob("outside.txt")))

    def test_the_supertonic_voices_use_the_same_program_and_change_no_recogniser(self):
        server.install_speech_part("parakeet-v3")
        server.install_speech_part(SMALL)
        self.assertFalse(server.supertonic_ready())
        status = server.install_speech_part("supertonic-3")
        self.assertEqual((status["operation"]["phase"], status["operation"]["part"]), ("complete", "supertonic-3"))
        self.assertTrue(status["downloads"]["supertonic-3"])
        self.assertEqual(status["recognition"], {"installed": ["parakeet-v3", SMALL], "model": SMALL})
        self.assertIn(("supertonic-woman", True), [(voice["voice"], voice["ready"]) for voice in status["voices"]])
        server.install_local_tool.assert_called_with("sherpa-onnx")
        self.assertEqual({path.name for path in (self.models / "supertonic-3").iterdir()},
                         {*local_downloads.SPEECH_MODELS["supertonic-3"]["files"], "installed.json"})
        # Without its program or with a damaged file the voices are gone.
        self.tool.return_value = False
        self.assertFalse(server.supertonic_ready())
        self.tool.return_value = True
        (self.models / "supertonic-3" / "voice.bin").write_bytes(b"cut")
        self.assertFalse(server.supertonic_ready())
        self.archives["supertonic-3"] = b"changed"
        with redirect_stderr(io.StringIO()), \
                self.assertRaisesRegex(RuntimeError, "Could not download the Supertonic voices"):
            server.install_speech_part("supertonic-3")

    def test_a_changed_or_incomplete_archive_installs_nothing(self):
        good = self.archives[SMALL]
        for data in (good + b"x", good[:-20], archive_bytes({"model/tokens.txt": b"only this"})):
            self.archives[SMALL] = data
            changed = data[:len(good)] == good
            pinned = {**local_downloads.SPEECH_MODELS[SMALL]}
            if not changed:
                pinned["sha256"] = hashlib.sha256(data).hexdigest()
            with self.subTest(size=len(data)), redirect_stderr(io.StringIO()), \
                    mock.patch.dict(local_downloads.SPEECH_MODELS, {SMALL: pinned}):
                with self.assertRaisesRegex(RuntimeError, "Could not download the speech recognition model"):
                    server.install_speech_part(SMALL)
                self.assertEqual(server.recognition_status()["installed"], [])
                self.assertEqual(server.local_provider_progress()["phase"], "error")
                self.assertEqual([path.name for path in self.models.iterdir()], [])

    def test_a_damaged_model_or_missing_program_is_not_ready(self):
        server.install_speech_part(SMALL)
        server.install_speech_part("parakeet-v3")
        (self.models / "parakeet-v3" / "tokens.txt").write_bytes(b"cut")
        self.assertEqual(server.recognition_status(), {"installed": [SMALL], "model": SMALL})
        self.tool.return_value = False
        self.assertEqual(server.recognition_status(), {"installed": [], "model": ""})
        with self.assertRaisesRegex(ValueError, "Settings → Downloads"):
            server.recognise_speech(io.BytesIO(recording()))

    def test_only_the_multilingual_model_gets_the_german_lead_in(self):
        self.assertTrue(server.SPEECH_LEAD_IN_PATH.is_file())
        server.SPEECH_ENGINE.request.return_value = ({"words": [{"word": "Guten", "start": 0, "end": 1}]}, b"")
        for model, lead_in in (("parakeet-v3", str(server.SPEECH_LEAD_IN_PATH)), (SMALL, None)):
            server.install_speech_part(model)
            result = server.recognise_speech(io.BytesIO(recording()), "Guten Tag!")
            request = server.SPEECH_ENGINE.request.call_args.args[0]
            self.assertEqual((request["folder"], request.get("lead_in")), (str(self.models / model), lead_in))
            self.assertEqual((result["model"], result["text"]), (model, "Guten"))
            self.assertEqual(result["expected_words"], [
                {"text": "Guten", "understood": True}, {"text": "Tag!", "understood": False},
            ])
        self.assertNotIn("expected_words", server.recognise_speech(io.BytesIO(recording())))


class RecognizeEndpointTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), server.SprechlyHandler)
        thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        for target, name in ((server, "recognise_speech"), (server.SprechlyHandler, "log_message")):
            patcher = mock.patch.object(target, name)
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)

    def post(self, fields, *, files=(("audio", b"RIFF"),), **headers):
        boundary = uuid.uuid4().hex
        parts = [f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode() + value.encode()
                 for name, value in fields.items()]
        parts += [f'Content-Disposition: form-data; name="{name}"; filename="x.wav"\r\n\r\n'.encode() + data
                  for name, data in files]
        body = b"".join(b"--" + boundary.encode() + b"\r\n" + part + b"\r\n" for part in parts)
        request = Request(f"{self.url}/api/speech/recognize", data=body + f"--{boundary}--\r\n".encode(), headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}", **headers,
        })
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def test_a_recording_comes_back_as_text(self):
        def recognise(file, expected):
            return {"text": file.read().decode(), "expected": expected}

        self.recognise_speech.side_effect = recognise
        self.assertEqual(self.post({"expected": "Grüsse aus Bern"}, Origin=self.url),
                         (200, {"text": "RIFF", "expected": "Grüsse aus Bern"}))

    def test_other_sites_missing_audio_and_problems_are_refused(self):
        self.assertEqual(self.post({}, Origin="https://example.test")[0], 403)
        self.assertEqual(self.post({"expected": "x"}, files=())[0], 400)
        with mock.patch("sprechly.routes.speech_routes.MAX_RECORDING_BYTES", 10):
            self.assertEqual(self.post({}), (400, {"error": "The recording is too long."}))
        self.recognise_speech.assert_not_called()
        for problem, status in ((ValueError("Set it up"), 400), (RuntimeError("Stopped"), 502)):
            self.recognise_speech.side_effect = problem
            self.assertEqual(self.post({}), (status, {"error": str(problem)}))


if __name__ == "__main__":
    unittest.main()

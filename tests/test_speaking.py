import io
import json
import tempfile
import threading
import unittest
import uuid
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import server
from sprechly import backup, speaking

TOPIC = {"mode": "talk", "title": "Brot selber backen", "points": ["Hefe oder Sauerteig", " "], "minutes": 3}
WORDS = [{"word": word, "start": index / 2, "end": index / 2 + 0.4}
         for index, word in enumerate("In meinem Vortrag geht es um Brot mit Hefe".split())]


class SpeakingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.folder = self.root / "speaking"
        self.recognise = mock.Mock(return_value={"words": WORDS, "model": "german-small", "duration_seconds": 5.0})
        paths = {
            "SPEAKING_DIR": self.folder, "LIBRARY_DIR": self.root / "library", "STATS_PATH": self.root / "stats.json",
            "VOCAB_DECK_CARDS_DIR": self.root / "cards", "VOCAB_BASKET_PATH": self.root / "basket.json",
            "TAGEBUCH_ENTRIES_DIR": self.root / "entries",
        }
        for name in ("library", "cards", "entries"):
            (self.root / name).mkdir()
        for name, value in {
            **paths, "recognise_speech": self.recognise, "supertonic_ready": lambda: False,
        }.items():
            patcher = mock.patch.object(server, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(server.SprechlyHandler, "log_message")
        patcher.start()
        self.addCleanup(patcher.stop)
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.SprechlyHandler)
        thread = threading.Thread(target=httpd.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        self.url = f"http://127.0.0.1:{httpd.server_address[1]}"

    def open(self, path, data=None, **headers):
        try:
            with urlopen(Request(self.url + path, data=data, headers=headers), timeout=5) as response:
                return response.status, response.read(), response.headers
        except HTTPError as error:
            with error:
                return error.code, error.read(), error.headers

    def request(self, path, payload=None, **headers):
        data = None if payload is None else json.dumps(payload).encode()
        status, body, _headers = self.open(f"/api/speaking/{path}", data, **{"Content-Type": "application/json", **headers})
        return status, json.loads(body)

    def upload(self, path, fields, audio=b"sound", content_type="audio/webm;codecs=opus", **headers):
        boundary = uuid.uuid4().hex
        parts = [f'Content-Disposition: form-data; name="{name}"\r\n\r\n{value}'.encode() for name, value in fields.items()]
        parts.append(f'Content-Disposition: form-data; name="audio"; filename="x"\r\nContent-Type: {content_type}\r\n\r\n'
                     .encode() + audio)
        body = b"".join(b"--" + boundary.encode() + b"\r\n" + part + b"\r\n" for part in parts) + f"--{boundary}--\r\n".encode()
        status, answer, _headers = self.open(f"/api/speaking/{path}", body, **{
            "Content-Type": f"multipart/form-data; boundary={boundary}", **headers,
        })
        return status, json.loads(answer)

    def topic(self, **changes):
        status, answer = self.request("topics", {**TOPIC, **changes})
        self.assertEqual(status, 200, answer)
        return answer["topic"]

    def recording(self, topic_id, **fields):
        status, answer = self.upload("recordings", {"topic_id": topic_id, "duration_seconds": 5, **fields})
        self.assertEqual(status, 200, answer)
        return answer["recording"]

    def test_a_topic_is_saved_changed_listed_and_deleted(self):
        self.assertEqual(self.request("topics"), (200, {"topics": []}))
        topic = self.topic()
        self.assertEqual((topic["title"], topic["points"], topic["minutes"]), ("Brot selber backen", ["Hefe oder Sauerteig"], 3))
        changed = self.topic(id=topic["id"], title="Brot und Brötchen")
        self.assertEqual((changed["id"], changed["created_at"]), (topic["id"], topic["created_at"]))
        self.topic(title="Tee kochen", minutes=4)
        titles = [entry["title"] for entry in self.request("topics")[1]["topics"]]
        self.assertEqual(titles, ["Tee kochen", "Brot und Brötchen"])
        self.assertEqual(self.request("topics/delete", {"id": topic["id"]})[0], 200)
        self.assertEqual(len(list(self.folder.iterdir())), 1)

    def test_bad_topics_are_refused(self):
        for changes in ({"mode": "poem"}, {"title": " "}, {"points": "x"}, {"points": [1]}, {"minutes": 0}, {"minutes": 31},
                        {"minutes": "4"}, {"title": "x" * 301}, {"points": ["x"] * 31}, {"id": "../library"}, {"id": "none"}):
            with self.subTest(changes=changes):
                self.assertEqual(self.request("topics", {**TOPIC, **changes})[0], 400)
        self.assertEqual(self.request("topics/delete", {"id": ".."})[0], 400)
        self.assertFalse(self.folder.exists() and list(self.folder.iterdir()))

    def test_a_recording_is_kept_evaluated_played_and_deleted(self):
        topic = self.topic()
        recording = self.recording(topic["id"])
        query = f"recording?topic_id={topic['id']}&id={recording['id']}"
        # The recording is safe before recognition starts.
        self.assertEqual(self.request(query)[1]["evaluation"], None)
        self.topic(id=topic["id"], title="Etwas anderes")

        status, answer = self.upload("evaluate", {"topic_id": topic["id"], "id": recording["id"]}, b"RIFF", "audio/wav")
        self.assertEqual(status, 200, answer)
        self.assertEqual(answer["evaluation"]["word_count"], len(WORDS))
        # It keeps the topic it was spoken for.
        self.assertEqual(answer["recording"]["title"], "Brot selber backen")
        self.assertIn("In meinem Vortrag geht es um Brot mit Hefe", answer["prompt"])
        self.assertNotIn("words", answer["recording"])
        self.assertEqual(self.request(query)[1], answer)
        listed = self.request("topics")[1]["topics"][0]["recordings"]
        self.assertEqual([(entry["id"], entry["words_per_minute"]) for entry in listed], [(recording["id"], 108)])

        path = f"/speaking/{topic['id']}/{recording['file']}"
        status, body, headers = self.open(path, Range="bytes=1-2")
        self.assertEqual((status, body, headers["Content-Type"]), (206, b"ou", "audio/webm"))
        for bad in (f"/speaking/{topic['id']}/topic.json", f"/speaking/../stats.json", f"/speaking/{topic['id']}",
                    f"/speaking/{topic['id']}/..%2Ftopic.json"):
            with self.subTest(path=bad):
                self.assertEqual(self.open(bad)[0], 404)

        self.assertEqual(self.request("recordings/delete", {"topic_id": topic["id"], "id": recording["id"]})[0], 200)
        self.assertEqual([path.name for path in (self.folder / topic["id"]).iterdir()], ["topic.json"])
        self.assertEqual(self.request(query)[0], 400)

    def test_a_failed_recognition_keeps_the_recording(self):
        topic = self.topic()
        recording = self.recording(topic["id"])
        self.recognise.side_effect = RuntimeError("The speech program stopped unexpectedly. Try again.")
        fields = {"topic_id": topic["id"], "id": recording["id"]}
        self.assertEqual(self.upload("evaluate", fields), (502, {"error": "The speech program stopped unexpectedly. Try again."}))
        self.assertEqual(self.request(f"recording?topic_id={topic['id']}&id={recording['id']}")[0], 200)

    def test_bad_recordings_and_other_sites_are_refused(self):
        topic = self.topic()
        good = {"topic_id": topic["id"], "duration_seconds": 5}
        for fields, options in (
            ({**good, "topic_id": "none"}, {}), ({**good, "duration_seconds": "x"}, {}), ({"topic_id": topic["id"]}, {}),
            ({**good, "turns": '[{"prompt": 1}]'}, {}), (good, {"content_type": "text/html"}), (good, {"audio": b""}),
        ):
            with self.subTest(fields=fields, options=options):
                self.assertEqual(self.upload("recordings", fields, **options)[0], 400)
        self.assertEqual([path.name for path in (self.folder / topic["id"]).iterdir()], ["topic.json"])
        other = {"Origin": "https://example.test"}
        self.assertEqual(self.upload("recordings", good, **other)[0], 403)
        self.assertEqual(self.upload("evaluate", good, **other)[0], 403)
        for path in ("topics", "topics/delete", "recordings/delete", "feedback", "say"):
            with self.subTest(path=path):
                self.assertEqual(self.request(path, {"id": topic["id"]}, **other)[0], 403)

    def test_feedback_asks_the_connected_ai_once_and_is_kept(self):
        topic = self.topic()
        recording = self.recording(topic["id"])
        ids = {"topic_id": topic["id"], "id": recording["id"]}
        with mock.patch.object(server, "call_responses_text", return_value="### Grammatik\nGut!") as ask:
            self.assertEqual(self.request("feedback", ids)[0], 400)
            ask.assert_not_called()
            self.upload("evaluate", ids)
            self.assertEqual(self.request("feedback", ids), (200, {"feedback": "### Grammatik\nGut!"}))
            self.assertIn("Thema: Brot selber backen", ask.call_args.args[1])
        saved = self.request(f"recording?topic_id={topic['id']}&id={recording['id']}")[1]
        self.assertEqual(saved["recording"]["feedback"], "### Grammatik\nGut!")

    def test_the_other_side_speaks_with_the_local_voice(self):
        with (
            mock.patch.object(server, "thorsten_model_status", return_value={"installed": True, "ready": True}),
            mock.patch.object(server, "request_thorsten_audio", return_value=b"RIFFsound") as voice,
        ):
            status, body, headers = self.open("/api/speaking/say", json.dumps({"text": " Schlafen ist gesund. "}).encode(),
                                              **{"Content-Type": "application/json"})
            self.assertEqual((status, body, headers["Content-Type"]), (200, b"RIFFsound", "audio/wav"))
            self.assertEqual(voice.call_args.args, ("Schlafen ist gesund.",))
            for text in ("", None, "x" * 400):
                self.assertEqual(self.request("say", {"text": text})[0], 400)

    def test_a_backup_brings_topics_and_recordings_back(self):
        topic = self.topic()
        recording = self.recording(topic["id"])
        self.upload("evaluate", {"topic_id": topic["id"], "id": recording["id"]})
        # Anything else in the folder stays out.
        (self.folder / topic["id"] / "notes.txt").write_text("x", encoding="utf-8")
        (self.folder / "lost").mkdir()
        before = self.request("topics")
        saved = io.BytesIO()
        backup.export_backup(server, saved)
        with zipfile.ZipFile(saved) as archive:
            folder = f"speaking/{topic['id']}"
            self.assertEqual(set(archive.namelist()), {
                f"{folder}/topic.json", f"{folder}/{recording['id']}.json", f"{folder}/{recording['file']}", "manifest.json",
            })
        self.request("topics/delete", {"id": topic["id"]})
        other = self.topic(title="Tee kochen")
        saved.seek(0)
        recovery, manual = backup.restore_backup(server, saved)
        self.assertEqual(self.request("topics"), before)
        self.assertEqual(speaking.audio_path(self.folder, topic["id"], recording["file"]).read_bytes(), b"sound")
        # What was there before is in the recovery file.
        with zipfile.ZipFile(recovery) as archive:
            self.assertIn(f"speaking/{other['id']}/topic.json", archive.namelist())
        self.assertIsNone(manual)

    def test_a_backup_names_a_recording_without_its_audio(self):
        topic = self.topic()
        recording = self.recording(topic["id"])
        (self.folder / topic["id"] / recording["file"]).unlink()
        with self.assertRaisesRegex(backup.BackupError, recording["id"]):
            backup.export_backup(server, io.BytesIO())
        # A damaged recording must not hide the topic or block the list.
        (self.folder / topic["id"] / f"{recording['id']}.json").write_text("{", encoding="utf-8")
        self.assertEqual(self.request("topics")[1]["topics"][0]["recordings"], [])


if __name__ == "__main__":
    unittest.main()

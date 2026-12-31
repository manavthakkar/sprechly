import io
import json
import os
import sys
import tempfile
import threading
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest import mock

import server
from sprechly import backup, config, http_handler
from sprechly import vocab


class QuietThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # A player that is closed before it read everything disconnects.
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


class ApiContractSmokeTests(unittest.TestCase):
    def assert_post_error(self, path, payload, status):
        req = Request(f"{self.base_url}{path}", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
        with self.assertRaises(HTTPError) as failed:
            urlopen(req, timeout=5)
        with failed.exception as response:
            self.assertEqual(response.code, status)
            self.assertIn("error", json.load(response))

    def download_backup(self):
        with urlopen(self.base_url + "/api/backup", timeout=5) as response:
            self.assertEqual(response.headers.get_content_type(), "application/zip")
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertIn("attachment", response.headers["Content-Disposition"])
            return response.read()

    def restore_backup(self, data, status=200, **headers):
        request = Request(self.base_url + "/api/backup/restore", data=data, headers={
            "Content-Type": "application/zip", "X-Sprechly-Restore": "replace", **headers,
        })
        if status != 200:
            with self.assertRaises(HTTPError) as failed:
                urlopen(request, timeout=5)
            with failed.exception as response:
                self.assertEqual(response.code, status)
                return json.load(response)["error"]
        with urlopen(request, timeout=5) as response:
            return json.load(response)

    def test_backup_round_trip_recovery_and_private_files(self):
        private = [config.OPENAI_KEY_PATH, config.ANTHROPIC_KEY_PATH,
                   server.CHATGPT_AUTH_DIR / "accounts.json", self.cache_dir / "private.txt"]
        for path in private:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"private-secret")
        lock = self.library_dir / ".running-app.lock"
        lock.write_bytes(b"private-secret")
        slug = server.create_speech_text_item("Grüße", "Grüß dich!")["slug"]
        with mock.patch("sprechly.log_receipts.RECEIPT_BATCH", 1):
            for log_id in ("one", "two"):
                server.mark_saved_item_practiced(slug, 20, log_id=log_id)
                server.merge_stats_log("2026-03-01", 20, log_id=log_id)
        server.saved_item_playback_progress_path(slug).write_text('{"word_index": 1, "total_words": 2}')
        for kind, filename in (("audio", "001.wav"), ("video", "source.mp4")):
            media = server.saved_item_dir(slug) / kind / filename
            media.parent.mkdir(exist_ok=True)
            media.write_bytes(kind.encode())
        server.save_tagebuch_entry({"date": "2026-03-01", "entry_text": "Hallo!"})
        topics = server.writing_topics({"title": "Meine Stadt", "task": "Wo wohnst du?"})
        items, _ = server.add_vocab_basket_items(["Käse"])
        card = self.request_json("POST", "/api/vocab/save", {"word": "Haus", "context": "Ein Haus."})["card"]
        rated = server.submit_vocab_review(card["key"], "good")
        data = self.download_backup()
        self.assertNotIn(b"private-secret", data)
        self.assertNotIn(b".sqlite3", data)
        server.delete_saved_item(slug)
        server.create_speech_text_item("Later", "Später.")
        server.delete_tagebuch_entry("2026-03-01")
        server.delete_writing_topic(topics[0])
        server.delete_vocab_basket_items([items[0]["id"]])
        server.merge_stats_log("2026-03-01", 7)
        recovery = self.restore_backup(data)["recovery_path"]
        self.assertEqual([item["slug"] for item in server.list_saved_items()], [slug])
        self.assertEqual(server.saved_item_playback_progress(slug)["word_index"], 1)
        self.assertEqual(media.read_bytes(), b"video")
        if os.name != "nt":
            self.assertEqual(self.stats_path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(Path(recovery).stat().st_mode & 0o777, 0o600)
        self.assertEqual(server.mark_saved_item_practiced(slug, 20, log_id="one")["practice_seconds"], 40)
        self.assertEqual(server.merge_stats_log("2026-03-01", 20, log_id="one")["speaking_seconds"], 40)
        self.assertEqual(server.list_vocab_basket(), items)
        self.assertEqual(server.list_vocab_cards()["cards"][0]["srs"], rated["card"]["srs"])
        with self.assertRaises(RuntimeError):
            server.submit_vocab_review(card["key"], undo_token=rated["undo_token"])
        self.assertEqual(server.load_tagebuch_entry("2026-03-01")["entry_text"], "Hallo!")
        self.assertEqual(server.writing_topics(), topics)
        self.restore_backup(Path(recovery).read_bytes())
        self.assertEqual([item["slug"] for item in server.list_saved_items()], ["later"])
        self.assertFalse(server.saved_item_dir(slug).exists())
        self.assertEqual(server.load_stats_store()["daily"]["2026-03-01"]["speaking_seconds"], 47)
        for path in [*private, lock]:
            self.assertEqual(path.read_bytes(), b"private-secret")

    def test_youtube_mp4_audio_survives_backup_and_recovery(self):
        source = self.cache_dir / "source.mp4"
        source.write_bytes(b"mp4 audio")
        transcript = {"snippets": [{"text": "Guten Tag", "start": 0, "duration": 2}]}
        youtube = server.youtube_import_service
        with (mock.patch.object(youtube, "fetch_german_transcript", return_value=transcript),
              mock.patch.object(youtube, "download_youtube_audio", return_value=source)):
            item = server.create_youtube_library_item("Test", "https://www.youtube.com/watch?v=abcdefghijk")
        path = server.audio_storage_path_from_url(item["lines"][0]["audio_url"])
        server.save_saved_item_playback_progress(item["slug"], 1, 2, position_version=200)
        data = self.download_backup()
        server.ENGLISH_TRANSLATIONS_FINISHED[item["slug"]] = {}
        recovery = self.restore_backup(data)["recovery_path"]
        self.assertNotIn(item["slug"], server.ENGLISH_TRANSLATIONS_FINISHED)
        self.assertEqual(server.saved_item_playback_progress(item["slug"])["word_index"], 1)
        server.save_saved_item_playback_progress(item["slug"], 0, 2, position_version=100)
        self.assertIsNone(server.saved_item_playback_progress(item["slug"]))
        self.assertEqual(path.read_bytes(), b"mp4 audio")
        server.delete_saved_item(item["slug"])
        self.restore_backup(Path(recovery).read_bytes())
        self.assertEqual(path.read_bytes(), b"mp4 audio")

    def test_restore_replaces_orphaned_media_and_progress_only_for_incoming_items(self):
        slug = server.create_speech_text_item("Heute", "Guten Tag!")["slug"]
        audio = server.saved_item_dir(slug) / "audio" / "001.wav"
        audio.parent.mkdir(exist_ok=True)
        audio.write_bytes(b"original")
        data = self.download_backup()
        server.saved_item_path(slug).unlink()
        audio.write_bytes(b"orphan")
        progress = server.saved_item_playback_progress_path(slug)
        progress.write_bytes(b'{"word_index": 1, "total_words": 2}')
        other = self.library_dir / "other" / "audio" / "001.wav"
        other.parent.mkdir(parents=True)
        other.write_bytes(b"unrelated")
        server.merge_stats_log("2026-03-01", 42)

        result = self.restore_backup(data)
        self.assertEqual(audio.read_bytes(), b"original")
        self.assertFalse(progress.exists())
        self.assertEqual(other.read_bytes(), b"unrelated")
        with zipfile.ZipFile(result["manual_recovery_path"]) as previous:
            self.assertEqual(previous.read(f"library/{slug}/audio/001.wav"), b"orphan")
            self.assertIn(f"library/{slug}/playback-progress.json", previous.namelist())
            self.assertNotIn("library/other/audio/001.wav", previous.namelist())
        self.restore_backup(Path(result["manual_recovery_path"]).read_bytes(), 400)
        self.restore_backup(Path(result["recovery_path"]).read_bytes())
        self.assertEqual(server.load_stats_store()["daily"]["2026-03-01"]["speaking_seconds"], 42)

    def test_restore_detaches_orphan_receipts_and_rolls_them_back_on_failure(self):
        slug = server.create_speech_text_item("Heute", "Hallo!")["slug"]
        paths = (self.stats_path, server.saved_item_path(slug))
        databases = [path.with_suffix(".receipts.sqlite3") for path in paths]

        def log(key):
            daily = server.merge_stats_log("2026-03-01", 10, log_id=key)
            item = server.mark_saved_item_practiced(slug, 10, log_id=key)
            return daily["speaking_seconds"], item["practice_seconds"]

        with mock.patch("sprechly.log_receipts.RECEIPT_BATCH", 1):
            log("first")
            data = self.download_backup()
            log("later")
            log("last")
            originals = [db.read_bytes() for db in databases]
            for path in paths:
                path.unlink()
            rename = Path.rename

            def fail_install(source, target):
                if target == self.stats_path:
                    raise OSError("install failed")
                return rename(source, target)

            with mock.patch.object(Path, "rename", fail_install):
                self.restore_backup(data, 503)
            self.assertEqual([db.read_bytes() for db in databases], originals)
            result = self.restore_backup(data)
            with zipfile.ZipFile(result["manual_recovery_path"]) as manual:
                self.assertEqual(manual.read("stats.receipts.sqlite3"), originals[0])
                self.assertEqual(manual.read(f"library/{slug}/item.receipts.sqlite3"), originals[1])
            self.assertFalse(any(db.exists() for db in databases))
            self.assertEqual(log("new"), (20, 20))
            self.assertEqual(log("later"), (30, 30))
            self.assertEqual(log("first"), (30, 30))

    def test_empty_referenced_media_rejected_except_in_recovery_copy(self):
        slug = server.create_speech_text_item("Heute", "Guten Tag!")["slug"]
        path = server.saved_item_path(slug)
        item = server.read_saved_item_json(path)
        item["lines"][0]["audio_url"] = f"/library/{slug}/audio/001.wav"
        item["video_url"] = f"/library/{slug}/video/source.mp4"
        path.write_text(json.dumps(item), encoding="utf-8")
        urls = (item["lines"][0]["audio_url"], item["video_url"])
        for url in urls:
            media = self.root / url[1:]
            media.parent.mkdir(exist_ok=True)
            media.write_bytes(b"valid")
        data = self.download_backup()
        for url in urls:
            with self.subTest(url=url):
                media = self.root / url[1:]
                media.write_bytes(b"")
                with self.assertRaises(HTTPError) as failed:
                    self.download_backup()
                with failed.exception as response:
                    self.assertEqual(response.code, 400)
                    self.assertIn(slug, json.load(response)["error"])
                recovery = self.restore_backup(data)["manual_recovery_path"]
                with zipfile.ZipFile(recovery) as previous:
                    self.assertEqual(previous.read(url[1:]), b"")
                self.restore_backup(Path(recovery).read_bytes(), 400)
                self.assertEqual(media.read_bytes(), b"valid")

    def test_unreadable_directory_blocks_backup_and_restore(self):
        server.merge_stats_log("2026-03-01", 20)
        data = self.download_backup()
        server.merge_stats_log("2026-03-01", 10)
        self.request_json("POST", "/api/vocab/save", {"word": "Haus", "context": "Ein Haus."})
        iterdir = Path.iterdir

        def denied(path):
            if path == self.vocab_dir:
                raise PermissionError
            return iterdir(path)

        with mock.patch.object(Path, "iterdir", denied):
            with self.assertRaises(HTTPError) as failed:
                self.download_backup()
            self.assertEqual(failed.exception.code, 400)
            self.restore_backup(data, 503)
        self.assertEqual(server.load_stats_store()["daily"]["2026-03-01"]["speaking_seconds"], 30)
        self.assertEqual(server.list_vocab_cards()["summary"]["total"], 1)

    def test_saves_and_deletion_during_backup_keep_the_original_snapshot(self):
        slug = server.create_speech_text_item("Heute", "Hallo!")["slug"]
        media = server.saved_item_dir(slug) / "video" / "source.mp4"
        media.parent.mkdir(exist_ok=True)
        media.write_bytes(b"video")
        with mock.patch("sprechly.log_receipts.RECEIPT_BATCH", 1):
            for log_id in ("first", "second"):
                server.merge_stats_log("2026-03-01", 20, log_id=log_id)

            # Stop the ZIP writer with the media open, as a slow disk would.
            started, resume = threading.Event(), threading.Event()
            copy = backup.shutil.copyfileobj

            def slow_copy(source, target, length=0):
                if str(getattr(source, "name", "")).endswith(".mp4"):
                    started.set()
                    resume.wait(timeout=12)
                return copy(source, target, length)

            with mock.patch.object(backup.shutil, "copyfileobj", slow_copy), ThreadPoolExecutor(1) as pool:
                download = pool.submit(self.download_backup)
                try:
                    self.assertTrue(started.wait(timeout=4))
                    self.request_json("POST", "/api/stats/log", {
                        "date": "2026-03-01", "speaking_seconds": 10, "log_id": "third",
                    })
                    self.request_json("POST", "/api/library/delete", {"slug": slug})
                    self.request_json("POST", "/api/vocab/basket/add", {"words": ["Brot"]})
                finally:
                    resume.set()
                data = download.result()
        self.assertFalse(media.exists())
        self.assertEqual(server.load_stats_store()["daily"]["2026-03-01"]["speaking_seconds"], 50)
        self.assertEqual(server.list_vocab_basket()[0]["word"], "Brot")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertEqual(archive.read(f"library/{slug}/video/source.mp4"), b"video")
            self.assertNotIn("vocab_deck/basket.json", archive.namelist())
            original = json.loads(archive.read("stats.json"))
            self.assertEqual(original["daily"]["2026-03-01"]["speaking_seconds"], 40)
            self.assertEqual(set(original["log_receipts"]), {"first", "second"})

    @unittest.skipUnless(os.name == "nt", "Windows sharing violation")
    def test_windows_backup_restore_with_a_locked_destination(self):
        server.merge_stats_log("2026-03-01", 20)
        server.add_vocab_basket_items(["Käse"])
        data = self.download_backup()
        server.merge_stats_log("2026-03-01", 30)
        with server.VOCAB_BASKET_PATH.open("rb"):
            self.restore_backup(data, 503)
        self.assertEqual(server.load_stats_store()["daily"]["2026-03-01"]["speaking_seconds"], 50)
        self.assertEqual(server.list_vocab_basket()[0]["word"], "Käse")
        self.restore_backup(data)
        self.assertEqual(server.load_stats_store()["daily"]["2026-03-01"]["speaking_seconds"], 20)

    def test_backup_guards_and_rejected_archives_leave_data_alone(self):
        server.merge_stats_log("2026-03-01", 20)
        before = self.stats_path.read_bytes()
        data = self.download_backup()
        for headers in ({"Origin": "https://example.com"}, {"Sec-Fetch-Site": "same-site"},
                        {"Host": "example.com"}):
            with self.assertRaises(HTTPError) as failed:
                urlopen(Request(self.base_url + "/api/backup", headers=headers), timeout=5)
            self.assertEqual(failed.exception.code, 403)
            self.restore_backup(data, 403, **headers)
        self.restore_backup(data, 403, **{"X-Sprechly-Restore": ""})
        self.restore_backup(data[:-15], 400)
        for name, payload in (
            ("../outside.json", {}), ("chatgpt/accounts.json", {}), ("library/demo/audio/test.html", {}),
            ("stats.json", {"daily": []}), ("vocab_deck/cards/test.json", {}),
            ("library/demo/item.json", {"slug": "../x", "lines": [{"german": "Hi"}]}),
            ("library/demo/item.json", {"lines": [{"german": "Hi", "staged_audio_path": "private"}]}),
            ("library/demo/item.json", {"lines": [{"german": "Hi", "audio_url": "/library/demo/audio/missing.wav"}]}),
        ):
            with self.subTest(name=name):
                stream = io.BytesIO()
                with zipfile.ZipFile(stream, "w") as archive:
                    archive.writestr(name, json.dumps(payload))
                    archive.writestr("manifest.json", json.dumps({"format": backup.FORMAT, "files": [name]}))
                self.restore_backup(stream.getvalue(), 400)
        with backup.learner_request():
            self.restore_backup(data, 409)
        self.assertEqual(self.stats_path.read_bytes(), before)
        self.assertFalse((self.root / "outside.json").exists())

    def test_backup_on_a_fresh_install_and_over_damaged_stats(self):
        with self.assertRaises(HTTPError) as failed:
            urlopen(self.base_url + "/api/backup", timeout=5)
        self.assertEqual(failed.exception.code, 400)
        server.merge_stats_log("2026-03-01", 20)
        data = self.download_backup()
        self.stats_path.unlink()
        self.assertIsNone(self.restore_backup(data)["recovery_path"])
        self.stats_path.write_bytes(b'{"daily":')
        result = self.restore_backup(data)
        self.assertIsNone(result["recovery_path"])
        with zipfile.ZipFile(result["manual_recovery_path"]) as previous:
            self.assertEqual(previous.read("stats.json"), b'{"daily":')
        self.assertEqual(server.load_stats_store()["daily"]["2026-03-01"]["speaking_seconds"], 20)

    def test_restore_over_damaged_stats_with_archived_receipts(self):
        with mock.patch("sprechly.log_receipts.RECEIPT_BATCH", 1):
            for log_id in ("one", "two"):
                server.merge_stats_log("2026-03-01", 20, log_id=log_id)
        archive = self.stats_path.with_suffix(".receipts.sqlite3")
        self.assertTrue(archive.exists())
        data = self.download_backup()
        for damaged, receipts in ((b'{"daily":', None), (b'{"daily": {}, "log_archive": true}', b"damaged")):
            with self.subTest(damaged=damaged):
                self.stats_path.write_bytes(damaged)
                if receipts:
                    archive.write_bytes(receipts)
                original = archive.read_bytes()
                recovery = self.restore_backup(data)["manual_recovery_path"]
                with zipfile.ZipFile(recovery) as previous:
                    self.assertEqual(previous.read("stats.json"), damaged)
                    self.assertEqual(previous.read("stats.receipts.sqlite3"), original)
                self.restore_backup(Path(recovery).read_bytes(), 400)
                self.assertFalse(archive.exists())
                self.assertEqual(server.merge_stats_log("2026-03-01", 20, log_id="one")["speaking_seconds"], 40)

    def test_backup_names_the_file_that_blocks_it(self):
        def error(path, data=None):
            headers = {"Content-Type": "application/zip", "X-Sprechly-Restore": "replace"} if data else {}
            with self.assertRaises(HTTPError) as failed:
                urlopen(Request(self.base_url + path, data=data, headers=headers), timeout=5)
            with failed.exception as response:
                self.assertEqual(response.code, 400)
                return json.load(response)["error"]

        self.request_json("POST", "/api/vocab/save", {"word": "Haus", "context": "Ein Haus."})
        data = self.download_backup()
        card = next(server.VOCAB_DECK_CARDS_DIR.glob("*.json"))
        copied = card.with_name("haus (1).json")
        copied.write_bytes(card.read_bytes())
        self.assertIn(copied.name, error("/api/backup"))
        self.assertIn(copied.name, error("/api/backup/restore", data))
        copied.unlink()
        slug = server.create_speech_text_item("Hallo", "Hallo!")["slug"]
        path = server.saved_item_path(slug)
        item = json.loads(path.read_text(encoding="utf-8"))
        item["lines"][0]["audio_url"] = f"/library/{slug}/audio/missing.mp3"
        path.write_text(json.dumps(item), encoding="utf-8")
        self.assertIn(f"library/{slug}/item.json", error("/api/backup"))

    def test_backup_link_check_ignores_other_spellings_of_a_path(self):
        folder = self.root / "folder"
        folder.mkdir()
        self.assertFalse(backup._linked(folder / ".." / "folder" / "item.json"))
        link = self.root / "link"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(folder), str(link))
        else:
            link.symlink_to(folder)
        self.assertTrue(backup._linked(link / "item.json"))

    def test_backup_refuses_linked_data(self):
        server.merge_stats_log("2026-03-01", 20)
        data = self.download_backup()
        self.stats_path.unlink()
        private = self.root / "private.json"
        private.write_bytes(b'{"daily": {}, "key": "private-secret"}')
        try:
            self.stats_path.symlink_to(private)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("This Windows account cannot create symbolic links")
            raise
        with self.assertRaises(HTTPError) as failed:
            urlopen(self.base_url + "/api/backup", timeout=5)
        self.assertEqual(failed.exception.code, 400)
        self.restore_backup(data, 503)
        self.assertIn(b"private-secret", private.read_bytes())

    def test_backup_rolls_back_a_failed_install(self):
        server.merge_stats_log("2026-03-01", 20)
        data = self.download_backup()
        server.merge_stats_log("2026-03-01", 10)
        before = self.stats_path.read_bytes()
        server.create_speech_text_item("Later", "Später.")
        rename = Path.rename

        def fail_install(source, target):
            if target == self.stats_path and source.parent.name.startswith(".restore-"):
                raise OSError("disk failure")
            return rename(source, target)

        with mock.patch.object(Path, "rename", fail_install):
            self.restore_backup(data, 503)
        self.assertEqual(list((self.stats_path.parent / ".backups").iterdir()), [])
        self.assertEqual(self.stats_path.read_bytes(), before)
        self.assertEqual(server.load_saved_item("later")["title"], "Later")

    def test_rollback_continues_after_an_error_and_keeps_unrestored_files(self):
        server.merge_stats_log("2026-03-01", 20)
        items, _ = server.add_vocab_basket_items(["Käse"])
        data = self.download_backup()
        server.merge_stats_log("2026-03-01", 10)
        before = self.stats_path.read_bytes()
        server.create_speech_text_item("Later", "Später.")
        rename = Path.rename

        def fail_twice(source, target):
            if target == server.VOCAB_BASKET_PATH and "old" not in source.parts:
                raise OSError("install failed")
            if source == self.stats_path and "old" not in target.parts:
                raise OSError("rollback failed")
            return rename(source, target)

        with mock.patch.object(Path, "rename", fail_twice):
            error = self.restore_backup(data, 500)
        recovery, = (self.stats_path.parent / ".backups").glob("*.zip")
        original, = self.stats_path.parent.glob(".restore-*/old/stats.json")
        self.assertIn(str(recovery), error)
        self.assertIn(str(original.parent), error)
        self.assertEqual(original.read_bytes(), before)
        self.assertEqual(server.list_vocab_basket(), items)
        self.assertEqual(server.load_saved_item("later")["title"], "Later")
        self.restore_backup(recovery.read_bytes())
        self.assertEqual(server.load_stats_store()["daily"]["2026-03-01"]["speaking_seconds"], 30)

    def test_log_retries_after_damaged_storage_and_rejects_bad_input(self):
        log = {"date": "2026-05-08", "speaking_seconds": 45, "log_id": "retry-1"}
        self.stats_path.write_bytes(b'{"daily":')
        for data, status in (
            (log, 503),
            ({**log, "date": "wrong"}, 400),
            ({**log, "speaking_seconds": "1e309"}, 400),
            ({**log, "session_increment": "1e309"}, 400),
            ({**log, "date": "0001-01-01", "carry_over_previous_day": True}, 400),
        ):
            self.assert_post_error("/api/stats/log", data, status)
        self.assertEqual(self.stats_path.read_bytes(), b'{"daily":')
        self.stats_path.write_text('{"daily": {}}')
        for _ in range(2):
            result = self.request_json("POST", "/api/stats/log", log)
            self.assertEqual(result["bucket"]["speaking_seconds"], 45)

    def test_restored_practice_handles_invalid_seconds_and_time_zone_overflow(self):
        item = server.create_speech_text_item("Rede", "Guten Tag.")
        practice = {"slug": item["slug"], "log_id": "rede-1", "practice_seconds": "1e309",
                    "practiced_at": "0001-01-01T00:00:00+02:00"}
        self.assert_post_error("/api/library/practice", practice, 400)
        practice["practice_seconds"] = 34
        now = datetime(2026, 5, 8, 10, tzinfo=timezone.utc)
        with mock.patch.object(server, "utc_now", return_value=now):
            saved = self.request_json("POST", "/api/library/practice", practice)
        self.assertEqual(saved["last_practiced_at"], now.isoformat())
        self.assertEqual(saved["practice_seconds"], 34)
        self.assertEqual(saved, self.request_json("POST", "/api/library/practice", practice))

    def test_restored_practice_credits_only_the_original_text_once(self):
        item = server.create_speech_text_item("Rede", "Guten Tag.")
        practice = {"slug": item["slug"], "created_at": item["created_at"], "practice_seconds": 34,
                    "practiced_at": "2026-05-08T10:00:00Z", "count_session": True, "log_id": "rede-1"}
        def send(**fields):
            return self.request_json("POST", "/api/library/practice", {**practice, **fields})

        with mock.patch("sprechly.log_receipts.RECEIPT_BATCH", 1):
            first = send()
            self.assertEqual(first["practice_seconds"], 34)
            self.assertEqual(first, send())
            second = send(log_id="rede-2", count_session=False, practiced_at="2026-05-06T09:00:00Z")
            server.update_saved_item_metadata(item["slug"], title="Neu")
            self.assertEqual(second, send())
            self.assertEqual(second["practice_count"], 1)
            self.assertEqual(second["practice_seconds"], 68)
            self.assertEqual(second["last_practiced_at"], first["last_practiced_at"])
        server.delete_saved_item(item["slug"])
        self.assertTrue(send()["skipped"])
        recreated = server.create_speech_text_item("Rede", "Guten Tag.")
        self.assertEqual(item["slug"], recreated["slug"])
        self.assertTrue(send()["skipped"])
        self.assertEqual(server.load_saved_item(item["slug"])["practice_seconds"], 0)

    def test_text_can_be_deleted_while_a_paused_player_holds_its_media(self):
        for folder, name in (("audio", "source.m4a"), ("video", "source.mp4")):
            with self.subTest(folder=folder):
                slug = server.create_speech_text_item("Rede", "Guten Tag.")["slug"]
                media = server.saved_item_dir(slug) / folder / name
                media.parent.mkdir(exist_ok=True)
                # Too large for the socket buffers, so the server is still sending it.
                with media.open("wb") as sparse:
                    sparse.truncate(64 * 1024 * 1024)
                request = Request(f"{self.base_url}/library/{slug}/{folder}/{name}", headers={"Range": "bytes=0-"})
                with urlopen(request, timeout=5) as player:
                    self.assertEqual(player.read(1), b"\0")
                    self.request_json("POST", "/api/library/delete", {"slug": slug})
                    self.assertFalse(server.saved_item_dir(slug).exists())

    @unittest.skipIf(os.name == "nt", "Windows refuses to replace a file that is open, so the race cannot happen")
    def test_media_size_comes_from_the_file_being_sent(self):
        slug = server.create_speech_text_item("Rede", "Guten Tag.")["slug"]
        media = server.saved_item_dir(slug) / "audio" / "source.m4a"
        media.parent.mkdir(exist_ok=True)
        media.write_bytes(b"old")
        real_open = http_handler.open_deletable

        def open_then_replace(path):
            handle = real_open(path)
            # A new recording replaces the file between opening and sending.
            replacement = media.with_name("new.m4a")
            replacement.write_bytes(b"new and longer")
            replacement.replace(media)
            return handle

        with mock.patch.object(http_handler, "open_deletable", open_then_replace), \
                urlopen(f"{self.base_url}/library/{slug}/audio/source.m4a", timeout=5) as response:
            self.assertEqual(response.headers["Content-Length"], "3")
            self.assertEqual(response.read(), b"old")

    def test_asset_types_ignore_the_windows_registry(self):
        extension = next(server.ASSET_ROOT.glob("assets/browser-extension/*.xpi"))
        with mock.patch("mimetypes.guess_type", return_value=("text/plain", None)):
            for path, expected in (
                ("static/js/main.js", "text/javascript"),
                ("static/css/main.css", "text/css"),
                (extension.relative_to(server.ASSET_ROOT).as_posix(), "application/x-xpinstall"),
            ):
                with urlopen(f"{self.base_url}/{path}", timeout=5) as response:
                    self.assertEqual(response.headers.get_content_type(), expected)

    def test_damaged_card_is_named_in_deck_and_review_errors(self):
        path = self.vocab_dir / "kaputt.json"
        for contents in (
            b'{broken', b'\xff', b'[]',
            b'{"word":"Haus","srs":{"fsrs":{"version":99}}}',
            b'{"word":"Haus","srs":{"interval_days":1e999}}',
            b'{"word":"Haus","srs":{"status":"review","interval_days":10000000}}',
            b'{"word":"Haus","srs":{"due_at":"0001-01-01T00:00:00+02:00"}}',
            b'{"word":"Haus","srs":{"due_at":"2026-03-32T00:00:00Z"}}',
            b'{"word":"Haus","srs":{"last_reviewed_at":"yesterday"}}',
            b'{"word":"Haus","review_history":[{"due_at":"broken"}]}',
            b'{"word":"Haus","contexts":[{"context":"Ein Haus.","saved_at":"broken"}]}',
            b'{"word":"Haus","review_history":[{"reviewed_at":"0001-01-01T00:00:00+02:00"}]}',
            b'{"word":"Haus","review_history":{}}',
            b'{"word":"Haus","review_history":[false]}',
            b'{"word":"Haus","review_history":[{"rating":"broken"}]}',
            b'{"word":"Haus","review_history":[{"rating":"good","interval_days":"broken"}]}',
            b'{"word":"Haus","review_history":[{"rating":"again","interval_days":{}}]}',
            b'{"word":"Haus","review_history":[{"rating":"hard","interval_days":"Infinity"}]}',
        ):
            path.write_bytes(contents)
            for endpoint in ("deck", "review"):
                with self.subTest(contents=contents, endpoint=endpoint):
                    with self.assertRaises(HTTPError) as failed:
                        urlopen(f"{self.base_url}/api/vocab/{endpoint}", timeout=5)
                    with failed.exception as response:
                        self.assertEqual(response.code, 400)
                        self.assertEqual(json.load(response), {"error": "Saved vocabulary card file is invalid: kaputt.json"})
                    self.assertEqual(path.read_bytes(), contents)

    def test_vocab_fsrs_previews_migration_and_saved_progress(self):
        now = datetime(2026, 3, 1, 12, tzinfo=timezone.utc)
        card = vocab.default_vocab_card("schreien", "schrie", card_id="smokefsrs", now_iso_fn=lambda: now.isoformat())
        card["srs"].update({
            "status": "review", "interval_days": 22, "review_count": 10,
            "lapse_count": 2, "last_reviewed_at": (now - timedelta(days=22)).isoformat(),
        })
        saved = vocab.save_vocab_deck_card(card, cards_dir=self.vocab_dir)
        path = vocab.vocab_deck_card_path(saved["id"], self.vocab_dir)
        original_bytes = path.read_bytes()
        with mock.patch.object(server, "utc_now", return_value=now):
            queue = self.request_json("GET", "/api/vocab/review?limit=all")
            self.assertEqual(queue["cards"][0]["srs"], saved["srs"])
            self.assertEqual(path.read_bytes(), original_bytes)
            delay = queue["cards"][0]["review_delays_seconds"]["hard"]
            reviewed = self.request_json("POST", "/api/vocab/review", {"card_key": saved["key"], "rating": "hard"})
            srs = reviewed["card"]["srs"]
            self.assertEqual(srs["due_at"], (now + timedelta(seconds=delay)).isoformat())
            self.assertEqual(srs["review_count"], 11)
            self.assertEqual(srs["lapse_count"], 2)
            self.assertEqual(srs["fsrs"]["version"], 1)
            self.assertGreater(srs["interval_days"], 3)
            self.assertEqual((self.vocab_dir.parent / "fsrs-backup-v1" / path.name).read_bytes(), original_bytes)
            deck = self.request_json("GET", "/api/vocab/deck")
            self.assertEqual(deck["cards"][0]["srs"], srs)
            restored = self.request_json("POST", "/api/vocab/review", {
                "card_key": saved["key"], "undo_token": reviewed["undo_token"],
            })
            self.assertEqual(restored["card"]["srs"], saved["srs"])
            self.assertEqual(restored["summary"], queue["summary"])
            self.assertEqual(json.loads(path.read_text())["review_history"], [])

    def test_undated_legacy_card_can_be_rated_once_with_its_queue_version(self):
        path = self.vocab_dir / "haus.json"
        original = b'{"word":"Haus"}'
        path.write_bytes(original)
        os.utime(path, (1700000000, 1700000000))
        endpoint = "/api/vocab/review"
        card = self.request_json("GET", endpoint)["cards"][0]
        self.assertEqual(card["updated_at"], datetime.fromtimestamp(1700000000, timezone.utc).isoformat())
        self.assertEqual(path.read_bytes(), original)
        request = {"card_key": card["key"], "rating": "good", "expected_updated_at": card["updated_at"]}
        self.assertEqual(self.request_json("POST", endpoint, request)["card"]["srs"]["review_count"], 1)
        self.assert_post_error(endpoint, request, 409)

    def test_stale_review_and_lost_reply_retry_cannot_rate_twice(self):
        endpoint = "/api/vocab/review"
        card = self.request_json("POST", "/api/vocab/save", {"word": "Haus", "context": "Ein Haus."})["card"]
        request = {"card_key": card["key"], "rating": "good", "expected_updated_at": card["updated_at"]}
        first = self.request_json("POST", endpoint, request)
        self.assert_post_error(endpoint, request, 409)
        self.assert_post_error(endpoint, {**request, "rating": "hard"}, 409)
        self.assertEqual(self.request_json("GET", "/api/vocab/deck")["cards"][0]["srs"], first["card"]["srs"])
        restored = self.request_json("POST", endpoint, {"card_key": card["key"], "undo_token": first["undo_token"]})
        self.assertEqual(restored["card"]["srs"], card["srs"])
        self.request_json("POST", "/api/vocab/delete", {"card_key": card["key"]})
        self.assert_post_error(endpoint, request, 409)

    def test_undo_only_reverts_the_matching_rating_and_keeps_later_examples(self):
        endpoint = "/api/vocab/review"
        card = self.request_json("POST", "/api/vocab/save", {"word": "Haus", "context": "Ein Haus."})["card"]
        key = card["key"]
        first = self.request_json("POST", endpoint, {"card_key": key, "rating": "easy"})
        path = vocab.vocab_deck_card_path(card["id"], self.vocab_dir)
        history = json.loads(path.read_text())["review_history"]
        second = self.request_json("POST", endpoint, {"card_key": key, "rating": "again"})
        self.request_json("POST", "/api/vocab/save", {"word": "Haus", "context": "Das Haus ist alt."})
        before = path.read_bytes()
        self.assert_post_error(endpoint, {"card_key": key, "undo_token": first["undo_token"]}, 400)
        self.assertEqual(path.read_bytes(), before)
        undo = {"card_key": key, "undo_token": second["undo_token"]}
        self.request_json("POST", endpoint, undo)
        restored = json.loads(path.read_text())
        self.assertEqual(restored["srs"], first["card"]["srs"])
        self.assertEqual(restored["review_history"], history)
        self.assertEqual(len(restored["contexts"]), 2)
        self.assert_post_error(endpoint, undo, 400)

    def test_add_samples_fills_an_empty_library_once_and_every_file_is_packaged(self):
        added = self.request_json("POST", "/api/library/add-samples", {})["added"]
        self.assertEqual(len(added), 5)
        items = self.request_json("GET", "/api/library/list")["items"]
        self.assertEqual({item["slug"] for item in items}, set(added))
        project = (server.ASSET_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        packaged = project.split("[tool.setuptools.data-files]", 1)[1].splitlines()
        for slug in added:
            item = self.request_json("POST", "/api/library/load", {"slug": slug})
            self.assertEqual(item["tags"], ["Sample"])
            self.assertTrue(item["created_at"])
            media = [line["audio_url"] for line in item["lines"]] + [item.get("video_url")]
            for url in filter(None, media):
                self.assertTrue((self.library_dir / url.removeprefix("/library/")).is_file(), url)
            for folder in {path.parent for path in (server.SAMPLE_LIBRARY_DIR / slug).rglob("*") if path.is_file()}:
                relative = folder.relative_to(server.ASSET_ROOT).as_posix()
                self.assertIn(f'"share/sprechly-assets/{relative}" = ["{relative}/*.*"]', packaged)

        self.request_json("POST", "/api/library/update", {"slug": added[0], "title": "Meine Version"})
        self.assertEqual(self.request_json("POST", "/api/library/add-samples", {}), {"added": []})
        self.assertEqual(
            self.request_json("POST", "/api/library/load", {"slug": added[0]})["title"], "Meine Version"
        )

    def test_failed_sample_copy_adds_nothing_and_can_retry(self):
        writes = [None, None, None, OSError("Disk full")]
        with mock.patch.object(server, "write_file_atomic", side_effect=writes):
            self.assert_post_error("/api/library/add-samples", {}, 500)
        self.assertEqual(list(self.library_dir.iterdir()), [])
        self.assertEqual(len(self.request_json("POST", "/api/library/add-samples", {})["added"]), 5)

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.root = Path(self.tmpdir.name)
        self.library_dir = self.root / "library"
        self.cache_dir = self.root / "cache"
        self.vocab_dir = self.root / "vocab"
        self.tagebuch_dir = self.root / "tagebuch"
        self.stats_path = self.root / "stats" / "stats.json"
        self.grammar_dir = self.root / "grammar"
        self.library_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.vocab_dir.mkdir(parents=True, exist_ok=True)
        self.tagebuch_dir.mkdir(parents=True, exist_ok=True)
        self.stats_path.parent.mkdir(parents=True, exist_ok=True)
        self.grammar_dir.mkdir(parents=True, exist_ok=True)

        patchers = [
            mock.patch.object(config, "OPENAI_KEY_PATH", self.root / "openai" / "api_key.json"),
            mock.patch.object(config, "ANTHROPIC_KEY_PATH", self.root / "anthropic" / "api_key.json"),
            mock.patch.dict(os.environ, OPENAI_API_KEY="", ANTHROPIC_API_KEY=""),
            mock.patch.object(server, "CHATGPT_AUTH_DIR", self.root / "chatgpt"),
            mock.patch.object(server, "LIBRARY_DIR", self.library_dir),
            mock.patch.object(server, "CACHE_DIR", self.cache_dir),
            mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", self.vocab_dir),
            mock.patch.object(server, "VOCAB_BASKET_PATH", self.root / "vocab-basket" / "basket.json"),
            mock.patch.object(server, "TAGEBUCH_ENTRIES_DIR", self.tagebuch_dir),
            mock.patch.object(server, "SPEAKING_DIR", self.root / "speaking"),
            mock.patch.object(server, "STATS_PATH", self.stats_path),
            mock.patch.object(server, "GERMAN_NOUNS_CSV_PATH", self.grammar_dir / "nouns.csv"),
            mock.patch.object(server, "GERMAN_NOUNS_DB_PATH", self.grammar_dir / "nouns.sqlite"),
            mock.patch.object(server, "GERMAN_NOUNS_METADATA_PATH", self.grammar_dir / "metadata.json"),
            mock.patch.object(server.SprechlyHandler, "log_message", lambda *_args: None),
            mock.patch.object(
                server,
                "translate_sentences",
                lambda sentences: [f"English: {sentence}" for sentence in sentences],
            ),
            mock.patch.object(
                server,
                "generate_vocab_meaning_markdown",
                lambda _prompt: "### Rauchtestwort\n\nA temporary smoke-test word.",
            ),
            mock.patch.object(server, "schedule_vocab_review_audio_generation", lambda *_args, **_kwargs: None),
            mock.patch.object(server, "build_lines_with_staged_audio", self.fake_build_lines_with_staged_audio),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

        self.httpd = QuietThreadingHTTPServer(("127.0.0.1", 0), server.SprechlyHandler)
        self.addCleanup(self.httpd.server_close)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join, timeout=5)
        self.addCleanup(self.httpd.shutdown)
        self.base_url = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def fake_build_lines_with_staged_audio(
        self,
        line_blueprints,
        slug,
        staging_audio_dir,
        instructions=None,
        progress_callback=None,
        audio_request_fn=None,
        audio_extension=None,
        voice_normalize_fn=None,
    ):
        staging_audio_dir.mkdir(parents=True, exist_ok=True)
        normalize_line_voice = voice_normalize_fn or server.normalize_voice_name
        lines = []
        for index, blueprint in enumerate(line_blueprints, start=1):
            filename = server.saved_item_audio_filename(index)
            staged_audio_path = staging_audio_dir / filename
            staged_audio_path.write_bytes(b"fake smoke audio")
            line = {
                "id": index,
                "german": server.clean_text(blueprint.get("german")),
                "english": server.normalize_translation_text(blueprint.get("english")) or f"English {index}",
                "voice": normalize_line_voice(blueprint.get("voice")),
                "audio_url": server.saved_item_audio_url(slug, filename),
                "staged_audio_path": str(staged_audio_path),
            }
            speaker_slot = server.normalize_speaker_slot(blueprint.get("speaker_slot"))
            if speaker_slot is not None:
                line["speaker_slot"] = speaker_slot
            speaker_name = server.clean_text(blueprint.get("speaker_name"))
            if speaker_name:
                line["speaker_name"] = speaker_name
            lines.append(line)
        return lines

    def request_json(self, method, path, payload=None):
        body = None
        headers = {}
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(f"{self.base_url}{path}", data=body, headers=headers, method=method)

        try:
            with urlopen(request, timeout=5) as response:
                raw = response.read().decode("utf-8")
        except HTTPError as exc:
            raw = exc.read().decode("utf-8")
            self.fail(f"{method} {path} returned {exc.code}: {raw}")

        return json.loads(raw) if raw else {}

    def request_multipart(self, path, fields, files):
        boundary = "sprechly-api-contract-boundary"
        chunks = []
        for name, value in fields.items():
            chunks.extend([
                f"--{boundary}\r\n".encode("utf-8"),
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"),
                str(value).encode("utf-8"),
                b"\r\n",
            ])
        for name, filename, content_type, payload in files:
            chunks.extend([
                f"--{boundary}\r\n".encode("utf-8"),
                f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode("utf-8"),
                f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"),
                payload,
                b"\r\n",
            ])
        chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
        body = b"".join(chunks)
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=5) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raw = exc.read().decode("utf-8")
            self.fail(f"POST {path} returned {exc.code}: {raw}")

    def test_downloaded_video_serves_head_and_seek_ranges_from_temporary_library(self):
        content = bytes(range(100))
        for slug in ("video-demo", "audio", "video"):
            with self.subTest(slug=slug):
                video_dir = self.library_dir / slug / "video"
                video_dir.mkdir(parents=True)
                (video_dir / "source.mp4").write_bytes(content)
                url = f"{self.base_url}/library/{slug}/video/source.mp4"
                with urlopen(Request(url, method="HEAD"), timeout=5) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.headers["Content-Type"], "video/mp4")
                    self.assertEqual(response.headers["Content-Length"], "100")
                    self.assertEqual(response.read(), b"")
                with urlopen(Request(url), timeout=5) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.headers["Content-Type"], "video/mp4")
                    self.assertEqual(response.read(), content)
                with urlopen(Request(url, headers={"Range": "bytes=40-49"}), timeout=5) as response:
                    self.assertEqual(response.status, 206)
                    self.assertEqual(response.headers["Content-Range"], "bytes 40-49/100")
                    self.assertEqual(response.headers["Accept-Ranges"], "bytes")
                    self.assertEqual(response.read(), content[40:50])
                with self.assertRaises(HTTPError) as invalid_range:
                    urlopen(Request(url, headers={"Range": "bytes=200-"}), timeout=5)
                self.assertEqual(invalid_range.exception.code, 416)

    def test_writing_topics_and_independent_attempts(self):
        with mock.patch.object(server, "call_responses_json", return_value={
            "title": "Goodbye", "task": "Schreib eine Karte.", "english": "Write a card.",
        }) as ask:
            generated = self.request_json("POST", "/api/tagebuch/generate-topic", {"category": "Card", "level": "A2"})
        self.assertIn("A2", ask.call_args.args[1])
        hints = {group: [{"german": "danke", "note": "thanks"}] for group in ("words", "connectors", "phrases", "grammar")}
        with mock.patch.object(server, "call_responses_json", return_value=hints) as ask:
            reply = self.request_json("POST", "/api/tagebuch/hints", {"topic": generated["topic"], "language": "de"})
        self.assertEqual(reply, {"hints": hints})
        self.assertIn("simple German", ask.call_args.args[0])
        self.assert_post_error("/api/tagebuch/hints", {"topic": None}, 400)
        self.assertEqual(self.request_json("GET", "/api/tagebuch/topics")["topics"], [])
        topic = generated["topic"]
        topic["tags"].extend(["Work", "card"])
        saved = self.request_json("POST", "/api/tagebuch/topics", topic)["topics"][0]
        self.assertEqual(saved["tags"], ["Card", "Work"])
        self.assertEqual(self.request_json("GET", "/api/tagebuch/topics")["topics"], [saved])
        date = "2026-09-10"
        ids = [date + "-" + char * 16 for char in "ab"]
        for key in ids:
            self.request_json("POST", "/api/tagebuch/save", {
                "id": key, "date": date, "topic": saved, "entry_text": "Liebe Anna", "notes_markdown": "Komma",
            })
        entries = self.request_json("GET", "/api/tagebuch/entries")["entries"]
        self.assertEqual({entry["id"] for entry in entries}, set(ids))
        self.assertIn("Komma", entries[0]["search_text"])
        # A page that has not seen the saved version can neither delete nor replace it.
        stale = {"date": ids[0], "expected_updated_at": "older"}
        self.assertIsNone(self.request_json("POST", "/api/tagebuch/delete", stale)["deleted"])
        first = self.request_json("GET", "/api/tagebuch/entry?date=" + ids[0])["entry"]
        self.assertEqual(first["entry_text"], "Liebe Anna")
        self.assertIsNone(self.request_json("POST", "/api/tagebuch/save", {
            "id": ids[0], "date": date, "entry_text": "Alt", "expected_updated_at": "older",
        })["entry"])
        current = {**stale, "expected_updated_at": first["updated_at"]}
        self.assertTrue(self.request_json("POST", "/api/tagebuch/delete", current)["deleted"])
        remaining = self.request_json("GET", "/api/tagebuch/entry?date=" + ids[1])["entry"]
        self.assertEqual(remaining["topic"], saved)

    def test_writing_hints_require_the_local_app_before_calling_ai(self):
        request = Request(
            f"{self.base_url}/api/tagebuch/hints",
            data=b'{"topic":{"title":"Letter"}}',
            headers={"Content-Type": "application/json", "Sec-Fetch-Site": "cross-site"},
        )
        with mock.patch.object(server, "call_responses_json") as ask:
            with self.assertRaises(HTTPError) as blocked:
                urlopen(request, timeout=5)
            blocked.exception.close()
            self.assertEqual(blocked.exception.code, 403)
            ask.assert_not_called()

    def test_hints_merge_only_into_the_existing_matching_attempt(self):
        key = "2026-09-10-abcdef0123456789"
        topic = {"title": "Letter", "tags": ["Formal"]}
        draft = {"id": key, "date": key[:10], "topic": topic, "entry_text": "Original"}
        hints = {group: [{"german": "danke", "note": "thanks"}] for group in ("words", "connectors", "phrases", "grammar")}
        patch = {"date": key, "topic": topic, "topic_hints": hints, "hints_only": True}

        def save(payload):
            return self.request_json("POST", "/api/tagebuch/save", payload)["entry"]

        save(draft)
        newer = save({**draft, "entry_text": "Anders.", "corrected_text": "New feedback"})
        self.assertEqual(save(patch), {**newer, "topic_hints": hints})
        self.assertEqual(server.load_tagebuch_entry(key), {**newer, "topic_hints": hints})
        changed = save({**draft, "topic": {**topic, "tags": ["Informal"]}})
        self.assertNotIn("topic_hints", changed)
        self.assertIsNone(save(patch))
        self.assertEqual(server.load_tagebuch_entry(key), changed)
        server.delete_tagebuch_entry(key)
        self.assertIsNone(save(patch))
        self.assertIsNone(server.load_tagebuch_entry(key))

    def test_feedback_saves_only_to_the_submitted_writing_version(self):
        key = "2026-09-10-abcdef0123456789"
        draft = {"id": key, "date": key[:10], "entry_text": "Heute ich bin müde."}
        reply = "## Korrigierter Text\nHeute bin ich müde.\n## Bessere Version\nIch bin müde.\n## Anmerkungen\n### Grammatik\n- Verb"

        def ask(while_waiting=None):
            def tutor(*_):
                if while_waiting:
                    while_waiting()
                return reply

            entry = self.request_json("POST", "/api/tagebuch/save", draft)["entry"]
            payload = {"prompt": "Bitte korrigieren", "date": key, "updated_at": entry["updated_at"]}
            with mock.patch.object(server, "call_responses_text", side_effect=tutor):
                return self.request_json("POST", "/api/tagebuch/feedback", payload)["entry"]

        saved = ask()
        self.assertEqual(saved, server.load_tagebuch_entry(key))
        self.assertEqual(saved["corrected_text"], "Heute bin ich müde.")
        self.assertEqual(saved["better_text"], "Ich bin müde.")
        self.assertEqual(saved["notes_markdown"], "### Grammatik\n- Verb")
        self.assertEqual(saved["raw_response"], reply)
        self.assertIsNone(ask(lambda: server.save_tagebuch_entry({**draft, "entry_text": "Anders."})))
        self.assertEqual(server.load_tagebuch_entry(key)["entry_text"], "Anders.")
        self.assertIsNone(ask(lambda: server.delete_tagebuch_entry(key)))
        self.assertIsNone(server.load_tagebuch_entry(key))
        # A bad ID is the request's fault (400), not the AI service's (502).
        with self.assertRaisesRegex(ValueError, "Invalid writing ID"):
            server.create_tagebuch_feedback("Bitte", date_value="2026-09-10-bad", updated_at="x")

    def test_edit_topic_supplies_missing_translation_without_rewriting_attempt(self):
        url = "/api/tagebuch/topics"
        original = self.request_json("POST", url, {
            "title": "My trip", "task": "Wie war die Reise?", "tags": ["Travel"],
        })["topics"][0]
        key = "2026-09-10-abcdef0123456789"
        self.request_json("POST", "/api/tagebuch/save", {
            "id": key, "date": key[:10], "topic": original, "entry_text": "Wunderbar!",
            "notes_markdown": "Gut.",
        })
        path = self.tagebuch_dir / f"{key}.json"
        before = path.read_bytes()
        edited = {**original, "english": "How was the trip?"}
        self.request_json("POST", url, {**edited, "previous": original})
        self.assertEqual(self.request_json("GET", url)["topics"], [edited])
        entry = self.request_json("GET", "/api/tagebuch/entry?date=" + key)["entry"]
        self.assertEqual(entry["topic_english"], edited["english"])
        self.assertEqual(entry["topic"], original)
        self.assertEqual(path.read_bytes(), before)

    def test_delete_topic_keeps_other_topics_and_past_writing(self):
        url = "/api/tagebuch/topics"
        trip = self.request_json("POST", url, {"title": "My trip", "task": "Wie war die Reise?"})["topics"][0]
        card = self.request_json("POST", url, {"title": "A card", "level": "A1"})["topics"][0]
        key = "2026-09-10-abcdef0123456789"
        self.request_json("POST", "/api/tagebuch/save", {
            "id": key, "date": key[:10], "topic": trip, "entry_text": "Wunderbar!",
        })
        path = self.tagebuch_dir / f"{key}.json"
        before = path.read_bytes()

        self.assertEqual(self.request_json("POST", url + "/delete", trip)["topics"], [card])
        self.assertEqual(self.request_json("GET", url)["topics"], [card])
        self.assertEqual(path.read_bytes(), before)
        self.assert_post_error(url + "/delete", trip, 400)

    def test_live_http_api_contracts_with_temporary_data(self):
        status = self.request_json("GET", "/api/status")
        self.assertTrue(status["ready"])

        voice_previews = self.request_json("GET", "/api/voice-previews")
        self.assertIn("preview_urls", voice_previews)

        grammar_status = self.request_json("GET", "/api/grammar/status")
        self.assertFalse(grammar_status["installed"])

        self.assertEqual(self.request_json("GET", "/api/library/list"), {"items": []})

        preview = self.request_json(
            "POST",
            "/api/library/preview-lines",
            {"text": "Hallo Welt. Der Rauchtest läuft."},
        )
        self.assertEqual(preview["line_count"], 2)

        audio_item = self.request_json(
            "POST",
            "/api/library/from-text",
            {
                "title": "API Contract Audio Smoke",
                "text": "Hallo Welt.",
                "voice": "alloy",
                "source": "contract-smoke",
            },
        )
        self.assertEqual(audio_item["source_type"], "manual")
        self.assertEqual(audio_item["lines"][0]["english"], "English: Hallo Welt.")
        self.assertEqual(audio_item["word_count"], 2)

        speech_item = self.request_json(
            "POST",
            "/api/library/speech-text",
            {
                "title": "API Contract Speech Smoke",
                "text": "Der Rauchtest läuft.",
                "source": "contract-smoke",
                "format_key": "speech",
            },
        )
        speech_slug = speech_item["slug"]
        self.assertEqual(speech_item["word_count"], 3)
        self.assertEqual(speech_item["source_type"], "speech")

        generated_reply = {
            "title": "Ein KI Rauchtest",
            "conversation": True,
            "speakers": [{"name": "Anna", "gender": "female"}, {"name": "Ben", "gender": "male"}],
            "text": "Anna: Hallo Ben.\nBen: Hallo Anna.",
        }
        with (
            mock.patch.object(server, "call_responses_json", return_value=generated_reply),
            mock.patch.object(server, "require_api_key", return_value="sk-test"),
        ):
            generated_speech = self.request_json(
                "POST",
                "/api/library/from-description",
                {"description": "Two friends say hello", "provider": "none", "progress_id": "ai-smoke-1"},
            )
            generated_audio = self.request_json(
                "POST",
                "/api/library/from-description",
                {"description": "Two friends say hello", "provider": "openai"},
            )
        self.assertEqual(generated_speech["source_type"], "speech")
        self.assertTrue(generated_speech["conversation_enabled"])
        self.assertEqual(generated_audio["source_type"], "manual")
        self.assertEqual([line["speaker_name"] for line in generated_audio["lines"]], ["Anna", "Ben"])
        generated_progress = self.request_json(
            "GET",
            "/api/library/from-text/progress?operation_id=ai-smoke-1",
        )
        self.assertEqual(generated_progress["phase"], "complete")

        cross_site = Request(
            f"{self.base_url}/api/library/from-description",
            data=json.dumps({"description": "x", "provider": "none"}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": "https://evil.example"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as blocked:
            urlopen(cross_site, timeout=5)
        self.assertEqual(blocked.exception.code, 403)
        blocked.exception.close()

        easy_german_item = self.request_multipart(
            "/api/library/easy-german-import",
            {"title": "", "tags": '["Podcast"]'},
            [
                ("audio", "episode.mp3", "audio/mpeg", b"ID3\x04contract audio"),
                (
                    "transcript",
                    "episode.html",
                    "text/html",
                    b'<h1 id="title">Easy German Smoke</h1><h4>Intro</h4>'
                    b'<p><b>Cari: </b><span title="0:01">Hallo</span>'
                    b'<span title="0:02"> Welt.</span></p>'
                    b'<p><b>Manuel: </b><span title="0:03">Sehr</span>'
                    b'<span title="0:04"> gut.</span></p>',
                ),
            ],
        )
        self.assertEqual(easy_german_item["source_kind"], "easy_german_podcast")
        self.assertEqual(easy_german_item["title"], "Easy German Smoke")
        self.assertEqual(easy_german_item["tags"], ["Podcast"])
        self.assertTrue(easy_german_item["conversation_enabled"])
        self.assertEqual(
            [turn["speaker_slot"] for turn in easy_german_item["lines"][0]["speech_conversation_turns"]],
            [0, 1],
        )
        self.assertEqual(easy_german_item["lines"][0]["word_timings"][1]["word"], "Welt")

        playback_progress = self.request_json(
            "POST",
            "/api/library/playback-progress",
            {"slug": easy_german_item["slug"], "word_index": 2, "total_words": 4},
        )
        self.assertEqual(playback_progress["playback_progress"]["word_index"], 2)
        resumed_easy_german = self.request_json(
            "POST",
            "/api/library/load",
            {"slug": easy_german_item["slug"]},
        )
        self.assertEqual(resumed_easy_german["playback_progress"]["word_index"], 2)

        loaded = self.request_json("POST", "/api/library/load", {"slug": speech_slug})
        self.assertEqual(loaded["slug"], speech_slug)

        updated = self.request_json(
            "POST",
            "/api/library/update",
            {
                "slug": speech_slug,
                "title": "API Contract Renamed Speech Smoke",
                "favorite": True,
                "source": "updated-source",
                "topics": ["smoke"],
            },
        )
        self.assertTrue(updated["favorite"])
        self.assertEqual(updated["slug"], speech_slug)
        self.assertEqual(updated["title"], "API Contract Renamed Speech Smoke")
        self.assertEqual(updated["source"], "updated-source")

        noted = self.request_json(
            "POST",
            "/api/library/line-note",
            {"slug": speech_slug, "line_id": 1, "note_markdown": "Smoke note"},
        )
        self.assertEqual(noted["lines"][0]["note_markdown"], "Smoke note")

        meaning = self.request_json(
            "POST",
            "/api/library/speech-meaning",
            {
                "slug": speech_slug,
                "line_id": 1,
                "key": "rauchtest-1",
                "token_index": 1,
                "occurrence_index": 0,
                "word": "Rauchtest",
                "surface_word": "Rauchtest",
                "context": "Der Rauchtest läuft.",
                "lemma": "Rauchtest",
                "meaning_markdown": "A smoke test.",
            },
        )
        self.assertEqual(meaning["lines"][0]["speech_meanings"][0]["key"], "rauchtest-1")

        marked = self.request_json(
            "POST",
            "/api/library/speech-mark",
            {
                "slug": speech_slug,
                "line_id": 1,
                "key": "laeuft-2",
                "token_index": 2,
                "occurrence_index": 0,
                "word": "läuft",
                "surface_word": "läuft",
                "context": "Der Rauchtest läuft.",
            },
        )
        self.assertEqual(marked["lines"][0]["speech_marks"][0]["key"], "laeuft-2")
        self.assertEqual(marked["pending_meaning_count"], 1)
        self.assertEqual(marked["speech_word_state"]["pending"][0]["token_index"], 2)
        listed = self.request_json("GET", "/api/library/list")
        self.assertEqual(next(item for item in listed["items"] if item["slug"] == speech_slug)["pending_meaning_count"], 1)
        unmarked = self.request_json(
            "POST",
            "/api/library/speech-mark",
            {"slug": speech_slug, "line_id": 1, "key": "laeuft-2", "marked": False},
        )
        self.assertNotIn("speech_marks", unmarked["lines"][0])
        self.assertEqual(unmarked["speech_word_state"]["pending"], [])
        stale = self.request_json("POST", "/api/library/speech-mark", {
            "slug": speech_slug, "line_id": 1, "key": "removed-word", "token_index": "2",
            "surface_word": "fehlte", "context": "Der Rauchtest fehlte.",
        })
        self.assertEqual(stale["pending_meaning_count"], 0)
        self.assertEqual(len(stale["speech_word_state"]["stale_marks"]), 1)
        cleared = self.request_json("POST", "/api/library/speech-mark", {
            "slug": speech_slug, "line_id": 1, "key": "removed-word", "marked": False,
        })
        self.assertEqual(cleared["speech_word_state"]["stale_marks"], [])
        listed = self.request_json("GET", "/api/library/list")
        self.assertEqual(next(item for item in listed["items"] if item["slug"] == speech_slug)["pending_meaning_count"], 0)

        youtube_item = server.write_saved_item({
            "slug": "api-contract-youtube-smoke",
            "title": "API Contract YouTube Smoke",
            "source_type": "speech",
            "source_kind": "youtube",
            "youtube_video_id": "nGFZAe2az9Q",
            "content": "Hallo Walt.",
            "lines": [
                {
                    "id": 1,
                    "german": "Hallo Walt.",
                    "english": "",
                    "audio_url": "/library/api-contract-youtube-smoke/audio/001.mp3",
                    "audio_start": 0,
                    "audio_end": 2,
                    "audio_duration": 2,
                    "word_timings": [
                        {"word_index": 0, "word": "Hallo", "start": 0, "end": 1},
                        {"word_index": 1, "word": "Walt", "start": 1, "end": 2},
                    ],
                }
            ],
        })
        corrected = self.request_json(
            "POST",
            "/api/library/transcript-word",
            {
                "slug": youtube_item["slug"],
                "line_id": 1,
                "word_index": 1,
                "replacement": "Welt",
                "expected_word": "Walt",
            },
        )
        self.assertEqual(corrected["lines"][0]["german"], "Hallo Welt.")
        self.assertEqual(corrected["lines"][0]["word_timings"][1]["word"], "Welt")
        with mock.patch.object(server, "translate_sentences", return_value=["Hello world."]):
            translated = self.request_json(
                "POST",
                "/api/library/english-translation",
                {"slug": youtube_item["slug"], "progress_id": "english-smoke"},
            )
        self.assertEqual(
            translated["lines"][0]["english_snippets"],
            [{"start": 0.0, "end": 2.0, "text": "Hello world."}],
        )
        self.assertEqual(translated["english_transcript_kind"], "openai")
        translation_progress = self.request_json(
            "GET", "/api/library/from-text/progress?operation_id=english-smoke",
        )
        self.assertEqual(translation_progress["phase"], "complete")

        grammar_lookup = self.request_json(
            "POST",
            "/api/grammar/lookup",
            {"lines": [{"id": 1, "german": "Der Rauchtest läuft."}]},
        )
        self.assertFalse(grammar_lookup["available"])
        self.assertEqual(grammar_lookup["lines"][0]["hints"]["highlights"], [])

        practice = self.request_json(
            "POST",
            "/api/library/practice",
            {"slug": speech_slug, "practice_seconds": 30},
        )
        self.assertTrue(practice["ok"])
        self.assertEqual(practice["practice_count"], 1)
        self.assertEqual(practice["practice_seconds"], 30)

        log = {"date": "2026-05-08", "speaking_seconds": 30, "session_increment": 1, "log_id": "smoke-1"}
        for _ in range(2):
            self.request_json("POST", "/api/stats/log", log)
        stats = self.request_json("GET", "/api/stats/summary?year=2026&month=05&today=2026-05-08")
        self.assertEqual(stats["total_speaking_seconds"], 30)
        self.assertEqual(stats["streaks"]["threshold_seconds"], 600)

        streak_goal = self.request_json("POST", "/api/stats/streak-goal", {"goal_minutes": 5})
        self.assertTrue(streak_goal["ok"])
        self.assertEqual(streak_goal["threshold_seconds"], 300)
        stats = self.request_json("GET", "/api/stats/summary?year=2026&month=05&today=2026-05-08")
        self.assertEqual(stats["streaks"]["threshold_seconds"], 300)

        carry = {"date": "2026-05-09", "speaking_seconds": 300, "carry_over_previous_day": True, "log_id": "smoke-2"}
        carried_log = self.request_json("POST", "/api/stats/log", carry)
        self.assertEqual(self.request_json("POST", "/api/stats/log", carry), carried_log)
        self.assertEqual(carried_log["carried_seconds"], 270)
        self.assertEqual(carried_log["carried_bucket"]["date"], "2026-05-08")
        self.assertEqual(carried_log["bucket"]["speaking_seconds"], 30)

        generated_meaning = self.request_json(
            "POST",
            "/api/vocab/meaning",
            {
                "word": "Rauchtestwort",
                "surface_word": "Rauchtestwort",
                "context": "Das ist ein Rauchtestwort.",
                "prompt": "Explain Rauchtestwort.",
            },
        )
        self.assertIn("meaning_markdown", generated_meaning)

        saved_card = self.request_json(
            "POST",
            "/api/vocab/save",
            {
                "word": "Rauchtestwort",
                "surface_word": "Rauchtestwort",
                "context": "Das ist ein Rauchtestwort.",
                "source_title": "API Contract Smoke",
                "source_slug": "api-contract-smoke",
                "source_meaning_key": "meaning-1",
                "meaning_markdown": generated_meaning["meaning_markdown"],
            },
        )
        card_key = saved_card["card"]["key"]

        # Compare the same local day even when the requests span midnight.
        with mock.patch.object(server, "utc_now", return_value=server.utc_now()):
            deck = self.request_json("GET", "/api/vocab/deck?q=Rauchtestwort&bucket=all")
            with mock.patch.object(vocab.vocab_fsrs, "review_delays_seconds", return_value={}) as preview:
                browse = self.request_json("GET", "/api/vocab/deck?q=Rauchtestwort&bucket=all&review_delays=0")
                counts = self.request_json("GET", "/api/vocab/deck?summary_only=1")
                preview.assert_not_called()
        self.assertEqual(counts["summary"], deck["summary"])
        self.assertEqual(counts["cards"], [])
        self.assertEqual(deck["cards"][0]["key"], card_key)
        self.assertIn("good", deck["cards"][0]["review_delays_seconds"])
        self.assertEqual(browse["cards"], [{**deck["cards"][0], "review_delays_seconds": {}}])
        self.assertEqual(browse["summary"], deck["summary"])

        review_queue = self.request_json("GET", "/api/vocab/review?limit=5")
        self.assertTrue(any(card["key"] == card_key for card in review_queue["cards"]))

        reviewed = self.request_json("POST", "/api/vocab/review", {"card_key": card_key, "rating": "good"})
        self.assertEqual(reviewed["card"]["key"], card_key)
        self.assertEqual(reviewed["card"]["contexts"][0]["source_slug"], "api-contract-smoke")
        self.assertEqual(reviewed["card"]["contexts"][0]["source_meaning_key"], "meaning-1")

        deleted_vocab = self.request_json("POST", "/api/vocab/delete", {"card_key": card_key})
        self.assertTrue(deleted_vocab["ok"])

        self.assertEqual(self.request_json("GET", "/api/vocab/basket")["items"], [])
        basket = self.request_json(
            "POST", "/api/vocab/basket/add", {"words": ["Feierabend"], "sentence": "Schönen Feierabend!"},
        )
        self.assertEqual(basket["added"], 1)
        self.assertEqual(basket["items"][0]["sentence"], "Schönen Feierabend!")
        self.assertEqual(self.request_json("GET", "/api/vocab/basket")["items"], basket["items"])
        replaced = self.request_json(
            "POST", "/api/vocab/basket/add", {"words": ["Feierabende"], "replace_ids": [basket["items"][0]["id"]]},
        )
        self.assertEqual([item["word"] for item in replaced["items"]], ["Feierabende"])
        paired = self.request_json("POST", "/api/vocab/basket/add", {
            "words": ["Haus", "Feierabend"], "sentences": ["Das Haus.", "Schönen Feierabend!"],
            "replace_ids": [replaced["items"][0]["id"]],
        })
        self.assertEqual(
            [(item["word"], item["sentence"]) for item in paired["items"]],
            [("Haus", "Das Haus."), ("Feierabend", "Schönen Feierabend!")],
        )
        one = self.request_json("POST", "/api/vocab/basket/delete", {"id": paired["items"][0]["id"]})
        self.assertEqual((one["deleted"], len(one["items"])), (1, 1))
        emptied = self.request_json("POST", "/api/vocab/basket/delete", {"ids": [one["items"][0]["id"], "gone"]})
        self.assertEqual((emptied["deleted"], emptied["items"]), (1, []))

        empty_tagebuch = self.request_json("GET", "/api/tagebuch/entries")
        self.assertEqual(empty_tagebuch["entries"], [])

        missing_tagebuch = self.request_json("GET", "/api/tagebuch/entry?date=2026-05-08")
        self.assertIsNone(missing_tagebuch["entry"])

        saved_tagebuch = self.request_json(
            "POST",
            "/api/tagebuch/save",
            {
                "date": "2026-05-08",
                "entry_text": "Heute war es draußen sehr schön.",
                "corrected_text": "Heute war es draußen sehr schön.",
                "notes_markdown": "- Alles korrekt.",
                "raw_response": "## Korrigierter Text\n...",
            },
        )
        self.assertTrue(saved_tagebuch["ok"])
        self.assertEqual(saved_tagebuch["entry"]["date"], "2026-05-08")
        self.assertEqual(saved_tagebuch["entry"]["entry_text"], "Heute war es draußen sehr schön.")

        tagebuch_entries = self.request_json("GET", "/api/tagebuch/entries")
        self.assertEqual([entry["date"] for entry in tagebuch_entries["entries"]], ["2026-05-08"])
        self.assertTrue(tagebuch_entries["entries"][0]["has_correction"])

        loaded_tagebuch = self.request_json("GET", "/api/tagebuch/entry?date=2026-05-08")
        self.assertEqual(loaded_tagebuch["entry"]["notes_markdown"], "- Alles korrekt.")

        with (
            mock.patch.object(server, "supertonic_ready", return_value=False),
            mock.patch.object(server, "thorsten_model_status", lambda voice: {"installed": True, "ready": True}),
        ):
            speech_voices = self.request_json("GET", "/api/tagebuch/speech-voices")
            self.assertEqual(speech_voices["voices"], list(server.THORSTEN_VOICE_OPTIONS))

            tagebuch_speech = self.request_json(
                "POST",
                "/api/tagebuch/speech",
                {"date": "2026-05-08", "text": "Heute war es draußen wunderschön.", "voice": speech_voices["voices"][0]},
            )
        self.assertEqual(tagebuch_speech["slug"], "tagebuch-2026-05-08")

        found = self.request_json(
            "POST",
            "/api/tagebuch/speech",
            {"date": "2026-05-08", "text": "Heute war es draußen wunderschön.", "existing_only": True},
        )
        self.assertEqual(found["item"]["slug"], "tagebuch-2026-05-08")
        self.assertEqual(found["item"]["lines"][0]["audio_version"], tagebuch_speech["lines"][0]["audio_version"])
        missing = {"date": "2026-05-08", "text": "Anders.", "existing_only": True}
        self.assertIsNone(self.request_json("POST", "/api/tagebuch/speech", missing)["item"])

        # Another site's page cannot spend the OpenAI key on Writing audio.
        with mock.patch.object(server, "create_tagebuch_speech_item") as create_speech:
            blocked_speech = Request(
                f"{self.base_url}/api/tagebuch/speech",
                data=json.dumps({"date": "2026-05-08", "text": "Gut.", "voice": " Shimmer "}).encode("utf-8"),
                headers={"Content-Type": "application/json", "Origin": "https://evil.example"},
            )
            with self.assertRaises(HTTPError) as blocked:
                urlopen(blocked_speech, timeout=5)
            blocked.exception.close()
            self.assertEqual(blocked.exception.code, 403)
            create_speech.assert_not_called()
        self.assertTrue(tagebuch_speech["has_audio"])
        library_after_speech = self.request_json("GET", "/api/library/list")
        self.assertNotIn(
            "tagebuch-2026-05-08",
            [item["slug"] for item in library_after_speech["items"]],
        )

        deleted_tagebuch = self.request_json("POST", "/api/tagebuch/delete", {"date": "2026-05-08"})
        self.assertTrue(deleted_tagebuch["ok"])
        self.assertTrue(deleted_tagebuch["deleted"])

        deleted_speech = self.request_json("POST", "/api/library/delete", {"slug": speech_slug})
        self.assertTrue(deleted_speech["ok"])

        deleted_audio = self.request_json("POST", "/api/library/delete", {"slug": audio_item["slug"]})
        self.assertTrue(deleted_audio["ok"])


class ApiContractSetupTests(unittest.TestCase):
    def test_failed_bind_restores_runtime_and_removes_temporary_data(self):
        original_dir = server.LIBRARY_DIR
        original_translate = server.translate_sentences
        original_logger = server.SprechlyHandler.log_message
        case = ApiContractSmokeTests("test_live_http_api_contracts_with_temporary_data")
        with mock.patch(f"{__name__}.QuietThreadingHTTPServer", side_effect=OSError("test bind failed")):
            result = case.run()
        self.assertEqual(len(result.errors), 1)
        self.assertIn("test bind failed", result.errors[0][1])
        self.assertIs(server.LIBRARY_DIR, original_dir)
        self.assertIs(server.translate_sentences, original_translate)
        self.assertIs(server.SprechlyHandler.log_message, original_logger)
        self.assertFalse(case.root.exists())


if __name__ == "__main__":
    unittest.main()

import shutil
import unittest
import io
import json
from http import HTTPStatus
from unittest import mock

import server
from sprechly.api_keys import openai_key
from sprechly.routes import library_routes


class FakeLibraryApp:
    DEFAULT_VOICE_NAME = "alloy"
    TEXT_CREATE_PROVIDER_OPENAI = server.TEXT_CREATE_PROVIDER_OPENAI
    normalize_text_create_provider = staticmethod(server.normalize_text_create_provider)

    def __init__(self, error_method=None, error_type=RuntimeError):
        self.error_method = error_method
        self.error_type = error_type
        self.calls = []

    def _maybe_raise(self, method):
        if self.error_method == method:
            raise self.error_type(f"{method} failed")

    def list_saved_items(self):
        self.calls.append(("list_saved_items", {}))
        return [{"slug": "eins"}]

    def preview_line_items_from_text(self, text, **kwargs):
        self.calls.append(("preview_line_items_from_text", {"text": text, **kwargs}))
        self._maybe_raise("preview_line_items_from_text")
        return {"lines": [{"text": text}], "options": kwargs}

    def merge_library_tags(self, **kwargs):
        self.calls.append(("merge_library_tags", kwargs))
        return {"merged_tags": kwargs}

    def translate_saved_item_english(self, slug, progress_callback=None):
        self.calls.append(("translate_saved_item_english", {"slug": slug}))
        self._maybe_raise("translate_saved_item_english")
        return {"slug": slug}

    def create_item_from_text(self, **kwargs):
        self.calls.append(("create_item_from_text", kwargs))
        self._maybe_raise("create_item_from_text")
        return {"item": kwargs}

    def create_item_from_description(self, description, provider="", progress_callback=None):
        self.calls.append((
            "create_item_from_description",
            {"description": description, "provider": provider, "has_progress": progress_callback is not None},
        ))
        if progress_callback:
            progress_callback({"active": True, "phase": "writing", "current": 0, "total": 0})
        self._maybe_raise("create_item_from_description")
        return {"slug": "generated"}

    def text_create_progress(self, operation_id):
        self.calls.append(("text_create_progress", {"operation_id": operation_id}))
        return {"operation_id": operation_id, "active": False, "current": 6, "total": 21}

    def youtube_import_status(self, operation_id):
        self.calls.append(("youtube_import_status", {"operation_id": operation_id}))
        return {"operation_id": operation_id, "active": False, "phase": "complete"}

    def update_text_create_progress(self, operation_id, **kwargs):
        self.calls.append(("update_text_create_progress", {"operation_id": operation_id, **kwargs}))
        return {"operation_id": operation_id, **kwargs}

    def create_speech_text_item(self, **kwargs):
        self.calls.append(("create_speech_text_item", kwargs))
        self._maybe_raise("create_speech_text_item")
        return {"speech_item": kwargs}

    def start_youtube_import_job(self, **kwargs):
        self.calls.append(("start_youtube_import_job", kwargs))
        self._maybe_raise("start_youtube_import_job")
        return {"operation_id": "yt-1", "active": True, "phase": "queued"}

    def create_easy_german_library_item(self, **kwargs):
        self.calls.append(("create_easy_german_library_item", kwargs))
        self._maybe_raise("create_easy_german_library_item")
        return {"easy_german_item": kwargs}

    def load_saved_item(self, slug):
        self.calls.append(("load_saved_item", {"slug": slug}))
        self._maybe_raise("load_saved_item")
        return {"slug": slug}

    def update_saved_item_metadata(self, **kwargs):
        self.calls.append(("update_saved_item_metadata", kwargs))
        self._maybe_raise("update_saved_item_metadata")
        return {"updated": kwargs}

    def update_saved_item_line_note(self, **kwargs):
        self.calls.append(("update_saved_item_line_note", kwargs))
        self._maybe_raise("update_saved_item_line_note")
        return {"line_note": kwargs}

    def update_saved_item_transcript_word(self, **kwargs):
        self.calls.append(("update_saved_item_transcript_word", kwargs))
        self._maybe_raise("update_saved_item_transcript_word")
        return {"transcript_word": kwargs}

    def update_saved_item_speech_meaning(self, **kwargs):
        self.calls.append(("update_saved_item_speech_meaning", kwargs))
        self._maybe_raise("update_saved_item_speech_meaning")
        return {"speech_meaning": kwargs}

    def update_saved_item_speech_mark(self, **kwargs):
        self.calls.append(("update_saved_item_speech_mark", kwargs))
        self._maybe_raise("update_saved_item_speech_mark")
        return {"speech_mark": kwargs}

    def coerce_bool_default(self, value, default):
        self.calls.append(("coerce_bool_default", {"value": value, "default": default}))
        return bool(value)

    def clean_text(self, value):
        self.calls.append(("clean_text", {"value": value}))
        return str(value).strip()

    def delete_saved_item(self, slug):
        self.calls.append(("delete_saved_item", {"slug": slug}))
        self._maybe_raise("delete_saved_item")
        return {"deleted": slug}

    def mark_saved_item_practiced(self, slug, practice_seconds=0, count_session=True):
        self.calls.append((
            "mark_saved_item_practiced",
            {
                "slug": slug,
                "practice_seconds": practice_seconds,
                "count_session": count_session,
            },
        ))
        self._maybe_raise("mark_saved_item_practiced")
        return {
            "slug": slug,
            "last_practiced_at": "2026-04-25T21:00:00+00:00",
            "practice_count": 3,
            "practice_seconds": 5520,
        }

    def save_saved_item_playback_progress(self, slug, word_index=0, total_words=0, position_version=None, *, created_at=None):
        self.calls.append((
            "save_saved_item_playback_progress",
            {
                "slug": slug,
                "word_index": word_index,
                "total_words": total_words,
                "position_version": position_version,
                "created_at": created_at,
            },
        ))
        self._maybe_raise("save_saved_item_playback_progress")
        return {"word_index": word_index, "total_words": total_words, "updated_at": "now"}


class FakeServer:
    server_address = ("127.0.0.1", 8000)


LOCAL_JSON_HEADERS = {"Host": "127.0.0.1:8000", "Content-Type": "application/json"}


class FakeLibraryHandler:
    def __init__(self, app=None, body=None, parse_error=None, multipart=None, headers=None):
        self.app = app or FakeLibraryApp()
        self.body = body if body is not None else {}
        self.parse_error = parse_error
        self.responses = []
        self.multipart = multipart or ({}, {})
        self.headers = dict(LOCAL_JSON_HEADERS if headers is None else headers)
        self.server = FakeServer()
        self.client_address = ("127.0.0.1", 50000)

    def read_json_body(self):
        if self.parse_error:
            return None, self.parse_error
        return self.body, None

    def read_multipart_form(self, max_bytes=None):
        if self.parse_error:
            return None, None, self.parse_error
        fields, files = self.multipart
        return fields, files, None

    def respond_json(self, status, payload):
        self.responses.append((status, payload))

    def close_multipart_files(self, files):
        for item in (files or {}).values():
            file_obj = item.get("file") if isinstance(item, dict) else None
            if file_obj is not None:
                file_obj.close()


class LibraryRoutesTests(unittest.TestCase):
    def test_sample_import_requires_same_origin_json_but_allows_other_devices(self):
        app = mock.Mock()
        app.add_sample_items.return_value = {"added": []}
        headers = {"Host": "192.168.1.10:8000", "Content-Type": "application/json",
                   "Origin": "http://192.168.1.10:8000"}
        for change in ({"Origin": "https://other.example"}, {"Sec-Fetch-Site": "cross-site"},
                       {"Sec-Fetch-Site": "same-site"}, {"Content-Type": "text/plain"}):
            with self.subTest(change=change):
                handler = FakeLibraryHandler(app, headers={**headers, **change})
                library_routes.handle_library_add_samples_request(handler)
                self.assertEqual(handler.responses[0][0], HTTPStatus.FORBIDDEN)

        handler = FakeLibraryHandler(app, headers=headers, body=[])
        library_routes.handle_library_add_samples_request(handler)
        self.assertEqual(handler.responses[0][0], HTTPStatus.BAD_REQUEST)
        app.add_sample_items.assert_not_called()

        handler = FakeLibraryHandler(app, headers=headers)
        handler.client_address = ("192.168.1.11", 50000)
        library_routes.handle_library_add_samples_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"added": []})])
        app.add_sample_items.assert_called_once_with()

    def test_sample_import_errors_do_not_show_file_paths(self):
        headers = {"Host": "127.0.0.1:8000", "Content-Type": "application/json"}
        for error, reason in (
            (PermissionError(13, "Permission denied", "/private/library"), "Permission denied."),
            (shutil.Error([("/private/a", "/private/b", "No space left on device")]),
             "Check free disk space and folder permissions, then try again."),
        ):
            with self.subTest(reason=reason):
                app = mock.Mock()
                app.add_sample_items.side_effect = error
                handler = FakeLibraryHandler(app, headers=headers)
                with mock.patch("sys.stderr", new_callable=io.StringIO) as stderr:
                    library_routes.handle_library_add_samples_request(handler)
                self.assertIn(str(error), stderr.getvalue())
                self.assertEqual(handler.responses, [(
                    HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not add the sample texts. {reason}"},
                )])

    def test_list_route_returns_saved_items(self):
        handler = FakeLibraryHandler()

        library_routes.handle_library_list_request(handler)

        self.assertEqual(handler.app.calls, [("list_saved_items", {})])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"items": [{"slug": "eins"}]})])

    def test_preview_lines_route_forwards_payload_and_reports_errors(self):
        body = {
            "text": "Hallo",
            "conversation_enabled": True,
            "line_texts": ["Hallo", "Tschuss"],
        }
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, body)

        library_routes.handle_library_preview_lines_request(handler)

        self.assertEqual(
            app.calls,
            [
                (
                    "preview_line_items_from_text",
                    {
                        "text": "Hallo",
                        "conversation_enabled": True,
                        "line_texts": ["Hallo", "Tschuss"],
                    },
                )
            ],
        )
        self.assertEqual(
            handler.responses,
            [
                (
                    HTTPStatus.OK,
                    {
                        "lines": [{"text": "Hallo"}],
                        "options": {"conversation_enabled": True, "line_texts": ["Hallo", "Tschuss"]},
                    },
                )
            ],
        )

        handler = FakeLibraryHandler(parse_error={"error": "Invalid JSON body."})
        library_routes.handle_library_preview_lines_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

        handler = FakeLibraryHandler(
            FakeLibraryApp(error_method="preview_line_items_from_text", error_type=ValueError),
            body,
        )
        library_routes.handle_library_preview_lines_request(handler)
        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_REQUEST, {"error": "preview_line_items_from_text failed"})],
        )

    def test_text_create_route_forwards_payload_defaults_and_tag_merge(self):
        body = {
            "title": "Titel",
            "text": "Text",
            "secondary_voice": "echo",
            "conversation_enabled": True,
            "conversation_speakers": [{"name": "Anna", "voice": "ash"}],
            "prompt": "Speak slowly",
            "source": "book",
            "line_texts": ["Text"],
            "tags": ["tag"],
            "topics": ["topic"],
            "format_label": "Dialog",
            "format_key": "dialog",
            "type": "legacy",
        }
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, body)

        library_routes.handle_text_create_request(handler)

        self.assertEqual(
            app.calls,
            [
                (
                    "merge_library_tags",
                    {
                        "tags": ["tag"],
                        "topics": ["topic"],
                        "format_label": "Dialog",
                        "format_key": "dialog",
                        "legacy_type": "legacy",
                    },
                ),
                (
                    "create_item_from_text",
                    {
                        "title": "Titel",
                        "text": "Text",
                        "voice": "alloy",
                        "secondary_voice": "echo",
                        "conversation_enabled": True,
                        "conversation_speakers": [{"name": "Anna", "voice": "ash"}],
                        "instructions": "Speak slowly",
                        "source": "book",
                        "line_texts": ["Text"],
                        "replace_slug": "",
                        "provider": "",
                        "keep_local_conversation": False,
                        "tags": {
                            "merged_tags": {
                                "tags": ["tag"],
                                "topics": ["topic"],
                                "format_label": "Dialog",
                                "format_key": "dialog",
                                "legacy_type": "legacy",
                            }
                        },
                    },
                ),
            ],
        )
        self.assertEqual(
            handler.responses,
            [
                (
                    HTTPStatus.OK,
                    {
                        "item": {
                            "title": "Titel",
                            "text": "Text",
                            "voice": "alloy",
                            "secondary_voice": "echo",
                            "conversation_enabled": True,
                            "conversation_speakers": [{"name": "Anna", "voice": "ash"}],
                            "instructions": "Speak slowly",
                            "source": "book",
                            "line_texts": ["Text"],
                            "replace_slug": "",
                            "provider": "",
                            "keep_local_conversation": False,
                            "tags": {
                                "merged_tags": {
                                    "tags": ["tag"],
                                    "topics": ["topic"],
                                    "format_label": "Dialog",
                                    "format_key": "dialog",
                                    "legacy_type": "legacy",
                                }
                            },
                        }
                    },
                )
            ],
        )

    def test_english_translation_route_maps_errors_and_never_leaves_progress_active(self):
        for error_type, status in (
            (ValueError, HTTPStatus.BAD_REQUEST),
            (RuntimeError, HTTPStatus.BAD_GATEWAY),
            (OSError, HTTPStatus.INTERNAL_SERVER_ERROR),
        ):
            with self.subTest(error_type=error_type.__name__):
                app = FakeLibraryApp(error_method="translate_saved_item_english", error_type=error_type)
                handler = FakeLibraryHandler(app, {"slug": "video", "progress_id": "english-1"})

                library_routes.handle_library_english_translation_request(handler)

                self.assertEqual(handler.responses[0][0], status)
                progress = [call[1] for call in app.calls if call[0] == "update_text_create_progress"]
                self.assertEqual(progress[-1]["active"], False)
                self.assertEqual(progress[-1]["phase"], "error")

        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, {"slug": "video", "progress_id": "english-2"})
        library_routes.handle_library_english_translation_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"slug": "video"})])
        self.assertEqual(app.calls[-1][1]["phase"], "complete")

    def test_description_create_route_forwards_payload_and_reports_progress(self):
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app=app, body={
            "description": "Ein Gespräch unter Freunden",
            "provider": "none",
            "progress_id": "ai-1",
        })

        library_routes.handle_description_create_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"slug": "generated"})])
        self.assertIn(
            ("create_item_from_description", {
                "description": "Ein Gespräch unter Freunden",
                "provider": "none",
                "has_progress": True,
            }),
            app.calls,
        )
        phases = [kwargs.get("phase") for name, kwargs in app.calls if name == "update_text_create_progress"]
        self.assertEqual(phases, ["starting", "writing", "complete"])

    def test_description_create_route_maps_errors(self):
        for error_type, status in ((ValueError, HTTPStatus.BAD_REQUEST), (RuntimeError, HTTPStatus.BAD_GATEWAY)):
            with self.subTest(error_type=error_type):
                app = FakeLibraryApp(error_method="create_item_from_description", error_type=error_type)
                handler = FakeLibraryHandler(app=app, body={"description": "x", "progress_id": "ai-2"})

                library_routes.handle_description_create_request(handler)

                self.assertEqual(handler.responses, [(status, {"error": "create_item_from_description failed"})])
                last_progress = [kwargs for name, kwargs in app.calls if name == "update_text_create_progress"][-1]
                self.assertEqual(last_progress["phase"], "error")
                self.assertFalse(last_progress["active"])

    def test_description_create_route_reports_save_failures_and_ends_progress(self):
        app = FakeLibraryApp(error_method="create_item_from_description", error_type=OSError)
        handler = FakeLibraryHandler(app=app, body={"description": "x", "progress_id": "ai-3"})

        library_routes.handle_description_create_request(handler)

        status, payload = handler.responses[0]
        self.assertEqual(status, HTTPStatus.INTERNAL_SERVER_ERROR)
        self.assertIn("Could not finish creating the text.", payload["error"])
        last_progress = [kwargs for name, kwargs in app.calls if name == "update_text_create_progress"][-1]
        self.assertEqual(last_progress["phase"], "error")
        self.assertFalse(last_progress["active"])

    def test_description_create_route_ends_progress_on_a_truncated_download(self):
        import http.client

        app = FakeLibraryApp(error_method="create_item_from_description", error_type=http.client.IncompleteRead)
        app.error_type = lambda message: http.client.IncompleteRead(b"partial", 100)
        handler = FakeLibraryHandler(app=app, body={"description": "x", "progress_id": "ai-4"})

        library_routes.handle_description_create_request(handler)

        self.assertEqual(handler.responses[0][0], HTTPStatus.INTERNAL_SERVER_ERROR)
        last_progress = [kwargs for name, kwargs in app.calls if name == "update_text_create_progress"][-1]
        self.assertEqual(last_progress["phase"], "error")
        self.assertFalse(last_progress["active"])

    def test_text_create_route_reports_save_failures(self):
        app = FakeLibraryApp(error_method="create_item_from_text", error_type=OSError)
        handler = FakeLibraryHandler(app=app, body={"title": "T", "text": "Hallo.", "progress_id": "p-1"})

        library_routes.handle_text_create_request(handler)

        self.assertEqual(handler.responses[0][0], HTTPStatus.INTERNAL_SERVER_ERROR)
        last_progress = [kwargs for name, kwargs in app.calls if name == "update_text_create_progress"][-1]
        self.assertFalse(last_progress["active"])

    def test_description_create_route_rejects_requests_from_other_sites(self):
        cases = {
            "other origin": {**LOCAL_JSON_HEADERS, "Origin": "https://evil.example"},
            "cross-site fetch": {**LOCAL_JSON_HEADERS, "Sec-Fetch-Site": "cross-site"},
            "form post": {"Host": "127.0.0.1:8000", "Content-Type": "text/plain"},
            "other host": {**LOCAL_JSON_HEADERS, "Host": "evil.example:8000"},
        }
        for label, headers in cases.items():
            with self.subTest(label):
                app = FakeLibraryApp()
                handler = FakeLibraryHandler(app=app, body={"description": "x"}, headers=headers)

                library_routes.handle_description_create_request(handler)

                self.assertEqual(handler.responses[0][0], HTTPStatus.FORBIDDEN)
                self.assertEqual(app.calls, [])

    def test_description_create_route_accepts_same_origin_requests(self):
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(
            app=app,
            body={"description": "x"},
            headers={**LOCAL_JSON_HEADERS, "Origin": "http://127.0.0.1:8000", "Sec-Fetch-Site": "same-origin"},
        )

        library_routes.handle_description_create_request(handler)

        self.assertEqual(handler.responses[0][0], HTTPStatus.OK)

    def test_description_create_route_validates_body_shape(self):
        for body in (None, [], "text", {"description": {"x": 1}}, {"description": "x", "provider": 3},
                     {"description": "x", "progress_id": 7}):
            with self.subTest(body=body):
                app = FakeLibraryApp()
                handler = FakeLibraryHandler(app=app)
                handler.body = body

                library_routes.handle_description_create_request(handler)

                self.assertEqual(handler.responses[0][0], HTTPStatus.BAD_REQUEST)
                self.assertEqual(app.calls, [])

    def test_text_create_route_forwards_replace_slug(self):
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, {"title": "Titel", "text": "Text", "replace_slug": "rede"})

        library_routes.handle_text_create_request(handler)

        self.assertEqual(app.calls[-1][0], "create_item_from_text")
        self.assertEqual(app.calls[-1][1]["replace_slug"], "rede")

    @mock.patch.object(openai_key, "text_enabled", new=lambda key: True)
    def test_remote_text_create_allows_only_local_providers_with_key_only(self):
        app = FakeLibraryApp()
        app.get_chatgpt_auth = mock.Mock()
        app.get_chatgpt_auth().status.return_value = {"connected": False}
        for provider in ("openai", "", "unknown", "local", "thorsten_libretranslate"):
            with self.subTest(provider=provider), mock.patch.object(openai_key, "api_key", return_value="sk-test"):
                handler = FakeLibraryHandler(app, {"text": "Hallo.", "provider": provider})
                handler.client_address = ("192.168.1.20", 50000)
                library_routes.handle_text_create_request(handler)
                if provider in ("local", "thorsten_libretranslate"):
                    self.assertEqual(handler.responses[0][0], HTTPStatus.OK)
                else:
                    self.assertEqual(handler.responses[0][0], HTTPStatus.FORBIDDEN)
                    self.assertEqual(app.calls, [])

    def test_remote_translation_cannot_switch_to_paid_key_between_batches(self):
        handler = FakeLibraryHandler(body={"slug": "demo", "progress_id": "job"})
        handler.client_address = ("192.168.1.20", 50000)
        auth = mock.Mock()
        auth.status.return_value = {"connected": True}
        auth.request_credentials.return_value = ("account", "token", "model")
        handler.app.get_chatgpt_auth = lambda: auth
        handler.app.translate_saved_item_english = lambda slug, progress_callback: server.translate_sentences(
            ["Hallo."] * (server.TRANSLATION_BATCH_SIZE + 1), progress_callback=progress_callback,
        )

        def first_batch(request, timeout):
            auth.status.return_value = {"connected": False}
            items = [{"id": i + 1, "english": "Hello."} for i in range(server.TRANSLATION_BATCH_SIZE)]
            response = {"status": "completed", "output_text": json.dumps({"translations": items})}
            event = json.dumps({"type": "response.completed", "response": response})
            return io.BytesIO(f"data: {event}\n\n".encode())

        with (
            mock.patch.object(server, "get_chatgpt_auth", return_value=auth),
            mock.patch.object(openai_key, "api_key", return_value="sk-test"),
            mock.patch.object(openai_key, "text_enabled", return_value=True),
            mock.patch.object(server, "urlopen", side_effect=first_batch) as opener,
        ):
            library_routes.handle_library_english_translation_request(handler)
            opener.assert_called_once()
            self.assertIn("other devices", handler.responses[0][1]["error"])
            self.assertEqual(handler.app.calls[-1][1]["phase"], "error")

    def _translation_with_provider_switch(self, handler, route=None, app_function="translate_saved_item_english"):
        auth = mock.Mock()
        auth.status.return_value = {"connected": True}
        auth.request_credentials.return_value = ("account", "token", "model")
        handler.app.get_chatgpt_auth = lambda: auth
        setattr(handler.app, app_function, lambda *args, progress_callback=None, **kwargs: server.translate_sentences(
            ["Hallo."] * (server.TRANSLATION_BATCH_SIZE + 1), progress_callback=progress_callback,
        ))

        def first_batch(request, timeout):
            auth.status.return_value = {"connected": False}
            items = [{"id": i + 1, "english": "Hello."} for i in range(server.TRANSLATION_BATCH_SIZE)]
            response = {"status": "completed", "output_text": json.dumps({"translations": items})}
            event = json.dumps({"type": "response.completed", "response": response})
            return io.BytesIO(f"data: {event}\n\n".encode())

        with (
            mock.patch.object(server, "get_chatgpt_auth", return_value=auth),
            mock.patch.object(openai_key, "api_key", return_value="sk-test"),
            mock.patch.object(openai_key, "text_enabled", return_value=True),
            mock.patch.object(server, "urlopen", side_effect=first_batch) as opener,
        ):
            (route or library_routes.handle_library_english_translation_request)(handler)
        return opener

    def test_local_translation_keeps_its_first_provider_across_batches(self):
        handler = FakeLibraryHandler(body={"slug": "demo", "progress_id": "job"})
        opener = self._translation_with_provider_switch(handler)
        opener.assert_called_once()
        self.assertEqual(handler.responses[0][0], HTTPStatus.BAD_GATEWAY)
        self.assertIn("provider changed", handler.responses[0][1]["error"])

    def test_generate_with_ai_keeps_its_first_provider_across_calls(self):
        handler = FakeLibraryHandler(body={"description": "Ein Gespräch im Café"})
        opener = self._translation_with_provider_switch(
            handler, library_routes.handle_description_create_request, "create_item_from_description",
        )
        opener.assert_called_once()
        self.assertEqual(handler.responses[0][0], HTTPStatus.BAD_GATEWAY)
        self.assertIn("provider changed", handler.responses[0][1]["error"])

    @mock.patch.object(openai_key, "text_enabled", new=lambda key: True)
    def test_paid_translation_needs_the_confirmed_api_key_provider(self):
        for body in ({"ai_provider": "chatgpt"}, {}, {"ai_provider": ["api_key"]}):
            with self.subTest(body=body):
                handler = FakeLibraryHandler(body={"slug": "demo", **body})
                handler.app.get_chatgpt_auth = mock.Mock()
                handler.app.get_chatgpt_auth().status.return_value = {"connected": False}
                handler.app.translate_saved_item_english = (
                    lambda slug, progress_callback: server.translate_sentences(["Hallo."])
                )
                with (
                    mock.patch.object(server, "get_chatgpt_auth", new=handler.app.get_chatgpt_auth),
                    mock.patch.object(openai_key, "api_key", return_value="sk-test"),
                    mock.patch.object(server, "urlopen") as opener,
                ):
                    library_routes.handle_library_english_translation_request(handler)
                opener.assert_not_called()
                self.assertIn("provider changed", handler.responses[0][1]["error"])

    @mock.patch.object(openai_key, "text_enabled", new=lambda key: True)
    def test_paid_translation_needs_a_json_request_from_this_app(self):
        for headers in (
            {**LOCAL_JSON_HEADERS, "Content-Type": "text/plain"},
            {**LOCAL_JSON_HEADERS, "Sec-Fetch-Site": "cross-site"},
        ):
            with self.subTest(headers=headers), mock.patch.object(openai_key, "api_key", return_value="sk-test"):
                handler = FakeLibraryHandler(body={"slug": "demo"}, headers=headers)
                handler.app.get_chatgpt_auth = mock.Mock()
                handler.app.get_chatgpt_auth().status.return_value = {"connected": False}
                library_routes.handle_library_english_translation_request(handler)
                self.assertEqual(handler.responses[0][0], HTTPStatus.FORBIDDEN)

    def test_text_create_route_forwards_provider(self):
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(
            app,
            {"title": "Titel", "text": "Text", "provider": "thorsten_libretranslate"},
        )

        library_routes.handle_text_create_request(handler)

        self.assertEqual(app.calls[-1][0], "create_item_from_text")
        self.assertEqual(app.calls[-1][1]["provider"], "thorsten_libretranslate")

    def test_text_create_route_updates_progress_when_progress_id_is_present(self):
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(
            app,
            {"title": "Titel", "text": "Text", "progress_id": "create-1"},
        )

        library_routes.handle_text_create_request(handler)

        self.assertEqual(app.calls[0][0], "update_text_create_progress")
        self.assertEqual(app.calls[0][1]["operation_id"], "create-1")
        self.assertEqual(app.calls[0][1]["phase"], "starting")
        self.assertEqual(app.calls[-1][0], "update_text_create_progress")
        self.assertEqual(app.calls[-1][1]["phase"], "complete")
        create_call = next(call for call in app.calls if call[0] == "create_item_from_text")
        self.assertTrue(callable(create_call[1]["progress_callback"]))

    def test_text_create_progress_route_returns_operation_status(self):
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app)

        library_routes.handle_text_create_progress_request(handler, {"operation_id": ["create-1"]})

        self.assertEqual(app.calls, [("text_create_progress", {"operation_id": "create-1"})])
        self.assertEqual(
            handler.responses,
            [
                (
                    HTTPStatus.OK,
                    {"operation_id": "create-1", "active": False, "current": 6, "total": 21},
                )
            ],
        )

    def test_youtube_import_routes_forward_payload_tags_and_status(self):
        body = {
            "title": "YT",
            "youtube_url": "https://youtu.be/nGFZAe2az9Q",
            "tags": ["tag"],
        }
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, body)

        library_routes.handle_youtube_import_request(handler)

        self.assertEqual(
            app.calls,
            [
                (
                    "merge_library_tags",
                    {
                        "tags": ["tag"],
                        "topics": None,
                        "format_label": None,
                        "format_key": None,
                        "legacy_type": None,
                    },
                ),
                (
                    "start_youtube_import_job",
                    {
                        "title": "YT",
                        "youtube_url": "https://youtu.be/nGFZAe2az9Q",
                        "download_video": False,
                        "tags": {
                            "merged_tags": {
                                "tags": ["tag"],
                                "topics": None,
                                "format_label": None,
                                "format_key": None,
                                "legacy_type": None,
                            }
                        },
                    },
                ),
            ],
        )
        self.assertEqual(handler.responses, [(HTTPStatus.ACCEPTED, {"operation_id": "yt-1", "active": True, "phase": "queued"})])

        handler = FakeLibraryHandler(app)
        library_routes.handle_youtube_import_status_request(handler, {"operation_id": ["yt-1"]})
        self.assertEqual(app.calls[-1], ("youtube_import_status", {"operation_id": "yt-1"}))
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"operation_id": "yt-1", "active": False, "phase": "complete"})])

    def test_youtube_import_download_choice_is_forwarded_and_validated(self):
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, body={"title": "YT", "url": "https://youtu.be/nGFZAe2az9Q", "download_video": True})
        library_routes.handle_youtube_import_request(handler)
        self.assertTrue(app.calls[-1][1]["download_video"])
        self.assertEqual(handler.responses[0][0], HTTPStatus.ACCEPTED)
        for value in ("false", 1, None):
            with self.subTest(value=value):
                handler = FakeLibraryHandler(app, body={"download_video": value})
                library_routes.handle_youtube_import_request(handler)
                self.assertEqual(handler.responses[0][0], HTTPStatus.BAD_REQUEST)

    def test_easy_german_import_route_forwards_files_title_and_tags(self):
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(
            app,
            multipart=(
                {"title": "Episode", "tags": '["Podcast"]'},
                {
                    "audio": {"filename": "episode.mp3", "file": io.BytesIO(b"ID3audio")},
                    "transcript": {"filename": "episode.html", "file": io.BytesIO(b"<html></html>")},
                },
            ),
        )

        library_routes.handle_easy_german_import_request(handler)

        self.assertEqual(
            app.calls,
            [
                (
                    "create_easy_german_library_item",
                    {
                        "title": "Episode",
                        "audio_filename": "episode.mp3",
                        "audio_bytes": None,
                        "transcript_filename": "episode.html",
                        "transcript_bytes": None,
                        "tags": ["Podcast"],
                        "audio_file": mock.ANY,
                        "transcript_file": mock.ANY,
                    },
                )
            ],
        )
        self.assertEqual(handler.responses[0][0], HTTPStatus.OK)

        invalid = FakeLibraryHandler(app, multipart=({"tags": "not-json"}, {}))
        library_routes.handle_easy_german_import_request(invalid)
        self.assertEqual(invalid.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid Easy German tags."})])

    def test_create_routes_report_parse_value_and_runtime_errors(self):
        handler = FakeLibraryHandler(parse_error={"error": "Invalid JSON body."})
        library_routes.handle_text_create_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

        handler = FakeLibraryHandler(
            FakeLibraryApp(error_method="create_item_from_text", error_type=ValueError),
            {"title": "Bad"},
        )
        library_routes.handle_text_create_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "create_item_from_text failed"})])

        handler = FakeLibraryHandler(FakeLibraryApp(error_method="create_speech_text_item"), {"title": "Bad"})
        library_routes.handle_speech_text_create_request(handler)
        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_GATEWAY, {"error": "create_speech_text_item failed"})],
        )

    def test_speech_text_create_route_forwards_payload_and_optional_tags(self):
        body = {
            "title": "Speech",
            "text": "Rede",
            "source": "notes",
            "conversation_enabled": True,
            "format_key": "speech",
        }
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, body)

        library_routes.handle_speech_text_create_request(handler)

        self.assertEqual(
            app.calls,
            [
                (
                    "merge_library_tags",
                    {
                        "tags": None,
                        "topics": None,
                        "format_label": None,
                        "format_key": "speech",
                        "legacy_type": None,
                    },
                ),
                (
                    "create_speech_text_item",
                    {
                        "title": "Speech",
                        "text": "Rede",
                        "source": "notes",
                        "conversation_enabled": True,
                        "tags": {
                            "merged_tags": {
                                "tags": None,
                                "topics": None,
                                "format_label": None,
                                "format_key": "speech",
                                "legacy_type": None,
                            }
                        },
                    },
                ),
            ],
        )
        self.assertEqual(
            handler.responses,
            [
                (
                    HTTPStatus.OK,
                    {
                        "speech_item": {
                            "title": "Speech",
                            "text": "Rede",
                            "source": "notes",
                            "conversation_enabled": True,
                            "tags": {
                                "merged_tags": {
                                    "tags": None,
                                    "topics": None,
                                    "format_label": None,
                                    "format_key": "speech",
                                    "legacy_type": None,
                                }
                            },
                        }
                    },
                )
            ],
        )

    def test_load_update_and_line_note_routes_forward_payloads_and_errors(self):
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, {"slug": "eins"})
        library_routes.handle_library_load_request(handler)
        self.assertEqual(app.calls, [("load_saved_item", {"slug": "eins"})])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"slug": "eins"})])

        handler = FakeLibraryHandler(FakeLibraryApp(error_method="load_saved_item"), {"slug": "missing"})
        library_routes.handle_library_load_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.NOT_FOUND, {"error": "load_saved_item failed"})])

        body = {
            "slug": "eins",
            "title": "Neuer Titel",
            "favorite": True,
            "source": "book",
            "topics": ["topic"],
        }
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, body)
        library_routes.handle_library_update_request(handler)
        self.assertEqual(app.calls[0][0], "merge_library_tags")
        self.assertEqual(
            app.calls[1],
            (
                "update_saved_item_metadata",
                {
                    "slug": "eins",
                    "tags": {
                        "merged_tags": {
                            "tags": None,
                            "topics": ["topic"],
                            "format_label": None,
                            "format_key": None,
                            "legacy_type": None,
                        }
                    },
                    "favorite": True,
                    "source": "book",
                    "title": "Neuer Titel",
                },
            ),
        )

        body = {"slug": "eins", "line_id": "line-1", "note_markdown": "Note"}
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, body)
        library_routes.handle_library_line_note_request(handler)
        self.assertEqual(
            app.calls,
            [
                (
                    "update_saved_item_line_note",
                    {"slug": "eins", "line_id": "line-1", "note_markdown": "Note"},
                )
            ],
        )

        handler = FakeLibraryHandler(parse_error={"error": "Invalid JSON body."})
        library_routes.handle_library_update_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

        handler = FakeLibraryHandler(FakeLibraryApp(error_method="update_saved_item_line_note"), body)
        library_routes.handle_library_line_note_request(handler)
        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_REQUEST, {"error": "update_saved_item_line_note failed"})],
        )

    def test_transcript_word_route_forwards_payload_and_errors(self):
        body = {
            "slug": "yt-demo",
            "line_id": "1",
            "word_index": 2,
            "replacement": "Welt",
            "expected_word": "Walt",
        }
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, body)

        library_routes.handle_library_transcript_word_request(handler)

        self.assertEqual(
            app.calls,
            [
                (
                    "update_saved_item_transcript_word",
                    {
                        "slug": "yt-demo",
                        "line_id": "1",
                        "word_index": 2,
                        "replacement": "Welt",
                        "expected_word": "Walt",
                    },
                )
            ],
        )
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"transcript_word": app.calls[0][1]})])

        handler = FakeLibraryHandler(parse_error={"error": "Invalid JSON body."})
        library_routes.handle_library_transcript_word_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

        handler = FakeLibraryHandler(FakeLibraryApp(error_method="update_saved_item_transcript_word"), body)
        library_routes.handle_library_transcript_word_request(handler)
        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_REQUEST, {"error": "update_saved_item_transcript_word failed"})],
        )

    def test_speech_meaning_route_forwards_payload(self):
        speech_body = {
            "slug": "eins",
            "line_id": "line-1",
            "key": "word-1",
            "token_index": 2,
            "occurrence_index": 1,
            "word": "Haus",
            "surface_word": "Haus",
            "context": "Das Haus.",
            "lemma": "Haus",
            "meaning_markdown": "house",
        }
        app = FakeLibraryApp()
        handler = FakeLibraryHandler(app, speech_body)

        library_routes.handle_library_speech_meaning_request(handler)

        self.assertEqual(
            app.calls,
            [
                (
                    "update_saved_item_speech_meaning",
                    {
                        "slug": "eins",
                        "line_id": "line-1",
                        "key": "word-1",
                        "token_index": "2",
                        "occurrence_index": "1",
                        "word": "Haus",
                        "surface_word": "Haus",
                        "context": "Das Haus.",
                        "lemma": "Haus",
                        "meaning_markdown": "house",
                    },
                )
            ],
        )
        self.assertEqual(handler.responses[0][0], HTTPStatus.OK)

    def test_speech_mark_route_forwards_payload_and_marked_flag(self):
        speech_body = {
            "slug": "eins",
            "line_id": 1,
            "key": "word-1",
            "token_index": 2,
            "occurrence_index": "0",
            "word": "Haus",
            "surface_word": "Haus",
            "context": "Das Haus.",
        }
        app = FakeLibraryApp()
        library_routes.handle_library_speech_mark_request(FakeLibraryHandler(app, speech_body))
        library_routes.handle_library_speech_mark_request(
            FakeLibraryHandler(app, {**speech_body, "marked": False})
        )

        expected = {
            "slug": "eins",
            "line_id": 1,
            "key": "word-1",
            "token_index": "2",
            "occurrence_index": "0",
            "word": "Haus",
            "surface_word": "Haus",
            "context": "Das Haus.",
        }
        self.assertEqual(
            app.calls,
            [
                ("update_saved_item_speech_mark", {**expected, "marked": True}),
                ("update_saved_item_speech_mark", {**expected, "marked": False}),
            ],
        )

    def test_speech_word_routes_keep_numeric_zero_indices(self):
        body = {
            "slug": "eins",
            "line_id": 1,
            "token_index": 0,
            "occurrence_index": 0,
            "word": "ja",
            "surface_word": "ja",
            "context": "ja ja",
            "meaning_markdown": "yes",
        }
        app = FakeLibraryApp()
        library_routes.handle_library_speech_mark_request(FakeLibraryHandler(app, body))
        library_routes.handle_library_speech_meaning_request(FakeLibraryHandler(app, body))
        library_routes.handle_library_speech_mark_request(
            FakeLibraryHandler(app, {**body, "token_index": None, "occurrence_index": None})
        )

        indices = [(kwargs["token_index"], kwargs["occurrence_index"]) for _name, kwargs in app.calls]
        self.assertEqual(indices, [("0", "0"), ("0", "0"), ("", "")])

    def test_delete_and_practice_routes_preserve_status_mapping(self):
        handler = FakeLibraryHandler(body={"slug": "   "})
        library_routes.handle_library_delete_request(handler)
        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_REQUEST, {"error": "Choose a saved practice to delete."})],
        )

        handler = FakeLibraryHandler(
            FakeLibraryApp(error_method="delete_saved_item"),
            {"slug": "missing"},
        )
        library_routes.handle_library_delete_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.NOT_FOUND, {"error": "delete_saved_item failed"})])

        class InvalidDeleteApp(FakeLibraryApp):
            def delete_saved_item(self, slug):
                self.calls.append(("delete_saved_item", {"slug": slug}))
                raise RuntimeError("Saved practice slug is invalid.")

        handler = FakeLibraryHandler(InvalidDeleteApp(), {"slug": "bad"})
        library_routes.handle_library_delete_request(handler)
        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_REQUEST, {"error": "Saved practice slug is invalid."})],
        )

        handler = FakeLibraryHandler(body={"slug": "eins", "practice_seconds": 56, "count_session": False})
        library_routes.handle_library_practice_request(handler)
        self.assertEqual(
            handler.app.calls[-1],
            (
                "mark_saved_item_practiced",
                {
                    "slug": "eins",
                    "practice_seconds": 56,
                    "count_session": False,
                },
            ),
        )
        self.assertEqual(
            handler.responses,
            [
                (
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "slug": "eins",
                        "last_practiced_at": "2026-04-25T21:00:00+00:00",
                        "practice_count": 3,
                        "practice_seconds": 5520,
                    },
                )
            ],
        )

        handler = FakeLibraryHandler(FakeLibraryApp(error_method="mark_saved_item_practiced"), {"slug": "bad"})
        library_routes.handle_library_practice_request(handler)
        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_REQUEST, {"error": "mark_saved_item_practiced failed"})],
        )

    def test_playback_progress_route_saves_and_clears_word_position(self):
        handler = FakeLibraryHandler(body={
            "slug": "episode",
            "word_index": 4000,
            "total_words": 6000,
            "position_version": 42,
            "created_at": "original",
        })

        library_routes.handle_library_playback_progress_request(handler)

        self.assertEqual(
            handler.app.calls[-1],
            (
                "save_saved_item_playback_progress",
                {
                    "slug": "episode",
                    "word_index": 4000,
                    "total_words": 6000,
                    "position_version": 42,
                    "created_at": "original",
                },
            ),
        )
        self.assertEqual(handler.responses[0][0], HTTPStatus.OK)
        self.assertEqual(handler.responses[0][1]["playback_progress"]["word_index"], 4000)


if __name__ == "__main__":
    unittest.main()

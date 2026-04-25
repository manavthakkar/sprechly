import json
import os
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler
from urllib.parse import parse_qs, urlparse


_RUNTIME = None


def configure_handler_runtime(runtime):
    global _RUNTIME
    _RUNTIME = runtime


def get_handler_runtime():
    if _RUNTIME is None:
        raise RuntimeError("Sprechly handler runtime is not configured.")
    return _RUNTIME


class SprechlyHandler(SimpleHTTPRequestHandler):
    @property
    def app(self):
        return get_handler_runtime()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(self.app.ROOT), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path
        query = parse_qs(parsed.query)

        if route == "/api/status":
            self.handle_status_request()
            return
        if route == "/api/stats/summary":
            self.handle_stats_summary_request(query)
            return
        if route == "/api/voice-previews":
            self.handle_voice_previews_request()
            return
        if route == "/api/library/list":
            self.handle_library_list_request()
            return
        if route == "/api/vocab/deck":
            self.handle_vocab_deck_request(query)
            return
        if route == "/api/vocab/review":
            self.handle_vocab_review_queue_request(query)
            return
        if route == "/api/vocab/export":
            self.handle_vocab_export_request()
            return

        if route.startswith("/api/"):
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": "Unknown endpoint."})
            return

        self.path = route
        super().do_GET()

    def do_POST(self):
        if self.path == "/api/stats/log":
            self.handle_stats_log_request()
            return
        if self.path == "/api/library/preview-lines":
            self.handle_library_preview_lines_request()
            return
        if self.path == "/api/library/from-text":
            self.handle_text_create_request()
            return
        if self.path == "/api/library/speech-text":
            self.handle_speech_text_create_request()
            return
        if self.path == "/api/library/load":
            self.handle_library_load_request()
            return
        if self.path == "/api/library/update":
            self.handle_library_update_request()
            return
        if self.path == "/api/library/line-note":
            self.handle_library_line_note_request()
            return
        if self.path == "/api/library/speech-meaning":
            self.handle_library_speech_meaning_request()
            return
        if self.path == "/api/library/annotations/import":
            self.handle_library_annotation_import_request()
            return
        if self.path == "/api/library/delete":
            self.handle_library_delete_request()
            return
        if self.path == "/api/library/practice":
            self.handle_library_practice_request()
            return
        if self.path == "/api/vocab/meaning":
            self.handle_vocab_meaning_request()
            return
        if self.path == "/api/vocab/save":
            self.handle_vocab_save_request()
            return
        if self.path == "/api/vocab/review":
            self.handle_vocab_review_submit_request()
            return

        if self.path.startswith("/api/"):
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": "Unknown endpoint."})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")

    def read_json_body(self):
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length)

        try:
            return json.loads(raw_body), None
        except json.JSONDecodeError:
            return None, {"error": "Invalid JSON body."}

    def handle_status_request(self):
        app = self.app
        api_key_present = bool(os.environ.get("OPENAI_API_KEY", "").strip())
        payload = {
            "ready": True,
            "api_key_present": api_key_present,
            "cache_dir": str(app.CACHE_DIR),
            "voice_preview_dir": str(app.VOICE_PREVIEW_DIR),
            "library_dir": str(app.LIBRARY_DIR),
            "stats_path": str(app.STATS_PATH),
            "saved_count": len(app.list_saved_items()),
            "voice_options": app.SUPPORTED_VOICE_OPTIONS,
            "default_voice": app.DEFAULT_VOICE_NAME,
            "default_voice_prompt": app.DEFAULT_VOICE_INSTRUCTIONS,
        }
        if not api_key_present:
            payload["warning"] = "OPENAI_API_KEY is not set. You can still load saved practice."
        self.respond_json(HTTPStatus.OK, payload)

    def handle_library_list_request(self):
        self.respond_json(HTTPStatus.OK, {"items": self.app.list_saved_items()})

    def handle_stats_summary_request(self, query):
        try:
            selected_year = None
            selected_month = None
            today_value = None
            if query.get("year"):
                selected_year = query["year"][0]
            if query.get("month"):
                selected_month = query["month"][0]
            if query.get("today"):
                today_value = query["today"][0]
            payload = self.app.build_stats_summary(
                selected_year=selected_year,
                selected_month=selected_month,
                today_value=today_value,
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, payload)

    def handle_stats_log_request(self):
        app = self.app
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            date_value = payload.get("date")
            speaking_seconds = app.coerce_non_negative_int(payload.get("speaking_seconds"), "speaking_seconds")
            session_increment = app.coerce_non_negative_int(payload.get("session_increment", 0), "session_increment")
            bucket = app.merge_stats_log(
                date_value,
                speaking_seconds=speaking_seconds,
                session_increment=session_increment,
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, {"ok": True, "bucket": bucket})

    def handle_voice_previews_request(self):
        try:
            preview_urls = self.app.build_voice_preview_urls()
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(
            HTTPStatus.OK,
            {
                "preview_text_template": self.app.VOICE_PREVIEW_TEMPLATE,
                "preview_urls": preview_urls,
            },
        )

    def handle_library_preview_lines_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            preview = self.app.preview_line_items_from_text(
                str(payload.get("text") or ""),
                conversation_enabled=payload.get("conversation_enabled"),
                line_texts=payload.get("line_texts"),
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, preview)

    def handle_text_create_request(self):
        app = self.app
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = app.create_item_from_text(
                title=str(payload.get("title") or ""),
                text=str(payload.get("text") or ""),
                voice=str(payload.get("voice") or app.DEFAULT_VOICE_NAME),
                secondary_voice=str(payload.get("secondary_voice") or ""),
                conversation_enabled=payload.get("conversation_enabled"),
                instructions=str(payload.get("prompt") or ""),
                source=payload.get("source") if "source" in payload else None,
                line_texts=payload.get("line_texts"),
                tags=app.merge_library_tags(
                    tags=payload.get("tags"),
                    topics=payload.get("topics"),
                    format_label=payload.get("format_label"),
                    format_key=payload.get("format_key"),
                    legacy_type=payload.get("type"),
                ) if any(
                    key in payload for key in ("tags", "topics", "format_label", "format_key", "type")
                ) else None,
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_speech_text_create_request(self):
        app = self.app
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = app.create_speech_text_item(
                title=str(payload.get("title") or ""),
                text=str(payload.get("text") or ""),
                source=payload.get("source") if "source" in payload else None,
                tags=app.merge_library_tags(
                    tags=payload.get("tags"),
                    topics=payload.get("topics"),
                    format_label=payload.get("format_label"),
                    format_key=payload.get("format_key"),
                    legacy_type=payload.get("type"),
                ) if any(
                    key in payload for key in ("tags", "topics", "format_label", "format_key", "type")
                ) else None,
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_load_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = self.app.load_saved_item(str(payload.get("slug") or ""))
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_update_request(self):
        app = self.app
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = app.update_saved_item_metadata(
                slug=str(payload.get("slug") or ""),
                tags=app.merge_library_tags(
                    tags=payload.get("tags"),
                    topics=payload.get("topics"),
                    format_label=payload.get("format_label"),
                    format_key=payload.get("format_key"),
                    legacy_type=payload.get("type"),
                ) if any(
                    key in payload for key in ("tags", "topics", "format_label", "format_key", "type")
                ) else None,
                favorite=payload.get("favorite"),
                source=payload.get("source") if "source" in payload else None,
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_line_note_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = self.app.update_saved_item_line_note(
                slug=str(payload.get("slug") or ""),
                line_id=payload.get("line_id"),
                note_markdown=payload.get("note_markdown"),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_speech_meaning_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = self.app.update_saved_item_speech_meaning(
                slug=str(payload.get("slug") or ""),
                line_id=payload.get("line_id"),
                key=str(payload.get("key") or ""),
                token_index=str(payload.get("token_index") or ""),
                occurrence_index=str(payload.get("occurrence_index") or ""),
                word=str(payload.get("word") or ""),
                surface_word=str(payload.get("surface_word") or ""),
                context=str(payload.get("context") or ""),
                lemma=str(payload.get("lemma") or ""),
                meaning_markdown=str(payload.get("meaning_markdown") or ""),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_annotation_import_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = self.app.update_saved_item_annotations_from_import(
                slug=str(payload.get("slug") or ""),
                annotation_text=payload.get("annotation_text"),
                speech_mode=self.app.coerce_bool_default(payload.get("speech_mode"), False),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_delete_request(self):
        app = self.app
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        slug = str(payload.get("slug") or "")
        if not app.clean_text(slug):
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Choose a saved practice to delete."})
            return

        try:
            payload = app.delete_saved_item(slug)
        except RuntimeError as exc:
            status = HTTPStatus.BAD_REQUEST if str(exc) == "Saved practice slug is invalid." else HTTPStatus.NOT_FOUND
            self.respond_json(status, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, payload)

    def handle_library_practice_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = self.app.mark_saved_item_practiced(str(payload.get("slug") or ""))
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(
            HTTPStatus.OK,
            {
                "ok": True,
                "slug": item["slug"],
                "last_practiced_at": item["last_practiced_at"],
                "practice_count": item["practice_count"],
            },
        )

    def handle_vocab_meaning_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = self.app.create_vocab_meaning(
                word=str(payload.get("word") or ""),
                surface_word=str(payload.get("surface_word") or ""),
                context=str(payload.get("context") or ""),
                prompt=str(payload.get("prompt") or ""),
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_vocab_deck_request(self, query):
        try:
            payload = self.app.list_vocab_cards(
                query=query.get("q", [""])[0],
                bucket=query.get("bucket", ["all"])[0],
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, payload)

    def handle_vocab_review_queue_request(self, query):
        payload = self.app.due_vocab_cards(limit=query.get("limit", ["20"])[0])
        self.respond_json(HTTPStatus.OK, payload)

    def handle_vocab_export_request(self):
        try:
            body, filename = self.app.export_vocab_cards_csv()
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_bytes(
            HTTPStatus.OK,
            body,
            "text/csv; charset=utf-8",
            extra_headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    def handle_vocab_save_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = self.app.save_vocab_card(
                word=str(payload.get("word") or ""),
                surface_word=str(payload.get("surface_word") or ""),
                context=str(payload.get("context") or ""),
                source_title=str(payload.get("source_title") or ""),
                meaning_markdown=str(payload.get("meaning_markdown") or ""),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_vocab_review_submit_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = self.app.submit_vocab_review(
                card_key=str(payload.get("card_key") or ""),
                rating=str(payload.get("rating") or ""),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def respond_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.respond_bytes(status, body, "application/json")

    def respond_bytes(self, status, body, content_type, extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

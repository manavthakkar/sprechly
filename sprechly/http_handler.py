import json
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

from sprechly.routes import grammar_routes, library_routes, stats_routes, system_routes, vocab_routes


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

    def static_library_audio_request(self):
        route = urlparse(self.path).path
        return route.startswith("/library/") and "/audio/" in route

    def end_headers(self):
        if self.static_library_audio_request():
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
        super().end_headers()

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
        if route == "/api/grammar/status":
            self.handle_grammar_status_request()
            return
        if route == "/api/library/list":
            self.handle_library_list_request()
            return
        if route == "/api/library/from-text/progress":
            self.handle_text_create_progress_request(query)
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
        if self.path == "/api/stats/streak-goal":
            self.handle_stats_streak_goal_request()
            return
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
        if self.path == "/api/grammar/download":
            self.handle_grammar_download_request()
            return
        if self.path == "/api/grammar/reinstall":
            self.handle_grammar_reinstall_request()
            return
        if self.path == "/api/grammar/lookup":
            self.handle_grammar_lookup_request()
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
        if self.path == "/api/vocab/delete":
            self.handle_vocab_delete_request()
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
        system_routes.handle_status_request(self)

    def handle_library_list_request(self):
        library_routes.handle_library_list_request(self)

    def handle_text_create_progress_request(self, query):
        library_routes.handle_text_create_progress_request(self, query)

    def handle_stats_summary_request(self, query):
        stats_routes.handle_stats_summary_request(self, query)

    def handle_stats_log_request(self):
        stats_routes.handle_stats_log_request(self)

    def handle_stats_streak_goal_request(self):
        stats_routes.handle_stats_streak_goal_request(self)

    def handle_voice_previews_request(self):
        system_routes.handle_voice_previews_request(self)

    def handle_library_preview_lines_request(self):
        library_routes.handle_library_preview_lines_request(self)

    def handle_text_create_request(self):
        library_routes.handle_text_create_request(self)

    def handle_speech_text_create_request(self):
        library_routes.handle_speech_text_create_request(self)

    def handle_library_load_request(self):
        library_routes.handle_library_load_request(self)

    def handle_library_update_request(self):
        library_routes.handle_library_update_request(self)

    def handle_library_line_note_request(self):
        library_routes.handle_library_line_note_request(self)

    def handle_library_speech_meaning_request(self):
        library_routes.handle_library_speech_meaning_request(self)

    def handle_grammar_status_request(self):
        grammar_routes.handle_grammar_status_request(self)

    def handle_grammar_download_request(self):
        grammar_routes.handle_grammar_download_request(self)

    def handle_grammar_reinstall_request(self):
        grammar_routes.handle_grammar_reinstall_request(self)

    def handle_grammar_lookup_request(self):
        grammar_routes.handle_grammar_lookup_request(self)

    def handle_library_delete_request(self):
        library_routes.handle_library_delete_request(self)

    def handle_library_practice_request(self):
        library_routes.handle_library_practice_request(self)

    def handle_vocab_meaning_request(self):
        vocab_routes.handle_vocab_meaning_request(self)

    def handle_vocab_deck_request(self, query):
        vocab_routes.handle_vocab_deck_request(self, query)

    def handle_vocab_review_queue_request(self, query):
        vocab_routes.handle_vocab_review_queue_request(self, query)

    def handle_vocab_export_request(self):
        vocab_routes.handle_vocab_export_request(self)

    def handle_vocab_save_request(self):
        vocab_routes.handle_vocab_save_request(self)

    def handle_vocab_review_submit_request(self):
        vocab_routes.handle_vocab_review_submit_request(self)

    def handle_vocab_delete_request(self):
        vocab_routes.handle_vocab_delete_request(self)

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

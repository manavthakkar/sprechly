import unittest
from http import HTTPStatus

from sprechly.routes import vocab_routes


class FakeVocabApp:
    def __init__(
        self,
        error_method=None,
        error_type=RuntimeError,
        error_message=None,
        thorsten_audio_format="wav",
    ):
        self.error_method = error_method
        self.error_type = error_type
        self.error_message = error_message
        self.THORSTEN_AUDIO_FORMAT = thorsten_audio_format
        self.calls = []

    def _maybe_raise(self, method):
        if self.error_method == method:
            raise self.error_type(self.error_message or f"{method} failed")

    def create_vocab_meaning(self, **kwargs):
        self.calls.append(("create_vocab_meaning", kwargs))
        self._maybe_raise("create_vocab_meaning")
        return {"meaning": kwargs}

    def list_vocab_cards(self, **kwargs):
        self.calls.append(("list_vocab_cards", kwargs))
        self._maybe_raise("list_vocab_cards")
        return {"cards": [], "query": kwargs.get("query"), "bucket": kwargs.get("bucket")}

    def due_vocab_cards(self, **kwargs):
        self.calls.append(("due_vocab_cards", kwargs))
        return {"cards": [], "limit": kwargs.get("limit")}

    def request_vocab_review_audio(self, **kwargs):
        self.calls.append(("request_vocab_review_audio", kwargs))
        self._maybe_raise("request_vocab_review_audio")
        return b"fake wav"

    def export_vocab_cards_csv(self):
        self.calls.append(("export_vocab_cards_csv", {}))
        self._maybe_raise("export_vocab_cards_csv")
        return b"german\nHaus\n", "vocab.csv"

    def save_vocab_card(self, **kwargs):
        self.calls.append(("save_vocab_card", kwargs))
        self._maybe_raise("save_vocab_card")
        return {"card": kwargs}

    def submit_vocab_review(self, **kwargs):
        self.calls.append(("submit_vocab_review", kwargs))
        self._maybe_raise("submit_vocab_review")
        return {"review": kwargs}

    def delete_vocab_card(self, card_key):
        self.calls.append(("delete_vocab_card", {"card_key": card_key}))
        self._maybe_raise("delete_vocab_card")
        return {"deleted": card_key}


class FakeVocabHandler:
    def __init__(self, app=None, body=None, parse_error=None):
        self.app = app or FakeVocabApp()
        self.body = body if body is not None else {}
        self.parse_error = parse_error
        self.responses = []
        self.byte_responses = []

    def read_json_body(self):
        if self.parse_error:
            return None, self.parse_error
        return self.body, None

    def respond_json(self, status, payload):
        self.responses.append((status, payload))

    def respond_bytes(self, status, body, content_type, extra_headers=None):
        self.byte_responses.append((status, body, content_type, extra_headers or {}))


class VocabRoutesTests(unittest.TestCase):
    def test_deck_route_forwards_query_values(self):
        app = FakeVocabApp()
        handler = FakeVocabHandler(app)

        vocab_routes.handle_vocab_deck_request(handler, {"q": ["Haus"], "bucket": ["due"]})

        self.assertEqual(app.calls, [("list_vocab_cards", {"query": "Haus", "bucket": "due"})])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"cards": [], "query": "Haus", "bucket": "due"})])

    def test_deck_route_reports_runtime_errors(self):
        handler = FakeVocabHandler(FakeVocabApp(error_method="list_vocab_cards"))

        vocab_routes.handle_vocab_deck_request(handler, {})

        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "list_vocab_cards failed"})])

    def test_review_queue_route_uses_query_limit_default(self):
        app = FakeVocabApp()
        handler = FakeVocabHandler(app)

        vocab_routes.handle_vocab_review_queue_request(handler, {})

        self.assertEqual(app.calls, [("due_vocab_cards", {"limit": "20"})])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"cards": [], "limit": "20"})])

    def test_export_route_returns_csv_attachment(self):
        handler = FakeVocabHandler()

        vocab_routes.handle_vocab_export_request(handler)

        self.assertEqual(
            handler.byte_responses,
            [
                (
                    HTTPStatus.OK,
                    b"german\nHaus\n",
                    "text/csv; charset=utf-8",
                    {"Content-Disposition": 'attachment; filename="vocab.csv"'},
                )
            ],
        )

    def test_export_route_reports_runtime_errors(self):
        handler = FakeVocabHandler(FakeVocabApp(error_method="export_vocab_cards_csv"))

        vocab_routes.handle_vocab_export_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "export_vocab_cards_csv failed"})])

    def test_review_audio_route_returns_wav_bytes(self):
        body = {"text": "Das Haus ist alt.", "voice": "thorsten-high"}
        app = FakeVocabApp()
        handler = FakeVocabHandler(app, body)

        vocab_routes.handle_vocab_review_audio_request(handler)

        self.assertEqual(app.calls, [("request_vocab_review_audio", body)])
        self.assertEqual(handler.byte_responses, [(HTTPStatus.OK, b"fake wav", "audio/wav", {})])

    def test_review_audio_route_uses_configured_audio_content_type(self):
        body = {"text": "Das Haus ist alt.", "voice": "thorsten-high"}
        app = FakeVocabApp(thorsten_audio_format="mp3")
        handler = FakeVocabHandler(app, body)

        vocab_routes.handle_vocab_review_audio_request(handler)

        self.assertEqual(handler.byte_responses, [(HTTPStatus.OK, b"fake wav", "audio/mpeg", {})])

    def test_review_audio_route_reports_validation_and_runtime_errors(self):
        body = {"text": "", "voice": "thorsten-high"}
        handler = FakeVocabHandler(
            FakeVocabApp(
                error_method="request_vocab_review_audio",
                error_message="Vocabulary review sentence is required.",
            ),
            body,
        )

        vocab_routes.handle_vocab_review_audio_request(handler)

        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_REQUEST, {"error": "Vocabulary review sentence is required."})],
        )

        handler = FakeVocabHandler(
            FakeVocabApp(
                error_method="request_vocab_review_audio",
                error_message="Thorsten Piper TTS failed.",
            ),
            {"text": "Das Haus ist alt.", "voice": "thorsten-high"},
        )

        vocab_routes.handle_vocab_review_audio_request(handler)

        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_GATEWAY, {"error": "Thorsten Piper TTS failed."})],
        )

    def test_meaning_route_reads_body_and_reports_value_or_runtime_errors(self):
        body = {
            "word": "laufen",
            "surface_word": "läuft",
            "context": "Er läuft.",
            "prompt": "Explain",
        }
        app = FakeVocabApp()
        handler = FakeVocabHandler(app, body)

        vocab_routes.handle_vocab_meaning_request(handler)

        self.assertEqual(app.calls, [("create_vocab_meaning", body)])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"meaning": body})])

        handler = FakeVocabHandler(parse_error={"error": "Invalid JSON body."})
        vocab_routes.handle_vocab_meaning_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

        handler = FakeVocabHandler(FakeVocabApp(error_method="create_vocab_meaning", error_type=ValueError), body)
        vocab_routes.handle_vocab_meaning_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "create_vocab_meaning failed"})])

        handler = FakeVocabHandler(FakeVocabApp(error_method="create_vocab_meaning"), body)
        vocab_routes.handle_vocab_meaning_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_GATEWAY, {"error": "create_vocab_meaning failed"})])

    def test_save_route_reads_body_and_reports_errors(self):
        body = {
            "word": "Haus",
            "surface_word": "Haus",
            "context": "Das Haus.",
            "source_title": "Demo",
            "meaning_markdown": "A house.",
        }
        app = FakeVocabApp()
        handler = FakeVocabHandler(app, body)

        vocab_routes.handle_vocab_save_request(handler)

        self.assertEqual(app.calls, [("save_vocab_card", body)])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"card": body})])

        handler = FakeVocabHandler(parse_error={"error": "Invalid JSON body."})
        vocab_routes.handle_vocab_save_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

        handler = FakeVocabHandler(FakeVocabApp(error_method="save_vocab_card"), body)
        vocab_routes.handle_vocab_save_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "save_vocab_card failed"})])

    def test_review_submit_route_reads_body_and_reports_errors(self):
        body = {"card_key": "Haus", "rating": "good"}
        app = FakeVocabApp()
        handler = FakeVocabHandler(app, body)

        vocab_routes.handle_vocab_review_submit_request(handler)

        self.assertEqual(app.calls, [("submit_vocab_review", body)])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"review": body})])

        handler = FakeVocabHandler(parse_error={"error": "Invalid JSON body."})
        vocab_routes.handle_vocab_review_submit_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

        handler = FakeVocabHandler(FakeVocabApp(error_method="submit_vocab_review"), body)
        vocab_routes.handle_vocab_review_submit_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "submit_vocab_review failed"})])

    def test_delete_route_reads_body_and_reports_errors(self):
        body = {"card_key": "Haus"}
        app = FakeVocabApp()
        handler = FakeVocabHandler(app, body)

        vocab_routes.handle_vocab_delete_request(handler)

        self.assertEqual(app.calls, [("delete_vocab_card", {"card_key": "Haus"})])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"deleted": "Haus"})])

        handler = FakeVocabHandler(parse_error={"error": "Invalid JSON body."})
        vocab_routes.handle_vocab_delete_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

        handler = FakeVocabHandler(FakeVocabApp(error_method="delete_vocab_card"), body)
        vocab_routes.handle_vocab_delete_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.NOT_FOUND, {"error": "delete_vocab_card failed"})])

        handler = FakeVocabHandler(
            FakeVocabApp(
                error_method="delete_vocab_card",
                error_message="Choose a vocabulary card to delete.",
            ),
            {"card_key": ""},
        )
        vocab_routes.handle_vocab_delete_request(handler)
        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_REQUEST, {"error": "Choose a vocabulary card to delete."})],
        )


if __name__ == "__main__":
    unittest.main()

import unittest
from http import HTTPStatus
from unittest import mock

from sprechly.routes import tagebuch_routes


class FakeTagebuchApp:
    def __init__(self, error=None, entry=None):
        self.error = error
        self.entry = entry
        self.list_calls = 0
        self.load_calls = []
        self.save_calls = []
        self.delete_calls = []
        self.feedback_calls = []
        self.feedback_error = None

    def list_tagebuch_entries(self):
        self.list_calls += 1
        if self.error:
            raise RuntimeError(self.error)
        return [{"date": "2026-09-10"}]

    def load_tagebuch_entry(self, date_value):
        self.load_calls.append(date_value)
        if self.error:
            raise RuntimeError(self.error)
        return self.entry

    def save_tagebuch_entry(self, payload):
        self.save_calls.append(payload)
        if self.error:
            raise RuntimeError(self.error)
        return {"date": payload.get("date"), "entry_text": payload.get("entry_text")}

    def create_tagebuch_feedback(self, prompt):
        self.feedback_calls.append(prompt)
        if self.feedback_error:
            raise self.feedback_error
        return {"raw_response": "## Korrigierter Text\nHallo."}

    def delete_tagebuch_entry(self, date_value, expected_updated_at=None):
        self.delete_calls.append(date_value)
        if self.error:
            raise RuntimeError(self.error)
        return True


_NO_BODY = object()


class FakeTagebuchHandler:
    def __init__(self, app=None, body=_NO_BODY, parse_error=None):
        self.app = app or FakeTagebuchApp()
        self.body = {} if body is _NO_BODY else body
        self.parse_error = parse_error
        self.responses = []

    def read_json_body(self):
        if self.parse_error:
            return None, self.parse_error
        return self.body, None

    def respond_json(self, status, payload):
        self.responses.append((status, payload))


class TagebuchRoutesTests(unittest.TestCase):
    def test_entries_request_returns_the_summary_list(self):
        handler = FakeTagebuchHandler()

        tagebuch_routes.handle_tagebuch_entries_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"entries": [{"date": "2026-09-10"}]})])

    def test_entries_request_reports_runtime_errors_as_bad_request(self):
        handler = FakeTagebuchHandler(app=FakeTagebuchApp(error="Broken."))

        tagebuch_routes.handle_tagebuch_entries_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Broken."})])

    def test_entry_request_passes_the_date_query_value(self):
        app = FakeTagebuchApp(entry={"date": "2026-09-10"})
        handler = FakeTagebuchHandler(app=app)

        tagebuch_routes.handle_tagebuch_entry_request(handler, {"date": ["2026-09-10"]})

        self.assertEqual(app.load_calls, ["2026-09-10"])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"entry": {"date": "2026-09-10"}})])

    def test_entry_request_returns_null_entry_for_an_unwritten_day(self):
        handler = FakeTagebuchHandler(app=FakeTagebuchApp(entry=None))

        tagebuch_routes.handle_tagebuch_entry_request(handler, {"date": ["2026-09-10"]})

        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"entry": None})])

    def test_entry_request_without_a_date_still_reaches_the_runtime(self):
        app = FakeTagebuchApp(entry=None)
        handler = FakeTagebuchHandler(app=app)

        tagebuch_routes.handle_tagebuch_entry_request(handler, {})

        self.assertEqual(app.load_calls, [""])

    def test_save_request_forwards_the_payload(self):
        app = FakeTagebuchApp()
        payload = {"date": "2026-09-10", "entry_text": "Guten Tag."}
        handler = FakeTagebuchHandler(app=app, body=payload)

        tagebuch_routes.handle_tagebuch_save_request(handler)

        self.assertEqual(app.save_calls, [payload])
        self.assertEqual(
            handler.responses,
            [(HTTPStatus.OK, {"ok": True, "entry": {"date": "2026-09-10", "entry_text": "Guten Tag."}})],
        )

    def test_save_request_reports_parse_errors(self):
        handler = FakeTagebuchHandler(parse_error={"error": "Invalid JSON body."})

        tagebuch_routes.handle_tagebuch_save_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

    def test_save_request_reports_runtime_errors_as_bad_request(self):
        handler = FakeTagebuchHandler(app=FakeTagebuchApp(error="Write something before saving the entry."))

        tagebuch_routes.handle_tagebuch_save_request(handler)

        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_REQUEST, {"error": "Write something before saving the entry."})],
        )

    def test_delete_request_forwards_the_date(self):
        app = FakeTagebuchApp()
        handler = FakeTagebuchHandler(app=app, body={"date": "2026-09-10"})

        tagebuch_routes.handle_tagebuch_delete_request(handler)

        self.assertEqual(app.delete_calls, ["2026-09-10"])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"ok": True, "deleted": True})])

    def test_delete_request_rejects_a_body_that_is_not_an_object(self):
        for body in (None, [], "2026-09-10"):
            with self.subTest(body=body):
                app = FakeTagebuchApp()
                handler = FakeTagebuchHandler(app=app, body=body)

                tagebuch_routes.handle_tagebuch_delete_request(handler)

                self.assertEqual(app.delete_calls, [])
                self.assertEqual(
                    handler.responses,
                    [(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})],
                )

    def test_delete_request_reports_runtime_errors_as_bad_request(self):
        handler = FakeTagebuchHandler(app=FakeTagebuchApp(error="Tagebuch date must use YYYY-MM-DD."))

        tagebuch_routes.handle_tagebuch_delete_request(handler)

        self.assertEqual(
            handler.responses,
            [(HTTPStatus.BAD_REQUEST, {"error": "Tagebuch date must use YYYY-MM-DD."})],
        )


if __name__ == "__main__":
    unittest.main()


class TagebuchFeedbackRouteTests(unittest.TestCase):
    def run_feedback(self, app=None, body=None, local=True):
        handler = FakeTagebuchHandler(app=app, body={"prompt": "Korrigiere bitte."} if body is None else body)
        with mock.patch.object(tagebuch_routes, "require_local_app_request", return_value=local) as guard:
            tagebuch_routes.handle_tagebuch_feedback_request(handler)
        return handler, guard

    def test_feedback_request_forwards_the_prompt_and_returns_the_reply(self):
        handler, guard = self.run_feedback()
        self.assertEqual(handler.app.feedback_calls, ["Korrigiere bitte."])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"raw_response": "## Korrigierter Text\nHallo."})])
        self.assertTrue(guard.call_args.kwargs["mutation"])

    def test_feedback_request_is_only_for_the_local_app(self):
        handler, _guard = self.run_feedback(local=False)
        self.assertEqual(handler.app.feedback_calls, [])
        self.assertEqual(handler.responses, [])

    def test_feedback_request_reports_a_missing_prompt_and_a_failed_reply(self):
        app = FakeTagebuchApp()
        app.feedback_error = ValueError("Write something before asking for feedback.")
        handler, _guard = self.run_feedback(app=app)
        self.assertEqual(handler.responses[0][0], HTTPStatus.BAD_REQUEST)
        app.feedback_error = RuntimeError("ChatGPT is not connected.")
        handler, _guard = self.run_feedback(app=app)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_GATEWAY, {"error": "ChatGPT is not connected."})])

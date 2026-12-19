import unittest
from http import HTTPStatus

from sprechly.routes import grammar_routes


class FakeGrammarApp:
    def __init__(self, error_method=None):
        self.error_method = error_method
        self.calls = []

    def grammar_dictionary_status(self):
        self.calls.append(("grammar_dictionary_status", {}))
        return {"installed": False}

    def download_grammar_dictionary(self):
        self.calls.append(("download_grammar_dictionary", {}))
        if self.error_method == "download_grammar_dictionary":
            raise RuntimeError("download failed")
        return {"installed": True}

    def lookup_grammar_dictionary_lines(self, lines):
        self.calls.append(("lookup_grammar_dictionary_lines", {"lines": lines}))
        if self.error_method == "lookup_grammar_dictionary_lines":
            raise RuntimeError("lookup failed")
        return {"available": False, "lines": []}


class FakeServer:
    server_address = ("127.0.0.1", 8000)


class FakeGrammarHandler:
    server = FakeServer()
    client_address = ("127.0.0.1", 50000)
    headers = {"Host": "127.0.0.1:8000", "Content-Type": "application/json"}

    def __init__(self, app=None, body=None, parse_error=None):
        self.app = app or FakeGrammarApp()
        self.body = body if body is not None else {}
        self.parse_error = parse_error
        self.responses = []

    def read_json_body(self):
        if self.parse_error:
            return None, self.parse_error
        return self.body, None

    def respond_json(self, status, payload):
        self.responses.append((status, payload))


class GrammarRoutesTests(unittest.TestCase):
    def test_status_route_returns_dictionary_status(self):
        handler = FakeGrammarHandler()

        grammar_routes.handle_grammar_status_request(handler)

        self.assertEqual(handler.app.calls, [("grammar_dictionary_status", {})])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"installed": False})])

    def test_download_and_reinstall_routes_return_status_or_gateway_error(self):
        handler = FakeGrammarHandler()

        grammar_routes.handle_grammar_download_request(handler)

        self.assertEqual(handler.app.calls, [("download_grammar_dictionary", {})])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"installed": True})])

        handler = FakeGrammarHandler(FakeGrammarApp(error_method="download_grammar_dictionary"))
        grammar_routes.handle_grammar_download_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_GATEWAY, {"error": "download failed"})])

        handler = FakeGrammarHandler()
        grammar_routes.handle_grammar_reinstall_request(handler)
        self.assertEqual(handler.app.calls, [("download_grammar_dictionary", {})])
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"installed": True})])

    def test_download_and_reinstall_refuse_other_sites_and_devices(self):
        json_headers = FakeGrammarHandler.headers
        for address, headers in (
            ("127.0.0.1", {**json_headers, "Content-Type": "text/plain"}),
            ("127.0.0.1", {**json_headers, "Origin": "https://example.test"}),
            ("192.168.1.20", json_headers),
        ):
            for route in (
                grammar_routes.handle_grammar_download_request,
                grammar_routes.handle_grammar_reinstall_request,
            ):
                with self.subTest(address=address, headers=headers, route=route.__name__):
                    handler = FakeGrammarHandler()
                    handler.client_address = (address, 50000)
                    handler.headers = headers
                    route(handler)
                    self.assertEqual(handler.responses[0][0], HTTPStatus.FORBIDDEN)
                    self.assertEqual(handler.app.calls, [])

    def test_lookup_route_forwards_lines_and_reports_errors(self):
        handler = FakeGrammarHandler(body={"lines": [{"id": 1, "german": "Das Haus."}]})

        grammar_routes.handle_grammar_lookup_request(handler)

        self.assertEqual(
            handler.app.calls,
            [("lookup_grammar_dictionary_lines", {"lines": [{"id": 1, "german": "Das Haus."}]})],
        )
        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"available": False, "lines": []})])

        handler = FakeGrammarHandler(parse_error={"error": "Invalid JSON body."})
        grammar_routes.handle_grammar_lookup_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

        handler = FakeGrammarHandler(
            FakeGrammarApp(error_method="lookup_grammar_dictionary_lines"),
            body={"lines": []},
        )
        grammar_routes.handle_grammar_lookup_request(handler)
        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "lookup failed"})])


if __name__ == "__main__":
    unittest.main()

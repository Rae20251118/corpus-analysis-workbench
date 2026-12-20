"""Exercise the provider boundary without calling a paid endpoint."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from threading import Thread
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest

from research import models
from research.models import AssistantError, ChatCompletions, DASHSCOPE, DEEPSEEK, endpoint


@pytest.mark.parametrize(("base", "local"), [
    ("http://example.org/v1", False),
    ("https://user:password@example.org", False),
    ("https://example.org/v1?key=leak", False),
    ("https://example.org#fragment", False),
    ("https://example.org:99999", False),
    ("https://127.0.0.1/v1", False),
    ("https://10.0.0.1/v1", False),
    ("http://localhost.example.org", True),
    ("file:///etc/config", True),
])
def test_reject_invalid_endpoint(base, local):
    with pytest.raises(AssistantError):
        endpoint(base, local)


def test_cloud_needs_own_key(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "must-not-be-used")
    with pytest.raises(AssistantError):
        ChatCompletions(DEEPSEEK, "deepseek-flash")
    with pytest.raises(AssistantError):
        ChatCompletions(DEEPSEEK, "deepseek-flash", "bad\nheader")


@pytest.mark.parametrize(("base", "extra"), [
    (DEEPSEEK, {"thinking": {"type": "disabled"}}),
    (DASHSCOPE, {"enable_thinking": False}),
    ("https://example.org/v1/chat/completions", {}),
])
def test_request_contract_and_redaction(monkeypatch, base, extra):
    sent = []

    def reject(req, timeout):
        sent.append(req)
        raise HTTPError(req.full_url, 401, "secret-token", {}, None)

    monkeypatch.setattr(models, "build_opener", lambda *_: Mock(open=reject))
    client = ChatCompletions(base, "my-model", "secret-token")
    with pytest.raises(AssistantError) as err:
        client.test_connection()
    assert "secret-token" not in repr(client) + str(err.value)
    request, = sent
    assert request.full_url.endswith("/chat/completions")
    assert request.full_url.count("/chat/completions") == 1
    assert request.get_header("Authorization") == "Bearer secret-token"
    assert b"secret-token" not in request.data
    body = json.loads(request.data)
    assert body["model"] == "my-model"
    assert body["response_format"] == {"type": "json_object"}
    assert {k: body[k] for k in ("thinking", "enable_thinking") if k in body} == extra


def test_local_http_json_and_no_redirect():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, self.headers.get("Authorization"), body))
            if body["model"] == "redirect":
                self.send_response(307)
                self.send_header("Location", "/other")
                self.end_headers()
                return
            response = {"choices": [{"finish_reason": "stop", "message": {"content": '{"ok":true}'}}]}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}/v1/"
            ChatCompletions(base, "test", local=True, json_mode=False).test_connection()
            with pytest.raises(AssistantError, match="307"):
                ChatCompletions(base, "redirect", "local-demo", local=True).test_connection()
        finally:
            server.shutdown()
            thread.join()
    assert len(requests) == 2
    path, key, body = requests[0]
    assert path == "/v1/chat/completions" and key is None
    assert "response_format" not in body
    assert len(body["messages"]) == 1 and body["messages"][0]["role"] == "user"

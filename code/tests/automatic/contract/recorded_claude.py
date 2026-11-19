# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The real Claude SDK on recorded HTTP responses, shared by the contract tests of the agents.

The responses follow the documented Messages API shape and hold no customer data;
the live tests confirm the real shape. No request leaves the image.
"""

import anthropic
import httpx2

MODEL = "claude-opus-5-5"
REQUEST_ID = "req_test"


def text(value: str) -> dict:
    """A text content block."""
    return {"type": "text", "text": value}


def message(content: list[dict], *, stop_reason="end_turn", usage=None, model=MODEL) -> dict:
    """A Messages API response body."""
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": usage
        or {
            "input_tokens": 100,
            "output_tokens": 50,
            "cache_read_input_tokens": 0,
            "cache_creation_input_tokens": 1200,
        },
    }


class FakeClaude:
    """Answers every request with one recorded response and remembers the requests."""

    def __init__(self, body: dict | None = None, status: int = 200, connection_fails=False):
        self.body = body
        self.status = status
        self.connection_fails = connection_fails
        self.requests: list[httpx2.Request] = []

    def handler(self, request: httpx2.Request) -> httpx2.Response:
        """Record the request and return the recorded response."""
        self.requests.append(request)
        if self.connection_fails:
            raise httpx2.ConnectError("connection refused", request=request)
        return httpx2.Response(self.status, json=self.body, headers={"request-id": REQUEST_ID})

    def client(self) -> anthropic.Anthropic:
        """A real SDK client whose HTTP goes to `handler`, without retries."""
        transport = httpx2.MockTransport(self.handler)
        return anthropic.Anthropic(
            api_key="sk-ant-test",
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(transport=transport),
        )

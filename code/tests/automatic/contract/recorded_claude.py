# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The real Claude SDK on recorded HTTP responses, shared by the contract tests of the agents.

The responses follow the documented Messages API shape and hold no customer data;
the live tests confirm the real shape. No request leaves the image. A streamed
request gets its recorded message as the server-sent events the API streams, so the
SDK's stream parser and tool runner run on them as they would live (M21).
"""

import json

import anthropic
import httpx2

MODEL = "claude-opus-5-5"
REQUEST_ID = "req_test"


def text(value: str) -> dict:
    """A text content block."""
    return {"type": "text", "text": value}


def tool_use(call_id: str, name: str, arguments: dict) -> dict:
    """A tool_use content block."""
    return {"type": "tool_use", "id": call_id, "name": name, "input": arguments}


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
        return sdk_client(self.handler)


class RecordedStreams:
    """Answers each streamed request with the next recorded message, or an HTTP status; remembers them."""

    def __init__(self, *answers: dict | int):
        self.answers = list(answers)
        self.requests: list[httpx2.Request] = []

    def handler(self, request: httpx2.Request) -> httpx2.Response:
        """Record the request and stream the next answer."""
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, int):
            failure = {
                "type": "error",
                "error": {"type": "api_error", "message": "recorded failure"},
            }
            return httpx2.Response(answer, json=failure, headers={"request-id": REQUEST_ID})
        headers = {"content-type": "text/event-stream", "request-id": REQUEST_ID}
        return httpx2.Response(200, content=event_stream(answer), headers=headers)

    def bodies(self) -> list[dict]:
        """The JSON bodies of the requests, in order."""
        return [json.loads(request.content) for request in self.requests]

    def client(self) -> anthropic.Anthropic:
        """A real SDK client whose HTTP goes to `handler`, without retries."""
        return sdk_client(self.handler)


def sdk_client(handler) -> anthropic.Anthropic:
    """A real SDK client whose HTTP goes to `handler`, without retries."""
    transport = httpx2.MockTransport(handler)
    return anthropic.Anthropic(
        api_key="sk-ant-test",
        max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=transport),
    )


def event_stream(body: dict) -> bytes:
    """The server-sent events of the Messages API for the message `body`: start, blocks, delta, stop."""
    usage = body["usage"]
    started = {**body, "content": [], "stop_reason": None, "usage": {**usage, "output_tokens": 1}}
    events = [("message_start", {"type": "message_start", "message": started})]
    for index, block in enumerate(body["content"]):
        events += _block_events(index, block)
    stopped = {"stop_reason": body["stop_reason"], "stop_sequence": None}
    events.append(
        (
            "message_delta",
            {
                "type": "message_delta",
                "delta": stopped,
                "usage": {"output_tokens": usage["output_tokens"]},
            },
        )
    )
    events.append(("message_stop", {"type": "message_stop"}))
    return "".join(f"event: {name}\ndata: {json.dumps(data)}\n\n" for name, data in events).encode()


def _block_events(index: int, block: dict) -> list[tuple[str, dict]]:
    """A text block streams its text; a tool_use block streams its input as JSON."""
    if block["type"] == "text":
        empty, delta = {"type": "text", "text": ""}, {"type": "text_delta", "text": block["text"]}
    else:
        empty = {**block, "input": {}}
        delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
    return [
        (
            "content_block_start",
            {"type": "content_block_start", "index": index, "content_block": empty},
        ),
        ("content_block_delta", {"type": "content_block_delta", "index": index, "delta": delta}),
        ("content_block_stop", {"type": "content_block_stop", "index": index}),
    ]

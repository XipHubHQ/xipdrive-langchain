"""The stand-in, which answers in place of the API and of the address it signs: an httpx transport
that keeps each request it is given and answers it as its reply says. Nothing it does reaches a
network."""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

import httpx

KEY = "xd_key_test_example"
PAGE = json.dumps(
    {
        "data": [
            {
                "id": "file_example",
                "type": "file",
                "space_id": "space_example",
                "parent_id": None,
                "name": "plan.md",
                "created_at": "2026-12-14T10:00:00Z",
                "size_bytes": 6,
                "media_type": "text/markdown",
                "doc_type": None,
                "scan": "clean",
            }
        ],
        "has_more": False,
        "next_cursor": None,
        "previous_cursor": None,
    }
).encode()


@dataclass(frozen=True)
class Reply:
    """What the stand-in answers a request with: a status, a body, the body's media type, and the
    headers the answer carries."""

    status: int
    body: bytes = b""
    media_type: str = "application/json"
    headers: Mapping[str, str] = field(default_factory=dict)


Answer = Callable[[httpx.Request], Reply]


class StandIn:
    """The stand-in, which a client takes as its transport: httpx_args={"transport": ...}."""

    def __init__(self, answer: Answer) -> None:
        # Each request the stand-in was given, in its order.
        self.requests: list[httpx.Request] = []
        self.answer = answer
        self.transport = httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        """Keeps the request, and answers it."""
        self.requests.append(request)
        reply = self.answer(request)
        headers = {"Content-Type": reply.media_type} if reply.body else {}
        return httpx.Response(
            reply.status, headers={**headers, **reply.headers}, content=reply.body
        )


def in_order(*replies: Reply) -> Answer:
    """An answer of each reply in turn, one a request."""
    rest = iter(replies)

    def answer(request: httpx.Request) -> Reply:
        return next(rest)

    return answer

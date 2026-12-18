"""Each tool against the stand-in: what it sends, and what it answers."""

import json
from contextlib import AbstractContextManager

import httpx
import pytest
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langchain_xipdrive import (
    XipDriveListFolder,
    XipDriveListSpace,
    XipDriveReadFile,
    XipDriveToolkit,
)
from xipdrive_sdk import XipDrive

from tests.standin import KEY, PAGE, Answer, Reply, StandIn, in_order

SIGNED = "https://storage.example.com/plan?signature=example"


def refusal(code: str) -> bytes:
    error = {
        "code": code,
        "details": [],
        "request_id": "request_example",
        "doc_url": "https://developer.xipdrive.com/docs/",
    }
    return json.dumps({"error": error}).encode()


def reached(monkeypatch: pytest.MonkeyPatch, answer: Answer) -> tuple[XipDrive, StandIn]:
    """A client whose requests, and the signed address's, the stand-in answers."""
    standin = StandIn(answer)

    def stream(method: str, url: str) -> AbstractContextManager[httpx.Response]:
        return httpx.Client(transport=standin.transport).stream(method, url)

    monkeypatch.setattr(httpx, "stream", stream)
    return XipDrive(KEY, httpx_args={"transport": standin.transport}), standin


def called(tool: BaseTool, **arguments: object) -> ToolMessage:
    """The tool called as an agent calls it."""
    message = tool.invoke(
        {"name": tool.name, "args": arguments, "id": "call_example", "type": "tool_call"}
    )
    assert isinstance(message, ToolMessage)
    return message


def signed_then(reply: Reply) -> Answer:
    return in_order(Reply(302, headers={"Location": SIGNED}), reply)


def test_list_space_sends_the_key_and_answers_the_page_as_the_api_wrote_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, standin = reached(monkeypatch, in_order(Reply(200, PAGE)))

    message = called(XipDriveListSpace(client=client), space_id="space_example")

    assert message.status == "success"
    assert message.content == PAGE.decode()
    [request] = standin.requests
    assert request.url.path == "/spaces/space_example/items"
    assert request.url.params["limit"] == "20"
    assert request.headers["authorization"] == f"Bearer {KEY}"


def test_list_folder_asks_for_the_page_after_the_cursor(monkeypatch: pytest.MonkeyPatch) -> None:
    client, standin = reached(monkeypatch, in_order(Reply(200, PAGE)))

    called(
        XipDriveListFolder(client=client),
        folder_id="folder_example",
        limit=5,
        starting_after="cursor_example",
    )

    [request] = standin.requests
    assert request.url.path == "/folders/folder_example/items"
    assert request.url.params["limit"] == "5"
    assert request.url.params["starting_after"] == "cursor_example"


def test_read_file_sends_no_key_to_the_signed_address_nor_answers_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    download = Reply(200, b"# Plan", "application/octet-stream")
    client, standin = reached(monkeypatch, signed_then(download))

    message = called(XipDriveReadFile(client=client), file_id="file_example")

    assert message.content == "# Plan"
    asked, fetched = standin.requests
    assert asked.url.path == "/files/file_example/content"
    assert asked.url.params.get("acknowledge_unscannable", "false") == "false"
    assert str(fetched.url) == SIGNED
    assert "authorization" not in fetched.headers


@pytest.mark.parametrize(
    ("body", "media_type", "content"),
    [
        (b"a" * 100_000, "text/plain; charset=utf-8", "a" * 100_000),
        (
            b"a" * 100_001,
            "text/plain; charset=utf-8",
            "a" * 100_000 + "\n[Cut at 100,000 characters.]",
        ),
        ("﻿date,café".encode(), "text/csv; charset=utf-8", "date,café"),
        (b'{"a": 1}', "application/octet-stream", '{"a": 1}'),
        (b"%PDF-1.7", "application/pdf", "Not a text file: application/pdf, 8 bytes."),
        (
            b"PK\x03\x04\x00\x00",
            "application/octet-stream",
            "Not a text file: application/octet-stream, 6 bytes.",
        ),
        (
            b"\xff\xfe\xfd",
            "application/octet-stream",
            "Not a text file: application/octet-stream, 3 bytes.",
        ),
    ],
)
def test_read_file_answers_text_and_says_what_is_not_text(
    monkeypatch: pytest.MonkeyPatch, body: bytes, media_type: str, content: str
) -> None:
    client, _ = reached(monkeypatch, signed_then(Reply(200, body, media_type)))

    message = called(XipDriveReadFile(client=client), file_id="file_example")

    assert message.content == content


def test_a_refusal_is_the_apis_error_object(monkeypatch: pytest.MonkeyPatch) -> None:
    body = refusal("content_not_clean")
    client, standin = reached(monkeypatch, in_order(Reply(409, body)))

    message = called(XipDriveReadFile(client=client), file_id="file_example")

    assert message.status == "error"
    assert message.content == body.decode()
    assert len(standin.requests) == 1


def unreached(request: httpx.Request) -> Reply:
    raise httpx.ConnectError("no route", request=request)


@pytest.mark.parametrize(
    ("answer", "content"),
    [
        (in_order(Reply(502, b"bad gateway", "text/html")), "XipDrive answered 502."),
        (unreached, "XipDrive could not be reached."),
        (in_order(Reply(409, b"<html/>", "text/html")), "XipDrive could not be reached."),
        (signed_then(Reply(403, b"<Error/>", "application/xml")), "XipDrive answered 403."),
    ],
)
def test_the_tools_own_refusals(
    monkeypatch: pytest.MonkeyPatch, answer: Answer, content: str
) -> None:
    client, _ = reached(monkeypatch, answer)

    message = called(XipDriveReadFile(client=client), file_id="file_example")

    assert message.status == "error"
    assert message.content == content


def test_the_key_is_in_no_repr_and_no_dump() -> None:
    toolkit = XipDriveToolkit(client=XipDrive(KEY))

    for held in (toolkit, *toolkit.get_tools()):
        assert KEY not in repr(held)
        assert "client" not in held.model_dump()

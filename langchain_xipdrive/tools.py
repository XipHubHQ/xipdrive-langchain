import codecs
from collections.abc import Callable
from http import HTTPStatus
from typing import Annotated, TypeVar

import httpx
from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field
from xipdrive_sdk import XipDrive
from xipdrive_sdk.api.files import get_file_content, list_folder_items, list_space_items
from xipdrive_sdk.errors import UnexpectedStatus, UnreadableAnswer
from xipdrive_sdk.types import UNSET, Response

Answered = TypeVar("Answered")

TEXT_CHARACTERS = 100_000
_CUT = "[Cut at 100,000 characters.]"
_UNREACHED = "XipDrive could not be reached."
_PLAIN_BYTES = "application/octet-stream"

_Limit = Annotated[
    int, Field(ge=1, le=100, description="Items per page, 1 to 100; 20 unless given.")
]
_StartingAfter = Annotated[
    str | None,
    Field(max_length=256, description="The page after this cursor: a page's `next_cursor`."),
]


class ListSpaceInput(BaseModel):
    space_id: str = Field(description="The space.")
    limit: _Limit = 20
    starting_after: _StartingAfter = None


class ListFolderInput(BaseModel):
    folder_id: str = Field(description="The folder.")
    limit: _Limit = 20
    starting_after: _StartingAfter = None


class ReadFileInput(BaseModel):
    file_id: str = Field(description="The file.")


class _XipDriveTool(BaseTool):
    # The client holds the key, so it is kept out of the tool's repr and of what it serializes.
    client: XipDrive = Field(exclude=True, repr=False)
    handle_tool_error: bool | str | Callable[[ToolException], str] | None = True

    def _answer(
        self, call: Callable[[], Response[Answered]], expected: HTTPStatus
    ) -> Response[Answered]:
        try:
            response = call()
        except UnexpectedStatus as stopped:
            raise ToolException(f"XipDrive answered {stopped.status_code}.") from None
        except (UnreadableAnswer, httpx.HTTPError):
            # An answer the SDK cannot read is told as one that never came.
            raise ToolException(_UNREACHED) from None
        if response.status_code != expected:
            # A refusal is the API's error object, as the API wrote it.
            raise ToolException(response.content.decode())
        return response


class XipDriveListSpace(_XipDriveTool):
    name: str = "xipdrive_list_space"
    description: str = "Lists what is in a space."
    args_schema: type[BaseModel] = ListSpaceInput

    def _run(self, space_id: str, limit: int = 20, starting_after: str | None = None) -> str:
        page = self._answer(
            lambda: list_space_items.sync_detailed(
                space_id,
                client=self.client,
                limit=limit,
                starting_after=starting_after or UNSET,
            ),
            HTTPStatus.OK,
        )
        return page.content.decode()


class XipDriveListFolder(_XipDriveTool):
    name: str = "xipdrive_list_folder"
    description: str = "Lists what is in a folder."
    args_schema: type[BaseModel] = ListFolderInput

    def _run(self, folder_id: str, limit: int = 20, starting_after: str | None = None) -> str:
        page = self._answer(
            lambda: list_folder_items.sync_detailed(
                folder_id,
                client=self.client,
                limit=limit,
                starting_after=starting_after or UNSET,
            ),
            HTTPStatus.OK,
        )
        return page.content.decode()


class XipDriveReadFile(_XipDriveTool):
    name: str = "xipdrive_read_file"
    description: str = "Reads a file's text."
    args_schema: type[BaseModel] = ReadFileInput

    def _run(self, file_id: str) -> str:
        # The API's acknowledge_unscannable stays unsent: a file the scanner could not check is
        # refused, as an infected or unchecked one is.
        signed = self._answer(
            lambda: get_file_content.sync_detailed(file_id, client=self.client),
            HTTPStatus.FOUND,
        )
        return _read(signed.headers["Location"])


def _read(address: str) -> str:
    # The signed address needs no key, so it is fetched by itself, never by the client that holds
    # one, and it goes no further than here: not into an answer, nor an error's message or cause.
    try:
        with httpx.stream("GET", address) as download:
            if download.status_code != HTTPStatus.OK:
                raise ToolException(f"XipDrive answered {download.status_code}.")
            content_type = download.headers.get("Content-Type", _PLAIN_BYTES)
            # The API types only a .txt or a .csv as text; a Markdown, JSON or log file comes as
            # plain bytes, so those are read and their bytes say whether they are text.
            if content_type.startswith(("text/", _PLAIN_BYTES)):
                text = _text(download)
                if text is not None:
                    return text
            size = download.headers["Content-Length"]
            return f"Not a text file: {content_type}, {size} bytes."
    except httpx.HTTPError:
        raise ToolException(_UNREACHED) from None


def _text(download: httpx.Response) -> str | None:
    """The download's text, cut at TEXT_CHARACTERS; None where its bytes aren't UTF-8 text."""
    decoder = codecs.getincrementaldecoder("utf-8-sig")()
    text = ""
    try:
        for chunk in download.iter_bytes():
            if b"\0" in chunk:
                return None
            text += decoder.decode(chunk)
            if len(text) > TEXT_CHARACTERS:
                return f"{text[:TEXT_CHARACTERS]}\n{_CUT}"
        return text + decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        return None

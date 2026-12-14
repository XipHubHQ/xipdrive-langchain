"""The guide's example, run against the stand-in with a scripted model in the reader's place."""

import runpy
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import langchain_xipdrive  # noqa: F401  (imported before XipDrive is swapped for the stand-in's)
import pytest
import xipdrive_sdk
from langchain_core.language_models import LanguageModelInput
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from xipdrive_sdk.xipdrive import XipDrive

from tests.standin import KEY, PAGE, Reply, StandIn, in_order

EXAMPLE = Path(__file__).parent.parent / "examples" / "agent.py"


class Scripted(FakeMessagesListChatModel):
    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | Callable[..., Any] | BaseTool],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> Runnable[LanguageModelInput, AIMessage]:
        return self


def test_the_guides_example_lists_the_team_folder(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    standin = StandIn(in_order(Reply(200, PAGE)))
    call = {"name": "xipdrive_list_space", "args": {"space_id": "space_example"}, "id": "call"}
    model = Scripted(
        responses=[
            AIMessage(content="", tool_calls=[call]),
            AIMessage(content="The team folder holds plan.md."),
        ]
    )

    def client(api_key: str) -> XipDrive:
        return XipDrive(api_key, httpx_args={"transport": standin.transport})

    monkeypatch.setattr(xipdrive_sdk, "XipDrive", client)
    monkeypatch.setattr("langchain.agents.factory.init_chat_model", lambda name: model)
    monkeypatch.setenv("XIPDRIVE_API_KEY", KEY)
    monkeypatch.setenv("SPACE_ID", "space_example")
    monkeypatch.setenv("MODEL", "example-model")

    runpy.run_path(str(EXAMPLE), run_name="__main__")

    [request] = standin.requests
    assert request.url.path == "/spaces/space_example/items"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert capsys.readouterr().out == "The team folder holds plan.md.\n"

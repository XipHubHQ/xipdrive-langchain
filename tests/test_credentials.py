"""The specs run with no credential in their environment."""

import os

import pytest

from tests import credentials


def test_the_environment_holds_no_credential() -> None:
    assert credentials.left() == [], "conftest.py strips each before any spec loads"


def test_strip_takes_a_key_a_token_and_the_xipdrive_variables_and_keeps_the_rest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("XIPDRIVE_API_KEY", "stand-in")
    monkeypatch.setenv("XIPDRIVE_SPACE_ID", "stand-in")
    monkeypatch.setenv("LANGSMITH_API_KEY", "stand-in")
    monkeypatch.setenv("GITHUB_TOKEN", "stand-in")
    monkeypatch.setenv("SPACE_ID", "kept")

    removed = credentials.strip()

    assert removed == [
        "GITHUB_TOKEN",
        "LANGSMITH_API_KEY",
        "XIPDRIVE_API_KEY",
        "XIPDRIVE_SPACE_ID",
    ]
    assert os.environ.get("SPACE_ID") == "kept"

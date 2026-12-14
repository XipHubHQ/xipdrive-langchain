"""LangChain's standard unit tests of a tool, for each of the three."""

from typing import Any

from langchain_core.tools import BaseTool
from langchain_tests.unit_tests import ToolsUnitTests
from langchain_xipdrive import XipDriveListFolder, XipDriveListSpace, XipDriveReadFile
from xipdrive_sdk import XipDrive


class OfXipDrive(ToolsUnitTests):
    @property
    def tool_constructor_params(self) -> dict[str, Any]:
        return {"client": XipDrive("xd_key_test_example")}


class TestListSpace(OfXipDrive):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return XipDriveListSpace

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"space_id": "space_example"}


class TestListFolder(OfXipDrive):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return XipDriveListFolder

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"folder_id": "folder_example"}


class TestReadFile(OfXipDrive):
    @property
    def tool_constructor(self) -> type[BaseTool]:
        return XipDriveReadFile

    @property
    def tool_invoke_params_example(self) -> dict[str, Any]:
        return {"file_id": "file_example"}

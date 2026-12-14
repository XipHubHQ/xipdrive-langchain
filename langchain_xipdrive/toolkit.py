from langchain_core.tools import BaseTool, BaseToolkit
from pydantic import ConfigDict, Field
from xipdrive_sdk import XipDrive

from .tools import XipDriveListFolder, XipDriveListSpace, XipDriveReadFile


class XipDriveToolkit(BaseToolkit):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    # The client holds the key, so it is kept out of the toolkit's repr and of what it serializes.
    client: XipDrive = Field(exclude=True, repr=False)

    def get_tools(self) -> list[BaseTool]:
        return [
            XipDriveListSpace(client=self.client),
            XipDriveListFolder(client=self.client),
            XipDriveReadFile(client=self.client),
        ]

import os

from langchain.agents import create_agent
from langchain_xipdrive import XipDriveToolkit
from xipdrive_sdk import XipDrive

toolkit = XipDriveToolkit(client=XipDrive(os.environ["XIPDRIVE_API_KEY"]))
agent = create_agent(os.environ["MODEL"], toolkit.get_tools())
result = agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": f"List the files in the team folder {os.environ['SPACE_ID']}",
            }
        ]
    }
)
print(result["messages"][-1].text)

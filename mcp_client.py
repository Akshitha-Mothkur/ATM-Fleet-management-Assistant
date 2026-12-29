import asyncio
import sys
import json

from pathlib import Path
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import ElicitResult

BASE_DIR = Path(__file__).resolve().parent


# MCP server configuration
server_params = StdioServerParameters(
    command=sys.executable,
    args=[str(BASE_DIR / "mcp_server.py")]
)

#MCP tool for human approval
async def handle_approval(context, params):

    print("\n--- Human Approval Required ---")
    print(params.message)

    choice = await asyncio.to_thread(
        input, "\nApprove this action? (yes/no): "
    )

    if choice.strip().lower() == "yes":

        return ElicitResult(
            action="accept",
            content={"confirmed": True}
        )

    return ElicitResult(action="decline")

# Establish MCP connection
@asynccontextmanager
async def connect_to_server(
    approval_callback=handle_approval):

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(
            read,
            write,
            elicitation_callback=approval_callback
        ) as session:

            await session.initialize()

            yield session


# Test MCP communication
async def main():

    async with connect_to_server() as session:

        print("\nMCP server connected successfully!")

        # Discover available tools
        response = await session.list_tools()

        print("\n--- Available MCP Tools ---")

        for tool in response.tools:

            print(f"\nTool: {tool.name}")
            print(f"Description: {tool.description}")

            print("Input Schema:")
            print(json.dumps(tool.inputSchema, indent=2))

        # Execute a tool
        print("\n--- Testing ATM Status Tool ---")

        result = await session.call_tool(
            "get_atm_status",
            arguments={"atm_id": "ATM001"}
        )

        for content in result.content:
            if content.type == "text":
                print(content.text)


if __name__ == "__main__":

    asyncio.run(main())
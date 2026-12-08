import asyncio
import sys
from typing import Optional, Any
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client

import json
from pydantic import AnyUrl


class MCPClient:
    def __init__(
        self,
        command: str,
        args: list[str],
        env: Optional[dict] = None,
    ):
        self._command = command
        self._args = args
        self._env = env
        self._session: Optional[ClientSession] = None
        self._exit_stack: AsyncExitStack = AsyncExitStack()

    async def connect(self):
        server_params = StdioServerParameters(
            command=self._command,
            args=self._args,
            env=self._env,
        )
        stdio_transport = await self._exit_stack.enter_async_context(
            stdio_client(server_params)
        )
        _stdio, _write = stdio_transport
        self._session = await self._exit_stack.enter_async_context(
            ClientSession(_stdio, _write)
        )
        await self._session.initialize()

    def session(self) -> ClientSession:
        if self._session is None:
            raise ConnectionError(
                "Client session not initialized or cache not populated. Call connect_to_server first."
            )
        return self._session

    async def list_tools(self) -> list[types.Tool]:
        """List the tools exposed by the connected holiday server."""
        result = await self.session().list_tools()
        return result.tools

    async def call_tool(
        self, tool_name: str, tool_input: dict[str, Any]
    ) -> types.CallToolResult:
        """Call a server tool, such as get_holidays_by_month."""
        return await self.session().call_tool(tool_name, tool_input)

    async def list_prompts(self) -> list[types.Prompt]:
        """List the holiday prompts exposed by the server."""
        result = await self.session().list_prompts()
        return result.prompts

    async def get_prompt(
        self, prompt_name: str, args: Optional[dict[str, str]] = None
    ) -> list[Any]:
        """Get a prompt, including holidays_for_month or annual_holiday_list."""
        result = await self.session().get_prompt(prompt_name, args or {})
        return result.messages

    async def read_resource(self, uri: str) -> Any:
        """Read a server resource and decode JSON resources into Python values."""
        result = await self.session().read_resource(AnyUrl(uri))
        if not result.contents:
            return None

        contents: list[Any] = []
        for resource in result.contents:
            if isinstance(resource, types.TextResourceContents):
                value: Any = resource.text
                if resource.mimeType == "application/json":
                    value = json.loads(resource.text)
                contents.append(value)
            elif isinstance(resource, types.BlobResourceContents):
                contents.append(resource.blob)
            else:
                contents.append(resource)

        return contents[0] if len(contents) == 1 else contents

    async def cleanup(self):
        await self._exit_stack.aclose()
        self._session = None

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.cleanup()


# For testing
async def main():
    async with MCPClient(
        # If using Python without UV, update command to 'python' and remove "run" from args.
        command="uv",
        args=["run", "mcp_server.py"],
    ) as _client:
        pass


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(main())

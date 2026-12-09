"""Command-line chat client for the holiday MCP server."""

import asyncio
import json
import os
import shlex
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from dotenv import load_dotenv
from prompt_toolkit import PromptSession

from core.chat import Chat
from core.claude import Claude
from mcp_client import MCPClient


load_dotenv()


def _prompt_text(message) -> str:
    """Extract readable text from an MCP prompt message."""
    content = message.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            item.text
            for item in content
            if getattr(item, "type", None) == "text"
        )
    if getattr(content, "type", None) == "text":
        return content.text
    return str(content)


async def _apply_prompt(client: MCPClient, chat: Chat, command: str) -> bool:
    """Expand a slash command using the prompt schema advertised by the server."""
    parts = shlex.split(command)
    prompt_name = parts[0][1:]
    prompts = await client.list_prompts()
    prompt = next((item for item in prompts if item.name == prompt_name), None)
    if prompt is None:
        available = ", ".join(f"/{item.name}" for item in prompts) or "none"
        print(f"Unknown prompt /{prompt_name}. Available prompts: {available}")
        return False

    arguments = {argument.name: value for argument, value in zip(prompt.arguments or [], parts[1:])}
    required = [
        argument.name
        for argument in prompt.arguments or []
        if argument.required and argument.name not in arguments
    ]
    if required:
        usage = " ".join(f"<{name}>" for name in required)
        print(f"Usage: /{prompt_name} {usage}")
        return False

    if len(parts) - 1 > len(prompt.arguments or []):
        names = " ".join(f"<{argument.name}>" for argument in prompt.arguments or [])
        print(f"Usage: /{prompt_name} {names}".strip())
        return False

    messages = await client.get_prompt(prompt_name, arguments)
    chat.messages.extend(
        {"role": "user" if message.role == "user" else "assistant", "content": _prompt_text(message)}
        for message in messages
    )
    return True


async def _attach_resources(client: MCPClient, text: str) -> str | None:
    """Replace @scheme://... mentions with the resource contents read from the server.

    Returns the text unchanged when it has no resource mentions, or None when a
    mentioned resource could not be read.
    """
    uris = [
        word[1:].rstrip(".,;:!?")
        for word in text.split()
        if word.startswith("@") and "://" in word
    ]
    if not uris:
        return text

    blocks = []
    for uri in dict.fromkeys(uris):
        try:
            value = await client.read_resource(uri)
        except Exception as exc:
            print(f"Could not read resource {uri}: {exc}")
            return None
        if not isinstance(value, str):
            value = json.dumps(value, indent=2)
        blocks.append(f'<resource uri="{uri}">\n{value}\n</resource>')

    return (
        "\n".join(blocks)
        + "\n\nUse the resource content above to answer this request. "
        + "The @ before a URI only marks it as a mentioned resource.\n"
        + text
    )


async def main() -> None:
    bridge_url = os.getenv("CLAUDE_BRIDGE_URL", "").strip()
    if not bridge_url:
        raise RuntimeError("CLAUDE_BRIDGE_URL is not set. Update the .env file.")

    claude_service = Claude(
        model=os.getenv("CLAUDE_MODEL", ""),
        base_url=bridge_url,
    )
    server_path = Path(__file__).resolve().with_name("mcp_server.py")

    async with AsyncExitStack() as stack:
        holiday_client = await stack.enter_async_context(
            MCPClient(command=sys.executable, args=[str(server_path)])
        )
        chat = Chat(
            clients={"holiday_server": holiday_client},
            claude_service=claude_service,
        )

        tools = await holiday_client.list_tools()
        prompts = await holiday_client.list_prompts()
        print("Holiday MCP chat is ready.")
        print("Tools: " + ", ".join(tool.name for tool in tools))
        if prompts:
            print("Prompts: " + ", ".join(f"/{prompt.name}" for prompt in prompts))
        resources = (await holiday_client.session().list_resources()).resources
        templates = (
            await holiday_client.session().list_resource_templates()
        ).resourceTemplates
        resource_names = [f"@{item.uri}" for item in resources] + [
            f"@{item.uriTemplate}" for item in templates
        ]
        if resource_names:
            print("Resources: " + ", ".join(resource_names))
        print("Type /exit to quit.")

        session = PromptSession()
        while True:
            try:
                user_input = (await session.prompt_async("> ")).strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not user_input:
                continue
            if user_input.casefold() in {"/exit", "/quit"}:
                break

            if user_input.startswith("/"):
                if await _apply_prompt(holiday_client, chat, user_input):
                    try:
                        response = await chat.run(
                            "Carry out the holiday lookup request in the prompt above."
                        )
                        print(f"\nResponse:\n{response}")
                    except Exception as exc:
                        print(f"Chat error: {exc}")
                continue

            query = await _attach_resources(holiday_client, user_input)
            if query is None:
                continue

            try:
                response = await chat.run(query)
                print(f"\nResponse:\n{response}")
            except Exception as exc:
                print(f"Chat error: {exc}")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(main())

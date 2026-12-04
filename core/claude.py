"""Claude service backed by a local "Claude bridge" instead of the Anthropic API.

The bridge exposes a single endpoint:

    POST {base_url}/generate
    body:  {"system": str, "prompt": str, "schema": <JSON Schema>}
    reply: {"output": <object matching schema>, "model": str, "ms": int,
            "usage": {"input": int, "output": int}}

It has no native message history or tool use, so this adapter:
  * flattens the conversation (including tool calls/results) into one prompt,
  * describes the available tools in the system prompt,
  * asks for a structured reply that is either plain text or tool calls,
  * converts that reply back into an `anthropic.types.Message`, so the rest
    of the app (Chat loop, ToolManager) works unchanged.
"""

import json
import os
import urllib.error
import urllib.request
import uuid
from typing import Any

from anthropic.types import Message, TextBlock, ToolUseBlock, Usage

DEFAULT_BRIDGE_URL = "http://127.0.0.1:8791"

TOOL_PROTOCOL = """\
You are the assistant in the conversation shown in the user prompt. Write the
assistant's NEXT turn only.

Reply with a JSON object:
- "text": what you say to the user. Can be empty when you are only calling tools.
- "tool_calls": a list of tool calls to make now, or [] if none.
  Each item has "name" (one of the available tools) and "input_json"
  (a JSON-encoded string of the arguments, matching the tool's input schema,
  e.g. "{\\"doc_id\\": \\"report.pdf\\"}").

If you call tools, their results will be shown to you in the next turn, so
do not guess what they return. When you have everything you need, answer with
"tool_calls": [].
"""


class BridgeError(RuntimeError):
    pass


class Claude:
    def __init__(
        self,
        model: str = "",
        base_url: str | None = None,
        timeout: float = 600.0,
    ):
        # The bridge picks its own model; `model` is kept for compatibility
        # and only used as a fallback label on returned messages.
        self.model = model
        self.base_url = (
            base_url or os.getenv("CLAUDE_BRIDGE_URL") or DEFAULT_BRIDGE_URL
        ).rstrip("/")
        self.timeout = timeout

    # ------------------------------------------------------------------ #
    # Helpers used by the rest of the app (unchanged behaviour)
    # ------------------------------------------------------------------ #
    def add_user_message(self, messages: list, message):
        user_message = {
            "role": "user",
            "content": message.content
            if isinstance(message, Message)
            else message,
        }
        messages.append(user_message)

    def add_assistant_message(self, messages: list, message):
        assistant_message = {
            "role": "assistant",
            "content": message.content
            if isinstance(message, Message)
            else message,
        }
        messages.append(assistant_message)

    def text_from_message(self, message: Message):
        return "\n".join(
            [block.text for block in message.content if block.type == "text"]
        )

    # ------------------------------------------------------------------ #
    # Main entry point
    # ------------------------------------------------------------------ #
    def chat(
        self,
        messages,
        system=None,
        temperature=1.0,  # not supported by the bridge; ignored
        stop_sequences=[],  # not supported by the bridge; ignored
        tools=None,
        thinking=False,  # not supported by the bridge; ignored
        thinking_budget=1024,  # not supported by the bridge; ignored
    ) -> Message:
        tools = tools or []

        body = {
            "system": self._build_system(system, tools),
            "prompt": self._build_prompt(messages),
            "schema": self._build_schema(tools),
        }
        reply = self._post("/generate", body)
        return self._to_message(reply, tools)

    # ------------------------------------------------------------------ #
    # Request building
    # ------------------------------------------------------------------ #
    def _build_system(self, system: str | None, tools: list[dict]) -> str:
        parts = []
        if system:
            parts.append(system.strip())
        parts.append(TOOL_PROTOCOL)
        if tools:
            lines = ["Available tools:"]
            for t in tools:
                lines.append(
                    f"- {t['name']}: {t.get('description') or ''}\n"
                    f"  input schema: {json.dumps(t.get('input_schema') or {})}"
                )
            parts.append("\n".join(lines))
        else:
            parts.append("No tools are available; always use \"tool_calls\": [].")
        return "\n\n".join(parts)

    def _build_schema(self, tools: list[dict]) -> dict:
        name_schema: dict[str, Any] = {"type": "string"}
        if tools:
            name_schema["enum"] = [t["name"] for t in tools]
        return {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "tool_calls": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": name_schema,
                            "input_json": {"type": "string"},
                        },
                        "required": ["name", "input_json"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["text", "tool_calls"],
            "additionalProperties": False,
        }

    def _build_prompt(self, messages: list) -> str:
        turns = [
            f"[{m['role']}]\n{self._render_content(m['content'])}"
            for m in messages
        ]
        return (
            "Conversation so far:\n\n"
            + "\n\n".join(turns)
            + "\n\nWrite the assistant's next turn."
        )

    def _render_content(self, content) -> str:
        if isinstance(content, str):
            return content
        return "\n".join(self._render_block(b) for b in content)

    def _render_block(self, block) -> str:
        # Blocks are either SDK objects (from previous responses) or dicts.
        if not isinstance(block, dict):
            block = block.model_dump() if hasattr(block, "model_dump") else {
                "type": "text",
                "text": str(block),
            }

        btype = block.get("type")
        if btype == "text":
            return block.get("text", "")
        if btype == "tool_use":
            return (
                f"<tool_call id={block.get('id')} name={block.get('name')}>"
                f"{json.dumps(block.get('input', {}))}</tool_call>"
            )
        if btype == "tool_result":
            result = block.get("content", "")
            if not isinstance(result, str):
                result = self._render_content(result)
            status = "error" if block.get("is_error") else "ok"
            return (
                f"<tool_result id={block.get('tool_use_id')} status={status}>"
                f"{result}</tool_result>"
            )
        return json.dumps(block, default=str)

    # ------------------------------------------------------------------ #
    # Transport
    # ------------------------------------------------------------------ #
    def _post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")
            raise BridgeError(
                f"Claude bridge returned HTTP {e.code}: {detail}"
            ) from e
        except urllib.error.URLError as e:
            raise BridgeError(
                f"Cannot reach Claude bridge at {self.base_url}: {e.reason}"
            ) from e

        if "error" in data:
            raise BridgeError(f"Claude bridge error: {data['error']}")
        if "output" not in data:
            raise BridgeError(f"Unexpected bridge reply: {data}")
        return data

    # ------------------------------------------------------------------ #
    # Response conversion
    # ------------------------------------------------------------------ #
    def _to_message(self, reply: dict, tools: list[dict]) -> Message:
        output = reply["output"] or {}
        text = (output.get("text") or "").strip()
        tool_names = {t["name"] for t in tools}

        content: list[TextBlock | ToolUseBlock] = []
        if text:
            content.append(TextBlock(type="text", text=text))

        for call in output.get("tool_calls") or []:
            name = call.get("name")
            if name not in tool_names:
                continue
            try:
                tool_input = json.loads(call.get("input_json") or "{}")
            except json.JSONDecodeError:
                tool_input = {}
            if not isinstance(tool_input, dict):
                tool_input = {}
            content.append(
                ToolUseBlock(
                    type="tool_use",
                    id=f"toolu_{uuid.uuid4().hex[:24]}",
                    name=name,
                    input=tool_input,
                )
            )

        has_tool_use = any(b.type == "tool_use" for b in content)
        if not content:
            content.append(TextBlock(type="text", text=""))

        usage = reply.get("usage") or {}
        return Message(
            id=f"msg_{uuid.uuid4().hex[:24]}",
            type="message",
            role="assistant",
            model=reply.get("model") or self.model or "claude-bridge",
            content=content,
            stop_reason="tool_use" if has_tool_use else "end_turn",
            stop_sequence=None,
            usage=Usage(
                input_tokens=int(usage.get("input", 0)),
                output_tokens=int(usage.get("output", 0)),
            ),
        )

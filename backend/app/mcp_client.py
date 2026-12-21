"""Official MCP Python SDK Streamable HTTP client for Twiggy Genie."""
import json
from contextlib import AsyncExitStack
from typing import Any, Dict, Optional

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


class MCPToolClient:
    """Authenticated MCP session reusable for the duration of an agent turn."""

    def __init__(
        self,
        token: str,
        mcp_url: Optional[str] = None,
        asgi_app: Any = None,
    ) -> None:
        self.token = token
        self.mcp_url = mcp_url or (
            "http://testserver/mcp" if asgi_app is not None else "http://127.0.0.1:8000/mcp"
        )
        self.asgi_app = asgi_app
        self._stack: Optional[AsyncExitStack] = None
        self._session: Optional[ClientSession] = None

    async def __aenter__(self) -> "MCPToolClient":
        stack = AsyncExitStack()
        await stack.__aenter__()
        try:
            client_kwargs: Dict[str, Any] = {
                "headers": {"Authorization": f"Bearer {self.token}"},
                "timeout": 15.0,
            }
            if self.asgi_app is not None:
                client_kwargs["transport"] = httpx.ASGITransport(app=self.asgi_app)

            http_client = await stack.enter_async_context(httpx.AsyncClient(**client_kwargs))
            read_stream, write_stream = await stack.enter_async_context(
                streamable_http_client(self.mcp_url, http_client=http_client)
            )
            session = await stack.enter_async_context(ClientSession(read_stream, write_stream))
            await session.initialize()
        except Exception:
            await stack.aclose()
            raise

        self._stack = stack
        self._session = session
        return self

    async def __aexit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> Optional[bool]:
        if self._stack is None:
            return None
        return await self._stack.__aexit__(exc_type, exc_value, traceback)

    async def call_tool(
        self,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if self._session is None:
            raise RuntimeError("MCPToolClient must be opened before calling tools")

        result = await self._session.call_tool(tool_name, arguments or {})
        text_parts = [
            content.text
            for content in (result.content or [])
            if getattr(content, "text", None)
        ]
        structured_content = getattr(
            result,
            "structuredContent",
            getattr(result, "structured_content", None),
        )
        parsed: Any = structured_content
        if parsed is None and text_parts:
            try:
                parsed = json.loads(text_parts[0])
            except json.JSONDecodeError:
                parsed = text_parts[0]

        is_error = bool(getattr(result, "isError", getattr(result, "is_error", False)))
        error = None
        if is_error:
            if isinstance(parsed, dict):
                error = parsed.get("error")
            if not error:
                error = text_parts[0] if text_parts else "MCP tool call failed"

        return {"isError": is_error, "result": parsed, "error": error}


async def call_mcp_tool(
    token: str,
    tool_name: str,
    arguments: Optional[Dict[str, Any]] = None,
    mcp_url: Optional[str] = None,
    asgi_app: Any = None,
) -> Dict[str, Any]:
    """Invoke an authenticated Twiggy Genie MCP tool via the official SDK."""
    async with MCPToolClient(token=token, mcp_url=mcp_url, asgi_app=asgi_app) as client:
        return await client.call_tool(tool_name, arguments)

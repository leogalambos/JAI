# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Bind transport-independent JAI tool callbacks to the pinned MCP SDK."""

from importlib.metadata import version

from .registry import governed_tool_contracts, tool_matrix

_SDK_VERSION = "2.3.0"


def create_server(service, credential, *, name="JAI", allow_governed=False, limiter=None):
    """Return a pinned MCP server using the canonical service and tool contracts.

    Args:
        service: Existing authenticated JAI tool service.
        credential: Callable returning the transport's server-owned credential.
        name: Protocol server label.
        allow_governed: Whether this transport can expose admitted governed jobs.
        limiter: Optional AnyIO capacity limiter for synchronous service calls.
    Raises:
        ValueError: SDK pin mismatch or governed jobs on an unsupported transport.
    """
    from anyio import to_thread
    from mcp.server.lowlevel import Server
    from mcp.shared.exceptions import MCPError
    from mcp_types import CallToolResult, ErrorData, ListToolsResult, Tool

    if version("mcp") != _SDK_VERSION:
        raise ValueError(f"MCP SDK {_SDK_VERSION} is required")
    schemas = {name: row["tool"]["inputSchema"] for name, row in tool_matrix()["operations"].items()
               if "tool" in row}
    if service.governed_configured:
        if not allow_governed:
            raise ValueError("governed execution requires a separately admitted connection")
        schemas.update({name: tool["inputSchema"] for name, tool in governed_tool_contracts().items()})

    async def list_tools(_context, params):
        if params is not None and params.cursor is not None:
            raise MCPError(ErrorData(code=-32602, message="INVALID_INPUT"))
        envelope = await to_thread.run_sync(service.list_tools, credential(), limiter=limiter)
        if envelope["status"] != "ok":
            raise MCPError(ErrorData(code=-32000, message=envelope["error"]["code"],
                                     data={"correlation_id": envelope["correlation_id"]}))
        return ListToolsResult(tools=[Tool.model_validate(tool) for tool in envelope["data"]["tools"]])

    async def call_tool(_context, params):
        envelope = await to_thread.run_sync(service.call_tool, credential(), params.name, params.arguments,
                                            limiter=limiter)
        return CallToolResult(content=[], structuredContent=envelope, isError=envelope["status"] != "ok")

    return Server(name, version="1", on_list_tools=list_tools, on_call_tool=call_tool,
                  get_tool_input_schema=schemas.get)

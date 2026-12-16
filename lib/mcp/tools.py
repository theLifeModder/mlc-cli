"""Translate tools from configured streamable HTTP servers into chat tools."""
import json
import re
from datetime import timedelta

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def discover(stack, endpoints):
    definitions = []
    routes = {}
    for name, url in endpoints.items():
        streams = await stack.enter_async_context(
            streamablehttp_client(url, timeout=15, sse_read_timeout=60))
        session = await stack.enter_async_context(ClientSession(
            streams[0], streams[1], read_timeout_seconds=timedelta(seconds=60)))
        await session.initialize()
        cursor = None
        while True:
            page = await session.list_tools(cursor=cursor)
            for tool in page.tools:
                public = re.sub(r"[^A-Za-z0-9_-]", "_", f"{name}_{tool.name}")[:64]
                if public in routes:
                    raise ValueError(f"Ambiguous tool name {public}")
                routes[public] = session, tool.name
                definitions.append({"type": "function", "function": {
                    "name": public, "description": tool.description or "",
                    "parameters": tool.inputSchema}})
            cursor = page.nextCursor
            if not cursor:
                break
    return definitions, routes


async def execute(call, routes):
    function = call["function"]
    if function["name"] not in routes:
        raise ValueError("Unknown tool requested by model")
    session, name = routes[function["name"]]
    args = function["arguments"]
    if isinstance(args, str):
        args = json.loads(args)
    if not isinstance(args, dict):
        raise ValueError("Invalid tool arguments")
    result = await session.call_tool(name, arguments=args)
    return {"role": "tool", "tool_call_id": call["id"],
            "content": result.model_dump_json(exclude_none=True)}

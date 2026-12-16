"""Authenticated, non-streaming chat endpoint next to a raw model endpoint."""
import asyncio
import json
import secrets
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, web

from tools import discover, execute


async def complete(plan, body, definitions, routes, allow):
    endpoint = f"http://127.0.0.1:{plan['port']}/v1/chat/completions"
    body["model"] = plan["model"]["source"]
    body["tools"] = definitions
    async with ClientSession(timeout=ClientTimeout(total=180)) as client:
        for step in range(5):
            async with client.post(endpoint, json=body, allow_redirects=False) as response:
                if response.status != 200:
                    return web.Response(status=response.status, body=await response.read(),
                                        content_type=response.content_type)
                answer = await response.json()
            message = answer["choices"][0]["message"]
            calls = message.get("tool_calls")
            if not calls or not allow:
                return web.json_response(answer)
            if step == 4 or len(calls) > 8:
                return web.json_response({"error": "Tool call limit reached"}, status=502)
            body["messages"].append(message)
            for call in calls:
                body["messages"].append(await execute(call, routes))


def application(plan, token):
    async def health(request):
        return web.json_response({"status": "ready"})

    async def handle(request):
        header = request.headers.get("Authorization", "")
        if not secrets.compare_digest(header.encode(), f"Bearer {token}".encode()):
            raise web.HTTPUnauthorized()
        if request.path == "/v1/models":
            return web.json_response({"object": "list", "data": [
                {"id": plan["model"]["source"], "object": "model"}]})
        if request.method == "POST":
            try:
                body = await request.json()
            except ValueError:
                raise web.HTTPBadRequest(text="Expected JSON")
            if not isinstance(body, dict) or not isinstance(body.get("messages"), list):
                raise web.HTTPBadRequest(text="Expected messages array")
            if body.get("stream"):
                raise web.HTTPBadRequest(text="Use stream=false for MCP chat")
        try:
            async with AsyncExitStack() as stack:
                definitions, routes = await discover(stack, plan["endpoints"])
                if request.path == "/tools":
                    return web.json_response(definitions)
                allow = request.headers.get("X-MLC-Allow-Tools") == "yes"
                return await complete(plan, body, definitions, routes, allow)
        except (asyncio.CancelledError, web.HTTPException):
            raise
        except Exception as exc:
            # Avoid returning endpoint credentials or response bodies to the client.
            print(f"MCP or inference request failed ({type(exc).__name__})", file=sys.stderr)
            return web.json_response({"error": "MCP or inference request failed"}, status=502)

    app = web.Application()
    app.router.add_get("/health", health)
    app.router.add_get("/tools", handle)
    app.router.add_get("/v1/models", handle)
    app.router.add_post("/v1/chat/completions", handle)
    return app


if __name__ == "__main__":
    path = Path(sys.argv[1])
    plan = json.loads(path.read_text(encoding="utf-8"))
    app = application(plan, path.with_suffix(".key").read_text(encoding="utf-8"))
    web.run_app(app, host="127.0.0.1", port=plan["chat_port"], print=None, access_log=None)

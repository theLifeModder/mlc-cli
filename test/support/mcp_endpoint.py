"""Minimal stateless Streamable HTTP MCP server for the gateway integration test."""
import json
from http.server import BaseHTTPRequestHandler


class Endpoint(BaseHTTPRequestHandler):
    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        method = payload["method"]
        if "id" not in payload:
            self.send_response(202)
            self.end_headers()
            return
        if method == "initialize":
            result = {"protocolVersion": payload["params"]["protocolVersion"],
                      "capabilities": {"tools": {}},
                      "serverInfo": {"name": "test", "version": "1"}}
        elif method == "tools/list":
            result = {"tools": [{"name": "double", "inputSchema": {
                "type": "object", "properties": {"x": {"type": "integer"}}}}]}
        elif method == "tools/call":
            self.server.calls += 1
            value = payload["params"]["arguments"]["x"] * 2
            result = {"content": [{"type": "text", "text": str(value)}]}
        else:
            self.send_error(400)
            return
        data = json.dumps({"jsonrpc": "2.0", "id": payload["id"], "result": result}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass

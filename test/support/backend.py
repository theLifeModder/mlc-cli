#!/usr/bin/env python3
"""Small real HTTP process standing in for a model engine in CLI tests."""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


class API(BaseHTTPRequestHandler):
    def reply(self, body):
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply({"status": "ok"})

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if request["messages"][-1]["role"] == "tool":
            message = {"role": "assistant", "content": request["messages"][-1]["content"]}
        else:
            function = request["tools"][0]["function"]
            call = {"id": "test", "type": "function",
                    "function": {"name": function["name"], "arguments": '{"x":7}'}}
            message = {"role": "assistant", "content": "", "tool_calls": [call]}
        self.reply({"choices": [{"message": message}]})

    def log_message(self, *args):
        pass


args = sys.argv[1:]
with open(os.environ["MLC_TEST_LOG"], "a") as out:
    out.write(json.dumps([os.getpid(), Path(sys.argv[0]).name, *args]) + "\n")
if args[0] in ("run", "pull"):
    sys.exit(0)
if args[0] == "serve":
    port = int(os.environ["OLLAMA_HOST"].split(":")[-1])
else:
    port = int(args[args.index("--port") + 1])
if os.getenv("MLC_TEST_BAD") == args[0]:
    sys.exit(17)
HTTPServer(("127.0.0.1", port), API).serve_forever()

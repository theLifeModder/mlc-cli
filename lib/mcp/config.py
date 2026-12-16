"""Session-private connection details for an MCP-aware chat endpoint."""
import json
import secrets
import sys
from pathlib import Path


def start_chat(session, plan, work):
    key = Path(work) / f"chat-{plan.chat_port}.key"
    config = key.with_suffix(".json")
    token = secrets.token_urlsafe(32)
    key.write_text(token, encoding="utf-8")
    key.chmod(0o600)
    config.write_text(json.dumps(plan.describe()), encoding="utf-8")
    config.chmod(0o600)
    if session.cache_only:
        return
    session.start(f"{plan.name} MCP", [sys.executable, Path(__file__).with_name("gateway.py"), config])
    session.wait_ready(plan.chat_port, "/health")
    print(f"{plan.name} MCP chat http://127.0.0.1:{plan.chat_port}/v1  Bearer key file {key}",
          flush=True)

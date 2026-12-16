"""Resolve a stored server into distinct model processes without starting anything."""
import os
import shlex
import socket
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Optional

from lib.models.descriptor import Model


def model_dir():
    return Path(os.getenv("MLC_MODEL_DIR", "~/.cache/mlc/models")).expanduser().resolve()


@dataclass
class Launch:
    name: str
    model: Model
    args: list
    endpoints: dict
    port: Optional[int] = None
    chat_port: Optional[int] = None

    def describe(self):
        return asdict(self)


def port_free(port):
    with socket.socket() as sock:
        # Match the servers' reuse semantics so a recently closed connection
        # in TIME_WAIT does not prevent a restart on the same saved port.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def default_port(store, backend):
    reserved = {int(row["port"]) for row in store.rows("launchers")}
    start = 11434 if backend == "ollama" else 8080
    for port in range(start, 65536):
        if port in reserved:
            continue
        try:
            if port_free(port):
                return port
        except PermissionError:
            # Configuration is possible in a shell without socket access.
            # A real launch checks availability again before spawning.
            return port
    raise ValueError("No available launcher ports")


def allocate(plans, check=True):
    reserved = set()
    for item in plans:
        port = item.model.port
        if port is not None:
            if port in reserved or (check and not port_free(port)):
                raise ValueError(f"Port {port} is already in use")
            item.port = port
            reserved.add(port)

    def free(start):
        for port in range(start, 65536):
            if port not in reserved and (not check or port_free(port)):
                reserved.add(port)
                return port
        raise ValueError("No available loopback ports")

    for item in plans:
        if not item.port:
            item.port = free(11434 if item.model.backend == "ollama" else 8080)
        if item.endpoints:
            item.chat_port = free(12000)


def effective(store, name, model, layers):
    key = "olargs" if model.backend == "ollama" else "llargs"
    column = key + "-id"
    selected = next((layer[column] for layer in layers if layer.get(column)), [])
    args = []
    for option_id in selected:
        for arg in store.get(key, option_id)["option_arg"]:
            args.extend(shlex.split(arg))
    reserved = {"--host", "--port", "-m", "--model", "-hf", "--hf-repo",
                "--model-url", "--mcp-servers-config", "--mcp-servers-json"}
    if any(token.partition("=")[0] in reserved for token in args):
        raise ValueError("Use launcher settings for the model, port and MCP configuration")
    endpoints = {}
    for layer in layers:
        if layer.get("mcp-id") or layer.get("mcpgrp-id"):
            ids = list(layer.get("mcp-id", []))
            for group in layer.get("mcpgrp-id", []):
                ids.extend(store.get("mcp-server-groups", group)["mcp-id"])
            endpoints = {key: store.get("mcp-servers", key)["url"] for key in ids}
            break
    return Launch(name, model, args, endpoints)


def build(store, name):
    server = store.get("servers", name)
    items = {}

    def include(key, parents):
        row = store.get("launchers", key)
        model = replace(Model.parse(row["launch-cmd"]), port=int(row["port"]))
        plan = effective(store, key, model, parents + [row])
        if key in items and items[key] != plan:
            raise ValueError(f"Conflicting overrides for launcher {key!r} in {name}")
        items[key] = plan

    for key in server["launcher-id"]:
        include(key, [server])
    for group in server["launchergrp-id"]:
        row = store.get("launcher-groups", group)
        for key in row["launcher-id"]:
            include(key, [server, row])
    result = list(items.values())
    for filename in server["modelfile"]:
        result.append(effective(store, filename, Model("llama-server", filename), [server]))
    if not result:
        raise ValueError(f"Server {name!r} has no models")
    return result

from urllib.parse import urlsplit

from src.cmds.common import identifier


def add(store, name, url):
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or
            parsed.port == 0 or any(char.isspace() for char in url)):
        raise ValueError("Expected an HTTP or HTTPS MCP endpoint")
    if store.find("mcp-server-groups", name):
        raise ValueError(f"{name} already identifies an MCP group")
    return store.save("mcp-servers", {"id": identifier(name), "url": url})

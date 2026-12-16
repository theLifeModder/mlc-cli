from src.cmds.common import checked, identifier, split, unique


def grp(store, name, members):
    if store.find("mcp-servers", name):
        raise ValueError(f"{name} already identifies an MCP endpoint")
    group = store.find("mcp-server-groups", name) or {"id": identifier(name), "mcp-id": []}
    group["mcp-id"] = unique(group["mcp-id"] + checked(store, "mcp-servers", split(members)))
    return store.save("mcp-server-groups", group, replace=True)

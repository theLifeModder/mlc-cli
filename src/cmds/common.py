"""Shared rules for the list and ID arguments of MLC commands."""
import shlex


def unique(values):
    return list(dict.fromkeys(values))


def split(values):
    parts = [part for value in values for part in value.split("::")]
    if any(not part.strip() for part in parts):
        raise ValueError("Empty item in a :: list")
    return unique(parts)


def identifier(value):
    if not value.strip() or "." in value or ":" in value or any(ord(c) < 32 for c in value):
        raise ValueError("IDs must be nonempty and cannot contain dots, colons or control characters")
    return value


def options(values):
    for value in values:
        if not shlex.split(value):
            raise ValueError("Empty backend option")
    return values


def checked(store, kind, values):
    for value in values:
        store.get(kind, value)
    return values


def configuration(store, largs, oargs, mcp, *, launcher=False):
    result = {"llargs-id": checked(store, "llargs", split(largs)),
              "olargs-id": checked(store, "olargs", split(oargs))}
    servers, groups = [], []
    for key in split(mcp):
        group = store.find("mcp-server-groups", key)
        if group and launcher:
            servers.extend(group["mcp-id"])
        elif group:
            groups.append(key)
        else:
            store.get("mcp-servers", key)
            servers.append(key)
    result["mcp-id"] = unique(servers)
    if not launcher:
        result["mcpgrp-id"] = groups
    return result


def apply_settings(row, settings):
    for field in ("llargs-id", "olargs-id"):
        if settings[field]:
            row[field] = settings[field]
    if settings["mcp-id"] or settings["mcpgrp-id"]:
        for field in ("mcp-id", "mcpgrp-id"):
            row[field] = settings[field]

"""Plain and machine-readable output for saved objects and lookup results."""
import json


def plain(value, depth=0):
    pad = "  " * depth
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, (list, dict)) and item:
                yield f"{pad}{key}"
                yield from plain(item, depth + 1)
            else:
                yield f"{pad}{key:<16} {item}"
    elif isinstance(value, list):
        for i, item in enumerate(value):
            if isinstance(item, dict) and i:
                yield ""
            if isinstance(item, (dict, list)):
                yield from plain(item, depth)
            else:
                yield f"{pad}- {item}"
    else:
        yield f"{pad}{value}"


def render(value, as_json=False):
    if as_json:
        return json.dumps(value, ensure_ascii=False, indent=2)
    return "\n".join(plain(value)) or "(empty)"

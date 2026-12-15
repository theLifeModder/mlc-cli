"""Encode and decode one fixed-order table, preserving spaces in values."""


class Layout:
    def __init__(self, config, table):
        self.sep = config.get("delimiter")
        if not isinstance(self.sep, str) or not self.sep or "\r" in self.sep or "\n" in self.sep:
            raise ValueError("Invalid field delimiter")
        self.fields = config["tables"][table]
        self.defaults = config.get("defaults", {}).get(table, {})
        self.header = config.get("headers", {}).get(table)
        if not isinstance(self.fields, dict) or self.fields.get("id") != "text":
            raise ValueError(f"{table} needs a text id")
        self.targets = {}
        for name, kind in self.fields.items():
            if kind in ("text", "list"):
                continue
            base, _, target = kind.partition(":")
            if base not in ("list", "ref") or target not in config["tables"]:
                raise ValueError(f"Invalid field type {kind!r} for {table}/{name}")
            self.targets[name] = target

    def text(self, value):
        if not isinstance(value, str) or self.sep in value or "\n" in value or "\r" in value:
            raise ValueError("Expected text without a field delimiter or line break")
        return value

    def pack(self, kind, value):
        if kind.startswith("list"):
            if not isinstance(value, list):
                raise ValueError("Expected a list")
            for item in value:
                if not self.text(item) or "::" in item or item.startswith(":") or item.endswith(":"):
                    raise ValueError("Ambiguous or empty list item")
            return ":" + "::".join(value) + ":"
        if kind.startswith("ref:") and isinstance(value, dict):
            if set(value) != {"$ref", "id"} or value["$ref"] != kind[4:]:
                raise ValueError("Incorrect reference target")
            value = value["id"]
        return self.text(value)

    def encode(self, obj):
        if not isinstance(obj, dict) or not obj.get("id"):
            raise ValueError("Expected a record with a nonempty string id")
        extra = obj.keys() - self.fields.keys()
        if extra:
            raise ValueError(f"Unknown fields: {sorted(extra)}")
        cells = []
        for name, kind in self.fields.items():
            default = self.defaults.get(name, [] if kind.startswith("list") else "")
            cells.append(self.pack(kind, obj.get(name, default)))
        line = self.sep.join(cells)
        if line.split(self.sep) != cells or line == self.header:
            raise ValueError("Ambiguous field boundary or reserved header")
        return line

    def decode(self, line):
        cells = line.rstrip("\r\n").split(self.sep)
        if len(cells) != len(self.fields):
            raise ValueError(f"Expected {len(self.fields)} fields, found {len(cells)}")
        obj = {}
        for (name, kind), cell in zip(self.fields.items(), cells):
            if kind.startswith("list"):
                if len(cell) < 2 or not cell.startswith(":") or not cell.endswith(":"):
                    raise ValueError(f"Malformed list in {name}")
                items = [] if cell == "::" else cell[1:-1].split("::")
                self.pack(kind, items)
                obj[name] = items
            elif kind.startswith("ref:") and cell:
                obj[name] = {"$ref": kind[4:], "id": cell}
            else:
                obj[name] = cell
        if not obj["id"]:
            raise ValueError("Empty id")
        return obj

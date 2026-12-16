"""Terminal-independent navigation and expandable object details."""
from dataclasses import dataclass
from textwrap import wrap


@dataclass(frozen=True)
class Row:
    label: str
    action: tuple = ()
    depth: int = 0


class Browser:
    def __init__(self, store):
        # Copy once so a user reading a long result never holds a storage lock.
        self.objects = {}
        self.links = {}
        with store.transaction():
            for kind in store.types:
                self.objects[kind] = {row["id"]: row for row in store.rows(kind)}
                for key, row in self.objects[kind].items():
                    self.links[kind, key] = list(store.links(kind, row))
        self.pages = [(("home",), "MLC", 0)]
        self.visited = set()
        self.expanded = set()
        self.cursor = 0

    @property
    def breadcrumb(self):
        return " / ".join(page[1] for page in self.pages)

    def back(self):
        if len(self.pages) > 1:
            self.cursor = self.pages.pop()[2]

    def activate(self, row):
        if not row.action:
            return
        self.visited.add(row.action)
        if row.action[0] == "expand":
            self.expanded.symmetric_difference_update({row.action})
        else:
            self.pages.append((row.action, row.label, self.cursor))
            self.cursor = 0

    def rows(self, width):
        page = self.pages[-1][0]
        view = page[0]
        if view == "home":
            return [Row("Objects", ("objects",))]
        if view == "objects":
            return [Row("All IDs", ("all",)), Row("By Type", ("types",))]
        if view == "types":
            return [Row(kind, ("type", kind)) for kind in self.objects]
        if view == "detail":
            return list(self.details(page[1], page[2], (), width))
        kinds = self.objects if view == "all" else [page[1]]
        entries = [(key, kind) for kind in kinds for key in self.objects[kind]]
        return [Row(f"{key}  /  {kind}" if view == "all" else key, ("detail", kind, key))
                for key, kind in sorted(entries)] or [Row("No saved objects here yet.")]

    def details(self, kind, key, trail, width):
        depth = len(trail)
        row = self.objects[kind].get(key)
        if not row:
            yield Row(f"Missing {kind} member {key}", depth=depth)
            return
        links = self.links[kind, key]
        for field, value in row.items():
            if field in {link[0] for link in links}:
                continue
            text = "  ·  ".join(value) if isinstance(value, list) else value
            for line in wrap(f"{field}   {text or '—'}", max(12, width - 10 - depth * 3),
                             subsequent_indent="  "):
                yield Row(line, depth=depth)
        if links:
            yield Row(":ITEMS:", depth=depth)
        for field, child, child_id in links:
            branch = trail + ((kind, key, field, child_id),)
            toggle = ("expand", branch)
            expanded = toggle in self.expanded
            label = f"{'−' if expanded else '+'}  {child_id}  /  {child}"
            yield Row(label, toggle, depth)
            if expanded:
                yield from self.details(child, child_id, branch, width)

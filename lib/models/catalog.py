"""Register one model per source, independent of launcher ports and options."""
import hashlib
import json
import re
import sys
from pathlib import Path

from lib.models.cache import local_path
from lib.models.descriptor import Model
from lib.models.metadata import gguf, ollama, publisher


def source_key(model):
    if model.backend == "ollama":
        return "ollama://" + model.source
    if model.hf:
        return "hf://" + model.source
    return model.source


def register(store, model, nickname=None):
    """Called inside a write transaction, without network or engine access."""
    source = source_key(model)
    rows = store.rows("models")
    for row in rows:
        if row["source"] == source:
            return row["id"]
    key = nickname
    if not key or any(row["id"] == key for row in rows):
        key = "model-" + hashlib.sha256(source.encode()).hexdigest()[:16]
    name = Path(model.source).name if model.backend == "llama-server" else model.source
    store.save("models", {"id": key, "name": name, "source": source})
    return key


def clean(value):
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", str(value))


def merge(row, fields):
    """Keep known information on partial reads and skip unrepresentable list items."""
    result = row.copy()
    for key, value in fields.items():
        if not value or key not in row or key in {"id", "source", "name"}:
            continue
        if key in ("strengths", "types"):
            items = value if isinstance(value, list) else [value]
            items = [clean(v).strip() for v in items if isinstance(v, str)]
            valid = [v for v in items if v and not v.startswith(":") and not v.endswith(":")
                     and not any(part in v for part in ("::", " <:_:> ", "\r", "\n"))]
            result[key] = list(dict.fromkeys(result[key] + valid))
        elif key == "technical-data":
            try:
                data = json.loads(row[key] or "{}")
            except ValueError:
                continue
            if isinstance(data, dict):
                result[key] = json.dumps({**data, **value}, ensure_ascii=False, indent=2)
        elif key in ("description", "run-requirements"):
            result[key] = clean(value)
        else:
            text = clean(value)
            if not any(part in text for part in (" <:_:> ", "\r", "\n")):
                result[key] = text
    return result


def inspect_files(model, prepared):
    if model.backend == "ollama":
        return ollama.local_info(model.source)
    if model.hf and not prepared:
        return {}
    return gguf.file_info(prepared or local_path(model.source))


def refresh(store, model, prepared=None, *, online=False):
    """Read metadata outside the lock. Missing publisher data is normal."""
    errors = (OSError, TypeError, ValueError, AttributeError, KeyError, IndexError,
              OverflowError, RecursionError)
    remote = {}
    if online:
        try:
            remote = publisher.lookup(model)
        except errors:
            # A changed page or unavailable API should not discard local data.
            pass
    try:
        fields = inspect_files(model, prepared)
    except errors:
        fields = {}
    if not fields and not remote:
        return
    try:
        with store.transaction(write=True):
            key = register(store, model)
            row = store.get("models", key)
            updated = merge(row, remote)
            if updated["description"]:
                fields.pop("description", None)
            if updated["size"] and not updated["size"].endswith(" bytes"):
                fields.pop("size", None)
            updated = merge(updated, fields)
            if updated != row:
                store.save("models", updated, replace=True)
    except errors as exc:
        print(f"MLC could not save model metadata for {model.source}: {exc}", file=sys.stderr)


def refresh_saved(store, action, row):
    if action == "llm add":
        refresh(store, Model.parse(row["launch-cmd"]), online=True)
    elif action == "llm srv":
        for path in row["modelfile"]:
            refresh(store, Model("llama-server", path), online=True)


def prepare_catalog(store, plans, sources):
    models = {source_key(p.model): p.model for p in plans}
    with store.transaction(write=True):
        for row in store.rows("launchers"):
            if row["model-id"]:
                continue
            try:
                model = Model.parse(row["launch-cmd"])
            except ValueError:
                continue
            if source_key(model) in models:
                row["model-id"] = register(store, model, row["id"])
                store.save("launchers", row, replace=True)
        known = {row["source"] for row in store.rows("models") if row["source-url"]}
    for source, model in models.items():
        # Retry incomplete remote records after an offline registration.
        online = source not in known and (model.hf or model.backend == "ollama")
        refresh(store, model, sources[model], online=online)

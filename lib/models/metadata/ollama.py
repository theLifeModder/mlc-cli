"""Inspect Ollama's local model descriptors without contacting a daemon."""
import json
import re

from lib.models.metadata.gguf import file_info
from lib.models.plan import model_dir


def reference(source):
    parts = source.split("/")
    if len(parts) == 1:
        parts.insert(0, "library")
    if len(parts) == 2:
        parts.insert(0, "ollama.com")
    if len(parts) != 3:
        return None
    host, namespace, name = parts
    name, _, tag = name.partition(":")
    parts = (host, namespace, name, tag or "latest")
    if not all(re.fullmatch(r"[\w-][\w.-]*", part) for part in parts):
        return None
    return parts


def local_info(source):
    parts = reference(source)
    if not parts:
        return {}
    base = model_dir() / "ollama"
    host, namespace, name, tag = parts
    hosts = ("ollama.com", "registry.ollama.ai") if host == "ollama.com" else (host,)
    paths = (base / version / domain / namespace / name / tag
             for version in ("manifests-v2", "manifests") for domain in hosts)
    path = next((p for p in paths if p.is_file()), None)
    if not path or path.stat().st_size > 2 ** 20:
        return {}
    manifest = json.loads(path.read_text(encoding="utf-8"))

    def blob(entry):
        digest = entry.get("digest", "")
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
            raise ValueError("Invalid blob digest")
        return base / "blobs" / digest.replace(":", "-")

    info = {}
    for layer in manifest.get("layers", []):
        if layer.get("mediaType") == "application/vnd.ollama.image.model":
            info = file_info(blob(layer))
            break
    config = blob(manifest.get("config", {}))
    if config.is_file() and config.stat().st_size <= 2 ** 20:
        data = json.loads(config.read_text(encoding="utf-8"))
        for source, target in (("model_format", "format"), ("model_family", "architecture"),
                               ("model_type", "parameters"), ("file_type", "quantization")):
            if data.get(source):
                info[target] = data[source]
        info.setdefault("technical-data", {})["ollama"] = data
    return info

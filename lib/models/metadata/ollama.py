"""Inspect Ollama manifests and public model listings without a daemon."""
import json
import re
from html.parser import HTMLParser

from lib.models.metadata.cards import extract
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


def metadata(source, fetch):
    parts = reference(source)
    if not parts or parts[0] not in ("ollama.com", "registry.ollama.ai"):
        return {}
    _, namespace, name, tag = parts
    page = f"https://ollama.com/{namespace}/{name}:{tag}"
    raw = fetch(page)
    if not raw:
        return {}
    parser = Listing()
    parser.feed(raw)
    fields = extract("".join(parser.markdown), {"description": parser.description})
    fields["source-url"] = page
    fields["download-url"] = f"https://registry.ollama.ai/v2/{namespace}/{name}/manifests/{tag}"
    try:
        manifest = json.loads(fetch(fields["download-url"]) or "{}")
        sizes = [layer["size"] for layer in manifest.get("layers", [])
                 if layer.get("mediaType") == "application/vnd.ollama.image.model"]
        if sizes and all(isinstance(size, int) for size in sizes):
            fields["size-bytes"] = str(sum(sizes))
    except (ValueError, AttributeError, KeyError, TypeError):
        pass  # The listing is still usable if the registry changes.
    fields["types"] = parser.types
    fields["strengths"].extend(parser.types)
    detail = {}
    labels = {"arch": "architecture", "parameters": "parameters",
              "quantization": "quantization", "context length": "context-length"}
    for label, value in zip(parser.details, parser.details[1:]):
        if label in labels:
            detail[label] = value
            fields[labels[label]] = value
        match = re.fullmatch(r"[0-9a-f]+\s*·\s*([\d.]+\s*[KMGT]?B)", label)
        if match:
            fields["size"] = match[1]
    if detail:
        fields["technical-data"] = {"ollama-listing": detail}
    return fields


class Listing(HTMLParser):
    def __init__(self):
        super().__init__()
        self.description = ""
        self.types = []
        self.details = []
        self.markdown = []
        self.editor = self.explorer = self.span = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name") == "description":
            self.description = attrs.get("content", "")
        if tag == "section" and attrs.get("id") == "file-explorer":
            self.explorer = True
        if tag == "textarea" and attrs.get("name") == "markdown":
            self.editor = True
        if tag == "span":
            self.span = True

    def handle_endtag(self, tag):
        if tag == "section":
            self.explorer = False
        if tag == "textarea":
            self.editor = False
        if tag == "span":
            self.span = False

    def handle_data(self, data):
        value = data.strip()
        if self.editor:
            self.markdown.append(data)
        elif self.explorer and value:
            self.details.append(value)
        elif self.span and value in {"tools", "thinking", "vision", "embedding", "embeddings",
                                    "completion", "insert", "audio", "image", "text"}:
            self.types.append(value)

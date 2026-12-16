"""Read public Hugging Face model data for the selected GGUF variant."""
import json
import re
from pathlib import Path
from urllib.parse import quote, urlencode

from lib.models.cache import select_gguf
from lib.models.metadata.cards import as_list, extract

HUB = "https://huggingface.co"
VARIANT = re.compile(r"(?:^|[.-])(I?Q\d[\w]*|BF16|F16|F32)(?=[.-])", re.I)


def family(filename):
    match = VARIANT.search(filename)
    return filename[:match.start()] if match else filename


def local_match(path, fetch):
    """Use just the filename stem for search. Require one unambiguous file match."""
    if not path.is_file() or path.suffix.lower() != ".gguf" or not path.stat().st_size:
        return None
    stem = re.split(r"[.-](?:I?Q\d|BF16|F16|F32)(?:[_.-]|$)", path.stem, 1, flags=re.I)[0]
    if len(stem) < 3:
        return None
    query = urlencode({"search": stem, "full": "true", "limit": 10})
    results = json.loads(fetch(f"{HUB}/api/models?{query}") or "[]")
    matches = [(repo["id"], entry["rfilename"]) for repo in results
               for entry in repo.get("siblings", [])
               if Path(entry["rfilename"]).name.casefold() == path.name.casefold()]
    return matches[0] if len(matches) == 1 else None


def metadata(model, fetch, path=None):
    local = path is not None
    if local:
        match = local_match(path, fetch)
        if not match:
            return {}
        repo, exact = match
        quant = ""
    else:
        repo, _, quant = model.source.removeprefix("hf.co/").partition(":")
    if not re.fullmatch(r"[\w-][\w.-]*/[\w-][\w.-]*", repo):
        return {}
    repo = quote(repo)
    info = json.loads(fetch(f"{HUB}/api/models/{repo}?blobs=true") or "{}")
    if not info:
        return {}
    files = {entry["rfilename"]: entry.get("size") for entry in info.get("siblings", [])}
    if local and files.get(exact) != path.stat().st_size:
        return {}
    try:
        selected = select_gguf(files, exact if local else quant)
    except ValueError:
        selected = []
    filename = selected[0] if selected else ""
    if local and filename != exact:
        return {}
    url = f"{HUB}/{repo}"
    card = info.get("cardData") or {}
    text = fetch(f"{url}/raw/main/README.md") if "README.md" in files else ""
    fields = extract(text, card, Path(filename).name)
    gguf = info.get("gguf") or {}
    config = info.get("config") or {}
    technical = {k: info[k] for k in ("id", "sha", "gguf", "safetensors", "library_name",
                                        "pipeline_tag") if info.get(k)}
    technical["config"] = {k: v for k, v in config.items() if k in (
        "model_type", "architectures", "max_position_embeddings", "torch_dtype", "quantization_config")}
    technical["files"] = {name: files[name] for name in selected}
    variants = [name for name in files if name.lower().endswith(".gguf")
                and "mmproj" not in name.lower()]
    # Hugging Face describes one representative GGUF per repository.
    # A repository can contain unrelated models with different dimensions.
    if len({family(name) for name in variants}) > 1 and not (
            filename and files[filename] and files[filename] == gguf.get("totalFileSize")):
        gguf = {}
    tags = [tag for tag in as_list(info.get("tags")) if isinstance(tag, str)
            and ":" not in tag and tag != "endpoints_compatible"]
    fields.update({
        "source-url": url,
        "types": (as_list(info.get("pipeline_tag")) + as_list(card.get("types"))
                  + as_list(card.get("tags")) + tags),
        "technical-data": {"huggingface": technical},
        "architecture": gguf.get("architecture") or config.get("model_type"),
        "parameters": gguf.get("total") or (info.get("safetensors") or {}).get("total"),
        "context-length": gguf.get("context_length") or config.get("max_position_embeddings"),
    })
    if filename:
        fields["download-url"] = f"{url}/resolve/main/{quote(filename)}"
        fields["format"] = "GGUF"
        variant = VARIANT.search(Path(filename).name)
        if variant:
            fields["quantization"] = variant[1]
        if all(isinstance(files[name], int) for name in selected):
            count = sum(files[name] for name in selected)
            fields["size-bytes"] = str(count)
            fields["size"] = fields["size"] or f"{count} bytes"
    return fields

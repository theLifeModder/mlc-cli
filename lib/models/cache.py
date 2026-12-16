"""Model preparation. Cache-only never starts an inference server."""
import os
import re
import subprocess
from pathlib import Path

from lib.models.plan import model_dir

BACKENDS = Path(__file__).resolve().parents[1] / "backends"


def select_gguf(files, quant):
    files = sorted(name for name in files if name.lower().endswith(".gguf")
                   and "mmproj" not in name.lower())
    preferred = [name for name in files if (quant or "Q4_K_M").lower() in name.lower()]
    if not preferred and (quant or not files):
        raise ValueError(f"No GGUF model matching {quant or 'the repository'}")
    first = (preferred or files)[0]
    match = re.fullmatch(r"(.+)-\d{5}-of-(\d{5})\.gguf", first)
    if match:
        prefix, count = match.groups()
        shards = [f"{prefix}-{n:05d}-of-{count}.gguf" for n in range(1, int(count)+1)]
        if not shards or not set(shards).issubset(files):
            raise ValueError(f"Incomplete GGUF shards for {prefix}")
        return shards
    return [first]


def download(source, directory):
    try:
        from huggingface_hub import HfApi, snapshot_download
    except ImportError as exc:
        raise RuntimeError("Install huggingface-hub for Hugging Face GGUF downloads") from exc
    repo, _, quant = source.partition(":")
    try:
        # Prefer an existing snapshot so a prepared server works offline.
        try:
            cached = Path(snapshot_download(repo, cache_dir=directory, local_files_only=True))
            local = [str(p.relative_to(cached)) for p in cached.rglob("*.gguf") if p.is_file()]
            return cached / select_gguf(local, quant)[0]
        except (OSError, ValueError):
            pass
        info = HfApi().model_info(repo)
        files = select_gguf([entry.rfilename for entry in info.siblings], quant)
        # Resolve main through the hub so it also records refs/main for offline reuse.
        snapshot = snapshot_download(repo, cache_dir=directory, allow_patterns=files)
        return Path(snapshot) / files[0]
    except Exception as exc:
        raise RuntimeError(f"Could not cache {source}: {exc}") from exc


def environment():
    return dict(os.environ, OLLAMA_MODELS=str(model_dir() / "ollama"),
                LLAMA_CACHE=str(model_dir() / "llama"))


def prepare(plans, cache_only):
    directory = model_dir()
    directory.mkdir(parents=True, exist_ok=True)
    sources = {}
    for plan in plans:
        model = plan.model
        if model in sources:
            continue
        if model.backend == "ollama":
            if cache_only:
                code = subprocess.call(["bash", BACKENDS / "ollama.sh", "cache", model.source],
                                       env=environment())
                if code:
                    raise RuntimeError("ollama pull failed. Cache-only requires an existing Ollama daemon")
            sources[model] = model.source
        else:
            if model.hf:
                path = download(model.source, directory / "huggingface")
            else:
                path = Path(model.source).expanduser()
                if not path.is_file() and not path.is_absolute():
                    path = directory / path
            if not path.is_file():
                raise ValueError(f"Model file unavailable: {path}")
            # Split GGUF models locate sibling shards by snapshot filename.
            sources[model] = str(path.absolute())
    return sources

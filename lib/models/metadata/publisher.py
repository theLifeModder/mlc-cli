"""Optional public catalog lookups. No model weights or credentials are sent."""
import os
from http.client import HTTPException
from urllib.request import Request, urlopen

from lib.models.cache import local_path
from lib.models.metadata import huggingface, ollama

MAX_BYTES = 2 ** 21


def fetch(url):
    request = Request(url, headers={"User-Agent": "MLC model metadata"})
    try:
        with urlopen(request, timeout=4) as response:
            raw = response.read(MAX_BYTES + 1)
            if len(raw) <= MAX_BYTES:
                return raw.decode("utf-8")
    except (OSError, HTTPException, UnicodeError):
        pass
    return ""


def lookup(model):
    if any(os.getenv(key, "").lower() in ("1", "yes", "true", "on")
           for key in ("MLC_METADATA_OFFLINE", "HF_HUB_OFFLINE")):
        return {}
    if model.hf:
        return huggingface.metadata(model, fetch)
    if model.backend == "ollama":
        return ollama.metadata(model.source, fetch)
    return huggingface.metadata(model, fetch, local_path(model.source))

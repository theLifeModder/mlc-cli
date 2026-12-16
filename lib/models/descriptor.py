"""Round-trip a fixed set of model launch descriptors. Never evaluate shell text."""
import re
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Model:
    backend: str
    source: str
    port: Optional[int] = None
    hf: bool = False

    def commands(self):
        if self.backend == "ollama":
            prefix = [f"OLLAMA_HOST=127.0.0.1:{self.port}"] if self.port else []
            return (shlex.join(prefix + ["ollama", "run", self.source]),
                    shlex.join(prefix + ["ollama", "show", self.source]))
        flag = "--hf-repo" if self.hf else "--model"
        port = ["--port", str(self.port)] if self.port else []
        command = ["llama-server", flag, self.source] + port
        info = ["hf", "models", "info", self.source.split(":")[0]] if self.hf else [
            "ls", "-lh", "--", self.source]
        return shlex.join(command), shlex.join(info)

    @classmethod
    def parse(cls, command):
        parts = shlex.split(command)
        port = None
        if parts and parts[0].startswith("OLLAMA_HOST=127.0.0.1:"):
            port = int(parts.pop(0).rsplit(":", 1)[1])
        if len(parts) == 3 and parts[:2] == ["ollama", "run"]:
            model = cls("ollama", parts[2], port, parts[2].startswith("hf.co/"))
        elif (len(parts) in (3, 5) and parts[0] == "llama-server"
              and parts[1] in ("-m", "--model", "-hf", "--hf-repo") and port is None):
            if len(parts) == 5:
                if parts[3] != "--port":
                    raise ValueError("Unexpected launcher parameters")
                port = int(parts[4])
            model = cls("llama-server", parts[2], port, parts[1] in ("-hf", "--hf-repo"))
        else:
            raise ValueError("Unrecognized launch-cmd, expected an MLC launcher")
        if not model.source or model.source.startswith("-") or (port is not None and not 1 <= port <= 65535):
            raise ValueError("Invalid model or port in launch-cmd")
        return model


def describe(source, llama, ollama, hf, owner, port):
    if llama and ollama:
        raise ValueError("Choose one backend")
    if owner and not hf:
        raise ValueError("--owner requires --hf")
    if not source.strip() or source.startswith("-"):
        raise ValueError("Expected a model name")
    if not llama and not ollama:
        ollama = bool(owner) if hf else not (source.lower().endswith(".gguf") or Path(source).is_file())
    backend = "ollama" if ollama else "llama-server"
    name = source
    repository = "no-repo"
    if hf:
        source = source.removeprefix("https://huggingface.co/").removeprefix("hf.co/")
        if "/" not in source and owner:
            source = f"{owner}/{source}"
        if not re.fullmatch(r"[\w.-]+/[\w.-]+(?::[\w.-]+)?", source):
            raise ValueError("Expected a Hugging Face OWNER/REPO[:QUANT]")
        namespace, name = source.split("/")
        if owner and namespace != owner:
            raise ValueError("--owner conflicts with the repository owner")
        owner = namespace
        repository = name.split(":")[0]
        if ollama:
            source = "hf.co/" + source
    elif not ollama:
        path = Path(source).expanduser()
        name = path.name
        # Bare names may refer to files in MLC_MODEL_DIR at launch time.
        if path.is_file() or "/" in source:
            source = str(path.resolve())
    model = Model(backend, source, port, hf)
    launch, info = model.commands()
    return {**({"port": str(port)} if port else {}),
            "launch-cmd": launch, "info-cmd": info, "model-name": name,
            "repository": repository, "owner": owner or "no-owner"}

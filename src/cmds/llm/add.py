from lib.models.catalog import register
from lib.models.descriptor import Model, describe
from lib.models.plan import default_port
from src.cmds.common import configuration, identifier


def add(store, name, model, llama, ollama, hf, owner, port, **settings):
    if store.find("launchers", name):
        raise ValueError(f"Duplicate launcher {name!r}")
    if store.find("launcher-groups", name):
        raise ValueError(f"{name} already identifies a launcher group")
    row = {"id": identifier(name), **describe(model, llama, ollama, hf, owner, port)}
    descriptor = Model.parse(row["launch-cmd"])
    if port is None:
        row["port"] = str(default_port(store, descriptor.backend))
    row.update(configuration(store, **settings, launcher=True))
    row["model-id"] = register(store, descriptor, name)
    return store.save("launchers", row)

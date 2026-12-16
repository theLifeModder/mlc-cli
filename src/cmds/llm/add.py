from lib.models.descriptor import describe
from src.cmds.common import configuration, identifier


def add(store, name, model, llama, ollama, hf, owner, port, **settings):
    if store.find("launcher-groups", name):
        raise ValueError(f"{name} already identifies a launcher group")
    row = {"id": identifier(name), **describe(model, llama, ollama, hf, owner, port)}
    row.update(configuration(store, **settings, launcher=True))
    return store.save("launchers", row)

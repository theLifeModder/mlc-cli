from pathlib import Path

from lib.models.catalog import register
from lib.models.descriptor import Model
from src.cmds.common import apply_settings, configuration, identifier, split


def srv(store, name, members, remove, **settings):
    row = store.find("servers", name)
    if remove:
        if row is None:
            raise ValueError(f"Unknown server {name!r}")
        if any(settings.values()):
            raise ValueError("Cannot change settings during --rm")
        for key in split(members):
            for field in ("launcher-id", "launchergrp-id"):
                if key in row[field]:
                    row[field].remove(key)
                    break
            else:
                raise ValueError(f"{key!r} is not a direct member of {name!r}")
    else:
        if row is None:
            row = {"id": identifier(name), "launcher-id": [], "launchergrp-id": [], "modelfile": []}
        for key in split(members):
            if store.find("launchers", key):
                field = "launcher-id"
            elif store.find("launcher-groups", key):
                field = "launchergrp-id"
            else:
                path = Path(key).expanduser()
                if not path.is_file():
                    raise ValueError(f"Expected a launcher, group or model file, got {key!r}")
                field, key = "modelfile", str(path.resolve())
            if key not in row[field]:
                row[field].append(key)
        apply_settings(row, configuration(store, **settings))
        for path in row["modelfile"]:
            register(store, Model("llama-server", path))
    return store.save("servers", row, replace=True)

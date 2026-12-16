from src.cmds.common import identifier, options, split


def arg(store, name, create, add, remove):
    matches = [kind for kind in ("llargs", "olargs") if store.find(kind, name)]
    if create:
        if matches:
            raise ValueError(f"Option set {name!r} already exists")
        kind = {"l": "llargs", "o": "olargs"}[create]
        row = {"id": identifier(name), "option_arg": []}
    else:
        if len(matches) != 1:
            raise ValueError(f"Expected one existing option set named {name!r}")
        kind = matches[0]
        row = store.get(kind, name)
    removing = split([remove]) if remove is not None else []
    for option in removing:
        if option not in row["option_arg"]:
            raise ValueError(f"Unknown option {option!r} in {name}")
        row["option_arg"].remove(option)
    if add is not None:
        row["option_arg"].extend(options(split([add])))
    return store.save(kind, row, replace=not create)

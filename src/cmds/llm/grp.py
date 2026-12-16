from src.cmds.common import apply_settings, checked, configuration, identifier, split, unique


def grp(store, name, members, create, **settings):
    if store.find("launchers", name):
        raise ValueError(f"{name} already identifies a launcher")
    if create:
        row = {"id": identifier(name), "launcher-id": []}
    else:
        row = store.get("launcher-groups", name)
    additions = checked(store, "launchers", split(members))
    row["launcher-id"] = unique(row["launcher-id"] + additions)
    apply_settings(row, configuration(store, **settings))
    return store.save("launcher-groups", row, replace=True)

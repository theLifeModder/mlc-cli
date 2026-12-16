"""Route a parsed command and bound the lifetime of its storage transaction."""
from dataclasses import dataclass

from lib.display.format import render
from lib.models.catalog import refresh_saved
from src.cmds.llm.arg import arg
from src.cmds.llm.add import add as llm_add
from src.cmds.llm.grp import grp as llm_grp
from src.cmds.llm.srv import srv
from src.cmds.llm.run import run
from src.cmds.mcp.add import add as mcp_add
from src.cmds.mcp.grp import grp as mcp_grp
from src.storage import Store


@dataclass(frozen=True)
class Request:
    action: str
    params: dict


WRITERS = {"llm arg": arg, "llm add": llm_add, "llm grp": llm_grp, "llm srv": srv,
            "mcp add": mcp_add, "mcp grp": mcp_grp}


def dispatch(request):
    action, params = request.action, request.params
    if action == "lscmds":
        return "\n".join(f"{name:<20} {desc}" for name, desc in params["commands"])
    store = Store()
    if action == "llm run":
        return run(store, **params)
    if action == "interactive":
        from lib.terminal.session import browse
        return browse(store)
    if action == "lookup":
        with store.transaction():
            value = store.lookup(params["query"], params["recursive"])
        return render(value, params["as_json"])
    with store.transaction(write=True):
        result = WRITERS[action](store, **params)
    if action in {"llm add", "llm srv"} and not params.get("remove"):
        refresh_saved(store, action, result)
    return render(result)

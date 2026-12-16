"""Command-line grammar only. Hand validated requests to the controller."""
import click

from src.controller import Request, dispatch
from src.storage import ROOT


def send(action, **params):
    try:
        message = dispatch(Request(action, params))
        if message is not None:
            click.echo(message)
    except (ValueError, OSError, RuntimeError) as exc:
        raise click.ClickException(str(exc)) from exc


@click.group()
@click.version_option(version=(ROOT / "doc/VERSION").read_text().strip(), prog_name="mlc")
def mlc():
    """Manage model launchers, MCP endpoints and local inference servers."""


@mlc.group()
def llm():
    """Configure and run local models."""


@mlc.group()
def mcp():
    """Manage HTTP MCP endpoints and groups."""


@mlc.command()
def lscmds():
    """List available commands and their purpose."""
    commands = [(f"{group.name} {name}", cmd.help)
                for group in (mlc, llm, mcp) for name, cmd in group.commands.items()
                if not isinstance(cmd, click.Group)]
    send("lscmds", commands=commands)


@mlc.command()
@click.option("-j", "--json", "as_json", is_flag=True)
@click.option("-r", "--recursive", is_flag=True)
@click.argument("query")
def lookup(query, as_json, recursive):
    """Look up objects.TYPE.ID, members or a field using dot notation."""
    send("lookup", query=query, as_json=as_json, recursive=recursive)


@mcp.command("add")
@click.argument("name")
@click.argument("url")
def mcp_add(name, url):
    """Register a named MCP endpoint."""
    send("mcp add", name=name, url=url)


@mcp.command("grp")
@click.argument("name")
@click.argument("members", nargs=-1, required=True)
def mcp_grp(name, members):
    """Create or extend a group with MCP IDs separated by ::."""
    send("mcp grp", name=name, members=members)


@llm.command(context_settings={"ignore_unknown_options": True})
@click.option("-c", "--create", type=click.Choice(["l", "o"]), help="l = llama-server, o = Ollama")
@click.option("-a", "--add", multiple=True, metavar="OPTIONS")
@click.option("-r", "--remove", multiple=True, metavar="OPTIONS")
@click.option("--id", "name")
@click.argument("items", nargs=-1, type=click.UNPROCESSED)
def arg(create, add, remove, name, items):
    """Create or edit an option set. Use [OPTIONS] ID or -a/-r OPTIONS --id ID."""
    if name is None and items:
        *items, name = items
    if not name or len(items) > 1 or len(add) > 1 or len(remove) > 1 or (items and (add or remove)):
        raise click.UsageError("Supply an ID and either one option string or one -a and/or -r")
    if not (create or items or add or remove):
        raise click.UsageError("Supply options to add or remove")
    send("llm arg", name=name, create=create, add=next(iter(add or items), None),
         remove=next(iter(remove), None))


def main(name):
    {"llm": llm, "mcp": mcp}.get(name, mlc)(prog_name=name)

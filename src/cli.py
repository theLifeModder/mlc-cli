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
@click.option("-i", "--interactive", is_flag=True, help="Browse objects in a full-screen terminal.")
@click.argument("query", required=False)
def lookup(query, as_json, recursive, interactive):
    """Look up objects.TYPE.ID, members or a field using dot notation."""
    if interactive:
        if query or recursive or as_json:
            raise click.UsageError("Use -i on its own")
        send("interactive")
    elif query:
        send("lookup", query=query, as_json=as_json, recursive=recursive)
    else:
        raise click.UsageError("Supply a dot query or -i")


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


class OptionSetCommand(click.Command):
    def parse_args(self, ctx, args):
        # A quoted backend string such as "-c 4096" is a single positional
        # operand, even when its first flag collides with our own short flags.
        normalized = []
        tokens = iter(args)
        for token in tokens:
            if token == "--":
                normalized.extend([token, *tokens])
                break
            if token in ("-a", "--add", "-r", "--remove", "-c", "--create", "--id"):
                normalized.append(token)
                value = next(tokens, None)
                if value is not None:
                    normalized.append(value)
            elif (token.startswith("-") and (" " in token or "::" in token)
                  and not token.startswith(("--add=", "--remove=", "--id="))):
                normalized.append("--literal=" + token)
            else:
                normalized.append(token)
        return super().parse_args(ctx, normalized)


@llm.command(cls=OptionSetCommand, context_settings={"ignore_unknown_options": True})
@click.option("--literal", multiple=True, hidden=True)
@click.option("-c", "--create", type=click.Choice(["l", "o"]), help="l = llama-server, o = Ollama")
@click.option("-a", "--add", multiple=True, metavar="OPTIONS")
@click.option("-r", "--remove", multiple=True, metavar="OPTIONS")
@click.option("--id", "name")
@click.argument("items", nargs=-1, type=click.UNPROCESSED)
def arg(create, add, remove, name, items, literal):
    """Create or edit an option set. Use [OPTIONS] ID or -a/-r OPTIONS --id ID."""
    if name is None and items:
        *items, name = items
    items = [*literal, *items]
    if not name or len(items) > 1 or len(add) > 1 or len(remove) > 1 or (items and (add or remove)):
        raise click.UsageError("Supply an ID and either one option string or one -a and/or -r")
    if not (create or items or add or remove):
        raise click.UsageError("Supply options to add or remove")
    send("llm arg", name=name, create=create, add=next(iter(add or items), None),
         remove=next(iter(remove), None))


def settings(function):
    """Consistent override options on launchers, groups and servers."""
    for short, long, help_text in [
        ("-l", "--largs", "llama-server option set IDs"),
        ("-o", "--oargs", "Ollama option set IDs"),
        ("-m", "--mcp", "MCP endpoint or group IDs"),
    ]:
        function = click.option(short, long, multiple=True, metavar="ID[::ID...]",
                                help=help_text)(function)
    return function


@llm.command("add")
@settings
@click.option("-p", "--port", type=click.IntRange(1, 65535))
@click.option("-H", "--hf", is_flag=True, help="Use a Hugging Face repository.")
@click.option("-u", "--owner", help="Hugging Face owner.")
@click.option("-L", "--llama", is_flag=True)
@click.option("-O", "--ollama", is_flag=True)
@click.argument("name")
@click.argument("model")
def llm_add(**params):
    """Register a model launcher for llama-server or Ollama."""
    send("llm add", **params)


@llm.command("grp")
@settings
@click.option("-c", "--create", is_flag=True, help="Create or replace the group.")
@click.argument("name")
@click.argument("members", nargs=-1, required=True)
def llm_grp(**params):
    """Group launcher IDs, preserving their individual settings."""
    send("llm grp", **params)


@llm.command("srv")
@settings
@click.option("--rm", "remove", is_flag=True, help="Remove member IDs. Put the server name last.")
@click.argument("items", nargs=-1, required=True, metavar="SERVER MEMBER...")
def llm_srv(items, remove, **params):
    """Build a server from launchers, groups or local model files."""
    if len(items) < 2:
        raise click.UsageError("Supply a server name and one or more members")
    if remove:
        *members, name = items
    else:
        name, *members = items
    send("llm srv", name=name, members=members, remove=remove, **params)


@llm.command("run")
@click.option("-c", "--cache-only", is_flag=True, help="Prepare the full launch and stop before backend execution.")
@click.option("--dry-run", is_flag=True, help="Show resolved settings without fetching or running.")
@click.argument("name")
def llm_run(**params):
    """Launch a saved server and supervise its models until stopped."""
    send("llm run", **params)


def main(name):
    {"llm": llm, "mcp": mcp}.get(name, mlc)(prog_name=name)

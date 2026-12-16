"""Upgrade the original nine-column launcher table under the database lock."""
import shlex


def command_port(command):
    """Import a legacy port only at write time. Commands are never executed."""
    try:
        args = shlex.split(command)
    except ValueError:
        return None
    if args and args[0].startswith("OLLAMA_HOST=127.0.0.1:"):
        return args[0].rsplit(":", 1)[-1]
    if len(args) == 5 and args[0] == "llama-server" and args[3] == "--port":
        return args[4]
    return None


def next_port(command, reserved):
    start = 11434 if command.startswith(("ollama ", "OLLAMA_HOST=")) else 8080
    for number in range(start, 65536):
        if str(number) not in reserved:
            return str(number)
    raise ValueError("No unassigned launcher ports")


def upgrade(db):
    table = "launchers.db"
    layout = db.layouts.get(table)
    if not layout or not layout.header or layout.fields.get("port") != "port":
        return
    path = db.open_table_path(table)
    if not path.exists():
        return
    with db.lock(True):
        if "models.db" in db.layouts:
            models = db.open_table_path("models.db")
            if not models.exists():
                models.touch(mode=0o600, exist_ok=True)
        with path.open(encoding="utf-8") as stream:
            first = next((line.rstrip("\r\n") for line in stream if line.strip()), "")
        old_header = layout.header.rsplit(layout.sep, 2)[0]
        if not first or (first != old_header and len(first.split(layout.sep)) != 9):
            return
        lines = path.read_text(encoding="utf-8").split("\n")
        records = []
        reserved = set()
        for index, line in enumerate(lines):
            if not line.strip() or (index == 0 and line == old_header):
                continue
            try:
                row = layout.decode(line + layout.sep * 2, legacy=True)
                port = command_port(row["launch-cmd"])
                if port:
                    reserved.add(port)
                records.append((index, row, port))
            except ValueError as exc:
                raise ValueError(f"{path}:{index + 1}: {exc}") from exc
        if lines[0] == old_header:
            lines[0] = layout.header
        for index, row, port in records:
            row["port"] = port or next_port(row["launch-cmd"], reserved)
            reserved.add(row["port"])
            lines[index] = layout.encode(row)
        db.replace_lines(path, lines)

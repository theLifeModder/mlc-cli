"""Linux memory pressure, including the current cgroup v2 hierarchy."""
from pathlib import Path

import psutil


def memory_usage(root=Path("/sys/fs/cgroup")):
    vm = psutil.virtual_memory()
    pressure = 100 * (1 - vm.available / vm.total)
    try:
        entry = next(line[3:] for line in Path("/proc/self/cgroup").read_text().splitlines()
                     if line.startswith("0::"))
    except (OSError, StopIteration):
        return pressure
    relative = Path(entry.lstrip("/"))
    group = root / relative if ".." not in relative.parts else root
    while True:
        try:
            maximum = (group / "memory.max").read_text().strip()
            if maximum != "max" and int(maximum) > 0:
                current = int((group / "memory.current").read_text())
                stats = dict(row.split() for row in (group / "memory.stat").read_text().splitlines())
                # Inactive file pages can be reclaimed under memory pressure.
                working = current - int(stats.get("inactive_file", 0))
                pressure = max(pressure, 100 * working / int(maximum))
        except (OSError, ValueError):
            pass
        if group == root:
            break
        group = group.parent
    return pressure

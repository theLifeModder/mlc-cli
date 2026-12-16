"""Memory guardrails and process-tree telemetry for one foreground session."""
import os
import sys
import time

import psutil

from lib.resources.platforms import memory_provider


def resident_mib(pids):
    seen = set()
    total = 0
    for pid in pids:
        try:
            process = psutil.Process(pid)
            family = [process] + process.children(recursive=True)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        for member in family:
            if member.pid in seen:
                continue
            seen.add(member.pid)
            try:
                total += member.memory_info().rss
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    return total / (1024 * 1024)


class Monitor:
    def __init__(self):
        self.memory = memory_provider()
        self.warn = int(os.getenv("MLC_MEMORY_WARN", "85"))
        self.stop = int(os.getenv("MLC_MEMORY_STOP", "95"))
        self.budget = int(os.getenv("MLC_MAX_RSS_MB", "0"))
        if not 0 < self.warn < self.stop <= 100 or self.budget < 0:
            raise ValueError("Require 0 < MLC_MEMORY_WARN < MLC_MEMORY_STOP <= 100 and nonnegative MLC_MAX_RSS_MB")
        psutil.cpu_percent()
        self.next_check = 0
        self.next_warning = 0

    def check(self, pids, *, force=False):
        now = time.monotonic()
        if not force and now < self.next_check:
            return
        self.next_check = now + 0.5
        pressure = self.memory()
        rss = resident_mib(pids)
        cpu = psutil.cpu_percent()
        stats = f"memory {pressure:.1f}%, session RSS {rss:.1f} MiB, CPU {cpu:.1f}%"
        if pressure >= self.stop or (self.budget and rss >= self.budget):
            raise RuntimeError(f"Stopping MLC session at memory limit ({stats})")
        if pressure >= self.warn or cpu >= 95 or (self.budget and rss >= self.budget * 0.85):
            if now >= self.next_warning:
                print(f"MLC resource warning ({stats})", file=sys.stderr, flush=True)
                self.next_warning = now + 30

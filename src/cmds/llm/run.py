"""Separate saved configuration resolution from long-running operations."""
import json

from lib.models.cache import prepare
from lib.models.plan import allocate, build, model_dir


def run(store, name, cache_only, dry_run):
    with store.transaction():
        plans = build(store, name)
    if not cache_only:
        allocate(plans, check=not dry_run)
    if dry_run:
        return json.dumps({"server": name, "directory": str(model_dir()),
                           "cache_only": cache_only, "models": [p.describe() for p in plans]},
                          indent=2)
    if not cache_only:
        from lib.backends.supervisor import check_backends, supervise
        check_backends(plans)
    sources = prepare(plans, cache_only)
    if cache_only:
        return "\n".join(f"Prepared {p.name}  {sources[p.model]}" for p in plans)
    supervise(plans, sources)

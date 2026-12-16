"""macOS memory pressure using the available (including reclaimable) page count."""
import psutil


def memory_usage():
    vm = psutil.virtual_memory()
    return 100 * (1 - vm.available / vm.total)

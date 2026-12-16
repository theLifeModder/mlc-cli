import platform


def memory_provider():
    system = platform.system()
    if system == "Linux":
        from lib.resources.linux import memory_usage
    elif system == "Darwin":
        from lib.resources.darwin import memory_usage
    else:
        raise RuntimeError(f"Unsupported system {system}. Use Linux, WSL or macOS.")
    return memory_usage

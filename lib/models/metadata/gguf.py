"""Read bounded GGUF metadata and skip tensor and tokenizer payloads."""
import math
import re
import struct
from pathlib import Path


# GGUF metadata type codes. Strings and arrays have variable size.
SCALARS = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f",
           7: "?", 10: "Q", 11: "q", 12: "d"}
FILE_TYPES = {0: "F32", 1: "F16", 2: "Q4_0", 3: "Q4_1", 7: "Q8_0",
              8: "Q5_0", 9: "Q5_1", 10: "Q2_K", 11: "Q3_K_S", 12: "Q3_K_M",
              13: "Q3_K_L", 14: "Q4_K_S", 15: "Q4_K_M", 16: "Q5_K_S",
              17: "Q5_K_M", 18: "Q6_K", 32: "BF16"}


def header(stream):
    if stream.read(4) != b"GGUF":
        return {}
    version = stream.read(4)
    endian = "<" if version[:1] in (b"\x02", b"\x03") else ">"

    def number(code):
        return struct.unpack(endian + code, stream.read(struct.calcsize(code)))[0]

    def length():
        size = number("Q")
        if size > 65536 or stream.tell() + size > 32 * 2 ** 20:
            raise ValueError("Large metadata entry")
        return size

    def string():
        return stream.read(length()).decode("utf-8")

    if struct.unpack(endian + "I", version)[0] not in (2, 3):
        return {}
    result = {"version": struct.unpack(endian + "I", version)[0]}
    try:
        tensors, entries = number("Q"), number("Q")
        for _ in range(min(entries, 2048)):
            key = string()
            kind = number("I")
            if kind == 8:
                value = string()
            elif kind == 9:
                element, count = number("I"), number("Q")
                if element == 8 and count <= 256:
                    value = [string() for _ in range(count)]
                elif element == 8 and count <= 500000:
                    for _ in range(count):
                        stream.seek(length(), 1)
                    continue
                elif element in SCALARS and count <= 500000:
                    stream.seek(struct.calcsize(SCALARS[element]) * count, 1)
                    continue
                else:
                    break
            elif kind in SCALARS:
                value = number(SCALARS[kind])
            else:
                break
            if key.startswith("general.") or key.endswith((".context_length", ".block_count",
                                                            ".embedding_length", ".attention.head_count")):
                result[key] = value
        else:
            # Count dimensions from tensor descriptors only. Payloads can be
            # many gigabytes and need never be opened by the catalog.
            if entries <= 2048 and 0 < tensors <= 32768:
                total = 0
                for _ in range(tensors):
                    string()
                    dimensions = number("I")
                    if not 1 <= dimensions <= 4:
                        return result
                    total += math.prod(number("Q") for _ in range(dimensions))
                    number("I")  # tensor encoding
                    number("Q")  # offset
                result["tensor_elements"] = total
    except (struct.error, ValueError):
        pass  # Partial and nonstandard headers can still contain useful fields.
    return result


def file_info(path):
    path = Path(path)
    if not path.is_file():
        return {}
    size = path.stat().st_size
    match = re.fullmatch(r"(.+)-\d{5}-of-(\d{5})\.gguf", path.name)
    if match:
        prefix, count = match.groups()
        names = {f"{prefix}-{i:05d}-of-{count}.gguf" for i in range(1, int(count) + 1)}
        sizes = [p.stat().st_size for p in path.parent.iterdir() if p.name in names and p.is_file()]
        if len(sizes) == len(names):
            size = sum(sizes)
    fields = {"size-bytes": str(size), "size": f"{size} bytes"}
    with path.open("rb") as stream:
        try:
            data = header(stream)
        except struct.error:
            data = {}
    if data:
        arch = data.get("general.architecture")
        fields.update({
            "format": "GGUF", "architecture": arch,
            "context-length": data.get(f"{arch}.context_length"),
            "parameters": data.get("general.parameter_count") or data.get("general.size_label")
                          or (None if match else data.get("tensor_elements")),
            "quantization": FILE_TYPES.get(data.get("general.file_type")) if isinstance(
                data.get("general.file_type"), int) else None,
            "description": data.get("general.description"), "types": data.get("general.tags"),
            "technical-data": {"gguf": data},
        })
    return fields

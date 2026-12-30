"""Parse independent newline-delimited readings, without executing payloads."""
from __future__ import annotations

import importlib.util
import json
import math
import re
from pathlib import Path
from collections.abc import Mapping, Callable

Number = int | float
Parser = Callable[[str], Mapping[str, Number] | None]
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
PAIR = re.compile(rf"([\w.\-]+)\s*[:=]\s*({NUMBER})(?=\s|[,;]|$)", re.UNICODE)
MAX_FIELDS = 64


def normalize(values: Mapping) -> dict[str, float]:
    """Only accept finite numerical values and printable, bounded names."""
    output = {}
    for key, value in values.items():
        name = str(key).strip()
        if not name or len(name) > 100 or not name.isprintable():
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        try:
            num = float(value)
        except (ValueError, OverflowError):
            continue
        if math.isfinite(num):
            output[name] = num
        if len(output) >= MAX_FIELDS:
            break
    return output


def flatten(value, prefix="", depth=0):
    if depth > 8:
        return
    if isinstance(value, dict):
        for key, child in value.items():
            yield from flatten(child, f"{prefix}.{key}" if prefix else key, depth + 1)
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from flatten(child, f"{prefix}.{i+1}" if prefix else f"ch{i+1}", depth + 1)
    elif prefix:
        yield prefix, value


def parse_builtin(line: str) -> dict[str, float]:
    line = line.strip()
    if not line:
        return {}
    if line.startswith(("{", "[")):
        try:
            obj = json.loads(line)
            return normalize(dict(flatten(obj)))
        except (ValueError, RecursionError):
            return {}
    pairs = list(PAIR.finditer(line))
    if pairs:
        # A line must consist entirely of pairs, not unrelated log text.
        remaining = PAIR.sub("", line)
        if not remaining.strip(" ,;\t"):
            return normalize({m[1]: float(m[2]) for m in pairs})
    fields = re.split(r"[,;\s]+", line)
    if len(fields) <= MAX_FIELDS and all(re.fullmatch(NUMBER, x) for x in fields):
        return normalize({("value" if len(fields) == 1 else f"ch{i+1}"): float(x) for i, x in enumerate(fields)})
    return {}


class AutoParser:
    def __init__(self):
        self.plugins: list[Parser] = []

    def load(self, path: Path | str):
        """Explicitly load a trusted user-selected Python parser."""
        path = Path(path).resolve()
        spec = importlib.util.spec_from_file_location(f"serialscope_plugin_{len(self.plugins)}", path)
        if spec is None or spec.loader is None:
            raise ValueError(f"Not a Python module: {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        parser = getattr(module, "parse", None)
        if not callable(parser):
            raise ValueError("Plugin must define parse(line).")
        self.plugins.append(parser)

    def parse(self, line: str) -> dict[str, float]:
        for parser in self.plugins:
            try:
                result = parser(line)
                if isinstance(result, Mapping):
                    normalized = normalize(result)
                    if normalized:
                        return normalized
            except Exception:
                # Plugin failures never interrupt serial acquisition.
                continue
        return parse_builtin(line)

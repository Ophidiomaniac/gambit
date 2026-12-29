"""Read the shared, editable curriculum catalogue."""
from functools import lru_cache
import json
from pathlib import Path


@lru_cache(maxsize=1)
def load_content():
    with Path(__file__).with_name("content.json").open(encoding="utf-8") as source:
        content = json.load(source)
    if content.get("schema_version") != 1:
        raise ValueError("Unsupported curriculum schema version")
    return content


CONTENT = load_content()


def frozen(value):
    """Restore immutable sequences used by the course APIs."""
    if isinstance(value, list):
        return tuple(frozen(item) for item in value)
    if isinstance(value, dict):
        return {key: frozen(item) for key, item in value.items()}
    return value

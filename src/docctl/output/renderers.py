"""JSON/text output renderers."""
import json
import sys
from typing import Any


def render_success(data: Any, extra: dict | None = None) -> None:
    result = {"ok": True, "data": data}
    if extra:
        result.update(extra)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def render_error(code: str, message: str, **kwargs) -> None:
    result = {"ok": False, "error": code, "message": message}
    result.update(kwargs)
    print(json.dumps(result, ensure_ascii=False, indent=2), file=sys.stderr)

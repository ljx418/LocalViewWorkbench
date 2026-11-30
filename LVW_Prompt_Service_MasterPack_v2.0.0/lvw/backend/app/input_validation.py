"""Shared CPU input guards using bundled canonical schemas, never client schemas."""
import json
import math
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from .errors import AppError


def finite_json(value) -> bool:
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, float) and not math.isfinite(item):
            return False
        if isinstance(item, dict):
            pending.extend(item.values())
        elif isinstance(item, (list, tuple)):
            pending.extend(item)
    return True


@lru_cache(maxsize=1)
def compile_validator():
    path = Path(__file__).resolve().parents[3] / "contracts/openapi.json"
    try:
        contract = json.loads(path.read_text(encoding="utf-8"))
        return Draft202012Validator({"$ref": "#/components/schemas/CompileRequest",
            "components": contract["components"]}, format_checker=FormatChecker())
    except (OSError, ValueError, KeyError) as error:
        raise AppError("CONTRACT_UNSUPPORTED", "本机编译合同不可用", status_code=503) from error


def validate_compile_input(value):
    # Internal composition may provide a PromptSpec instance. Preserve the
    # fields actually supplied; defaults cannot cure missing request fields.
    if isinstance(value, dict) and hasattr(value.get("spec"), "model_dump"):
        value = {**value, "spec": value["spec"].model_dump(mode="python", exclude_unset=True)}
    if not finite_json(value):
        raise AppError("INVALID_REQUEST", "编译请求不能包含非有限数字", status_code=422)
    error = next(compile_validator().iter_errors(value), None)
    if error is not None:
        raise AppError("INVALID_REQUEST", "编译请求不符合冻结合同", status_code=422,
                       details={"path": [str(x) for x in error.absolute_path]})
    return value

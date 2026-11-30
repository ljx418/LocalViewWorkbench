"""DTOs of the existing V1 CPU compile contract; canonical models stay strict."""
from typing import Literal
from pydantic import model_validator

from .models import PromptSpec, StrictModel
from .input_validation import validate_compile_input


class CompileRequest(StrictModel):
    @model_validator(mode="before")
    @classmethod
    def _canonical_input(cls, value):
        return validate_compile_input(value)

    spec: PromptSpec
    target: Literal["natural", "image", "edit", "motion"]
    rendering: Literal["natural", "sd_tags", "generic", "qwen", "h3"]


class CompileResult(StrictModel):
    text: str
    warnings: list[str]
    template_version: str

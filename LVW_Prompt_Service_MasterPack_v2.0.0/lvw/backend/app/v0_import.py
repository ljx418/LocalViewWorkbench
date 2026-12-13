"""Parse the frozen V0 JSON, retaining its bytes as unverified provenance."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from .errors import AppError
from .input_validation import finite_json
from .models import Domains, PromptSpec, Technical
from .workbench_models import EditorFields
from .body_limit import MAX_V0_IMPORT_FILE_BYTES


def _pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON key")
        value[key] = item
    return value


def parse_v0(raw: str):
    try:
        encoded = raw.encode("utf-8")
        if len(encoded) > MAX_V0_IMPORT_FILE_BYTES:
            raise ValueError("input limit")
        value = json.loads(raw, object_pairs_hook=_pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite")))
        if not finite_json(value):
            raise ValueError("nonfinite exponent or nested number")
        schema_path = Path(__file__).resolve().parents[3] / "contracts/v0-result.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        # The bundled schema only uses local definitions. Input supplies no
        # schemas or resolver; imported URLs and paths are inert text.
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        if next(validator.iter_errors(value), None) is not None:
            raise ValueError("V0Result contract")
    except (ValueError, TypeError, UnicodeError, RecursionError) as error:
        raise AppError("PACKAGE_INVALID", "旧JSON损坏、版本不支持或超出输入边界", status_code=422) from error
    except OSError as error:
        raise AppError("CONTRACT_UNSUPPORTED", "本机缺少V0导入规格", status_code=503) from error
    draft = value["draft"]
    editor = EditorFields(naturalZh=draft["natural_zh"], naturalEn=draft["natural_en"],
                          imagePrompt=draft["image_prompt"], videoPrompt=draft["video_prompt"],
                          negative=draft["negative"], tags=", ".join(draft["tags"]))
    if value["suggestion"] is not None:
        spec = PromptSpec.model_validate(value["suggestion"])
    else:
        spec = PromptSpec(schema_version="lvw.prompt/1", mode="realistic", domains=Domains(observation=[], inference=[],
            user_evidence=[], creative_intent=[], unknowns=[]), technical=Technical(
            duration_seconds=None, aspect_ratio="", fps_intent=None, camera_motion="",
            subject_action="", lighting="", composition="", style_notes="", beats=[]),
            locked_fields=[], text_zh="", text_en="", tags=[], negative="",
            template_id="v0-import", template_version="1")
    # Draft is the last human-editable V0 state. Its seventh field must not
    # disappear just because the present editor has six controls.
    creative = list(spec.domains.creative_intent)
    if draft["edit_instruction"] and draft["edit_instruction"] not in creative:
        creative.append(draft["edit_instruction"])
    domains = spec.domains.model_copy(update={"creative_intent": creative})
    spec = spec.model_copy(update={"domains": domains, "text_zh": editor.naturalZh,
        "text_en": editor.naturalEn, "negative": editor.negative, "tags": list(draft["tags"])})
    return spec, editor, hashlib.sha256(encoded).hexdigest()

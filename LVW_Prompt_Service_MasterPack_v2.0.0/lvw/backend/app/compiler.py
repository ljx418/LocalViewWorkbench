"""Deterministic CPU compilation: no model, translation, persistence or path input."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .compiler_models import CompileRequest, CompileResult
from .errors import AppError
from .input_validation import finite_json
from .models import PromptSpec


class PromptCompiler:
    COMPATIBLE = {"natural": {"natural"}, "image": {"natural", "sd_tags"},
                  "edit": {"generic"}, "motion": {"generic"}}

    def __init__(self, template_root: Path | None = None):
        # This argument belongs to application composition, never a request.
        self.template_root = template_root or Path(__file__).resolve().parents[3] / "templates"

    def export_revision(self, shots, revision_id: str, format: str):
        if format not in {"json", "txt"}:
            raise AppError("INVALID_REQUEST", "不支持的导出格式", status_code=422)
        revision = shots.get_revision(revision_id)
        if format == "json":
            return revision
        # A readable historical revision is not a fresh external request.
        # Its source metadata may predate the stricter compile contract.
        return self._render(revision.spec_snapshot, "natural", "natural").text

    def compile(self, request: CompileRequest) -> CompileResult:
        return self._render(request.spec, request.target, request.rendering)

    def _render(self, spec: PromptSpec, target: str, rendering: str) -> CompileResult:
        if not finite_json(spec.model_dump(mode="python")):
            raise AppError("INVALID_REQUEST", "规格包含非有限数字", status_code=422)
        if rendering in {"qwen", "h3"}:
            raise AppError("CONTRACT_UNSUPPORTED", "该目标的专用模型格式尚未验证，请使用通用格式",
                           status_code=422)
        if target not in self.COMPATIBLE or rendering not in self.COMPATIBLE[target]:
            raise AppError("INVALID_REQUEST", "目标与输出格式不兼容", status_code=422)
        # Only validated enums enter paths. spec.template_id is provenance,
        # never a filesystem name, and is not changed by compilation.
        templates = []
        try:
            for kind, identity in (("modes", spec.mode), ("targets", target)):
                data = (self.template_root / kind / (identity + ".json")).read_bytes()
                value = json.loads(data)
                if value["id"] != identity or not value["version"] or not value["rule"]:
                    raise ValueError("template identity")
                templates.append((data, value))
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise AppError("CONTRACT_UNSUPPORTED", "本机编译模板缺失或不兼容", status_code=503) from error
        mode, target_template = templates[0][1], templates[1][1]
        digest = hashlib.sha256(b"\0".join(x[0] for x in templates)).hexdigest()[:16]
        version = f"cpu/1:{spec.mode}@{mode['version']}:{target}@{target_template['version']}:{digest}"
        warnings = ["纯CPU整理现有信息，未执行翻译或事实核验。"]
        if not spec.text_zh.strip():
            warnings.append("中文描述未填写，未自动翻译。")
        if not spec.text_en.strip():
            warnings.append("英文描述未填写，未自动翻译。")
        if spec.locked_fields:
            warnings.append("锁定字段原值保持不变；编译仅生成文本副本。")
        sections: list[str] = []

        def section(label: str, values) -> None:
            filled = [str(x) for x in values if str(x).strip()]
            if filled:
                sections.append(label + "\n" + "\n".join(filled))

        if rendering == "sd_tags":
            # Preserve each original tag; embedded commas are escaped rather
            # than splitting a user's one tag into several unrelated tags.
            sections.append(", ".join(tag.replace("\\", "\\\\").replace(",", "\\,") for tag in spec.tags))
            if not spec.tags:
                warnings.append("没有已填写标签，未从自然语言虚构标签。")
        else:
            section("中文描述", [spec.text_zh])
            section("English description", [spec.text_en])
            section("观察记录（沿用输入声明，未经本次核验）", spec.domains.observation)
            section("推断（不作为已核实事实）", spec.domains.inference)
            section("用户提供的依据", [json.dumps(x, ensure_ascii=False, sort_keys=True)
                                      for x in spec.domains.user_evidence])
            section("创作意图（不是观察事实）", spec.domains.creative_intent)
            section("未知与待确认", spec.domains.unknowns)
            technical = spec.technical
            if target in {"natural", "image"}:
                section("已填写的视觉设计", [f"{name}：{value}" for name, value in (
                    ("构图", technical.composition), ("光线", technical.lighting),
                    ("风格", technical.style_notes), ("画幅", technical.aspect_ratio)) if value])
            if target == "edit":
                section("编辑规则", ["保持：已锁定字段及未提出变更的原始内容。",
                                     "改变：仅执行上面明确填写的创作意图；未填写则待用户补充。",
                                     "限制：不得将新增设定或推断冒充原始观察。"])
                if not spec.domains.creative_intent:
                    warnings.append("未填写编辑变更要求。")
            if target == "motion":
                section("已填写的动作/镜头意图（不是本次视频识别）", [
                    f"主体动作：{technical.subject_action}" if technical.subject_action else "",
                    f"相机：{technical.camera_motion}" if technical.camera_motion else "",
                    f"时长意图：{technical.duration_seconds}秒" if technical.duration_seconds is not None else "",
                    f"帧率意图：{technical.fps_intent}" if technical.fps_intent is not None else "",
                    *[f"节拍 {i + 1}：{beat}" for i, beat in enumerate(technical.beats)]])
                warnings.append("静图推演的运动属于创作；此编译不证明动作或物理运镜。")
            section("模式表达指引（创作规则，不补造事实）", [mode["rule"]])
            section("标签", spec.tags)
        section("负向提示（可空）", [spec.negative])
        return CompileResult(text="\n\n".join(sections), warnings=warnings,
                             template_version=version)

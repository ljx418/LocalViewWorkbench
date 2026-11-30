"""Read-only provenance of an actual Comfy preview; never starts a task.

The canonical Job and ModelRun are views of the SAME recorded execution.
They are not inserted into the legacy executor and do not claim GPU unload.
"""
from copy import deepcopy
import hashlib
import json
import re

from .errors import AppError
from .models import Domains, Job, ModelRun, PromptSpec, Technical
from .workbench_models import EditorFields, EngineExecution


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def project_source(previews, preview_id):
    record = previews.previews.get(preview_id)
    if record is None:
        return None
    media, _ = previews.media.get(record.media_id)
    identities = (record.media_sha256, record.input_copy_sha256, record.workflow_sha256,
                  record.submitted_graph_sha256)
    if (record.phase != "succeeded" or record.cancel_requested
            or record.submission_state != "identified" or not record.prompt_id
            or record.execution_state != "terminal" or record.cleanup_state != "released"
            or record.error is not None or not record.raw or not record.shots
            or not record.generation_config or media is None
            or media.sha256 != record.media_sha256
            or not all(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value)
                       for value in identities)):
        raise AppError("SOURCE_BINDING_INVALID", "该工作流来源尚未完成或缺少可核验身份；不能保存为模型采纳",
                       status_code=422)
    shots = deepcopy(record.shots)
    def joined(field):
        return "\n".join(shot.get(field, "") for shot in shots if shot.get(field))
    editor = EditorFields(naturalZh=joined("description"), naturalEn="",
                          imagePrompt=joined("positive_prompt"),
                          videoPrompt=joined("video_prompt") if record.workflow == "video" else "",
                          negative=joined("negative_prompt"), tags="")
    spec = PromptSpec(mode="documentary",
        domains=Domains(observation=[shot["description"] for shot in shots if shot.get("description")],
            inference=["模型未核实陈述：" + shot[field] for shot in shots
                       for field in ("camera_move", "subject_motion", "lighting", "style")
                       if shot.get(field)], user_evidence=[],
            creative_intent=[value for value in (editor.imagePrompt, editor.videoPrompt) if value],
            unknowns=["模型观察未经人工核实；稀疏采样不能证明完整动作、因果或物理运镜。",
                      "只有分析副本近似秒；没有正式源PTS或可核验的帧内容hash。",
                      "模型权重digest及共享模型卸载未由此次来源接口核实。"]),
        technical=Technical(duration_seconds=media.duration_seconds,
            aspect_ratio=f"{media.width}:{media.height}", fps_intent=None,
            camera_motion="", subject_action="", lighting="", composition="", style_notes="", beats=[]),
        locked_fields=[], text_zh=editor.naturalZh, text_en="", tags=[], negative=editor.negative,
        template_id="comfy-workflow", template_version=record.profile_id)
    execution = EngineExecution(preview_id=record.id, prompt_id=record.prompt_id,
        media_ref_id=record.media_id,
        media_sha256=record.media_sha256, input_copy_sha256=record.input_copy_sha256,
        workflow_sha256=record.workflow_sha256, submitted_graph_sha256=record.submitted_graph_sha256,
        profile_id=record.profile_id, generation_config=deepcopy(record.generation_config),
        shots=shots, workflow_reports=deepcopy(record.workflow_reports), editor=editor)
    run = ModelRun(id=record.id, job_id=record.id, attempt_id=record.prompt_id,
        model_tag=record.model, model_digest=None, status="succeeded", input_sha256=record.media_sha256,
        template_sha256=record.workflow_sha256, config_sha256=fingerprint(execution.generation_config),
        raw_response=record.raw, parsed_spec=spec, error_code=None, frames=[])
    job = Job(id=record.id, kind="analyze", status="succeeded", resource_state="released",
        attempt_id=record.prompt_id, cancel_epoch=0, progress_done=1, progress_total=1,
        result_ref=run.id, error_code=None)
    return run, job, execution

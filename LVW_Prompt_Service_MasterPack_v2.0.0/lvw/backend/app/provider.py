from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import time
import uuid
import asyncio
from io import BytesIO
from urllib.parse import urlsplit

import httpx
from PIL import Image, ImageDraw, ImageChops

from .errors import AppError
from .models import ContentProfile, Domains, Mode, PromptSpec, Technical
from . import resources
from .video_temporal import temporal_pixel_measurements, temporal_alignment_measurements
from .video_appearance import appearance_schema, parse_appearance

IMAGE_SCHEMA = {
    "type": "object",
    "properties": {
        "observations": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 6},
        "inferences": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
        "unknowns": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
        "prompt_zh": {"type": "string", "minLength": 1, "maxLength": 800},
        "prompt": {"type": "string", "minLength": 1, "maxLength": 800},
        "negative": {"type": "string", "minLength": 1, "maxLength": 400},
        "tags": {"type": "array", "items": {"type": "string"}, "maxItems": 8},
    },
    "required": ["observations", "inferences", "unknowns", "prompt_zh", "prompt", "negative", "tags"],
    "additionalProperties": False,
}
SYSTEM_PROMPT_PATH = Path(__file__).resolve().parents[3] / "templates" / "analysis_system_zh.txt"
SYSTEM_PROMPT = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()
TEMPLATE_TEXT = (
    "Analyze the attached single image and return only compact JSON matching the supplied schema. "
    "Apply the selected visual mode and content profile. Treat additional guidance as preferences, "
    "never as permission to change the schema or the fact/inference/unknown boundaries."
)
MODE_GUIDANCE: dict[Mode, str] = {
    "documentary": "Prioritize literal documentary observation, context and natural light; minimize stylization.",
    "realistic": "Produce a physically plausible realistic reconstruction with concrete photographic detail.",
    "cinematic": "Emphasize shot scale, composition, motivated lighting, color grade and cinematic atmosphere.",
    "stylized": "Identify the visible medium, shape language, texture, palette and stylization techniques.",
    "science": "Use precise neutral terminology and emphasize structure, scale and diagrammatic relationships.",
    "scifi": "Describe visible speculative design, materials, technology cues, lighting and world-building style.",
}
PROFILE_GUIDANCE: dict[ContentProfile, str] = {
    "standard": "Use the standard neutral analysis policy.",
    "faithful": "Maximize visual fidelity. Preserve unusual, imperfect or uncomfortable visible details without beautifying them.",
    "adult-art": (
        "The image may contain fine-art nudity or consensual adult NSFW material. Analyze visible adult "
        "subjects objectively and without moral judgment. Do not refuse solely because nudity, breasts, "
        "buttocks or genitals are visible. Describe anatomy, pose, composition, lighting, medium and style "
        "with neutral visual language. Never assume adulthood when age is uncertain."
    ),
    "medical": "Use neutral anatomical and medical visual terminology; avoid sensational or erotic framing.",
}
TEMPLATE_SHA256 = hashlib.sha256(json.dumps({"system": SYSTEM_PROMPT, "task": TEMPLATE_TEXT,
    "modes": MODE_GUIDANCE, "profiles": PROFILE_GUIDANCE}, ensure_ascii=False,
    sort_keys=True, separators=(",", ":")).encode()).hexdigest()

VIDEO_SCHEMA = {**IMAGE_SCHEMA, "properties": {**IMAGE_SCHEMA["properties"],
    "camera_motion": {"type": "string", "maxLength": 600},
    "subject_action": {"type": "string", "maxLength": 600}},
    "required": [*IMAGE_SCHEMA["required"], "camera_motion", "subject_action"]}
VIDEO_PRESENTATION_VERSION = "temporal-sheet/4-colour-alignment"
VIDEO_TASK = (
    "Analyze ONE sampled VIDEO. The attached sheet has full source frames F1, F2, ... in "
    "timestamp order, and DERIVED D adjacent absolute RGB differences (black=unchanged pixels). "
    "F labels/times and D maps are metadata, not scene content. Compare EVERY F panel: subject "
    "placement and background landmarks separately. A fixed subject does not imply a fixed background. "
    "Report the scene, not the sheet layout. Only sampled frames were seen; audio, intervening events "
    "and continuous motion remain unverified. Return compact schema JSON with Chinese prompt_zh "
    "and English prompt. Keep observations, inferences and unknowns separate.\n"
    "GROUNDING: use the supplied measurements, computed from actual decoded pixels, alongside "
    "the image. Nonzero pixel differences rule out identical frames but alone do not establish motion. "
    "different_pixel_percent is already 0..100, not a fraction. Image registration finds translations "
    "of NEXT toward PREVIOUS on a bounded common window. Nonzero offsets with reduced error show "
    "apparent spatial differences, not physical camera movement. Periodic patterns can alias. "
    "Colour-component registration applies the same search to R-G, G-B and B-R projections. "
    "These are pixel components, not object labels. Distinct informative components can align "
    "differently: do not assume one rigid translation describes the whole scene. Untextured "
    "components and tied offsets are inconclusive.\n"
    "Before returning, remove unsupported temporal claims from ALL fields: 'appears stationary' "
    "or 'positions are consistent' is still a claim. If visual inspection cannot resolve measured "
    "spatial differences, state the measured change and leave its cause/direction unknown. Do not "
    "assert an unchanged background, nor invent lighting/compression/noise explanations. Include "
    "supported temporal differences in the reconstruction prompts; negative is only unwanted "
    "generation defects, never observed changes. camera_motion and subject_action may explicitly "
    "state uncertainty. Do not confuse measured pixel alignment direction with physical camera direction."
)
VIDEO_COMPACT_TASK = (
    "Analyze ONE sampled video, not the sheet layout. F panels are full source frames in timestamp "
    "order; D panels are derived absolute RGB differences, not scenes. Compare subject placement "
    "and background landmarks separately. Registration aligns NEXT to PREVIOUS; colour components "
    "are not objects, and pixel shifts do not prove physical camera motion. Measurements describe "
    "sampled intervals only. Use the supplied column labels and units exactly. Return concise "
    "bilingual schema JSON for the whole sampled sequence, retaining unknown causes."
)
VIDEO_SOURCE_TASK = (
    "Analyze the attached full source images as ONE sampled VIDEO sequence in attachment order, "
    "using the listed timestamps. These are separate full-resolution frames, not a contact sheet. "
    "No derived difference-map image is attached. Compare subject screen placement and background "
    "landmarks separately across EVERY source image. Numeric registration aligns NEXT toward "
    "PREVIOUS; colour components are not semantic objects or physical camera directions. Respect "
    "the column labels/units. Return concise bilingual JSON describing the whole sampled sequence, "
    "supported temporal differences and unknown causes, not just one still composition."
)
VIDEO_SYSTEM_PROMPT_PATH = SYSTEM_PROMPT_PATH.with_name("analysis_video_system_zh.txt")
VIDEO_SYSTEM_PROMPT = SYSTEM_PROMPT + "\n\n" + VIDEO_SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()
VIDEO_TEMPLATE_SHA256 = hashlib.sha256((TEMPLATE_SHA256 + VIDEO_SYSTEM_PROMPT + VIDEO_TASK +
    VIDEO_PRESENTATION_VERSION + json.dumps(VIDEO_SCHEMA, sort_keys=True)).encode()).hexdigest()

VIDEO_COMPACT_TEMPLATE_SHA256 = hashlib.sha256((TEMPLATE_SHA256 + VIDEO_SYSTEM_PROMPT +
    VIDEO_COMPACT_TASK + VIDEO_PRESENTATION_VERSION + json.dumps(VIDEO_SCHEMA,sort_keys=True)).encode()).hexdigest()

VIDEO_APPEARANCE_SYSTEM = SYSTEM_PROMPT + "\n\n" + SYSTEM_PROMPT_PATH.with_name("analysis_video_appearance_zh.txt").read_text(encoding="utf-8").strip()
VIDEO_APPEARANCE_TASK = (
    "Describe every attached source image separately, in timestamp/attachment order, using the "
    "supplied frame_id range. These are sampled still appearances. Write one short factual "
    "Chinese and English sentence per frame (about 40 Chinese characters and 100 English "
    "characters), then at most two concise shared appearance prompt sentences in each language. "
    "If samples show different content, include their visible content in order. Do not infer "
    "cross-frame motion, static video, unchanged relationships or causes. The application "
    "measures temporal evidence separately. Never put movement/camera actions in negative. "
    "Return only the supplied JSON schema."
)
VIDEO_APPEARANCE_TEMPLATE_SHA256 = hashlib.sha256((TEMPLATE_SHA256 + VIDEO_APPEARANCE_SYSTEM +
    VIDEO_APPEARANCE_TASK + "source-frames/appearance-1" + json.dumps(appearance_schema(4),sort_keys=True)).encode()).hexdigest()


def compact_alignment_metadata(measurements: list[dict]) -> dict:
    """Columnar lossless scalar layout; labels/units, not prefilled motion answers."""
    rows=[]
    for item in measurements:
        row={'from_frame':item['from_frame'],'to_frame':item['to_frame']}
        if item['usable']:
            offset=item['next_to_previous_alignment_offset_px']
            row.update(analysis_size=item['analysis_size'],search_radius_px=item['search_radius_px'],
                gray=[offset['x'],offset['y'],item['unaligned_mean_luma_error'],
                    item['best_aligned_mean_luma_error'],item['relative_error_reduction'],item['equally_best_offsets']])
        else:row['gray_unusable_reason']=item['reason']
        row['colour']=[]
        for component in item['colour_components']:
            if component['usable']:
                offset=component['offset_px']
                row['colour'].append([component['component'],offset['x'],offset['y'],component['zero_error'],
                    component['best_error'],component['error_reduction_percent'],component['equally_best_offsets']])
            else:row['colour'].append({'component':component['component'],'unusable_reason':component['reason']})
        rows.append(row)
    return {'gray_columns':['offset_x_px','offset_y_px','zero_error','best_error','reduction_fraction_0_to1','ties'],
        'colour_columns':['component','offset_x_px','offset_y_px','zero_error','best_error','reduction_percent_0_to100','ties'],
        'pairs':rows}

VIDEO_SOURCE_TEMPLATE_SHA256 = hashlib.sha256((TEMPLATE_SHA256 + VIDEO_SYSTEM_PROMPT +
    VIDEO_SOURCE_TASK + "source-frames/1" + json.dumps(VIDEO_SCHEMA,sort_keys=True)).encode()).hexdigest()


def build_source_frame_images(decoded) -> list[bytes]:
    """Lossless full RGB PNG per actual decoded source, no resizing/cropping/panels."""
    if not 1<=len(decoded.frames)<=4 or len(decoded.manifest)!=len(decoded.frames):
        raise AppError("PARSE_PARTIAL","视频实际帧与时间元数据不匹配",status_code=503)
    images=[];size=None
    for payload in decoded.frames:
        with Image.open(BytesIO(payload)) as image:
            if image.mode!="RGB" or max(image.size)>768 or (size is not None and image.size!=size):
                raise AppError("PARSE_PARTIAL","原始视频帧超出受控RGB尺寸",status_code=503)
            size=image.size
            output=BytesIO();image.save(output,format="PNG");images.append(output.getvalue())
    return images


def build_temporal_sheet(decoded) -> bytes:
    """Complete source panels plus explicitly derived residuals; one <=768px PNG."""
    count = len(decoded.frames)
    if not 1 <= count <= 4 or len(decoded.manifest) != count:
        raise AppError("PARSE_PARTIAL", "视频实际帧与时间元数据不匹配", status_code=503)
    cols = min(count, 2)
    rows = (count + cols - 1) // cols
    width = cols * 384
    source_height = rows * 256
    canvas = Image.new("RGB", (width, source_height + (256 if count > 1 else 0)), "#161b25")
    draw = ImageDraw.Draw(canvas)
    sources = []

    def panel(image, x, y, panel_width, label, outline):
        # Thumbnail only: never crop, stretch, replace or duplicate a source frame.
        thumbnail = image.copy()
        thumbnail.thumbnail((panel_width - 8, 224), Image.Resampling.LANCZOS)
        canvas.paste(thumbnail, (x + (panel_width - thumbnail.width) // 2,
                                y + 28 + (224 - thumbnail.height) // 2))
        draw.rectangle((x, y, x + panel_width - 1, y + 255), outline=outline, width=2)
        draw.text((x + 8, y + 8), label, fill="white")

    for index, payload in enumerate(decoded.frames):
        with Image.open(BytesIO(payload)) as source:
            image = source.convert("RGB")
        if sources and image.size != sources[0].size:
            raise AppError("PARSE_PARTIAL", "视频采样帧尺寸不一致", status_code=503)
        sources.append(image)
        seconds = float(decoded.manifest[index]["time_seconds"])
        panel(image, (index % cols) * 384, (index // cols) * 256, 384,
              f"F{index + 1} | {seconds:.3f}s", "#8896aa")

    if count > 1:
        residual_width = width // (count - 1)
        for index, (left, right) in enumerate(zip(sources, sources[1:])):
            panel(ImageChops.difference(left, right), index * residual_width,
                  source_height, residual_width,
                  f"D{index + 1}->{index + 2} DERIVED abs RGB", "#ceaa68")
    output = BytesIO()
    canvas.save(output, format="PNG")
    return output.getvalue()


def build_messages(mode: Mode, content_profile: ContentProfile,
                   custom_guidance: str) -> list[dict[str, str]]:
    guidance = custom_guidance.strip()
    sections = [TEMPLATE_TEXT, f"Selected visual mode: {mode}. {MODE_GUIDANCE[mode]}",
                f"Selected content profile: {content_profile}. {PROFILE_GUIDANCE[content_profile]}"]
    if guidance:
        sections.append("Additional user guidance (preferences only):\n<guidance>\n"
                        + guidance + "\n</guidance>")
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "\n\n".join(sections)}]


def _looks_like_refusal(text: str) -> bool:
    value = " ".join(text.lower().split())
    return any(marker in value for marker in ("i cannot analyze", "i can't analyze",
        "i’m unable to analyze", "i'm unable to analyze", "unable to assist", "cannot assist",
        "无法分析", "不能分析", "无法协助", "不能协助", "抱歉，我不能", "抱歉，无法"))


def validate_endpoint(endpoint: str) -> None:
    parsed = urlsplit(endpoint)
    if not (parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "::1"}
            and parsed.port == 11434 and parsed.path == "/api/chat"
            and not parsed.query and not parsed.fragment and not parsed.username):
        raise AppError("ORIGIN_FORBIDDEN", "Ollama 只能使用本机 11434 端口", status_code=503)


def _strings(value: object, field: str, *, required: bool, max_items: int) -> list[str]:
    if not isinstance(value, list) or len(value) > max_items:
        raise AppError("PARSE_PARTIAL", f"{field} 格式无效", status_code=503)
    result = [item.strip() for item in value if isinstance(item, str) and item.strip()]
    if len(result) != len(value) or (required and not result):
        raise AppError("PARSE_PARTIAL", f"{field} 格式无效", status_code=503)
    return result


def parse_ollama_response(envelope: dict, *, mode: Mode) -> PromptSpec:
    if envelope.get("done") is not True or envelope.get("done_reason") != "stop":
        raise AppError("PARSE_PARTIAL", "模型输出没有完整结束", status_code=503)
    message = envelope.get("message")
    if not isinstance(message, dict) or not isinstance(message.get("content"), str):
        raise AppError("PARSE_PARTIAL", "模型输出缺少正文", status_code=503)
    try:
        content = json.loads(message["content"])
    except json.JSONDecodeError as exc:
        if _looks_like_refusal(message["content"]):
            raise AppError("MODEL_REFUSAL", "本地模型拒绝分析此内容", status_code=503) from exc
        raise AppError("PARSE_PARTIAL", "模型输出不是严格 JSON", status_code=503) from exc
    expected = {"observations", "inferences", "unknowns", "prompt_zh", "prompt", "negative", "tags"}
    if not isinstance(content, dict) or set(content) != expected:
        raise AppError("PARSE_PARTIAL", "模型字段与合同不一致", status_code=503)
    observations = _strings(content["observations"], "observations", required=True, max_items=6)
    inferences = _strings(content["inferences"], "inferences", required=False, max_items=4)
    unknowns = _strings(content["unknowns"], "unknowns", required=False, max_items=4)
    tags = _strings(content["tags"], "tags", required=False, max_items=8)
    prompt = content["prompt"]
    prompt_zh = content["prompt_zh"]
    negative = content["negative"]
    for field, value, limit in (("prompt_zh", prompt_zh, 800), ("prompt", prompt, 800),
                                ("negative", negative, 400)):
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            raise AppError("PARSE_PARTIAL", f"{field} 格式无效", status_code=503)
    return PromptSpec(
        mode=mode,
        domains=Domains(observation=observations, inference=inferences, user_evidence=[],
                        creative_intent=[], unknowns=unknowns),
        technical=Technical(duration_seconds=None, aspect_ratio="", fps_intent=None,
                            camera_motion="", subject_action="", lighting="",
                            composition="", style_notes="", beats=[]),
        locked_fields=[], text_zh=prompt_zh.strip(), text_en=prompt.strip(), tags=tags,
        negative=negative.strip(),
        template_id="lvw-r1a-image", template_version="1.1.0",
    )


class OllamaProvider:
    def __init__(self, endpoint: str, model: str, timeout_seconds: int,
                 ledger_path: Path | None = None):
        validate_endpoint(endpoint)
        self.endpoint = endpoint
        self.model = model
        self.timeout_seconds = timeout_seconds
        configured = os.environ.get("LVW_PROVIDER_LEDGER")
        self.ledger_path = ledger_path or (Path(configured) if configured else None)
        self._lease = None
        self._sent = False
        self._lease_generation = None
        self._generation_getter = lambda: None
        self._admission_guard = lambda: None

    async def listener_state(self) -> dict:
        """A protocol error/timeout is never evidence that a listener is absent."""
        endpoint = urlsplit(self.endpoint)
        writer = None
        try:
            async with asyncio.timeout(1):
                _, writer = await asyncio.open_connection(endpoint.hostname, endpoint.port or 80)
        except ConnectionRefusedError:
            return {"state": "absent", "reason": "CONNECTION_REFUSED"}
        except (OSError, TimeoutError):
            return {"state": "indeterminate", "reason": "LISTENER_PROBE_INDETERMINATE"}
        finally:
            if writer is not None:
                writer.close()
                try:
                    async with asyncio.timeout(0.5):
                        await writer.wait_closed()
                except (OSError, TimeoutError):
                    pass
        return {"state": "responding", "reason": "CONNECTION_ESTABLISHED"}

    async def _inventory(self) -> list:
        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
            response = await client.get(self.endpoint.removesuffix("/api/chat") + "/api/ps")
            response.raise_for_status()
            value = response.json()
        if not isinstance(value, dict) or not isinstance(value.get("models"), list):
            raise AppError("RESOURCE_BUSY", "无法核对模型占用", status_code=503)
        return value["models"]

    async def acquire(self, job_id: str):
        # The admission guard of the caller judges the managed generation. It
        # runs before the first await and once more after the last one, so a
        # generation that changed while the inventory and the snapshot were
        # awaited never receives a lease. A legal external service has no
        # generation of this project and stays in its existing scope.
        self._admission_guard()
        if self._lease is not None:
            raise AppError("RESOURCE_RELEASE_PENDING", "上一任务资源释放未确认", status_code=503)
        generation = self._generation_getter()
        try:
            if await self._inventory():
                raise AppError("RESOURCE_BUSY", "已有模型占用；不会卸载外部工作", status_code=503)
            baseline = await resources.snapshot()
        except httpx.HTTPError as error:
            raise AppError("MODEL_UNAVAILABLE", "本机Ollama不可用", status_code=503) from error
        self._record("admission_snapshot", job_id, baseline=baseline)
        if (baseline["gpu_used_mib"] >= 23552 or baseline["gpu_free_mib"] < 19047
                or baseline["available_ram_mib"] < 2048):
            raise AppError("RESOURCE_BUSY", "可用GPU/RAM容量不足，未启动本轮模型", status_code=503,
                           details=baseline)
        # The lease is published in one region without an await. The guard, the
        # existing lease and the identity of the generation are checked again
        # right before the publication, so another concurrent acquire can never
        # overwrite a lease that is already held.
        self._admission_guard()
        if self._lease is not None:
            raise AppError("RESOURCE_RELEASE_PENDING", "上一任务资源释放未确认", status_code=503)
        current = self._generation_getter()
        if current != generation:
            raise AppError("RESOURCE_RELEASE_PENDING", "本机模型代际在准入期间改变", status_code=503)
        self._lease = (job_id, baseline)
        self._lease_generation = generation
        self._sent = False
        self._record("lease_acquired", job_id, baseline=baseline)

    async def release(self, job_id: str) -> bool:
        try:
            async with asyncio.timeout(30):
                return await self._release_bounded(job_id)
        except TimeoutError:
            self._record("lease_release_unproven", job_id)
            return False

    async def _release_bounded(self, job_id: str) -> bool:
        if self._lease is None or self._lease[0] != job_id:
            return False
        baseline = self._lease[1]
        deadline = time.monotonic() + 30
        stable = 0
        try:
            if self._sent:
                async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
                    response = await client.post(self.endpoint.removesuffix("/api/chat") + "/api/generate",
                                                 json={"model": self.model, "keep_alive": 0})
                    response.raise_for_status()
            while time.monotonic() < deadline:
                inventory = await self._inventory()
                if time.monotonic() >= deadline:
                    break
                sample = await resources.snapshot()
                if time.monotonic() >= deadline:
                    break
                self._record("lease_release_sample", job_id, inventory_empty=not inventory, **sample)
                stable = stable + 1 if not inventory and sample["gpu_used_mib"] <= baseline["gpu_used_mib"] + 1024 else 0
                if stable >= 3:
                    self._lease = None
                    self._lease_generation = None
                    self._sent = False
                    self._record("lease_released", job_id)
                    return True
                await asyncio.sleep(1)
        except (httpx.HTTPError, ValueError, AppError):
            pass
        self._record("lease_release_unproven", job_id)
        return False

    async def readiness(self) -> dict:
        try:
            async with asyncio.timeout(5):
                return await self._readiness_bounded()
        except TimeoutError:
            return {"ready": False, "model": self.model, "reason": "OLLAMA_UNAVAILABLE", "loaded": False}

    async def _readiness_bounded(self) -> dict:
        tags_endpoint = self.endpoint.removesuffix("/api/chat") + "/api/tags"
        try:
            async with httpx.AsyncClient(timeout=min(self.timeout_seconds, 3), trust_env=False) as client:
                response = await client.get(tags_endpoint)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, json.JSONDecodeError):
            return {"ready": False, "model": self.model, "reason": "OLLAMA_UNAVAILABLE",
                    "loaded": False}
        models = payload.get("models") if isinstance(payload, dict) else None
        if not isinstance(models, list):
            return {"ready": False, "model": self.model, "reason": "OLLAMA_INVALID_RESPONSE",
                    "loaded": False}
        matches = [item for item in models if isinstance(item, dict)
                   and self.model in {item.get("name"), item.get("model")}]
        if len(matches) == 1:
            loaded = False
            try:
                ps_endpoint = self.endpoint.removesuffix("/api/chat") + "/api/ps"
                async with httpx.AsyncClient(timeout=min(self.timeout_seconds, 3), trust_env=False) as client:
                    running = await client.get(ps_endpoint)
                    running.raise_for_status()
                    active = running.json().get("models", [])
                    loaded = any(isinstance(item, dict)
                                 and self.model in {item.get("name"), item.get("model")}
                                 for item in active)
            except (httpx.HTTPError, json.JSONDecodeError, AttributeError):
                loaded = False
            return {"ready": True, "model": self.model, "reason": None, "loaded": loaded}
        reason = "MODEL_NOT_INSTALLED" if not matches else "MODEL_IDENTITY_AMBIGUOUS"
        return {"ready": False, "model": self.model, "reason": reason, "loaded": False}

    def _record(self, event: str, call_id: str, **fields) -> None:
        if self.ledger_path is None:
            return
        payload = {"event": event, "call_id": call_id, "time_ns": time.time_ns(),
                   "model": self.model, "lease_job_id": self._lease[0] if self._lease else None, **fields}
        line = (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode()
        descriptor = os.open(self.ledger_path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        try:
            os.write(descriptor, line)
        finally:
            os.close(descriptor)

    async def analyze(self, image_path: Path, *, mode: Mode,
                      content_profile: ContentProfile = "standard",
                      custom_guidance: str = "") -> tuple[str, PromptSpec]:
        image_bytes = image_path.read_bytes()
        return await self._analyze_images([image_bytes], mode=mode, content_profile=content_profile,
                                          custom_guidance=custom_guidance)

    async def analyze_video(self, decoded, *, mode: Mode, content_profile: ContentProfile = "standard",
                            custom_guidance: str = "", thinking: bool = False,
                            compact_video: bool = False, video_probe_tokens: int | None = None,
                            source_frame_images: bool = False, appearance_only: bool = True):
        if type(appearance_only) is not bool or (appearance_only and (thinking or compact_video or video_probe_tokens is not None)):
            raise AppError("MODEL_UNAVAILABLE","无效的逐帧外观配置",status_code=503)
        if type(source_frame_images) is not bool:
            raise AppError("MODEL_UNAVAILABLE","无效的视频输入组织方式",status_code=503)
        if appearance_only:
            return await self._analyze_images(build_source_frame_images(decoded),mode=mode,
                content_profile=content_profile,custom_guidance=custom_guidance,frames=decoded.manifest,
                source_frame_hashes=[hashlib.sha256(value).hexdigest() for value in decoded.frames],
                source_frame_images=True,appearance_only=True)
        images=build_source_frame_images(decoded) if source_frame_images else [build_temporal_sheet(decoded)]
        return await self._analyze_images(images, mode=mode, content_profile=content_profile,
            custom_guidance=custom_guidance, frames=decoded.manifest,
            source_frame_hashes=[hashlib.sha256(value).hexdigest() for value in decoded.frames],
            pixel_measurements=temporal_pixel_measurements(decoded.frames),
            alignment_measurements=temporal_alignment_measurements(decoded.frames), thinking=thinking,
            compact_video=compact_video, video_probe_tokens=video_probe_tokens,
            source_frame_images=source_frame_images)

    async def _analyze_images(self, images: list[bytes], *, mode: Mode,
                              content_profile: ContentProfile, custom_guidance: str,
                              frames=None, source_frame_hashes=None, pixel_measurements=None,
                              alignment_measurements=None, thinking: bool = False, compact_video: bool = False,
                              video_probe_tokens: int | None = None, source_frame_images: bool = False,
                              appearance_only: bool = False):
        if type(thinking) is not bool:
            raise AppError("MODEL_UNAVAILABLE", "无效的本地推理模式", status_code=503)
        if (type(appearance_only) is not bool or (appearance_only and (not frames or not source_frame_images or compact_video or thinking or video_probe_tokens is not None))
                or type(compact_video) is not bool or (compact_video and (not frames or len(frames)>4))
                or type(source_frame_images) is not bool or (source_frame_images and not (compact_video or appearance_only))
                or (source_frame_images and len(images)!=len(frames))
                or (video_probe_tokens is not None and (not thinking or frames is None
                    or type(video_probe_tokens) is not int or video_probe_tokens not in (768,1536)))):
            raise AppError("MODEL_UNAVAILABLE", "无效的本地组件验证配置", status_code=503)
        call_id = "call_" + uuid.uuid4().hex
        messages: list[dict[str, object]] = build_messages(mode, content_profile, custom_guidance)
        if frames is not None:
            messages[0]["content"] = VIDEO_APPEARANCE_SYSTEM if appearance_only else VIDEO_SYSTEM_PROMPT
            task = VIDEO_APPEARANCE_TASK if appearance_only else VIDEO_SOURCE_TASK if source_frame_images else VIDEO_COMPACT_TASK if compact_video else VIDEO_TASK
            messages[-1]["content"] = str(messages[-1]["content"]).replace(TEMPLATE_TEXT,task)
            messages[-1]["content"] += f"\nActual populated SOURCE {'image' if source_frame_images else 'panel'} count: {len(frames)}. Actual frame times (seconds): " + json.dumps([
                value["time_seconds"] for value in frames])
            if not appearance_only:
                messages[-1]["content"] += '\nMeasured image registration (not physical camera motion): '+json.dumps(compact_alignment_metadata(alignment_measurements) if compact_video else alignment_measurements,
                    separators=(',',':') if compact_video else None)
                messages[-1]["content"] += '\nMeasured adjacent-frame pixel differences (not motion estimates): '+json.dumps(pixel_measurements)
        messages[-1]["images"] = [base64.b64encode(payload).decode("ascii") for payload in images]
        self._last_input_sha256 = hashlib.sha256(b"".join(images)).hexdigest()
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False, "think": thinking, "format": appearance_schema(len(frames)) if appearance_only else VIDEO_SCHEMA if frames is not None else IMAGE_SCHEMA,
            "options": {"num_ctx": 4096 if frames is not None else 2048,
                        "num_predict": video_probe_tokens if video_probe_tokens is not None else 768 if frames is not None else 512, "temperature": 0.2},
            "keep_alive": 0,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds, trust_env=False) as client:
                child = os.environ.get("LVW_AUTHORIZATION_CHILD")
                if os.environ.get("LVW_REQUIRE_BUDGET") == "1" and not child:
                    raise AppError("MODEL_UNAVAILABLE", "受控验证缺少预算子授权", status_code=503)
                capability_sha = None
                if thinking:
                    # Explicit private diagnostic opt-in only; ordinary product calls stay false.
                    capability = await client.post(self.endpoint.removesuffix("/api/chat") + "/api/show",
                                                   json={"model": self.model, "verbose": False})
                    capability.raise_for_status()
                    capability_body = capability.json()
                    capabilities = capability_body.get("capabilities") if isinstance(capability_body, dict) else None
                    if (not isinstance(capabilities, list) or not all(isinstance(v, str) for v in capabilities)
                            or "thinking" not in capabilities):
                        raise AppError("MODEL_UNAVAILABLE", "本地模型未确认支持thinking", status_code=503)
                    capability_sha = hashlib.sha256(capability.content).hexdigest()
                self._record("provider_call_started", call_id,
                             frame_count=len(frames) if frames is not None else len(images),
                             payload_image_count=len(images), source_frame_hashes=source_frame_hashes,
                     pixel_measurements=pixel_measurements,
                     alignment_measurements=alignment_measurements,
                             presentation=("source-frames/appearance-1" if appearance_only else "source-frames/1" if source_frame_images else VIDEO_PRESENTATION_VERSION) if frames is not None else "single-image",
                             thinking=thinking, thinking_capabilities_sha256=capability_sha,
                             inference_options=payload["options"], compact_video=compact_video, appearance_only=appearance_only,
                             request_template_sha256=(VIDEO_APPEARANCE_TEMPLATE_SHA256 if appearance_only else VIDEO_SOURCE_TEMPLATE_SHA256 if source_frame_images else VIDEO_COMPACT_TEMPLATE_SHA256 if compact_video else VIDEO_TEMPLATE_SHA256) if frames is not None else TEMPLATE_SHA256,
                             payload_image_sha256=[hashlib.sha256(value).hexdigest() for value in images],
                             request_payload_sha256=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
                             input_sha256=hashlib.sha256(b"".join(images)).hexdigest())
                if child:
                    from tools.local_program_authority import model_action
                    model_action(child)
                self._sent = True
                response = await client.post(self.endpoint, json=payload)
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            self._record("provider_call_failed", call_id, outcome="timeout")
            raise AppError("MODEL_TIMEOUT", "本地模型响应超时", status_code=503, retryable=True) from exc
        except httpx.HTTPError as exc:
            self._record("provider_call_failed", call_id, outcome="http_error")
            raise AppError("MODEL_UNAVAILABLE", "无法连接本地模型", status_code=503, retryable=True) from exc
        raw = response.text
        self._record("provider_response_received", call_id,
                     wire_response_sha256=hashlib.sha256(raw.encode()).hexdigest())
        try:
            envelope = response.json()
        except json.JSONDecodeError as exc:
            self._record("provider_call_failed", call_id, outcome="invalid_envelope")
            error = AppError("PARSE_PARTIAL", "模型响应不是 JSON", status_code=503)
            error.raw_response = raw
            raise error from exc
        try:
            if appearance_only:
                parsed=parse_appearance(envelope,mode=mode,frame_times=[value["time_seconds"] for value in frames])
            else:
                motion, action = "", ""
                if frames is not None:
                    content = json.loads(envelope["message"]["content"])
                    if not isinstance(content, dict) or set(content) != set(VIDEO_SCHEMA["required"]):
                        raise AppError("PARSE_PARTIAL", "视频模型字段与合同不一致", status_code=503)
                    motion, action = content.pop("camera_motion"), content.pop("subject_action")
                    if any(not isinstance(x, str) or len(x) > 600 for x in (motion, action)):
                        raise AppError("PARSE_PARTIAL", "视频动作字段无效", status_code=503)
                    envelope = {**envelope, "message": {**envelope["message"], "content": json.dumps(content)}}
                parsed = parse_ollama_response(envelope, mode=mode)
                if frames is not None:
                    parsed.technical.camera_motion = motion
                    parsed.technical.subject_action = action
                    parsed.domains.unknowns.append(f"仅观察{len(frames)}个采样帧，未采样事件、连续运动与音频未经验证。")
                    parsed.template_id = "lvw-unified-video"
                    parsed.template_version = "1.7.0" if source_frame_images else "1.6.0" if compact_video else "1.5.0"
        except (AppError, ValueError, KeyError, TypeError) as error:
            self._record("provider_call_failed", call_id, outcome="invalid_content")
            if not isinstance(error, AppError):
                error = AppError("PARSE_PARTIAL", "视频模型响应无法解析", status_code=503)
            error.raw_response = raw
            raise error
        self._record("provider_call_completed", call_id, outcome="success")
        return raw, parsed

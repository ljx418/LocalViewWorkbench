"""Per-shot vision understanding via the NATIVE ComfyUI VLM text encoder.

This reuses the exact calling path of ComfyUI's core "Generate Text" node
(comfy_extras/nodes_textgen.py :: TextGenerateV2):

    tokens = clip.tokenize(prompt, videos=[frames], system_prompt=..., ...)
    ids    = clip.generate(tokens, max_length=..., temperature=..., ...)
    text   = clip.decode(ids)

The loaded CLIP *is* the vision-language model (Qwen-VL / JoyImage / Gemma / ...
via CLIPLoader). No separate clip_vision tower, no external API, no JoyCaption.
Each shot's frames are passed as a video batch so the model sees motion, and it
returns a structured reverse-engineering record + a ready-to-use video prompt.
"""
from __future__ import annotations

import json
import math
import re
import string

# The production-method label set used by rea-video.
LABELS = ["live_action", "ai_video", "avatar", "cg_3d", "code_render", "screen_capture",
          "still_motion", "static_hold", "anim_2d", "stop_motion", "film_footage"]

SYSTEM_EN = """You are a video reverse-engineering analyst. You are shown the frames of ONE shot from a video, in chronological order. Describe ONLY what is actually visible and moving; do not invent people, objects, text or actions that are not there.

Return STRICT JSON (no markdown fences, no commentary) with exactly these keys:
{
  "description": "2-4 sentences: subject(s) and appearance, setting, lighting, colour, style, and what happens across the shot",
  "made_of": "one of: live_action, ai_video, avatar, cg_3d, code_render, screen_capture, still_motion, static_hold, anim_2d, stop_motion, film_footage",
  "made_of_reason": "one short sentence of visual evidence for that judgement",
  "shot_size": "one of: extreme_close_up, close_up, medium, wide, extreme_wide, top_down, pov",
  "camera_move": "what the camera does: static / pan left / pan right / tilt / push in / pull out / track / handheld / orbit, with speed",
  "subject_motion": "what moves in the frame and how",
  "lighting": "short lighting description",
  "style": "short visual style / grade description",
  "video_prompt": "a single ready-to-use text-to-video prompt: one continuous paragraph, present-progressive verbs, chronological, objective and observable, weaving in shot size + camera move + viewpoint + lighting + style. No headings, no timestamps, no 'the scene opens'. This prompt must let a video model recreate THIS shot."
}
Judge made_of from visual evidence: real camera footage = live_action; smooth dreamlike / melted details = ai_video; fixed talking presenter = avatar; shaded 3D surfaces = cg_3d; flat vector / text / UI motion graphics = code_render; app or desktop interface = screen_capture; a single photo with pan/zoom = still_motion; a frozen card = static_hold. If unsure, pick the closest and lower your confidence in made_of_reason."""

SYSTEM_ZH = """你是视频逆向拆解分析师。你会看到某个视频【一个镜头】的按时间顺序排列的画面帧。只描述真实可见、真实在运动的内容；不要虚构不存在的人物、物体、文字或动作。

只返回严格 JSON（不要 markdown 代码块、不要多余说明），键如下：
{
  "description": "2-4 句：主体及外观、场景、灯光、色彩、风格，以及镜头中发生的变化",
  "made_of": "取值之一: live_action, ai_video, avatar, cg_3d, code_render, screen_capture, still_motion, static_hold, anim_2d, stop_motion, film_footage",
  "made_of_reason": "一句视觉证据说明该判断",
  "shot_size": "取值之一: extreme_close_up, close_up, medium, wide, extreme_wide, top_down, pov",
  "camera_move": "相机运动: 固定 / 左摇 / 右摇 / 俯仰 / 推近 / 拉远 / 跟移 / 手持 / 环绕，含速度",
  "subject_motion": "画面中什么在动、如何动",
  "lighting": "简短灯光描述",
  "style": "简短视觉风格/调色描述",
  "video_prompt": "一段可直接使用的文生视频提示词：单段连续文字、现在进行时、按时间顺序、客观可观察，自然融入景别+运镜+视角+灯光+风格。不要标题、不要时间戳、不要'画面开始'。该提示词须能让视频模型复刻此镜头。"
}
依据视觉证据判断 made_of：真实相机拍摄=live_action；平滑梦幻/细节融化=ai_video；固定口播主播=avatar；有光影的 3D 表面=cg_3d；扁平矢量/文字/UI 动效=code_render；应用或桌面界面=screen_capture；单张照片推拉=still_motion；定格卡片=static_hold。不确定时选最接近者并在 made_of_reason 中降低把握。"""

USER_TMPL = ("Shot duration: {duration:.2f}s. Measured global camera: {camera} "
             "(pan {pan:.0f}px/s, zoom {zoom:+.1f}%/s). Analyse these frames and return the JSON.")

# The only placeholders an optional user prompt template may use. There is no
# eval, no import and no file access here: the values are the ones this
# function already computed and the format spec is applied to them by the
# standard formatter.
PROMPT_PLACEHOLDERS = ("duration", "camera", "pan", "zoom")

# The modes of the reader input of the node.
#
# "legacy" is the default and keeps the behaviour of the node before this
# change: the frames of a shot go to the model as one video batch and the
# model applies its own video sampling. "timestamped_images" sends the very
# frames that the caller sampled as an ordered image sequence and writes the
# time of every frame into the prompt. The new mode never samples again and
# never copies a frame of a short shot.
READER_INPUT_MODES = ("legacy", "timestamped_images", "minimax_native_video")


# The control markers of the chat and the vision tokens. A prompt that
# carries one of them can change the way the encoder builds its text, so the
# new mode refuses them instead of hoping that the template is used.
CONTROL_MARKERS = ("<|im_start|>", "<|im_end|>", "<|im_sep|>", "<|endoftext|>",
                   "<|vision_start|>", "<|vision_end|>", "<|image_pad|>",
                   "<|video_pad|>", "<|object_ref_start|>", "<|fim_prefix|>",
                   "<|fim_suffix|>", "<|file_sep|>")


def _reject_control_markers(text, label):
    """A prompt with a control marker is refused before anything is sent."""
    if not isinstance(text, str):
        raise ValueError("%s_NOT_A_STRING:%r" % (label, type(text).__name__))
    for marker in CONTROL_MARKERS:
        if marker in text:
            raise ValueError("%s_CONTROL_MARKER_REJECTED:%s" % (label, marker))
    return text


def _validate_frame_times(frame_times, count, duration):
    """The times of the frames of this shot, checked before anything is sent.

    The times must be one per frame, finite, not negative, not decreasing
    and inside the span of the shot. A missing, a wrong number or an illegal
    value is a refusal, never a guess and never the 24 frames per second
    default of the video path.
    """
    if frame_times is None:
        raise ValueError("FRAME_TIMES_MISSING")
    try:
        values = list(frame_times)
    except TypeError:
        raise ValueError("FRAME_TIMES_NOT_A_SEQUENCE")
    if count <= 0:
        raise ValueError("FRAME_TIMES_EMPTY")
    if len(values) != count:
        raise ValueError("FRAME_TIMES_COUNT_MISMATCH:%d!=%d" % (len(values), count))
    checked = []
    previous = None
    for raw_value in values:
        try:
            number = float(raw_value)
        except (TypeError, ValueError):
            raise ValueError("FRAME_TIME_NOT_A_NUMBER:%r" % (raw_value,))
        if not math.isfinite(number):
            raise ValueError("FRAME_TIME_NOT_FINITE:%r" % (raw_value,))
        if number < 0.0:
            raise ValueError("FRAME_TIME_NEGATIVE:%r" % (raw_value,))
        if previous is not None and number < previous:
            raise ValueError("FRAME_TIME_NOT_MONOTONIC:%r" % (raw_value,))
        if duration is not None and number > float(duration) + 1e-3:
            raise ValueError("FRAME_TIME_OUT_OF_SHOT:%r>%r" % (number, duration))
        checked.append(number)
        previous = number
    # The times are counted from the start of the shot. A first time that is
    # not zero would contradict the text of the prompt, so it is refused. The
    # place of the shot in the source is declared apart, with the offset.
    if checked[0] != 0.0:
        raise ValueError("FRAME_TIME_ORIGIN_NOT_ZERO:%r" % (checked[0],))
    return checked


def _validate_time_offset(offset):
    """The declared place of the shot in the source, if there is one."""
    if offset is None:
        return None
    try:
        value = float(offset)
    except (TypeError, ValueError):
        raise ValueError("TIME_OFFSET_NOT_A_NUMBER:%r" % (offset,))
    if not math.isfinite(value):
        raise ValueError("TIME_OFFSET_NOT_FINITE:%r" % (offset,))
    if value < 0.0:
        raise ValueError("TIME_OFFSET_NEGATIVE:%r" % (offset,))
    return value


def _bound_images(tokens):
    """The images that the encoder really bound, in the order of the tokens."""
    found = []
    if not isinstance(tokens, dict):
        return found
    for entries in tokens.values():
        for batch in entries or []:
            for item in batch or []:
                head = item[0] if isinstance(item, (tuple, list)) and item else None
                if isinstance(head, dict) and head.get("type") == "image":
                    found.append(head)
    return found


def _same_frames(bound, sent):
    """Whether the bound frame is the frame that was sent."""
    import numpy as np

    def values(candidate):
        if hasattr(candidate, "detach"):
            candidate = candidate.detach().cpu().float().numpy()
        return np.asarray(candidate, dtype="float32")
    try:
        return values(bound).shape == values(sent).shape and bool(
            np.array_equal(values(bound), values(sent)))
    except Exception:
        return False


def _bound_minimax_video_blocks(tokens):
    """Return native MiniMax temporal-pair embeddings in tokenizer order."""
    found = []
    if not isinstance(tokens, dict):
        return found
    for entries in tokens.values():
        for batch in entries or []:
            for item in batch or []:
                head = item[0] if isinstance(item, (tuple, list)) and item else None
                if (isinstance(head, dict) and head.get("type") == "image"
                        and head.get("minimax_video_block") is True):
                    found.append(head)
    return found


def _validate_minimax_video_binding(tokens, batch):
    """Fail closed unless the tokenizer bound all expected 2-frame blocks."""
    import numpy as np

    count = int(batch.shape[0])
    if count <= 0:
        raise RuntimeError("MINIMAX_VIDEO_FRAMES_EMPTY")
    expected_count = (count + 1) // 2
    bound = _bound_minimax_video_blocks(tokens)
    if len(bound) != expected_count:
        raise RuntimeError("MINIMAX_VIDEO_BINDING_COUNT:%d!=%d" % (len(bound), expected_count))
    for position, entry in enumerate(bound):
        first_index = position * 2
        second_index = min(first_index + 1, count - 1)
        expected = batch[first_index:second_index + 1]
        if second_index == first_index:
            try:
                import torch
                expected = torch.cat([expected, expected[-1:]], dim=0)
            except Exception as error:
                raise RuntimeError("MINIMAX_VIDEO_ODD_FRAME_PADDING_UNVERIFIABLE") from error
        actual = entry.get("data")
        try:
            if hasattr(actual, "detach"):
                actual = actual.detach().cpu().float().numpy()
            if hasattr(expected, "detach"):
                expected = expected.detach().cpu().float().numpy()
            actual = np.asarray(actual, dtype="float32")
            expected = np.asarray(expected, dtype="float32")
        except Exception as error:
            raise RuntimeError("MINIMAX_VIDEO_BINDING_UNREADABLE:%d" % position) from error
        if actual.shape != expected.shape or not bool(np.array_equal(actual, expected)):
            raise RuntimeError("MINIMAX_VIDEO_BINDING_ORDER:%d" % position)
    return len(bound)


def _timestamped_user_prompt(base, frame_times, duration, lang="en", offset=None):
    """The prompt of the timestamped mode: the frames and their own times."""
    listing = "; ".join("Frame%d=%.3fs" % (index + 1, value)
                        for index, value in enumerate(frame_times))
    origin = ""
    if offset is not None:
        # The offset is a place in the time line of the analysis copy. It is
        # not a place in the source file and it is not the start of the shot
        # in the source.
        origin = ("\u8fd9\u4e2a\u955c\u5934\u5728\u5206\u6790\u526f\u672c\u65f6\u95f4\u8f74\u4e0a\u7684\u504f\u79fb\u662f %.3f \u79d2\uff0c"
                  "\u4e0b\u9762\u7684\u65f6\u95f4\u4ee5\u8fd9\u4e2a\u504f\u79fb\u4e3a 0 \u79d2\u3002" % float(offset))
    if lang == "zh":
        return (base + origin + "\n\n\u4ee5\u4e0b\u8f93\u5165\u662f\u540c\u4e00\u4e2a\u955c\u5934\u6309\u65f6\u95f4\u987a\u5e8f\u6392\u5217\u7684\u91c7\u6837\u56fe\u7247\u5e8f\u5217\uff0c"
                "\u4e0d\u662f\u539f\u751f\u89c6\u9891\uff1a" + listing + "\u3002"
                "\u65f6\u95f4\u4ee5\u672c\u955c\u5934\u7b2c\u4e00\u4e2a\u91c7\u6837\u5e27\u4e3a 0 \u79d2\uff0c\u5355\u4f4d\u4e3a\u79d2\uff0c"
                "\u6765\u81ea\u5206\u6790\u526f\u672c\u7684\u65f6\u95f4\u8f74\uff0c\u4e0d\u662f\u6e90\u7247\u7684 PTS\u3002"
                "\u8bf7\u6309\u8fd9\u4e2a\u65f6\u95f4\u8868\u63cf\u8ff0\u53ef\u89c1\u7684\u53d8\u5316\uff0c"
                "\u4e0d\u8981\u628a\u76f8\u90bb\u4e24\u5e27\u4e4b\u95f4\u7684\u5dee\u5f02\u8865\u6210\u8fde\u7eed\u7684\u52a8\u4f5c\uff0c"
                "\u4e5f\u4e0d\u8981\u4e3a\u770b\u4e0d\u6e05\u7684\u52a8\u4f5c\u8865\u51fa\u7ec6\u8282\u3002")
    return (base + origin + "\n\nThe input below is an ordered sequence of sampled images of one shot, not a native video: "
            + listing + ". The times start at 0.000s on the first sampled frame of this shot, are given in seconds "
            "and belong to the time line of the analysis copy. They are not the timestamps of the source file. "
            "Describe the visible changes with this time table. Do not turn the difference between two neighbouring "
            "frames into a continuous action and do not fill in the details of a movement you cannot see.")


def _minimax_video_user_prompt(base, frame_times, lang="en", offset=None):
    """Describe the native temporal-pair time anchors without claiming source PTS."""
    pair_times = []
    for index in range(0, len(frame_times), 2):
        next_index = min(index + 1, len(frame_times) - 1)
        pair_times.append((frame_times[index] + frame_times[next_index]) / 2.0)
    listing = "; ".join("Pair%d=%.1fs" % (index + 1, value)
                        for index, value in enumerate(pair_times))
    offset_text = ""
    if offset is not None:
        offset_text = (" Shot offset in analysis-copy seconds: %.3f."
                       % float(offset))
    if lang == "zh":
        return (base + offset_text + "\n\n输入是按时间顺序组成的原生视频帧对：" + listing + "。"
                "每个时间锚点是该帧对两帧时间的平均值，时间来自分析副本并以镜头首帧为零点，"
                "不是源视频PTS。只描述画面直接支持的变化；稀疏采样不足以证明连续动作时请说明不确定。")
    return (base + offset_text + "\n\nThe input is a native video represented by chronological two-frame temporal blocks: "
            + listing + ". Each anchor is the midpoint of its pair's analysis-copy times, relative to this shot; "
            "these are not source-video PTS. Describe only changes supported by the frames; state uncertainty "
            "when sparse sampling cannot establish continuous motion.")




def _prompt_override(value, label: str) -> str:
    """The override is used only when it is a non-empty string.

    A value that is neither None nor a string is refused. It is never
    coerced into a prompt.
    """
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("%s must be a string, got %s" % (label, type(value).__name__))
    return value.strip()


def render_prompt_template(template: str, values: dict) -> str:
    """Fill only the four known placeholders of a user prompt template.

    The whole template is parsed. An unknown name, an attribute or index
    access, a conversion, a nested field, an unbalanced brace or a format
    spec that does not fit the value is refused. A refused template raises:
    it never falls back to another prompt and it never reaches the model.
    """
    parts = []
    try:
        parsed = list(string.Formatter().parse(template))
    except ValueError as error:
        raise ValueError("the user prompt template is not a valid format string: %s" % error)
    for literal, field, spec, conversion in parsed:
        parts.append(literal)
        if field is None:
            continue
        if field not in PROMPT_PLACEHOLDERS:
            raise ValueError("unknown placeholder in the user prompt template: %s" % field)
        if conversion:
            raise ValueError("a conversion is not allowed in the user prompt template: %s" % field)
        if spec and ("{" in spec or "}" in spec):
            raise ValueError("a nested field is not allowed in the user prompt template: %s" % field)
        try:
            parts.append(format(values[field], spec))
        except (ValueError, TypeError) as error:
            raise ValueError("bad format spec for %s in the user prompt template: %s"
                             % (field, error))
    return "".join(parts)


def _strip_think(text: str) -> str:
    _, sep, body = text.partition("</think>")
    return (body if sep else text).strip()


def parse_record(text: str) -> dict:
    """Pull the JSON object out of a VLM reply, tolerating fences / prose."""
    t = _strip_think(text)
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t.strip(), flags=re.MULTILINE).strip()
    try:
        obj = json.loads(t)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    m = re.search(r"\{.*\}", t, flags=re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    # last resort: keep the raw text as the prompt so nothing is lost
    return {"description": t, "video_prompt": t, "made_of": "unknown", "_raw": True}


def _to_torch(frames_np):
    import torch
    import numpy as np
    arr = np.ascontiguousarray(np.stack(frames_np, 0).astype(np.float32))
    return torch.from_numpy(arr)  # [N,H,W,3] NHWC, 0..1


def read_shot(clip, frames_np, duration: float, camera: dict, lang: str = "en",
              max_length: int = 1024, temperature: float = 0.4, seed: int = 0,
              max_frames: int = 16, max_side: int = 512,
              system_prompt: str | None = None,
              user_prompt_template: str | None = None,
              input_mode: str = "legacy",
              frame_times_seconds=None,
              analysis_fps=None,
              time_offset_seconds=None) -> dict:
    """Run the native VLM generate path on one shot's frames. Returns a record dict.
    frames_np: list of HWC RGB float32 0..1 arrays (already sampled for the shot)."""
    import cv2
    import numpy as np

    mode = input_mode or "legacy"
    if mode not in READER_INPUT_MODES:
        raise ValueError("READER_INPUT_MODE_UNKNOWN:%s" % mode)
    resampled = False
    reader_duplicated = False
    frame_times = None
    time_offset = _validate_time_offset(time_offset_seconds)
    frame_binding_count = None
    frame_binding_unit = "unknown"
    # bound vision cost: subsample frames + downscale
    if mode == "legacy":
        if len(frames_np) > max_frames:
            idx = np.linspace(0, len(frames_np) - 1, max_frames).round().astype(int)
            reader_duplicated = len(set(idx)) != len(idx)
            frames_np = [frames_np[i] for i in idx]
            resampled = True
    else:
        # The caller sampled the shot and owns the times of those frames.
        # This mode never samples again and never copies a frame.
        if len(frames_np) > max_frames:
            raise ValueError("TIMESTAMPED_FRAMES_OVER_MAX:%d>%d" % (len(frames_np), max_frames))
        frame_times = _validate_frame_times(frame_times_seconds, len(frames_np), duration)
    sized = []
    for f in frames_np:
        h, w = f.shape[:2]
        if max(h, w) > max_side:
            s = max_side / max(h, w)
            f = cv2.resize(f, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
        sized.append(f)
    batch = _to_torch(sized)

    system = SYSTEM_ZH if lang == "zh" else SYSTEM_EN
    user = USER_TMPL.format(duration=duration, camera=camera.get("camera", "static"),
                            pan=camera.get("pan_px_per_s", 0.0), zoom=camera.get("zoom_pct_per_s", 0.0))
    # An override is used only when it is a non-empty legal string. An
    # illegal one raises here, before anything is sent to the model: the
    # built-in template is never used in its place.
    override_system = _prompt_override(system_prompt, "system_prompt")
    if override_system:
        system = override_system
    override_user = _prompt_override(user_prompt_template, "user_prompt_template")
    if override_user:
        user = render_prompt_template(override_user, {
            "duration": duration,
            "camera": camera.get("camera", "static"),
            "pan": camera.get("pan_px_per_s", 0.0),
            "zoom": camera.get("zoom_pct_per_s", 0.0),
        })

    if mode in ("timestamped_images", "minimax_native_video"):
        # The frames go to the model as an ordered image sequence with their
        # own times, or as MiniMax-native temporal video blocks. No second
        # sampling happens and neither mode silently switches input type.
        _reject_control_markers(user, "USER_PROMPT")
        _reject_control_markers(system, "SYSTEM_PROMPT")
        if mode == "minimax_native_video":
            user = _minimax_video_user_prompt(user, frame_times, lang, time_offset)
        else:
            user = _timestamped_user_prompt(user, frame_times, duration, lang, time_offset)
    if mode == "timestamped_images":
        imgs = [batch[i:i + 1] for i in range(batch.shape[0])]
        try:
            tokens = clip.tokenize(user, images=imgs, system_prompt=system,
                                   skip_template=False, min_length=1, thinking=False)
        except TypeError as error:
            raise RuntimeError("TIMESTAMPED_TOKENIZE_TYPE_ERROR:%s" % error) from error
        # The binding of the frames is verified before the model is asked:
        # the number of the bound images and their order must be the ones
        # that were sent. An encoder that bound nothing is a refusal and
        # never a silent answer without the frames.
        bound = _bound_images(tokens)
        if len(bound) != len(imgs):
            raise RuntimeError("TIMESTAMPED_IMAGE_BINDING_COUNT:%d!=%d"
                               % (len(bound), len(imgs)))
        for position, entry in enumerate(bound):
            if not _same_frames(entry.get("data"), imgs[position]):
                raise RuntimeError("TIMESTAMPED_IMAGE_BINDING_ORDER:%d" % position)
        frame_binding_count = len(bound)
        frame_binding_unit = "image_frames"
        sent_as = "images"
    elif mode == "minimax_native_video":
        # MiniMax H3 ignores the generic `videos=` keyword. Its native path is
        # `minimax_ref_items`; no still-image fallback is allowed here.
        try:
            tokens = clip.tokenize(
                user,
                minimax_ref_items=[{"type": "video", "data": batch,
                                    "timestamps": list(frame_times)}],
                system_prompt=system, skip_template=False, min_length=1,
                thinking=False)
        except TypeError as error:
            raise RuntimeError("MINIMAX_NATIVE_VIDEO_TOKENIZE_TYPE_ERROR:%s" % error) from error
        frame_binding_count = _validate_minimax_video_binding(tokens, batch)
        frame_binding_unit = "minimax_temporal_frame_pairs"
        sent_as = "minimax_ref_items_video"
    else:
        # Mirror TextGenerateV2 exactly. Prefer video (motion); fall back to stills.
        sent_as = "videos"
        try:
            tokens = clip.tokenize(user, videos=[batch], system_prompt=system,
                                   skip_template=False, min_length=1, thinking=False)
        except TypeError:
            imgs = [batch[i:i + 1] for i in range(batch.shape[0])]
            tokens = clip.tokenize(user, images=imgs, system_prompt=system,
                                   skip_template=False, min_length=1, thinking=False)
            sent_as = "images"

    ids = clip.generate(tokens, do_sample=True, max_length=max_length,
                        temperature=temperature, top_k=64, top_p=0.95, min_p=0.0,
                        repetition_penalty=1.05, presence_penalty=0.0, seed=seed, mtp=True)
    text = clip.decode(ids)
    rec = parse_record(text if isinstance(text, str) else str(text))
    # The metadata of the input is written by this production code. It is not
    # a statement of the model about its own input.
    rec["reader_input"] = {
        "mode": mode,
        # The branch that really carried the frames. The legacy mode can fall
        # back to the images, and then the videos are not what was sent.
        "sent_as": sent_as,
        "time_basis": ("analysis_copy_seconds_from_shot_start"
                       if mode in ("timestamped_images", "minimax_native_video")
                       else ("legacy_images_without_frame_times" if sent_as == "images"
                             else "legacy_video_batch_without_frame_times")),
        "time_origin": "shot_start" if mode in ("timestamped_images", "minimax_native_video") else None,
        "analysis_copy_offset_seconds": time_offset,
        "analysis_copy_fps": float(analysis_fps) if analysis_fps is not None else None,
        "frames": len(sized),
        "frame_times_seconds": list(frame_times) if frame_times is not None else None,
        "frame_binding_count": frame_binding_count,
        "frame_binding_unit": frame_binding_unit,
        # What this reader did to the frames of the shot. What the encoder
        # does with them afterwards is not measured here and stays unknown.
        "reader_local_resampled": resampled,
        "reader_local_duplicated_frames": reader_duplicated,
        "downstream_sampling": "unknown",
        "downstream_frame_count": None,
        "native_temporal_pair_count": ((len(sized) + 1) // 2
                                        if mode == "minimax_native_video" else None),
        "native_odd_frame_padding": (bool(len(sized) % 2)
                                     if mode == "minimax_native_video" else None),
        "native_pair_midpoint_seconds": ([
            (frame_times[index] + frame_times[min(index + 1, len(frame_times) - 1)]) / 2.0
            for index in range(0, len(frame_times), 2)]
            if mode == "minimax_native_video" else None),
        "native_time_contract": ("analysis_copy_frame_pair_midpoints_not_source_pts"
                                 if mode == "minimax_native_video" else None),
    }
    rec.setdefault("video_prompt", rec.get("description", ""))
    rec.setdefault("made_of", "unknown")
    if rec.get("made_of") not in LABELS:
        rec["made_of"] = "unknown"
    return rec

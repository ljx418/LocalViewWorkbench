#!/usr/bin/env python3
"""Apply the optional prompt inputs to the ComfyUI-ReaVideoBreakdown plugin.

The plugin lives outside this repository (C:/ComfyUI-aki-v2/ComfyUI/custom_nodes/
ComfyUI-ReaVideoBreakdown). This tool never installs, starts or restarts anything.
It only edits two files of that plugin, and only when they are byte for byte the
version this patch was written against.

    python3 apply_prompt_patch.py --plugin-dir <dir>            # dry run, writes nothing
    python3 apply_prompt_patch.py --plugin-dir <dir> --apply    # backup, then write

The dry run is the default. The tool refuses to touch a file whose content it
does not recognise, refuses a symbolic link, and is idempotent: a file that
already carries the patch is reported as already applied and left alone.

Scope of the change (see README.md):
  * nodes.py       two optional STRING inputs on ReaVideoBreakdown, passed to
                   read_shot. Empty means the original behaviour, byte for byte.
  * rea_clip/vlm.py  read_shot accepts the two overrides. A user prompt template
                   may only use the placeholders {duration} {camera} {pan} {zoom}.
                   There is no eval, no import and no file access.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

# The upstream version this patch is written against. A file whose digest is
# not one of the two known values is refused: an unknown version is never
# patched by guesswork.
UPSTREAM_NODES_SHA256 = "f63240a920237bcb6a6642a9b2c6a6f65e096717340aa9edb6303a9f09060630"
UPSTREAM_VLM_SHA256 = "5d8c08b8e6852b805a2677be4d823ab4a411b8ef190ab44596374885bdabe72c"

# The digests after the patch. They are the idempotency marker.
PATCHED_NODES_SHA256 = "1d30e6cb880c4fade7d3599d37690c344f273b71e790b07167e5cd7cca94f4e8"
PATCHED_VLM_SHA256 = "488dd07c0d0bc254704336b14b8d387533e5335c1bc82b1ba500e4935bdc865b"

TARGETS = ("nodes.py", "rea_clip/vlm.py")

DEFAULT_PLUGIN_DIRS = (
    "/mnt/c/ComfyUI-aki-v2/ComfyUI/custom_nodes/ComfyUI-ReaVideoBreakdown",
    r"C:\ComfyUI-aki-v2\ComfyUI\custom_nodes\ComfyUI-ReaVideoBreakdown",
)
ENV_PLUGIN_DIR = "LVW_REA_VIDEO_PLUGIN_DIR"
BACKUP_DIR_NAME = ".rea-video-prompt-v1-backup"

# --------------------------------------------------------------------------
# The edits. Each one is an exact old string that must occur exactly once in
# the target file, and its replacement. Nothing else in the plugin changes.
# --------------------------------------------------------------------------

_NODES_OLD_INPUT = '''                "max_side": ("INT", {"default": 512, "min": 224, "max": 1024, "step": 32, "tooltip": "downscale frames to this max side before the VLM (bounds VRAM)"}),
            },
        }
'''

_NODES_NEW_INPUT = '''                "max_side": ("INT", {"default": 512, "min": 224, "max": 1024, "step": 32, "tooltip": "downscale frames to this max side before the VLM (bounds VRAM)"}),
                "system_prompt": ("STRING", {"default": "", "multiline": True,
                                             "tooltip": "optional system prompt for the per-shot VLM reading; empty = the built-in prompt"}),
                "user_prompt_template": ("STRING", {"default": "", "multiline": True,
                                                    "tooltip": "optional user prompt template; only {duration} {camera} {pan} {zoom} are allowed; empty = the built-in template"}),
            },
        }
'''

_NODES_OLD_SIGNATURE = '''    def analyze(self, images, fps, clip, sensitivity=0.5, min_shot_seconds=0.24, frames_per_shot=8,
                max_length=1024, temperature=0.4, seed=0, language="en", max_side=512):
'''

_NODES_NEW_SIGNATURE = '''    def analyze(self, images, fps, clip, sensitivity=0.5, min_shot_seconds=0.24, frames_per_shot=8,
                max_length=1024, temperature=0.4, seed=0, language="en", max_side=512,
                system_prompt="", user_prompt_template=""):
'''

_NODES_OLD_DEFAULTS = '''        language = "en" if language not in ("en", "zh") else language
'''

_NODES_NEW_DEFAULTS = '''        language = "en" if language not in ("en", "zh") else language
        system_prompt = "" if system_prompt is None else str(system_prompt)
        user_prompt_template = "" if user_prompt_template is None else str(user_prompt_template)
'''

_NODES_OLD_CALL = '''                v = read_shot(clip, shot_frames, d["duration"], cam, lang=language,
                              max_length=max_length, temperature=temperature, seed=seed,
                              max_frames=frames_per_shot, max_side=max_side)
'''

_NODES_NEW_CALL = '''                v = read_shot(clip, shot_frames, d["duration"], cam, lang=language,
                              max_length=max_length, temperature=temperature, seed=seed,
                              max_frames=frames_per_shot, max_side=max_side,
                              system_prompt=system_prompt, user_prompt_template=user_prompt_template)
'''

_VLM_OLD_TEMPLATE = '''USER_TMPL = ("Shot duration: {duration:.2f}s. Measured global camera: {camera} "
             "(pan {pan:.0f}px/s, zoom {zoom:+.1f}%/s). Analyse these frames and return the JSON.")
'''

_VLM_NEW_TEMPLATE = '''USER_TMPL = ("Shot duration: {duration:.2f}s. Measured global camera: {camera} "
             "(pan {pan:.0f}px/s, zoom {zoom:+.1f}%/s). Analyse these frames and return the JSON.")

# The only placeholders an optional user prompt template may use. There is no
# eval, no import and no file access here: the values are the ones this
# function already computed and the format spec is applied to them by the
# standard formatter.
PROMPT_PLACEHOLDERS = ("duration", "camera", "pan", "zoom")
_FIELD_RE = re.compile(r"\\{([A-Za-z_][A-Za-z0-9_]*)(?::([^{}]*))?\\}")


def _clean_prompt_text(value) -> str:
    """A prompt override is used only when it is a non-empty string."""
    if not isinstance(value, str):
        return ""
    return value.strip()


def render_prompt_template(template: str, values: dict) -> str:
    """Fill only the four known placeholders of a user prompt template.

    Any other placeholder, or a malformed one, is refused instead of being
    silently ignored, so a template never quietly turns into something else.
    """
    unknown = []

    def _replace(match):
        name, spec = match.group(1), match.group(2)
        if name not in PROMPT_PLACEHOLDERS:
            unknown.append(name)
            return match.group(0)
        try:
            return format(values[name], spec or "")
        except (ValueError, TypeError):
            raise ValueError("bad format spec for %s" % name)

    out = _FIELD_RE.sub(_replace, template)
    if unknown:
        raise ValueError("unknown placeholder(s): " + ", ".join(sorted(set(unknown))))
    leftover = _FIELD_RE.sub("", template)
    if re.search(r"\\{[^{}]*\\}", leftover):
        raise ValueError("malformed placeholder")
    return out
'''

_VLM_OLD_SIGNATURE = '''def read_shot(clip, frames_np, duration: float, camera: dict, lang: str = "en",
              max_length: int = 1024, temperature: float = 0.4, seed: int = 0,
              max_frames: int = 16, max_side: int = 512) -> dict:
'''

_VLM_NEW_SIGNATURE = '''def read_shot(clip, frames_np, duration: float, camera: dict, lang: str = "en",
              max_length: int = 1024, temperature: float = 0.4, seed: int = 0,
              max_frames: int = 16, max_side: int = 512,
              system_prompt: str | None = None,
              user_prompt_template: str | None = None) -> dict:
'''

_VLM_OLD_PROMPTS = '''    system = SYSTEM_ZH if lang == "zh" else SYSTEM_EN
    user = USER_TMPL.format(duration=duration, camera=camera.get("camera", "static"),
                            pan=camera.get("pan_px_per_s", 0.0), zoom=camera.get("zoom_pct_per_s", 0.0))
'''

_VLM_NEW_PROMPTS = '''    system = SYSTEM_ZH if lang == "zh" else SYSTEM_EN
    user = USER_TMPL.format(duration=duration, camera=camera.get("camera", "static"),
                            pan=camera.get("pan_px_per_s", 0.0), zoom=camera.get("zoom_pct_per_s", 0.0))
    # An optional override is used only when it is a non-empty legal string.
    # Without one the built-in templates above stay byte for byte the same.
    note = None
    override_system = _clean_prompt_text(system_prompt)
    if override_system:
        system = override_system
    override_user = _clean_prompt_text(user_prompt_template)
    if override_user:
        try:
            user = render_prompt_template(override_user, {
                "duration": duration,
                "camera": camera.get("camera", "static"),
                "pan": camera.get("pan_px_per_s", 0.0),
                "zoom": camera.get("zoom_pct_per_s", 0.0),
            })
        except ValueError as exc:
            note = "user_prompt_template rejected: %s; the built-in template was used" % exc
            print("[ReaVideo] " + note)
'''

_VLM_OLD_RETURN = '''    rec.setdefault("made_of", "unknown")
    if rec.get("made_of") not in LABELS:
        rec["made_of"] = "unknown"
    return rec
'''

_VLM_NEW_RETURN = '''    rec.setdefault("made_of", "unknown")
    if rec.get("made_of") not in LABELS:
        rec["made_of"] = "unknown"
    if note:
        rec["_prompt_note"] = note
    return rec
'''

EDITS = {
    "nodes.py": [
        (_NODES_OLD_INPUT, _NODES_NEW_INPUT),
        (_NODES_OLD_SIGNATURE, _NODES_NEW_SIGNATURE),
        (_NODES_OLD_DEFAULTS, _NODES_NEW_DEFAULTS),
        (_NODES_OLD_CALL, _NODES_NEW_CALL),
    ],
    "rea_clip/vlm.py": [
        (_VLM_OLD_TEMPLATE, _VLM_NEW_TEMPLATE),
        (_VLM_OLD_SIGNATURE, _VLM_NEW_SIGNATURE),
        (_VLM_OLD_PROMPTS, _VLM_NEW_PROMPTS),
        (_VLM_OLD_RETURN, _VLM_NEW_RETURN),
    ],
}

ORIGINAL_SHA256 = {
    "nodes.py": UPSTREAM_NODES_SHA256,
    "rea_clip/vlm.py": UPSTREAM_VLM_SHA256,
}

PATCHED_SHA256 = {
    "nodes.py": PATCHED_NODES_SHA256,
    "rea_clip/vlm.py": PATCHED_VLM_SHA256,
}


class PatchError(Exception):
    """A refusal. The tool never guesses and never writes on a refusal."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def patched_text(relative: str, original: str) -> str:
    """The patched content of one file, computed from its original content.

    The anchors are matched against the newline normalized text. The upstream
    files use CRLF; the line ending of the file is restored by
    patched_bytes() so that only the patched lines change.
    """
    edits = EDITS.get(relative)
    if edits is None:
        raise PatchError("no edits are defined for %s" % relative)
    out = original
    for old, new in edits:
        count = out.count(old)
        if count != 1:
            raise PatchError("the anchor of %s occurs %d times, expected exactly one"
                             % (relative, count))
        out = out.replace(old, new)
    return out


def patched_bytes(relative: str, data: bytes) -> bytes:
    """The patched bytes of one file, keeping its own line ending."""
    ending = "\r\n" if b"\r\n" in data else "\n"
    original = data.decode("utf-8").replace("\r\n", "\n")
    patched = patched_text(relative, original)
    if ending != "\n":
        patched = patched.replace("\n", "\r\n")
    return patched.encode("utf-8")


def resolve_plugin_dir(value: str | None) -> Path:
    """The plugin directory. Never guessed from a glob and never searched."""
    if value:
        return Path(value)
    from_env = os.environ.get(ENV_PLUGIN_DIR)
    if from_env:
        return Path(from_env)
    for candidate in DEFAULT_PLUGIN_DIRS:
        if Path(candidate).is_dir():
            return Path(candidate)
    return Path(DEFAULT_PLUGIN_DIRS[0])


def _read_target(plugin_dir: Path, relative: str) -> tuple[Path, bytes]:
    path = plugin_dir / relative
    if path.is_symlink():
        raise PatchError("%s is a symbolic link; this tool refuses to write through one"
                         % relative)
    if not path.is_file():
        raise PatchError("%s is missing under %s" % (relative, plugin_dir))
    return path, path.read_bytes()


def plan(plugin_dir: Path) -> list[dict]:
    """What would happen to each target file. Writes nothing."""
    entries = []
    for relative in TARGETS:
        entry = {"file": relative, "action": None, "reason": None,
                 "old_sha256": None, "new_sha256": None}
        try:
            path, data = _read_target(plugin_dir, relative)
        except PatchError as error:
            entry["action"] = "refused"
            entry["reason"] = str(error)
            entries.append(entry)
            continue
        digest = sha256_bytes(data)
        entry["old_sha256"] = digest
        if digest == PATCHED_SHA256[relative]:
            entry["action"] = "already_applied"
            entry["new_sha256"] = digest
        elif digest == ORIGINAL_SHA256[relative]:
            entry["action"] = "pending"
            entry["new_sha256"] = PATCHED_SHA256[relative]
        else:
            entry["action"] = "refused"
            entry["reason"] = ("unknown version: the digest matches neither the upstream "
                               "file this patch was written against nor the patched file")
        entries.append(entry)
    return entries


def _write_atomic(path: Path, data: bytes) -> None:
    temporary = path.with_name(path.name + ".rea-video-prompt-v1.tmp")
    with open(temporary, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    shutil.copymode(path, temporary)
    os.replace(temporary, path)


def apply(plugin_dir: Path) -> list[dict]:
    """Backup and write the pending targets. Raises PatchError on a refusal."""
    entries = plan(plugin_dir)
    refused = [entry for entry in entries if entry["action"] == "refused"]
    if refused:
        raise PatchError("; ".join("%s: %s" % (entry["file"], entry["reason"])
                                   for entry in refused))
    backup_dir = plugin_dir / BACKUP_DIR_NAME
    for entry in entries:
        if entry["action"] != "pending":
            continue
        relative = entry["file"]
        path, data = _read_target(plugin_dir, relative)
        new_data = patched_bytes(relative, data)
        digest = sha256_bytes(new_data)
        if digest != PATCHED_SHA256[relative]:
            raise PatchError("%s does not reproduce the recorded patched digest" % relative)
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_path = backup_dir / ("%s.%s.bak" % (relative.replace("/", "__"),
                                                   ORIGINAL_SHA256[relative][:12]))
        if not backup_path.exists():
            backup_path.write_bytes(data)
        _write_atomic(path, new_data)
        entry["action"] = "applied"
        entry["new_sha256"] = digest
        entry["backup"] = str(backup_path)
    return entries


def emit_patch_text(originals: dict[str, str]) -> str:
    """The unified diff of the patch. Recomputed, never stored by hand."""
    chunks = []
    for relative in TARGETS:
        old = originals[relative]
        new = patched_text(relative, old)
        chunks.extend(difflib.unified_diff(
            old.splitlines(keepends=True), new.splitlines(keepends=True),
            fromfile="a/" + relative, tofile="b/" + relative, n=3))
    return "".join(chunks)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plugin-dir", default=None,
                        help="the ComfyUI-ReaVideoBreakdown directory")
    parser.add_argument("--apply", action="store_true",
                        help="write the patch; without it nothing is written")
    parser.add_argument("--emit-patch", default=None,
                        help="write the recomputed unified diff to this path")
    parser.add_argument("--verify-patch", default=None,
                        help="compare this patch file with the recomputed one")
    parser.add_argument("--json", action="store_true", help="print the manifest as JSON")
    args = parser.parse_args(argv)

    plugin_dir = resolve_plugin_dir(args.plugin_dir)

    if args.emit_patch or args.verify_patch:
        originals = {}
        for relative in TARGETS:
            path, data = _read_target(plugin_dir, relative)
            digest = sha256_bytes(data)
            if digest not in (ORIGINAL_SHA256[relative], PATCHED_SHA256[relative]):
                raise PatchError("%s has an unknown digest %s" % (relative, digest))
            originals[relative] = data.decode("utf-8").replace("\r\n", "\n")
        if args.emit_patch:
            Path(args.emit_patch).write_text(emit_patch_text(originals), encoding="utf-8")
        if args.verify_patch:
            stored = Path(args.verify_patch).read_text(encoding="utf-8")
            if stored != emit_patch_text(originals):
                print("the stored patch is not the recomputed one", file=sys.stderr)
                return 3

    entries = plan(plugin_dir)
    if args.apply:
        try:
            entries = apply(plugin_dir)
        except PatchError as error:
            print("refused: %s" % error, file=sys.stderr)
            return 2
    refused = [entry for entry in entries if entry["action"] == "refused"]
    if args.json:
        print(json.dumps({"plugin_dir": str(plugin_dir), "entries": entries},
                         ensure_ascii=False, indent=2))
    else:
        print("plugin dir: %s" % plugin_dir)
        for entry in entries:
            print("- %-16s %s" % (entry["file"], entry["action"]))
            if entry.get("old_sha256"):
                print("    old sha256 %s" % entry["old_sha256"])
            if entry.get("new_sha256"):
                print("    new sha256 %s" % entry["new_sha256"])
            if entry.get("backup"):
                print("    backup      %s" % entry["backup"])
            if entry.get("reason"):
                print("    reason      %s" % entry["reason"])
    return 2 if refused else 0


if __name__ == "__main__":
    sys.exit(main())

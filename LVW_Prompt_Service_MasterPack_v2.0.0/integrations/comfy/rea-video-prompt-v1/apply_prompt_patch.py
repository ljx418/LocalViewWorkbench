#!/usr/bin/env python3
"""Apply the optional prompt inputs to the ComfyUI-ReaVideoBreakdown plugin.

The plugin lives outside this repository (C:/ComfyUI-aki-v2/ComfyUI/custom_nodes/
ComfyUI-ReaVideoBreakdown). This tool never installs, starts or restarts anything.
It only edits two files of that plugin, and only when they are byte for byte the
version this patch was written against.

    python3 apply_prompt_patch.py --plugin-dir <dir>            # dry run, writes nothing
    python3 apply_prompt_patch.py --plugin-dir <dir> --apply    # backup, then write

The dry run is the default. Before a single byte is written the whole write
boundary is proved: the plugin directory and its parents, the directory of
every target, the backup directory and every existing backup have to be real
paths of this tree. A symbolic link or a Windows reparse point anywhere in
that boundary is refused, and a target is only replaced through an exclusively
created temporary file of its own directory.

The tool refuses to touch a file whose content it does not recognise, refuses a
symbolic link, and is idempotent: a file that already carries the patch is
reported as already applied and left alone.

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
import tempfile
from pathlib import Path

# The upstream version this patch is written against. A file whose digest is
# not one of the two known values is refused: an unknown version is never
# patched by guesswork.
UPSTREAM_NODES_SHA256 = "f63240a920237bcb6a6642a9b2c6a6f65e096717340aa9edb6303a9f09060630"
UPSTREAM_VLM_SHA256 = "5d8c08b8e6852b805a2677be4d823ab4a411b8ef190ab44596374885bdabe72c"

# The digests after the patch. They are the idempotency marker.
PATCHED_NODES_SHA256 = "cd0b010e01ffc29028914029b3ec3161d403b13d612fc4a8409b067514101640"
PATCHED_VLM_SHA256 = "8f5518956283dc56eebb32e2f9f714e24e428df993182db3bb37a9f178f86f68"

TARGETS = ("nodes.py", "rea_clip/vlm.py")

DEFAULT_PLUGIN_DIRS = (
    "/mnt/c/ComfyUI-aki-v2/ComfyUI/custom_nodes/ComfyUI-ReaVideoBreakdown",
    r"C:\ComfyUI-aki-v2\ComfyUI\custom_nodes\ComfyUI-ReaVideoBreakdown",
)
ENV_PLUGIN_DIR = "LVW_REA_VIDEO_PLUGIN_DIR"
BACKUP_DIR_NAME = ".rea-video-prompt-v1-backup"
# The temporary file of a target is created with an exclusive, unique name in
# the directory of that target. No predictable name is ever opened.
TEMP_PREFIX = ".rea-video-prompt-v1."
TEMP_SUFFIX = ".tmp"
# FILE_ATTRIBUTE_REPARSE_POINT of Windows: a junction or another reparse
# point is a link even when the path does not read as one.
REPARSE_POINT = 0x400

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
        # An override that is neither None nor a string is refused by
        # read_shot. It is never coerced into a prompt here.
        system_prompt = "" if system_prompt is None else system_prompt
        user_prompt_template = "" if user_prompt_template is None else user_prompt_template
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

_VLM_OLD_IMPORTS = '''from __future__ import annotations

import json
import re
'''

_VLM_NEW_IMPORTS = '''from __future__ import annotations

import json
import re
import string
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
'''

_VLM_OLD_RETURN = '''    rec.setdefault("made_of", "unknown")
    if rec.get("made_of") not in LABELS:
        rec["made_of"] = "unknown"
    return rec
'''

_VLM_NEW_RETURN = '''    rec.setdefault("made_of", "unknown")
    if rec.get("made_of") not in LABELS:
        rec["made_of"] = "unknown"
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
        (_VLM_OLD_IMPORTS, _VLM_NEW_IMPORTS),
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


def is_link(path: Path) -> bool:
    """A symbolic link or a Windows reparse point.

    Both are followed by an ordinary open, so neither may be inside the write
    boundary of this tool.
    """
    try:
        info = os.lstat(path)
    except OSError:
        return False
    if os.path.islink(path):
        return True
    attributes = getattr(info, "st_file_attributes", 0)
    return bool(attributes & REPARSE_POINT)


def check_no_links(path: Path, label: str) -> None:
    """No directory of the chain may be a link or a reparse point."""
    current = path
    seen = set()
    while True:
        key = str(current)
        if key in seen:
            return
        seen.add(key)
        if is_link(current):
            raise PatchError("%s is a link or a reparse point: %s" % (label, current))
        parent = current.parent
        if parent == current:
            return
        current = parent


def validate_boundary(plugin_dir: Path) -> None:
    """The whole write boundary is proved before a single byte is written."""
    if not plugin_dir.is_dir():
        raise PatchError("the plugin directory does not exist: %s" % plugin_dir)
    check_no_links(plugin_dir, "the plugin directory")
    backup_dir = plugin_dir / BACKUP_DIR_NAME
    if is_link(backup_dir):
        raise PatchError("the backup directory is a link or a reparse point: %s" % backup_dir)
    if backup_dir.exists() and not backup_dir.is_dir():
        raise PatchError("the backup path is not a directory: %s" % backup_dir)
    for relative in TARGETS:
        target = plugin_dir / relative
        check_no_links(target.parent, "the directory of %s" % relative)
        if is_link(target):
            raise PatchError("%s is a link or a reparse point: %s" % (relative, target))
        if target.exists() and not target.is_file():
            raise PatchError("%s is not a regular file: %s" % (relative, target))


def _read_target(plugin_dir: Path, relative: str) -> tuple[Path, bytes]:
    path = plugin_dir / relative
    if is_link(path):
        raise PatchError("%s is a link or a reparse point; this tool refuses to write "
                         "through one" % relative)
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


def _write_exclusive(path: Path, data: bytes) -> None:
    """Create a new file. It is never opened through a link."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(path, flags, 0o644)
    try:
        handle = os.fdopen(descriptor, "wb")
    except BaseException:
        os.close(descriptor)
        raise
    with handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _write_atomic(path: Path, data: bytes) -> None:
    """Replace one target through an exclusively created temporary file.

    The temporary name is unique and lives in the directory of the target, so
    a pre-existing link at a predictable name is never written through. Only
    the temporary file of this call is removed when the write fails; a file
    that this call did not create is never removed.
    """
    descriptor, name = tempfile.mkstemp(dir=str(path.parent), prefix=TEMP_PREFIX,
                                         suffix=TEMP_SUFFIX)
    temporary = Path(name)
    try:
        try:
            handle = os.fdopen(descriptor, "wb")
        except BaseException:
            os.close(descriptor)
            raise
        with handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        shutil.copymode(path, temporary)
        os.replace(temporary, path)
    except BaseException:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def backup_path(plugin_dir: Path, relative: str) -> Path:
    return (plugin_dir / BACKUP_DIR_NAME /
            ("%s.%s.bak" % (relative.replace("/", "__"), ORIGINAL_SHA256[relative][:12])))


def ensure_backup(plugin_dir: Path, relative: str, data: bytes) -> Path:
    """The backup of the original bytes is created or proved, never assumed.

    An existing backup is only accepted when it holds the known original
    bytes of that file. A backup that is a link is refused.
    """
    backup_dir = plugin_dir / BACKUP_DIR_NAME
    if not backup_dir.exists():
        try:
            os.mkdir(backup_dir, 0o755)
        except FileExistsError:
            pass
    if is_link(backup_dir) or not backup_dir.is_dir():
        raise PatchError("the backup directory is not a real directory: %s" % backup_dir)
    path = backup_path(plugin_dir, relative)
    if is_link(path):
        raise PatchError("the existing backup is a link or a reparse point: %s" % path)
    if path.exists():
        if sha256_bytes(path.read_bytes()) != ORIGINAL_SHA256[relative]:
            raise PatchError("the existing backup does not hold the known original bytes "
                             "of %s: %s" % (relative, path))
        return path
    _write_exclusive(path, data)
    return path


def verify_backups(plugin_dir: Path, entries: list[dict]) -> None:
    """The backups of both bound files are proved before anything is written.

    The proof does not depend on which file still needs a mutation: the whole
    bound set is checked. Every existing backup has to be a real regular file
    with the exact original bytes of its file. A file that is already applied
    needs its verified original backup as well, because its original bytes
    are gone and cannot be manufactured from the patched bytes. A missing or
    damaged backup of such a file is refused.
    """
    actions = {entry["file"]: entry["action"] for entry in entries}
    for relative in TARGETS:
        path = backup_path(plugin_dir, relative)
        if is_link(path):
            raise PatchError("the backup of %s is a link or a reparse point: %s"
                             % (relative, path))
        if path.exists():
            if not path.is_file():
                raise PatchError("the backup of %s is not a regular file: %s"
                                 % (relative, path))
            if sha256_bytes(path.read_bytes()) != ORIGINAL_SHA256[relative]:
                raise PatchError("the existing backup does not hold the known original bytes "
                                 "of %s: %s" % (relative, path))
        elif actions.get(relative) == "already_applied":
            raise PatchError("the original backup of the already applied %s is missing: %s"
                             % (relative, path))


def apply(plugin_dir: Path) -> list[dict]:
    """Backup and write the pending targets. Raises PatchError on a refusal."""
    entries = plan(plugin_dir)
    refused = [entry for entry in entries if entry["action"] == "refused"]
    if refused:
        raise PatchError("; ".join("%s: %s" % (entry["file"], entry["reason"])
                                   for entry in refused))
    # The whole write boundary is proved before the first write.
    validate_boundary(plugin_dir)
    # The backups of both bound files are proved first, read only, and
    # independently of which file still needs a mutation. A damaged or
    # missing backup refuses the whole apply before any backup is created
    # and before any target is replaced.
    verify_backups(plugin_dir, entries)
    originals = {}
    for entry in entries:
        if entry["action"] != "pending":
            continue
        path, data = _read_target(plugin_dir, entry["file"])
        originals[entry["file"]] = data
    # Every backup is created or proved before the first target is replaced,
    # so an interrupted apply stays recoverable.
    for entry in entries:
        if entry["action"] != "pending":
            continue
        relative = entry["file"]
        entry["backup"] = str(ensure_backup(plugin_dir, relative, originals[relative]))
    for entry in entries:
        if entry["action"] != "pending":
            continue
        relative = entry["file"]
        path, data = _read_target(plugin_dir, relative)
        new_data = patched_bytes(relative, data)
        digest = sha256_bytes(new_data)
        if digest != PATCHED_SHA256[relative]:
            raise PatchError("%s does not reproduce the recorded patched digest" % relative)
        _write_atomic(path, new_data)
        entry["action"] = "applied"
        entry["new_sha256"] = digest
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

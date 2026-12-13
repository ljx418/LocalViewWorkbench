"""Pure path classifier shared by parent and child S3 media-access tests.

This module does not stat, resolve symlinks, open, or otherwise touch paths.
It normalizes spelling only, so recording an attempted path cannot itself
access the approved media root.
"""

from __future__ import annotations

import os
import ntpath
import posixpath
import re

APPROVED_MEDIA_ROOTS = (
    "/mnt/c/workSpace/videoWorkLine/testSource",
    r"C:\workSpace\videoWorkLine\testSource",
)


def normalize_audit_path(value, cwd: str | None = None) -> str:
    """Return a lexical absolute path, case-folded for Windows path rules."""
    text = os.fsdecode(os.fspath(value))
    # Normalize Windows drive paths in the Windows namespace first. Mapping
    # before this step lets ``C:/../x`` escape the drive's lexical root.
    win_text = text.replace("\\", "/")
    drive = re.match(r"^([a-zA-Z]):(?:/|$)(.*)$", win_text)
    if drive:
        win_normalized = ntpath.normpath(win_text).replace("\\", "/")
        drive_letter, tail = win_normalized[:2], win_normalized[2:].lstrip("/")
        text = "/mnt/%s/%s" % (drive_letter[0].lower(), tail)
    else:
        text = win_text
    if not text.startswith("/"):
        base = (cwd if cwd is not None else os.getcwd()).replace("\\", "/")
        # A Windows cwd is mapped the same way as any other drive path.
        text = posixpath.join(normalize_audit_path(base), text)
    # Collapse repeated leading separators too: POSIX normpath preserves `//`.
    normalized = posixpath.normpath("/" + text.lstrip("/"))
    return normalized.casefold()


def is_under_media_root(value, roots=APPROVED_MEDIA_ROOTS, cwd: str | None = None) -> bool:
    """Match an exact root or descendant after lexical Windows-aware folding."""
    candidate = normalize_audit_path(value, cwd=cwd).rstrip("/")
    for root in roots:
        normalized_root = normalize_audit_path(root, cwd=cwd).rstrip("/")
        if candidate == normalized_root or candidate.startswith(normalized_root + "/"):
            return True
    return False

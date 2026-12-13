from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_root: Path
    static_root: Path | None = None
    ollama_endpoint: str = "http://127.0.0.1:11434/api/chat"
    model: str = "gemma4:26b"
    request_timeout_seconds: int = 120
    ollama_executable: Path | None = None
    # Optional local Comfy backend for the workflow preview. The endpoint and
    # the shared Comfy root are server side configuration; a client never
    # chooses them. An unset root keeps the preview unavailable with an
    # explicit reason instead of guessing a path. The model of the preview
    # profile is fixed in the code and is not configurable.
    comfy_endpoint: str = "http://127.0.0.1:8188"
    comfy_root: str | None = None
    comfy_timeout_seconds: int = 90
    # Opt-in, process-local acceptance campaign budget receipt. The browser
    # cannot select this path; ordinary installations leave it unset.
    comfy_campaign_child_receipt: Path | None = None
    # The python that belongs to the local Comfy installation. It is the
    # interpreter of the very same aki installation, never a command that a
    # request or a browser chooses.
    comfy_python: str = r"C:\ComfyUI-aki-v2\python\python.exe"

    @classmethod
    def local(cls, data_root: Path | None = None, static_root: Path | None = None,
              comfy_root: Path | str | None = None) -> "Settings":
        configured_root = os.environ.get("LVW_DATA_ROOT") if data_root is None else None
        root = data_root or (Path(configured_root) if configured_root else Path.cwd() / ".lvw-runtime")
        configured_ollama = os.environ.get("LVW_OLLAMA_EXE")
        configured_comfy_root = comfy_root or os.environ.get("LVW_COMFY_ROOT")
        configured_comfy_endpoint = os.environ.get("LVW_COMFY_ENDPOINT") or "http://127.0.0.1:8188"
        return cls(data_root=root.resolve(), static_root=static_root.resolve() if static_root else None,
                   ollama_executable=Path(configured_ollama).resolve() if configured_ollama else None,
                   comfy_endpoint=configured_comfy_endpoint,
                   # The root stays the text that was configured. It is
                   # normalised for this host later, so a WSL path and a
                   # Windows path of the same directory stay comparable.
                   comfy_root=str(configured_comfy_root) if configured_comfy_root else None,
                   comfy_campaign_child_receipt=(Path(os.environ['LVW_COMFY_CAMPAIGN_CHILD_RECEIPT'])
                       if os.environ.get('LVW_COMFY_CAMPAIGN_CHILD_RECEIPT') else None),
                   comfy_python=os.environ.get("LVW_COMFY_PYTHON")
                   or r"C:\ComfyUI-aki-v2\python\python.exe")

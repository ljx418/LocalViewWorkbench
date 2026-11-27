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
    # explicit reason instead of guessing a path.
    comfy_endpoint: str = "http://127.0.0.1:8188"
    comfy_root: Path | None = None
    comfy_model: str = "Qwen3.5-9B-abliterated_int8_convrot.safetensors"
    comfy_timeout_seconds: int = 90

    @classmethod
    def local(cls, data_root: Path | None = None, static_root: Path | None = None,
              comfy_root: Path | None = None) -> "Settings":
        configured_root = os.environ.get("LVW_DATA_ROOT") if data_root is None else None
        root = data_root or (Path(configured_root) if configured_root else Path.cwd() / ".lvw-runtime")
        configured_ollama = os.environ.get("LVW_OLLAMA_EXE")
        configured_comfy_root = comfy_root or os.environ.get("LVW_COMFY_ROOT")
        configured_comfy_endpoint = os.environ.get("LVW_COMFY_ENDPOINT") or "http://127.0.0.1:8188"
        configured_comfy_model = os.environ.get("LVW_COMFY_MODEL") or \
            "Qwen3.5-9B-abliterated_int8_convrot.safetensors"
        return cls(data_root=root.resolve(), static_root=static_root.resolve() if static_root else None,
                   ollama_executable=Path(configured_ollama).resolve() if configured_ollama else None,
                   comfy_endpoint=configured_comfy_endpoint,
                   comfy_root=Path(configured_comfy_root) if configured_comfy_root else None,
                   comfy_model=configured_comfy_model)

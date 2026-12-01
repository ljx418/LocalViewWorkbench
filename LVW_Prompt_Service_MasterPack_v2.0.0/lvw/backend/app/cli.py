"""Thin local CPU CLI over the same compiler, repository and workbench services."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from pydantic import ValidationError

from .compiler import PromptCompiler
from .compiler_models import CompileRequest
from .errors import AppError
from .repositories import Repository
from .shots import ShotService
from .storage import Database
from .workbench import WorkbenchService
from .workbench_models import V0ImportRequest
from .body_limit import MAX_V0_IMPORT_FILE_BYTES


def services(data_root: Path):
    database = Database(data_root / "lvw.sqlite3")
    repository = Repository(database)
    shots = ShotService(database, repository)
    return shots, WorkbenchService(database, repository, shots)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    compile_parser = commands.add_parser("compile")
    compile_parser.add_argument("request", type=Path, help="UTF-8 canonical CompileRequest JSON")
    export_parser = commands.add_parser("export")
    export_parser.add_argument("revision_id")
    export_parser.add_argument("--data-root", type=Path, required=True)
    export_parser.add_argument("--format", choices=("json", "txt"), default="json")
    import_parser = commands.add_parser("import-v0")
    import_parser.add_argument("input", type=Path)
    import_parser.add_argument("--title", required=True)
    import_parser.add_argument("--data-root", type=Path, required=True)
    import_parser.add_argument("--idempotency-key", required=True)
    args = parser.parse_args(argv)
    try:
        compiler = PromptCompiler()
        if args.command == "compile":
            # Same HTTP body limit, without loading an unbounded file.
            with args.request.open("rb") as stream:
                raw = stream.read(MAX_V0_IMPORT_FILE_BYTES + 1)
            if len(raw) > MAX_V0_IMPORT_FILE_BYTES:
                raise AppError("MEDIA_LIMIT_EXCEEDED", "编译请求超过1MiB", status_code=422)
            result = compiler.compile(CompileRequest.model_validate_json(raw))
        elif args.command == "import-v0":
            if not 1 <= len(args.idempotency_key) <= 128:
                raise AppError("INVALID_REQUEST", "幂等键长度无效", status_code=422)
            with args.input.open("rb") as stream:
                raw = stream.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise AppError("MEDIA_LIMIT_EXCEEDED", "导入文件超过1MiB", status_code=422)
            _, workbench = services(args.data_root)
            result = workbench.import_v0(V0ImportRequest(title=args.title,
                v0_json=raw.decode("utf-8")), idempotency_key=args.idempotency_key)
        else:
            shots, _ = services(args.data_root)
            result = compiler.export_revision(shots, args.revision_id, args.format)
        if hasattr(result, "model_dump"):
            sys.stdout.write(json.dumps(result.model_dump(mode="json"), ensure_ascii=False) + "\n")
        else:
            sys.stdout.write(result)
        return 0
    except AppError as error:
        sys.stderr.write(json.dumps({"code": error.code, "message": error.message}, ensure_ascii=False) + "\n")
        return 1
    except (OSError, ValueError, ValidationError) as error:
        # Do not leak local absolute paths or user file contents in diagnostics.
        sys.stderr.write(json.dumps({"code": "INVALID_REQUEST", "message": "本地输入无法读取或格式无效"}, ensure_ascii=False) + "\n")
        return 1


def module_main() -> int:
    """Keep the command's byte protocol UTF-8 on Windows and redirected pipes.

    Imported callers keep control of their streams. Only the actual module
    entry configures the command's own stdout/stderr, before argparse can
    produce an error or the shared service can emit a result.
    """
    for stream in (sys.stdout, sys.stderr):
        configure = getattr(stream, "reconfigure", None)
        if configure is not None:
            configure(encoding="utf-8", errors="strict", newline="\n")
    return main()


if __name__ == "__main__":
    raise SystemExit(module_main())

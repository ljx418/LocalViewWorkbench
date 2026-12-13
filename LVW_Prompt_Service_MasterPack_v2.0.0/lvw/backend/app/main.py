from __future__ import annotations

from pathlib import Path
import uuid

from fastapi import BackgroundTasks, FastAPI, Header, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .comfy_runtime import ComfyRuntime
from .config import Settings
from .build_info import build_id
from .errors import AppError
from .engine_preview import (EngineConnectionRequest, EnginePreviewRequest,
                              EnginePreviewService)
from .media import MediaStore
from .models import AnalyzeRequest, ShotCreate, RevisionCreate
from .storage import Database
from .repositories import Repository
from .shots import ShotService
from .workbench import WorkbenchService
from .workbench_models import SaveRequest, V0ImportRequest
from .comfy_source import project_source
from .compiler import PromptCompiler
from .compiler_models import CompileRequest
from .provider import OllamaProvider
from .runtime import OllamaRuntime
from .service import AnalysisService
from .body_limit import RequestBodyLimit, MAX_UPLOAD_REQUEST_BYTES, BodyLimitExceeded
from urllib.parse import urlsplit

SCHEMA_VERSION = "lvw.api/1"


def envelope(data, request_id: str) -> dict:
    value = data.model_dump(mode="json") if hasattr(data, "model_dump") else data
    return {"data": value, "request_id": request_id, "schema_version": SCHEMA_VERSION}


def create_app(settings: Settings | None = None, provider=None, runtime=None, comfy=None,
               comfy_runtime=None, database=None, comfy_campaign_debit=None,
               comfy_campaign_validate=None, comfy_model_digest_expectations=None) -> FastAPI:
    identity = build_id()
    settings = settings or Settings.local()
    settings.data_root.mkdir(parents=True, exist_ok=True)
    database = database or Database(settings.data_root / "lvw.sqlite3")
    repository = Repository(database)
    media = MediaStore(settings.data_root, repository)
    shots = ShotService(database, repository)
    provider = provider or OllamaProvider(settings.ollama_endpoint, settings.model,
                                          settings.request_timeout_seconds)
    runtime = runtime or OllamaRuntime(provider, settings.ollama_executable, settings.data_root)
    provider._generation_getter = getattr(runtime, "current_generation", lambda: None)
    service = AnalysisService(media, provider, runtime=runtime)
    provider._admission_guard = service.ensure_resource_admission
    runtime._active_job_getter = lambda: service._active

    def preview_conflict() -> str | None:
        """Why a workflow preview may not start right now.

        The legacy lease check is reused as it is. It reads local state only
        and never calls the Ollama service.
        """
        if service._active:
            return "已有分析正在执行"
        if any(job.status == "queued" for job in service.jobs.values()):
            return "已有分析正在排队"
        if service._controller_busy:
            return "模型服务正在切换"
        try:
            service.ensure_resource_admission()
        except AppError as error:
            return error.message or error.code
        return None

    campaign_debit = comfy_campaign_debit
    campaign_validate = comfy_campaign_validate
    if campaign_debit is None and settings.comfy_campaign_child_receipt is not None:
        # Imported only for explicitly receipt-bound local acceptance
        # processes. Ordinary user launches keep the campaign path disabled.
        campaign_path = settings.comfy_campaign_child_receipt
        if (not campaign_path.is_absolute() or campaign_path.is_symlink()
                or not campaign_path.is_file()):
            raise ValueError("LVW_COMFY_CAMPAIGN_CHILD_RECEIPT must be an absolute, non-linked receipt file")
        from tools.local_program_authority import comfy_campaign_action, validate_comfy_campaign
        campaign_debit = lambda action: comfy_campaign_action(campaign_path, action)
        campaign_validate = lambda action: validate_comfy_campaign(campaign_path, action)
    previews = EnginePreviewService(media, settings, client=comfy,
                                     conflict_probe=preview_conflict,
                                     campaign_debit=campaign_debit,
                                     campaign_validate=campaign_validate,
                                     expected_model_digests=comfy_model_digest_expectations)
    # The narrow owner of the local Comfy service. It may start the service
    # of the registered root and stop the generation it created itself.
    comfy_runtime = comfy_runtime or ComfyRuntime(settings, previews, settings.data_root)
    def resolve_model_run(model_run_id: str):
        """The live model run and its job, or None when it is absent.

        A missing run is ABSENT and not an empty pair: a stored and
        already verified capture can then still establish the provenance
        of a save after a restart of the service.  The workbench asks
        for the run of an identifier and it verifies the run, the job,
        the attempt, the status, the released resources and the media
        itself; the client never provides any of them.
        """
        run = service.runs.get(model_run_id)
        if run is None:
            return project_source(previews, model_run_id)
        job = service.jobs.get(run.job_id)
        if job is None:
            return None
        return run, job


    workbench = WorkbenchService(database, repository, shots, run_resolver=resolve_model_run,
                                 run_media_resolver=service.media_ref_id_for_run)
    app = FastAPI(title="LVW Prompt Service", version="0.1.0", docs_url=None, redoc_url=None)
    app.add_middleware(RequestBodyLimit, upload_limit=MAX_UPLOAD_REQUEST_BYTES)
    app.state.database = database
    app.state.repository = repository
    app.state.shots = shots
    app.state.workbench = workbench
    compiler = PromptCompiler()
    app.state.compiler = compiler
    app.state.media = media
    app.state.analysis = service
    app.state.runtime = runtime
    app.state.engine_previews = previews
    app.state.comfy_runtime = comfy_runtime
    app.state.upload_keys = {}
    @app.get("/api/v1/engine-previews/{preview_id}/source-capture")
    async def preview_source(preview_id: str, request: Request):
        source = project_source(previews, preview_id)
        if source is None:
            raise AppError("PREVIEW_NOT_FOUND", "找不到工作流来源", status_code=404)
        run, job, execution = source
        return envelope({"schema_version": "lvw.comfy-source/1",
                         "model_run": run.model_dump(mode="json"),
                         "job": job.model_dump(mode="json"),
                         "engine_execution": execution.model_dump(mode="json")}, request.headers.get("X-Request-ID") or uuid.uuid4().hex)
    app.router.add_event_handler("shutdown", service.close)
    app.router.add_event_handler("shutdown", runtime.close)
    app.router.add_event_handler("shutdown", previews.close)
    app.router.add_event_handler("shutdown", comfy_runtime.close)

    @app.middleware("http")
    async def local_security_headers(request: Request, call_next):
        # TestClient is an in-process transport, never a production network identity.
        host = urlsplit("http://" + request.headers.get("host", ""))
        if request.client and request.client.host != "testclient":
            if request.client.host not in {"127.0.0.1", "::1"} or host.hostname not in {"127.0.0.1", "::1"}:
                return JSONResponse(status_code=403, content={"error": {"code": "ORIGIN_FORBIDDEN",
                    "message": "仅允许本机地址", "retryable": False, "details": {}}, "request_id": uuid.uuid4().hex})
        origin = request.headers.get("origin")
        if origin and (origin != "http://" + request.headers.get("host", "")):
            return JSONResponse(status_code=403, content={"error": {"code": "ORIGIN_FORBIDDEN",
                "message": "仅允许同源访问", "retryable": False, "details": {}}, "request_id": uuid.uuid4().hex})
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; media-src 'self' blob:; object-src 'none'; base-uri 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        return JSONResponse(status_code=exc.status_code, content={"error": {
            "code": exc.code, "message": exc.message, "retryable": exc.retryable,
            "details": exc.details}, "request_id": request_id})

    @app.exception_handler(BodyLimitExceeded)
    async def handle_body_limit(request: Request, exc: BodyLimitExceeded):
        return await handle_app_error(request, AppError("MEDIA_LIMIT_EXCEEDED", exc.detail, status_code=422))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        # A malformed request keeps the same envelope as every other error of
        # this service.
        details = {"errors": [{"loc": [str(part) for part in item.get("loc", ())],
                               "msg": str(item.get("msg", "")), "type": str(item.get("type", ""))}
                              for item in exc.errors()]}
        return await handle_app_error(request, AppError("INVALID_REQUEST", "请求内容不符合接口约定",
                                                         status_code=422, details=details))

    @app.get("/health")
    async def health(request: Request):
        return envelope({"status": "ok", "model": settings.model, "scope": "R1-unified", "build_id": identity},
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.get("/api/v1/capabilities")
    async def capabilities(request: Request):
        return envelope({"media": ["image", "video"], "modes": ["documentary", "realistic", "scifi",
                         "science", "cinematic", "stylized"], "targets": ["natural", "image", "video"],
                         "stage": "R1-unified", "build_id": identity,
                         "comfy_config": previews.config_signature()},
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.get("/api/v1/readiness")
    async def readiness(request: Request):
        value = await provider.readiness()
        try:
            service.ensure_resource_admission()
        except AppError:
            value = {**value, "ready": False, "reason": "RESOURCE_RELEASE_PENDING"}
        return envelope(value,
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.get("/api/v1/runtime/status")
    async def runtime_status(request: Request):
        return envelope(await runtime.status(),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    def require_runtime_control(request: Request) -> None:
        if request.headers.get("X-LVW-Control") != "local-ui":
            raise AppError("RUNTIME_CONTROL_FORBIDDEN", "Runtime control requires the local UI",
                           status_code=403)

    @app.post("/api/v1/runtime/ollama/start")
    async def runtime_start(request: Request):
        require_runtime_control(request)
        previews.assert_idle()
        return envelope(await service.runtime_control(runtime.start),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/runtime/resources/cleanup")
    async def runtime_cleanup(request: Request):
        require_runtime_control(request)
        if request.query_params or await request.body():
            raise AppError("INVALID_REQUEST", "资源清理不接受路径、进程或模型参数", status_code=422)
        # The preview admission is checked at the control handoff, after the
        # body was read, so a delayed request cannot cross the guard.
        previews.assert_idle()
        return envelope(await service.runtime_control(runtime.cleanup_resources, release_remaining=False),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/runtime/ollama/reset")
    async def runtime_reset(request: Request):
        require_runtime_control(request)
        previews.assert_idle()
        return envelope(await service.runtime_control(runtime.reset),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/runtime/ollama/stop")
    async def runtime_stop(request: Request):
        require_runtime_control(request)
        previews.assert_idle()
        return envelope(await service.runtime_control(runtime.stop),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/media", status_code=201)
    async def upload_media(request: Request, file: UploadFile,
                           idempotency_key: str = Header(min_length=1, max_length=128)):
        ref = await media.ingest(file, idempotency_key=idempotency_key)
        return envelope(ref, request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/shots", status_code=201)
    async def create_shot(body: ShotCreate, request: Request,
                           idempotency_key: str = Header(min_length=1, max_length=128)):
        shot = shots.create_shot(body, idempotency_key=idempotency_key)
        return envelope(shot, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.get("/api/v1/shots/{id}")
    async def get_shot(id: str, request: Request, response: Response):
        shot = shots.get_shot(id)
        response.headers["ETag"] = shot.etag
        return envelope(shot, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.put("/api/v1/shots/{id}")
    async def update_shot(id: str, body: ShotCreate, request: Request, response: Response,
                          if_match: str | None = Header(default=None, alias="If-Match")):
        shot = shots.update_shot(id, body, if_match=if_match)
        response.headers["ETag"] = shot.etag
        return envelope(shot, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.post("/api/v1/prompts/revisions", status_code=201)
    async def create_revision(body: RevisionCreate, request: Request,
                              idempotency_key: str = Header(min_length=1, max_length=128),
                              if_match: str | None = Header(default=None, alias="If-Match")):
        revision = shots.append_revision(body, idempotency_key=idempotency_key,
                                         if_match=if_match)
        return envelope(revision, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.get("/api/v1/prompts/revisions")
    async def list_revisions(request: Request, shot_id: str = Query(...),
                              limit: int | None = Query(default=None, ge=1, le=100),
                              cursor: str | None = Query(default=None)):
        page = shots.list_revisions(shot_id, limit=limit, cursor=cursor)
        return envelope(page, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.post("/api/v1/prompts/compile")
    async def compile_prompt(body: CompileRequest, request: Request):
        return envelope(compiler.compile(body), request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.get("/api/v1/prompts/revisions/{id}/export")
    async def export_revision(id: str, request: Request,
                              format: str = Query(default="json", pattern="^(json|txt)$")):
        exported = compiler.export_revision(shots, id, format)
        if format == "json":
            return envelope(exported, request.headers.get("X-Request-ID") or uuid.uuid4().hex)
        return Response(content=exported, media_type="text/plain")


    @app.get("/api/v1/prompts/revisions/{id}")
    async def get_revision(id: str, request: Request):
        revision = shots.get_revision(id)
        return envelope(revision, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    def require_local_ui(request: Request) -> None:
        """A write of the workbench comes from the local interface."""
        if request.headers.get("X-LVW-Control") != "local-ui":
            raise AppError("RUNTIME_CONTROL_FORBIDDEN", "工作台写入需要本地界面控制头",
                           status_code=403)


    @app.post("/api/v1/workbench/imports/v0", status_code=201)
    async def import_v0_document(body: V0ImportRequest, request: Request,
                                  idempotency_key: str = Header(min_length=1, max_length=128)):
        require_local_ui(request)
        document = workbench.import_v0(body, idempotency_key=idempotency_key)
        return envelope(document, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.get("/api/v1/workbench/documents")
    async def list_documents(request: Request,
                              limit: int | None = Query(default=None, ge=1, le=100),
                              cursor: str | None = Query(default=None)):
        page = workbench.list_documents(limit=limit, cursor=cursor)
        return envelope(page, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.post("/api/v1/workbench/documents", status_code=201)
    async def save_document(body: SaveRequest, request: Request,
                            idempotency_key: str = Header(min_length=1, max_length=128)):
        require_local_ui(request)
        document = workbench.save_document(body, shot_id=None, if_match=None,
                                           idempotency_key=idempotency_key)
        return envelope(document, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.get("/api/v1/workbench/documents/{id}")
    async def get_document(id: str, request: Request):
        document = workbench.get_document(id)
        return envelope(document, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.put("/api/v1/workbench/documents/{id}")
    async def update_document(id: str, body: SaveRequest, request: Request,
                              idempotency_key: str = Header(min_length=1, max_length=128),
                              if_match: str | None = Header(default=None, alias="If-Match")):
        require_local_ui(request)
        document = workbench.save_document(body, shot_id=id, if_match=if_match,
                                           idempotency_key=idempotency_key)
        return envelope(document, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.get("/api/v1/workbench/documents/{id}/revisions")
    async def list_document_revisions(id: str, request: Request,
                                      limit: int | None = Query(default=None, ge=1, le=100),
                                      cursor: str | None = Query(default=None)):
        page = workbench.list_document_revisions(id, limit=limit, cursor=cursor)
        return envelope(page, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.get("/api/v1/workbench/documents/{id}/revisions/{revision_id}")
    async def get_document_revision(id: str, revision_id: str, request: Request):
        document = workbench.get_document_revision(id, revision_id)
        return envelope(document, request.headers.get("X-Request-ID") or uuid.uuid4().hex)


    @app.post("/api/v1/jobs/analyze", status_code=202)
    async def analyze(body: AnalyzeRequest, request: Request, background_tasks: BackgroundTasks,
                      idempotency_key: str = Header(min_length=1, max_length=128)):
        previews.assert_idle()
        service.ensure_resource_admission()
        ready = await provider.readiness()
        if not ready["ready"]:
            raise AppError("MODEL_UNAVAILABLE", "本地视觉模型尚未就绪", status_code=503,
                           retryable=True, details={"model": ready["model"],
                                                    "reason": ready["reason"]})
        # The readiness probe was awaited. A workflow preview may have taken
        # the machine in the meantime, so the admission is checked again right
        # before the legacy owner submits its work.
        previews.assert_idle()
        job = service.submit(body, idempotency_key)
        if job.status == "queued":
            background_tasks.add_task(service.run, job.id, body)
        return envelope(job, request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.get("/api/v1/jobs/{id}")
    async def get_job(id: str, request: Request):
        return envelope(service.get_job(id), request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/jobs/{id}/cancel")
    async def cancel_job(id: str, request: Request,
                         idempotency_key: str = Header(min_length=1, max_length=128)):
        require_runtime_control(request)
        return envelope(service.cancel(id), request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.get("/api/v1/media/{id}")
    async def get_media(id: str, request: Request):
        ref, _ = media.get(id)
        return envelope(ref, request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.get("/api/v1/model-runs/{id}")
    async def get_run(id: str, request: Request):
        return envelope(service.get_run(id), request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    # ---- optional Comfy/Qwen workflow preview -------------------------
    # A separate, optional entry. It never touches the Ollama provider and it
    # never runs next to the old analysis, the resource cleanup or a service
    # switch: the owners are serialized by the thin guards above.

    # ---- the lifecycle of the local Comfy service -------------------------
    # A narrow, local management entry of the service this product may own.
    # The configuration comes from the server side applied connection; the
    # request carries no path, no process and no command.

    async def require_empty_request(request: Request) -> None:
        if request.query_params or await request.body():
            raise AppError("INVALID_REQUEST", "服务启停不接受路径、进程或命令参数",
                           status_code=422)

    @app.get("/api/v1/runtime/comfy/status")
    async def comfy_runtime_status(request: Request):
        return envelope(await comfy_runtime.status(),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/runtime/comfy/start")
    async def comfy_runtime_start(request: Request):
        require_runtime_control(request)
        await require_empty_request(request)
        previews.assert_idle()
        return envelope(await service.runtime_control(comfy_runtime.start),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/runtime/comfy/stop")
    async def comfy_runtime_stop(request: Request):
        require_runtime_control(request)
        await require_empty_request(request)
        previews.assert_idle()
        return envelope(await service.runtime_control(comfy_runtime.stop),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/runtime/comfy/reset")
    async def comfy_runtime_reset(request: Request):
        require_runtime_control(request)
        await require_empty_request(request)
        previews.assert_idle()
        return envelope(await service.runtime_control(comfy_runtime.reset),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.get("/api/v1/engine-previews/status")
    async def engine_preview_status(request: Request):
        return envelope(await previews.status(),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.get("/api/v1/engine-previews/locations")
    async def engine_locations(request: Request):
        return envelope(previews.locations_payload(),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/engine-previews/connection")
    async def engine_connection(body: EngineConnectionRequest, request: Request):
        require_runtime_control(request)
        if comfy_runtime.owns_generation():
            # The ownership of a running generation is never lost by editing
            # the configuration of the connection.
            raise AppError("COMFY_RUNTIME_OWNED",
                           "本工作台正在管理本机 Comfy，请先停止该服务再切换连接",
                           status_code=409)
        current = previews.apply_connection(body.root_id, body.endpoint, body.enabled)
        return envelope({"current": current, "status": await previews.status()},
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/engine-previews", status_code=202)
    async def create_engine_preview(body: EnginePreviewRequest, request: Request,
                                    campaign_sample_id: str | None = Header(default=None,
                                        alias="X-LVW-Campaign-Sample-ID"),
                                    idempotency_key: str | None = Header(default=None,
                                        alias="Idempotency-Key")):
        return envelope(await previews.submit(body.media_id, body.profile_id,
                                              campaign_sample_id=campaign_sample_id,
                                              idempotency_key=idempotency_key),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.get("/api/v1/engine-previews/requests/{idempotency_key}")
    async def get_engine_preview_request(idempotency_key: str, request: Request):
        return envelope(previews.get_submission_request(idempotency_key),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.get("/api/v1/engine-previews/{id}")
    async def get_engine_preview(id: str, request: Request):
        return envelope(previews.get(id), request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    @app.post("/api/v1/engine-previews/{id}/cancel")
    async def cancel_engine_preview(id: str, request: Request):
        require_runtime_control(request)
        return envelope(previews.cancel(id),
                        request.headers.get("X-Request-ID") or uuid.uuid4().hex)

    static_root = settings.static_root
    if static_root and (static_root / "index.html").is_file():
        app.mount("/", StaticFiles(directory=static_root, html=True), name="frontend")
    return app


def default_app() -> FastAPI:
    package_root = Path(__file__).resolve().parents[2]
    return create_app(Settings.local(static_root=package_root / "frontend" / "dist"))


app = default_app()

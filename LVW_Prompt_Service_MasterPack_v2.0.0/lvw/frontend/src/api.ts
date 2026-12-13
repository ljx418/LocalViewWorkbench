import type { WorkbenchDocument, WorkbenchDocumentPage, WorkbenchSaveRequest, ComfySourceReply, CompileResult, CompileTarget, CompileRendering, PromptSpec } from "./types";
import type { ApiEnvelope, CleanupResult, ComfyRuntimeStatus, ContentProfile, EngineConnection, EngineLocations, EnginePreview, EnginePreviewStatus, Job, MediaRef, ModelRun, Mode, Readiness, RuntimeStatus } from "./types";

export const MAX_V0_IMPORT_FILE_BYTES = 1024 * 1024;

export class ApiError extends Error {
  code: string;
  retryable: boolean;

  constructor(code: string, message: string, retryable = false) {
    super(message);
    this.code = code;
    this.retryable = retryable;
  }
}

async function read<T>(response: Response): Promise<T> {
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(payload?.error?.code ?? (response.status === 404 ? "ENDPOINT_NOT_FOUND" : `HTTP_${response.status}`),
      payload?.error?.message ?? "请求失败", payload?.error?.retryable ?? false);
  }
  if (!payload || typeof payload !== "object" || !("data" in payload)) throw new ApiError("INVALID_RESPONSE", "后端返回了无法读取的结果");
  return (payload as ApiEnvelope<T>).data;
}

function key(prefix: string): string {
  return `${prefix}-${crypto.randomUUID()}`;
}

export async function uploadMedia(file: File, signal?: AbortSignal): Promise<MediaRef> {
  const body = new FormData();
  body.append("file", file);
  return read(await fetch("/api/v1/media", {
    method: "POST", body, signal, headers: { "Idempotency-Key": key("upload") },
  }));
}

export async function getReadiness(signal?: AbortSignal): Promise<Readiness> {
  return read(await fetch("/api/v1/readiness", { signal }));
}

export async function getRuntimeStatus(signal?: AbortSignal): Promise<RuntimeStatus> {
  return read(await fetch("/api/v1/runtime/status", { signal }));
}

export async function cleanupResources(): Promise<CleanupResult> {
  return read(await fetch("/api/v1/runtime/resources/cleanup", {
    method: "POST", headers: { "X-LVW-Control": "local-ui" },
  }));
}

export async function controlOllama(action: "start" | "reset" | "stop",
                                    signal?: AbortSignal): Promise<RuntimeStatus> {
  return read(await fetch(`/api/v1/runtime/ollama/${action}`, {
    method: "POST", signal, headers: { "X-LVW-Control": "local-ui" },
  }));
}

// ---- the lifecycle of the local Comfy service ---------------------------
// The request carries no path, no process and no command. The configuration
// is the server side applied connection.

export async function getComfyRuntimeStatus(signal?: AbortSignal): Promise<ComfyRuntimeStatus> {
  return read(await fetch("/api/v1/runtime/comfy/status", { signal }));
}

export async function controlComfyRuntime(action: "start" | "stop" | "reset",
                                           signal?: AbortSignal): Promise<ComfyRuntimeStatus> {
  return read(await fetch(`/api/v1/runtime/comfy/${action}`, {
    method: "POST", signal, headers: { "X-LVW-Control": "local-ui" },
  }));
}

export async function startAnalysis(mediaRefId: string, mode: Mode, contentProfile: ContentProfile,
                                    customGuidance: string, signal?: AbortSignal): Promise<Job> {
  return read(await fetch("/api/v1/jobs/analyze", {
    method: "POST", signal,
    headers: { "Content-Type": "application/json", "Idempotency-Key": key("analysis") },
    body: JSON.stringify({ media_ref_id: mediaRefId, shot_id: null, mode,
      config_profile: "local-default", content_profile: contentProfile,
      custom_guidance: customGuidance }),
  }));
}

export async function getJob(id: string, signal?: AbortSignal): Promise<Job> {
  return read(await fetch(`/api/v1/jobs/${encodeURIComponent(id)}`, { signal }));
}

export async function cancelJob(id: string): Promise<Job> {
  return read(await fetch(`/api/v1/jobs/${encodeURIComponent(id)}/cancel`, {
    method: "POST", keepalive: true, headers: { "Idempotency-Key": key("cancel"), "X-LVW-Control": "local-ui" },
  }));
}

export async function getModelRun(id: string, signal?: AbortSignal): Promise<ModelRun> {
  return read(await fetch(`/api/v1/model-runs/${encodeURIComponent(id)}`, { signal }));
}

export async function waitForJob(initial: Job, signal?: AbortSignal, onProgress?: (job: Job) => void): Promise<Job> {
  let job = initial;
  const terminal = new Set(["succeeded", "partial", "failed", "cancelled", "interrupted"]);
  while (!terminal.has(job.status)) {
    onProgress?.(job);
    await new Promise<void>((resolve, reject) => {
      if (signal?.aborted) { reject(new DOMException("Aborted", "AbortError")); return; }
      const abort = () => { window.clearTimeout(timer); reject(new DOMException("Aborted", "AbortError")); };
      const timer = window.setTimeout(() => { signal?.removeEventListener("abort", abort); resolve(); }, 450);
      signal?.addEventListener("abort", abort, { once: true });
    });
    job = await getJob(job.id, signal);
  }
  return job;
}

// Compatibility for the accepted single-image entry.
export const uploadImage = uploadMedia;

// ---- optional Comfy/Qwen workflow preview -------------------------------
// The request carries the media reference and the fixed profile only. The
// endpoint, the model and the graph stay on the server.

export async function getEnginePreviewStatus(signal?: AbortSignal): Promise<EnginePreviewStatus> {
  return read(await fetch("/api/v1/engine-previews/status", { signal }));
}

export async function getEngineLocations(signal?: AbortSignal): Promise<EngineLocations> {
  return read(await fetch("/api/v1/engine-previews/locations", { signal }));
}

export async function applyEngineConnection(rootId: string, endpoint: string,
                                             enabled: boolean): Promise<{ current: EngineConnection; status: EnginePreviewStatus }> {
  return read(await fetch("/api/v1/engine-previews/connection", {
    method: "POST", headers: { "Content-Type": "application/json", "X-LVW-Control": "local-ui" },
    body: JSON.stringify({ root_id: rootId, endpoint, enabled }),
  }));
}

export async function startEnginePreview(mediaId: string, profileId: string,
                                         signal?: AbortSignal): Promise<EnginePreview> {
  return read(await fetch("/api/v1/engine-previews", {
    method: "POST", signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ media_id: mediaId, profile_id: profileId }),
  }));
}

export async function getEnginePreview(id: string, signal?: AbortSignal): Promise<EnginePreview> {
  return read(await fetch(`/api/v1/engine-previews/${encodeURIComponent(id)}`, { signal }));
}

/** A status read is repeatable; bound one stalled read so it cannot freeze the
 * only poller for an otherwise completed preview. An owner signal can still
 * cancel the read when its file/request identity is replaced. */
export async function getEnginePreviewBounded(id: string, signal?: AbortSignal,
                                               timeoutMs = 12000): Promise<EnginePreview> {
  const controller = new AbortController();
  const forwardAbort = () => controller.abort(signal?.reason);
  if (signal?.aborted) forwardAbort();
  else signal?.addEventListener("abort", forwardAbort, { once: true });
  const timeout = globalThis.setTimeout(() => {
    controller.abort(new DOMException("Preview status read timed out", "TimeoutError"));
  }, timeoutMs);
  try {
    return await getEnginePreview(id, controller.signal);
  } finally {
    globalThis.clearTimeout(timeout);
    signal?.removeEventListener("abort", forwardAbort);
  }
}

export async function cancelEnginePreview(id: string, signal?: AbortSignal): Promise<EnginePreview> {
  return read(await fetch(`/api/v1/engine-previews/${encodeURIComponent(id)}/cancel`, {
    method: "POST", headers: { "X-LVW-Control": "local-ui" }, signal,
  }));
}

// Ambiguous save responses keep the original idempotency key in the editor.
async function workbenchRequest<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try { response = await fetch(path, init); }
  catch { throw new ApiError("NETWORK_ERROR", "本机请求未确认，原稿仍保留；重试会复用操作标识。", true); }
  return read<T>(response);
}
export async function getComfySource(id: string): Promise<ComfySourceReply> {
  return workbenchRequest(`/api/v1/engine-previews/${encodeURIComponent(id)}/source-capture`);
}

export async function compilePrompt(spec: PromptSpec, target: CompileTarget,
                                     rendering: CompileRendering): Promise<CompileResult> {
  return workbenchRequest("/api/v1/prompts/compile", { method: "POST",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify({ spec, target, rendering }) });
}

export async function importV0Document(title: string, v0Json: string,
                                       idempotencyKey: string): Promise<WorkbenchDocument> {
  return workbenchRequest("/api/v1/workbench/imports/v0", { method: "POST",
    headers: { "Content-Type": "application/json", "X-LVW-Control": "local-ui",
      "Idempotency-Key": idempotencyKey }, body: JSON.stringify({ title, v0_json: v0Json }) });
}
// -- the workbench: the documents of the user on the local database ------
function pageQuery(limit?: number, cursor?: string | null): string {
  const query = new URLSearchParams();
  if (limit !== undefined) query.set("limit", String(limit));
  if (cursor) query.set("cursor", cursor);
  const text = query.toString();
  return text ? `?${text}` : "";
}

export async function listWorkbenchDocuments(limit?: number, cursor?: string | null,
                                             signal?: AbortSignal): Promise<WorkbenchDocumentPage> {
  return workbenchRequest(`/api/v1/workbench/documents${pageQuery(limit, cursor)}`, { signal });
}

export async function getWorkbenchDocument(id: string, signal?: AbortSignal): Promise<WorkbenchDocument> {
  return workbenchRequest(`/api/v1/workbench/documents/${encodeURIComponent(id)}`, { signal });
}

export async function saveWorkbenchDocument(document: WorkbenchSaveRequest,
                                             options: { id?: string | null; ifMatch?: string | null;
                                                        idempotencyKey: string },
                                             signal?: AbortSignal): Promise<WorkbenchDocument> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    "Idempotency-Key": options.idempotencyKey,
    "X-LVW-Control": "local-ui",
  };
  if (options.ifMatch) headers["If-Match"] = options.ifMatch;
  const path = options.id
    ? `/api/v1/workbench/documents/${encodeURIComponent(options.id)}`
    : "/api/v1/workbench/documents";
  return workbenchRequest(path, {
    method: options.id ? "PUT" : "POST", headers, signal, body: JSON.stringify(document),
  });
}

export async function listWorkbenchRevisions(id: string, limit?: number, cursor?: string | null,
                                              signal?: AbortSignal): Promise<WorkbenchDocumentPage> {
  const path = `/api/v1/workbench/documents/${encodeURIComponent(id)}/revisions`;
  return workbenchRequest(`${path}${pageQuery(limit, cursor)}`, { signal });
}

export async function getWorkbenchRevision(id: string, revisionId: string,
                                            signal?: AbortSignal): Promise<WorkbenchDocument> {
  const path = `/api/v1/workbench/documents/${encodeURIComponent(id)}/revisions/${encodeURIComponent(revisionId)}`;
  return workbenchRequest(path, { signal });
}


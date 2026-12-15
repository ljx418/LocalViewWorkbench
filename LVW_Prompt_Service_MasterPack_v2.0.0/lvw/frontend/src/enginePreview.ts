import type { Draft } from "./domain";
import type { ComfyRuntimeState, ComfyRuntimeStatus, EngineConnection, EngineKind, EnginePreview, EnginePreviewError, EnginePreviewShot, EnginePreviewStatus, RuntimeStatus } from "./types";

/** The default fixed profile of the optional Comfy workflow preview.
 * The user-approved V0-LU route is the Qwen3.5-9B local Comfy profile; the
 * retired H3 profile is never selected automatically and never used as a
 * fallback. */
export const COMFY_PROFILE_ID = "comfy-qwen35-9b-v1";
const PREVIEW_READ_RETRY_BASE_MS = 1200;
const PREVIEW_READ_RETRY_MAX_MS = 15000;

/** Back off repeatable status reads without abandoning the accepted request.
 * A status-read retry never repeats the underlying Comfy inference. */
export function previewReadRetryDelayMs(consecutiveFailures: number): number {
  const failures = Number.isFinite(consecutiveFailures)
    ? Math.max(1, Math.floor(consecutiveFailures)) : 1;
  return Math.min(PREVIEW_READ_RETRY_MAX_MS,
    PREVIEW_READ_RETRY_BASE_MS * 2 ** Math.min(failures - 1, 4));
}

export const TERMINAL_PHASES = ["succeeded", "failed", "cancelled"];

export function isTerminalPhase(phase: string): boolean {
  return TERMINAL_PHASES.includes(phase);
}

/**
 * The tracked state of one request. It is separate from the result that the
 * page shows: a request can still be running while its result was withdrawn.
 */
export interface RunState {
  phase: string;
  execution_state: string;
  cleanup_state: string;
}

export interface TrackedRun extends RunState {
  id: string;
  prompt_id: string | null;
  error: EnginePreviewError | null;
  warnings: string[];
}

/**
 * A run is settled when its phase is terminal and neither the remote
 * execution nor the cleanup of that run is still in flight. A request that
 * never started an execution is settled once it failed or was cancelled and
 * its cleanup is released.
 */
export function isSettledRun(run: RunState | null): boolean {
  if (!run || !isTerminalPhase(run.phase)) return false;
  if (run.execution_state === "running") return false;
  if (run.cleanup_state === "pending") return false;
  return true;
}

/** The admission of the machine is still held by this run. */
export function holdsAdmission(run: RunState | null): boolean {
  if (!run) return false;
  return run.execution_state === "unknown" || run.cleanup_state === "unknown"
    || run.cleanup_state === "pending";
}

/**
 * The read of a run ends only when the cleanup of that run is proven or
 * explicitly unknown. A transient unknown keeps the read going, so a later
 * terminal state is still observed.
 */
export function isPollingFinished(run: RunState | null): boolean {
  if (!run || !isTerminalPhase(run.phase)) return false;
  return run.cleanup_state === "released" || run.cleanup_state === "unknown";
}

export function isStaleResponse(epoch: number, currentEpoch: number): boolean {
  return epoch !== currentEpoch;
}

/** The local stage of one request. */
export type LocalPhase = "idle" | "uploading" | "submitting" | "accepted" | "submitting_unknown";

/**
 * Whether this page still owns a request.
 *
 * An explicit failure ends the local stage at once. A transport unknown keeps
 * the stage open and follows the admission of the service, because the
 * service may still be working.
 */
export function computeBusy(phase: LocalPhase, run: RunState | null,
                            admissionBlocked: boolean | null): boolean {
  if (phase === "uploading" || phase === "submitting" || phase === "accepted") return true;
  if (phase === "submitting_unknown") return admissionBlocked === true;
  return run !== null && !isSettledRun(run);
}

/**
 * Whether a request may still be created after the upload returned.
 *
 * A cancel that arrived during the upload withdraws the creation: the
 * returned upload must not trigger a request.
 */
export function mayCreateRequest(cancelRequested: boolean): boolean {
  return !cancelRequested;
}

/**
 * What the page knows about a request that did not answer.
 *
 * A refused upload never sent anything, so the local request ends. A lost
 * create receipt leaves the outcome unknown: the service may still work, so
 * the admission of the service keeps the machine protected.
 */
export function classifyCreateOutcome(stage: LocalPhase, explicitAnswer: boolean): "idle" | "unknown" {
  if (stage === "uploading") return "idle";
  return explicitAnswer ? "idle" : "unknown";
}

export function previewStatusText(run: RunState | null): string {
  if (!run) return "还没有运行工作流分析。";
  switch (run.phase) {
    case "queued": return "已排队，等待本机 Comfy 接收。";
    case "running": return run.execution_state === "running"
      ? "工作流正在本机执行。" : "正在准备本轮输入。";
    case "succeeded": return "本次请求已完成。";
    case "cancelled": return holdsAdmission(run)
      ? "已撤销本次结果发布；远端推理终态仍未确认，未谎称已停止。"
      : "已按你的取消意图撤销本次结果发布。";
    case "failed": return "本次工作流分析没有完成。";
    default: return "状态未知。";
  }
}

export function previewErrorText(run: { error: EnginePreviewError | null } | null): string {
  if (!run?.error) return "";
  const { code, message } = run.error;
  return code ? `${message}（${code}）` : message;
}

export function executionStateText(run: RunState | null): string {
  if (!run) return "";
  switch (run.execution_state) {
    case "not_started": return "推理尚未开始";
    case "running": return "推理执行中，远端终态未确认";
    case "terminal": return "推理终态已确认";
    case "unknown": return "推理终态未知";
    default: return "";
  }
}

export function cleanupStateText(run: RunState | null): string {
  if (!run) return "";
  switch (run.cleanup_state) {
    case "not_started": return "本轮临时文件尚未清理";
    case "pending": return "本轮临时文件清理待确认";
    case "released": return "本轮临时文件已清理";
    case "unknown": return "本轮临时文件清理未确认";
    default: return "";
  }
}

/**
 * The engine the page starts with.
 *
 * CHANGE-COMFY-PRIMARY-01 (ADR-25): Comfy is the only selectable route of
 * this page. The first start, a failed metadata read, the recommendation of
 * the service and an older stored choice all resolve to Comfy. Ollama is
 * deferred to V3 and is never selected silently.
 */
export const PRIMARY_ENGINE: EngineKind = "comfy";

/** The engine whose compatibility is planned for V3 and is paused here. */
export const DEFERRED_ENGINE: EngineKind = "ollama";

/** The words of the page about the deferred engine. */
export const DEFERRED_ENGINE_NOTE = "V3兼容规划，当前暂停";

export function resolveEngine(current: EngineKind | null, chosen: boolean,
                              recommended: EngineKind): EngineKind {
  // The arguments are kept, so the callers and their tests keep their shape.
  // None of them may move this page away from the primary route.
  void current; void chosen; void recommended;
  return PRIMARY_ENGINE;
}

/**
 * The top bar text of the Comfy engine.
 *
 * Every state is named on its own: the service being reachable is not the
 * same as the nodes being there, the model being registered or the model
 * being resident in the memory.
 */
/**
 * Whether a new analysis may run.
 *
 * A failed metadata read or the local disconnect keeps it disabled, and the
 * button and the handler use this one value.
 */
export function analysisAllowedState(ready: boolean | null, readFailed: boolean,
                                    locallyDisabled: boolean): boolean {
  return !readFailed && !locallyDisabled && ready === true;
}

/**
 * Whether an accepted runtime observation is an authoritative negative.
 *
 * The production DTO defines the eligibility of the provider: the service
 * must be reachable and the model must be ready. An accepted answer that
 * says otherwise is as authoritative as a failed read.
 */
export function observationIsNegative(runtime: RuntimeStatus | null): boolean {
  if (!runtime) return true;
  const reason = runtime.ollama.reason;
  const reachable = reason !== "OLLAMA_UNAVAILABLE";
  return !reachable || !runtime.ollama.model_ready;
}

/** The reason a new analysis may not run, in the words of the page. */
export function analysisRefusalText(readFailed: boolean, reason: string | null,
                                    admissionReason: string | null = null,
                                    reachable: boolean | null = null,
                                    modelRegistered: boolean | null = null): string {
  if (readFailed) return "最近一次本机状态读取失败，请先在「本地模型环境」里检查环境。";
  if (reason === "MODEL_NOT_INSTALLED" || reason === "MODEL_IDENTITY_AMBIGUOUS") {
    return "本机 Ollama 没有可用的视觉模型，请先在「本地模型环境」里检查环境。";
  }
  if (reason === "RESOURCE_RELEASE_PENDING") {
    // Only the facts that are actually known are claimed. The service and
    // the model may both be unknown here.
    return ollamaFactsText(reachable, modelRegistered) + "，但资源准入尚未通过："
      + (ollamaAdmissionLabel(admissionReason) || "请先完成资源清理。");
  }
  return "本页已断开与本机 Ollama 的连接，请先在「本地模型环境」里检查环境。";
}

export interface Readiness {
  ready: boolean;
  reason: string;
}

/**
 * The effective readiness of one media kind.
 *
 * The run needs a usable and trusted directory, the nodes of that kind, the
 * registered model, a verifiably idle queue and a machine that is not held
 * by an unknown run. A directory record alone is never readiness.
 */
export function comfyRunReadiness(status: EnginePreviewStatus | null,
                                 kind: "image" | "video"): Readiness {
  if (!status) return { ready: false, reason: "正在检查本机 Comfy 服务" };
  if (status.service_state === "disabled") return { ready: false, reason: "本项目已与本机 Comfy 断开" };
  if (status.service_state !== "online") return { ready: false, reason: "本机 Comfy 服务未响应" };
  if (status.path_state !== "configured") return { ready: false, reason: "选择的本机 Comfy 目录没有可用的 input 目录" };
  if (status.model_state !== "registered") return { ready: false, reason: `本机未登记固定权重（${status.model}）` };
  // An outstanding or unknown admission keeps the machine blocked.
  if (status.admission_blocked) return { ready: false, reason: "上一轮执行或清理未确认" };
  // An unread queue is not an idle queue.
  if (status.queue_busy === null) return { ready: false, reason: "Comfy 队列状态未知" };
  if (status.queue_busy) return { ready: false, reason: "Comfy 队列忙" };
  const kindReady = status.effective_readiness?.[kind] ?? status.available_by_kind?.[kind];
  if (kindReady === false) return { ready: false, reason: "该素材类型的工作流节点不齐" };
  return { ready: true, reason: "" };
}

export function comfyEngineStatusText(status: EnginePreviewStatus | null,
                                       kind: "image" | "video" = "image"): string {
  if (!status) return "正在检查本机 Comfy 服务";
  const readiness = comfyRunReadiness(status, kind);
  if (!readiness.ready) return `${readiness.reason}，可人工编辑`;
  return "Comfy可分析（按需加载）";
}

export interface StatusDecision {
  status: EnginePreviewStatus | null;
  revision: number;
}

/** The connection tuple that the service confirmed last. */
export type ConnectionTuple = EngineConnection;

export interface ObservationGate {
  /** Take a token before a request is issued. */
  issue(): number;
  /** Whether the answer of that token may still change the observation. */
  accepts(token: number): boolean;
  /** Release the ownership of exactly this token. */
  settle(token: number): void;
  /** Whether an observation of this provider is in flight. */
  busy(): boolean;
}

/**
 * The ordering owner of the observations of one provider.
 *
 * Every read takes a token before its request is issued and only the newest
 * token may change the observation, so an older answer that arrives late
 * cannot restore a readiness that a newer failure has already invalidated.
 * The gate also owns the reads that are in flight: a background poll skips
 * while an observation of that provider is outstanding, so a foreground read
 * is never superseded by the next tick and a slow read can still finish.
 */
export function createObservationGate(): ObservationGate {
  let latest = 0;
  const inFlight = new Set<number>();
  return {
    issue: () => {
      const token = ++latest;
      inFlight.add(token);
      return token;
    },
    accepts: (token: number) => token === latest,
    settle: (token: number) => { inFlight.delete(token); },
    busy: () => inFlight.size > 0,
  };
}

/** Whether a status may be accepted as a fresh observation of the service. */
export function acceptsObservation(decision: ConnectionDecision, status: EnginePreviewStatus | null): boolean {
  if (!status) return false;
  return (status.connection?.revision ?? 0) >= decision.revision;
}

export interface ConnectionDecision {
  /** The status that is shown. */
  status: EnginePreviewStatus | null;
  /** The connection tuple that the service confirmed last. */
  confirmed: ConnectionTuple | null;
  /** The highest revision that was accepted. */
  revision: number;
}

/**
 * Accept one answer of the service.
 *
 * The displayed status and the confirmed connection tuple move together and
 * only forward: the tuple of an accepted status is the actual connection of
 * the service, and a stale status, a stale action answer or the initial
 * locations can never roll it back. The tuple that the reconnect and the
 * disconnect use is therefore the newest accepted one.
 */
export function acceptConnection(current: ConnectionDecision, status: EnginePreviewStatus | null,
                                 tuple: ConnectionTuple | null): ConnectionDecision {
  let revision = current.revision;
  let confirmed = current.confirmed;
  for (const candidate of [status?.connection ?? null, tuple]) {
    if (!candidate || typeof candidate.revision !== "number") continue;
    if (candidate.revision >= revision) {
      revision = candidate.revision;
      confirmed = { root_id: candidate.root_id ?? null, endpoint: candidate.endpoint,
                    enabled: candidate.enabled, revision: candidate.revision };
    }
  }
  const statusRevision = status?.connection?.revision ?? 0;
  const displayed = status && statusRevision >= current.revision ? status : current.status;
  return { status: displayed, confirmed, revision };
}

export type EnvironmentKind = "comfy" | "ollama";

export interface EnvironmentInput {
  engine: EnvironmentKind;
  kind: "image" | "video";
  comfy: EnginePreviewStatus | null;
  /** The last read of the Comfy metadata failed. The old values are kept
   *  for the details, but they are not a fresh observation. */
  comfyFailed: boolean;
  ollamaReady: boolean | null;
  ollamaReachable: boolean | null;
  ollamaReasonText: string;
  ollamaDisabled: boolean;
  analyzing: boolean;
}

export interface RuntimeObservation {
  /** The value of the last successful read, kept for the diagnostics. */
  runtime: RuntimeStatus | null;
  /** The last read failed, so the values are not a fresh observation. */
  failed: boolean;
  ready: boolean | null;
  reachable: boolean | null;
  /** The model is registered on the service. */
  modelRegistered: boolean | null;
  /** The concrete cause of a closed admission. */
  admissionReason: string | null;
  reason: string | null;
  reasonText: string;
  admissionText: string;
}

/**
 * The observation of one runtime read.
 *
 * A failed read is not an observation: the reachability and the readiness
 * stay unknown, while the last known values are kept for the details.
 */
/**
 * The reachability of the service, as a fact.
 *
 * The value of the service is used when the backend reports it. An older
 * backend does not report it, so only a reason that *proves* it may be used;
 * a composite summary of a blocked admission proves nothing and stays unknown.
 */
export function ollamaReachableFact(ollama: RuntimeStatus["ollama"]): boolean | null {
  if (typeof ollama.reachable === "boolean") return ollama.reachable;
  if (ollama.reason === "OLLAMA_UNAVAILABLE") return false;
  if (ollama.reason === "MODEL_NOT_INSTALLED" || ollama.reason === "MODEL_IDENTITY_AMBIGUOUS") {
    return true;
  }
  if (ollama.reason === null || ollama.reason === undefined) return true;
  return null;
}

/**
 * Whether the model is registered on the service, as a fact.
 *
 * An unreachable service cannot answer the question, so the fact stays
 * unknown there and is never a false one.
 */
export function ollamaModelRegisteredFact(ollama: RuntimeStatus["ollama"]): boolean | null {
  if (typeof ollama.model_registered === "boolean") return ollama.model_registered;
  if (ollama.model_registered === null) return null;
  if (ollama.reason === "MODEL_NOT_INSTALLED") return false;
  if (ollama.reason === null || ollama.reason === undefined) return true;
  // An ambiguous identity and a failed registry read cannot answer the
  // question. The concrete reason is kept beside it.
  return null;
}

export function runtimeObservation(runtime: RuntimeStatus | null, failed: boolean): RuntimeObservation {
  if (failed || !runtime) {
    return { runtime, failed: true, ready: null, reachable: null, modelRegistered: null,
             admissionReason: null, reason: null, reasonText: "", admissionText: "" };
  }
  const reason = runtime.ollama.reason;
  const admissionReason = runtime.ollama.admission_reason ?? null;
  // The reachability is the fact of the service, not a guess from the
  // summary of the reason. An older backend does not report the model
  // registration: that fact then stays unknown.
  return { runtime, failed: false, ready: Boolean(runtime.ollama.model_ready),
           reachable: ollamaReachableFact(runtime.ollama),
           modelRegistered: ollamaModelRegisteredFact(runtime.ollama),
           admissionReason, reason,
           reasonText: ollamaReasonLabel(reason),
           admissionText: ollamaAdmissionLabel(admissionReason) };
}

/** The Chinese explanation of an Ollama reason, without the raw enum. */
export function ollamaReasonLabel(reason: string | null): string {
  if (!reason) return "";
  if (reason === "OLLAMA_UNAVAILABLE") return "本机 Ollama 服务不可达";
  if (reason === "MODEL_NOT_INSTALLED") return "本机 Ollama 没有安装该视觉模型，请在高级管理中启动服务或安装模型";
  if (reason === "MODEL_IDENTITY_AMBIGUOUS") return "本机 Ollama 上有多个同名模型，无法确定使用哪一个";
  if (reason === "OLLAMA_INVALID_RESPONSE") return "本机 Ollama 的模型登记信息读取失败，是否登记未知";
  if (reason === "RESOURCE_RELEASE_PENDING") return "资源释放尚未确认，请先完成资源清理";
  return "本机 Ollama 的视觉模型尚未就绪";
}

/**
 * The Chinese explanation of the concrete cause of a closed admission.
 *
 * The admission is a different fact from the model: a service that answers
 * and a registered model can still be closed for a new analysis.
 */
export function ollamaAdmissionLabel(reason: string | null): string {
  if (!reason) return "";
  if (reason === "LEASE_RETAINED") return "上一轮分析的资源释放尚未确认";
  if (reason === "NATIVE_CLEANUP_PENDING") return "本机模型服务的清理终态尚未确认";
  if (reason === "GENERATION_TERMINAL_UNKNOWN") return "本机模型进程的终态尚未证明";
  if (reason === "NATIVE_TERMINAL_UNKNOWN" || reason === "NATIVE_TERMINAL_CLAIMED") {
    return "本机模型进程的终态尚未证明";
  }
  if (reason === "NATIVE_READER_EOF" || reason === "NATIVE_READER_ERROR"
      || reason === "NATIVE_READER_CANCELLED" || reason === "NATIVE_READER_ABSENT") {
    return "本机模型进程的控制管道没有读到结尾";
  }
  if (reason === "NATIVE_PROTOCOL_ERROR" || reason.startsWith("NATIVE_PROTOCOL_")) {
    return "本机模型进程的协议记录异常";
  }
  if (reason === "NATIVE_CONTROL_CHANNEL_ABSENT") return "本机模型进程的控制通道缺失";
  if (reason === "PRELAUNCH_REFUSED") return "本机模型进程在启动前被拒绝";
  if (reason === "NATIVE_ROOT_NOT_READY") return "本机模型进程还在启动";
  if (reason === "NATIVE_JOB_IDENTITY_MISSING") return "本机模型进程的身份还没有绑定";
  if (reason === "NATIVE_STOP_REQUESTED") return "本机模型进程正在停止";
  if (reason === "NATIVE_LISTENER_NOT_PROVEN") return "本机模型进程的监听还没有证明";
  if (reason === "GENERATION_UNADMITTED" || reason === "GENERATION_UNPROVED") {
    return "本机模型进程未通过准入核对";
  }
  return "资源准入尚未通过";
}

/**
 * The note of an environment check.
 *
 * The three facts stay apart: the service answers, the model is registered and
 * the admission of this product is open. A closed admission is never
 * described as a missing model.
 */
export function ollamaFactsText(reachable: boolean | null, modelRegistered: boolean | null): string {
  if (reachable === false) return "本机 Ollama 服务不可达";
  if (reachable === null) return "本机 Ollama 服务是否可达未知";
  if (modelRegistered === true) return "本机 Ollama 服务可达且视觉模型已登记";
  if (modelRegistered === false) return "本机 Ollama 服务可达，但没有登记该视觉模型";
  return "本机 Ollama 服务可达，视觉模型是否登记未知";
}

export function ollamaCheckNote(observation: RuntimeObservation): string {
  if (observation.reachable === false) {
    return "本机 Ollama 服务不可达：" + (observation.reasonText || "请在高级管理中启动服务。");
  }
  if (observation.modelRegistered === false) {
    return "本机 Ollama 服务可达，但没有登记该视觉模型："
      + (observation.reasonText || "请在高级管理中检查。");
  }
  if (observation.reachable === null || observation.modelRegistered === null) {
    // The facts of the service or of the model are unknown. Nothing is
    // claimed about them.
    return "本机 Ollama 的状态未知：" + (observation.reasonText || "请在高级管理中检查环境。");
  }
  // The service answers and the model is registered. What is closed is the
  // admission of this product.
  return "本机 Ollama 服务可达且视觉模型已登记，但资源准入尚未通过："
    + (observation.admissionText || observation.reasonText || "请先完成资源清理。");
}

/**
 * The admission of the shown environment, when the backend reports it.
 *
 * A failed read keeps the last known values, but they are not the current
 * state. The detail then says so instead of claiming that the admission is
 * open.
 */
export function ollamaAdmissionStateText(runtime: RuntimeStatus | null, failed = false): string {
  if (!runtime) return "未知";
  if (failed) return "未知（上次成功状态）";
  const reason = runtime.ollama.admission_reason;
  if (reason === undefined || reason === null) {
    // An older backend does not report the admission at all. That is not a
    // proof that the admission is open.
    return reason === null ? "未阻断" : "未知";
  }
  return ollamaAdmissionLabel(reason);
}

/** Whether the model is registered on the service, when the backend says. */
export function ollamaModelRegisteredText(runtime: RuntimeStatus | null, failed = false): string {
  if (!runtime) return "未知";
  if (failed) return "未知（上次成功状态）";
  const value = runtime.ollama.model_registered;
  if (value === undefined || value === null) return "未知";
  return String(value);
}

export interface EnvironmentView {
  summary: string;
  detail: string;
}

/**
 * The Chinese summary of the environment.
 *
 * The default surface never shows the raw enum of the service. The loading
 * text stays truthful: Comfy loads on demand and its residency is unknown.
 */
export function environmentView(input: EnvironmentInput): EnvironmentView {
  if (input.analyzing) return { summary: "正在分析", detail: "" };
  if (input.engine === "ollama") {
    if (input.ollamaDisabled) return { summary: "环境未连接", detail: "本页已断开，不停止本机服务" };
    if (input.ollamaReady === null) return { summary: "正在检查", detail: "" };
    // A reachable service without the model is a missing model, not a missing
    // service.
    if (input.ollamaReachable === false) {
      return { summary: "环境未连接", detail: input.ollamaReasonText || "本机 Ollama 服务不可达" };
    }
    if (!input.ollamaReady) {
      return { summary: "模型不可用", detail: input.ollamaReasonText || "本机 Ollama 的视觉模型尚未就绪" };
    }
    return { summary: "可以分析", detail: "" };
  }
  const status = input.comfy;
  if (!status) return { summary: "正在检查", detail: "" };
  // A failed read is not a fresh observation. The last known values stay in
  // the details, but the summary does not claim readiness.
  if (input.comfyFailed) return { summary: "正在检查", detail: "上次读取本机 Comfy 状态失败，正在重新检查" };
  if (status.service_state === "disabled") return { summary: "环境未连接", detail: "本项目已与本机 Comfy 断开" };
  if (status.service_state !== "online") return { summary: "环境未连接", detail: "本机 Comfy 服务未响应" };
  if (status.path_state !== "configured") return { summary: "环境未连接", detail: "选择的本机 Comfy 目录没有可用的 input 目录" };
  if (status.model_state !== "registered") return { summary: "模型不可用", detail: `本机未登记固定权重（${status.model}）` };
  if (status.admission_blocked) return { summary: "执行状态待确认", detail: status.admission_note ?? "上一轮终态未确认" };
  if (status.queue_busy !== false) {
    return { summary: "服务忙，请稍候", detail: status.queue_busy ? "Comfy 队列忙" : "Comfy 队列状态未知" };
  }
  const readiness = comfyRunReadiness(status, input.kind);
  if (!readiness.ready) return { summary: "服务忙，请稍候", detail: readiness.reason };
  return { summary: "可以分析", detail: "按需加载，权重驻留未知" };
}

/**
 * Whether the Comfy form differs from the connection the service confirmed.
 *
 * The form is never applied silently: a difference is shown as pending until
 * an explicit apply succeeds.
 */
export function comfyParamsPending(form: { root_id: string; endpoint: string },
                                  confirmed: ConnectionTuple | null): boolean {
  if (!confirmed) return true;
  return form.root_id !== (confirmed.root_id ?? "")
    || form.endpoint.trim() !== confirmed.endpoint.trim();
}

/**
 * The local connection state of this page towards the Ollama service.
 *
 * Only an explicit action changes it. A refresh or a poll never undoes the
 * local disable, and switching the environment never undoes it either.
 */
export function ollamaLocalState(disabled: boolean, action: "none" | "disconnect" | "connect"): boolean {
  if (action === "disconnect") return true;
  if (action === "connect") return false;
  return disabled;
}

/**
 * Whether the analysis of this page may run.
 *
 * The local disconnect of the Ollama environment is honoured by the button
 * and by the handler, and the polling never clears it.
 */
export function ollamaAnalysisAllowed(engine: EnvironmentKind,
                                     ollamaDisabled: boolean): { allowed: boolean; reason: string } {
  if (engine === "ollama" && ollamaDisabled) {
    return { allowed: false, reason: "本页已断开与本机 Ollama 的连接；请先在「本地模型环境」里检查环境并应用配置。" };
  }
  return { allowed: true, reason: "" };
}

export function shotTimeLabel(shot: EnginePreviewShot): string {
  if (shot.start_seconds === null || shot.end_seconds === null) return "时间未确认";
  return `${shot.start_seconds.toFixed(2)}s – ${shot.end_seconds.toFixed(2)}s`;
}

/**
 * The editable field of a card. The photo card edits the positive prompt and
 * the video card edits the video prompt. A cleared field stays cleared: the
 * card never falls back to another field of the same card.
 */
export function shotPromptField(workflow: "image" | "video"): "positive_prompt" | "video_prompt" {
  return workflow === "video" ? "video_prompt" : "positive_prompt";
}

export function shotPromptText(shot: EnginePreviewShot, workflow: "image" | "video"): string {
  return workflow === "video" ? shot.video_prompt : shot.positive_prompt;
}

export interface Publication {
  displayed: EnginePreview | null;
  pending: { record: EnginePreview; shots: EnginePreviewShot[] } | null;
}

/**
 * What the page may show after a run answered.
 *
 * A withdrawn request publishes nothing at all. A new result never takes the
 * identity of the result that is already shown: it waits as pending until
 * the user replaces it on purpose.
 */
export function decidePublication(displayed: EnginePreview | null, incoming: EnginePreview,
                                  cancelled: boolean): Publication {
  if (cancelled) return { displayed, pending: null };
  if (incoming.phase !== "succeeded" || !incoming.shots.length) return { displayed, pending: null };
  if (displayed) return { displayed, pending: { record: incoming, shots: incoming.shots } };
  return { displayed: incoming, pending: null };
}

export function shotsToDraft(shots: EnginePreviewShot[], workflow: "image" | "video"): Partial<Draft> {
  const description = shots.map((shot) => shot.description).filter(Boolean).join("\n");
  const positive = shots.map((shot) => shot.positive_prompt).filter(Boolean).join("\n");
  const video = shots.map((shot) => shot.video_prompt).filter(Boolean).join("\n");
  const negative = shots.map((shot) => shot.negative_prompt).filter(Boolean).join("\n");
  if (workflow === "image") {
    return { naturalZh: description, imagePrompt: positive, videoPrompt: "", negative };
  }
  return { naturalZh: description, imagePrompt: positive, videoPrompt: video, negative };
}

/** The five visual language fields of the original workflow. */
export const VISUAL_FIELDS = [
  { name: "shot_size", label: "景别" },
  { name: "camera_move", label: "运镜" },
  { name: "subject_motion", label: "主体动作" },
  { name: "lighting", label: "光线" },
  { name: "style", label: "视觉风格" },
] as const;

export type VisualFieldName = typeof VISUAL_FIELDS[number]["name"];

export type ProvenanceKind = "model_output_unverified" | "model_estimate" | "human_edit" | "unknown";

export interface FieldProvenance {
  kind: ProvenanceKind;
  original_value: string | null;
  source_field: string;
}

export const PROVENANCE_LABELS: Record<ProvenanceKind, string> = {
  model_output_unverified: "模型输出（未经验证）",
  model_estimate: "模型估计（未经验证）",
  human_edit: "人工修改",
  unknown: "未知",
};

/**
 * The provenance of one visual field.
 *
 * The current value is compared with the immutable parsed baseline. A value
 * that was changed by the user is a human edit, a value that came from the
 * model is unverified model output, and a field the answer did not provide
 * stays unknown. The camera move is an estimate of the model.
 */
export function fieldProvenance(field: VisualFieldName, current: string | null | undefined,
                               original: EnginePreviewShot | undefined): FieldProvenance {
  const source_field = field;
  // The emptiness is normalized for the comparison and for the display, but
  // no valid text is rewritten.
  const originalRaw = (original?.[field] as string | null | undefined) ?? null;
  const originalValue = originalRaw && originalRaw.trim() ? originalRaw : null;
  const currentRaw = current ?? null;
  const currentValue = currentRaw && currentRaw.trim() ? currentRaw : null;
  if (currentValue === null) {
    if (originalValue === null) {
      // Nothing was ever there and nothing is there now.
      return { kind: "unknown", original_value: null, source_field };
    }
    // A known field that the user cleared is a human edit; the model never
    // supplied the empty text.
    return { kind: "human_edit", original_value: originalValue, source_field };
  }
  if (originalValue === null) {
    // The machine baseline is unknown, so nonempty text is a human edit.
    return { kind: "human_edit", original_value: null, source_field };
  }
  if (currentValue !== originalValue) {
    return { kind: "human_edit", original_value: originalValue, source_field };
  }
  const kind: ProvenanceKind = field === "camera_move" ? "model_estimate" : "model_output_unverified";
  return { kind, original_value: originalValue, source_field };
}

export function buildPreviewText(preview: EnginePreview, cards: EnginePreviewShot[]): string {
  const lines = [
    `工作流分析导出`,
    `profile：${preview.profile_id}`,
    `模型：${preview.model}`,
    `工作流图指纹：${preview.workflow_sha256 || "未记录"}`,
    `prompt_id：${preview.prompt_id ?? "未确认"}`,
    `媒体指纹：${preview.media_sha256}`,
    `分析副本指纹：${preview.input_copy_sha256 ?? "无"}`,
    `推理终态：${preview.execution_state}`,
    `清理：${preview.cleanup_state}`,
    "",
  ];
  cards.forEach((shot, position) => {
    const original = preview.shots?.[position];
    lines.push(`镜头 ${shot.index + 1}｜${shotTimeLabel(shot)}`);
    if (shot.description) lines.push(`描述：${shot.description}`);
    const prompt = shotPromptText(shot, preview.workflow);
    if (prompt) lines.push(`提示词：${prompt}`);
    if (shot.negative_prompt) lines.push(`负向：${shot.negative_prompt}`);
    if (shot.camera) lines.push(`镜头信息：${shot.camera}`);
    if (preview.workflow === "video") {
      for (const field of VISUAL_FIELDS) {
        const value = (shot[field.name] as string | null | undefined) ?? null;
        const provenance = fieldProvenance(field.name, value, original);
        lines.push(`${field.label}（${field.name}）：${value ?? "未知"}`
          + `［${PROVENANCE_LABELS[provenance.kind]}］`);
      }
      const measurements = shot.workflow_measurements;
      if (measurements) {
        lines.push(`工作流报告的全局图像运动估计（只读、未经验证、不是独立测量或真实摄影机运动）：`
          + `camera_label=${measurements.camera_label ?? "未知"}`
          + `，pan_px_per_s=${measurements.pan_px_per_s ?? "未知"}`
          + `，zoom_pct_per_s=${measurements.zoom_pct_per_s ?? "未知"}`);
      }
    }
    if (shot.uncertainties.length) lines.push(`不确定：${shot.uncertainties.join("；")}`);
    lines.push(`来源：${shot.source}`);
    lines.push("");
  });
  if (preview.warnings.length) {
    lines.push("提示与限制：");
    preview.warnings.forEach((warning) => lines.push(`- ${warning}`));
  }
  return lines.join("\n");
}

export function buildWorkflowReportText(preview: EnginePreview): string {
  const reports = preview.workflow_reports;
  if (!reports) return "";
  const lines = [
    "原工作流报告，未包含人工编辑",
    `prompt_id：${reports.source.prompt_id ?? "未确认"}`,
    "",
  ];
  const entries: Array<[keyof typeof reports, string]> = [
    ["video_md", "原 video_md"], ["prompts", "原 prompts"], ["summary", "原 summary"],
  ];
  for (const [name, label] of entries) {
    const value = reports[name];
    lines.push(`—— ${label} ——`);
    lines.push(typeof value === "string" && value.length ? value : "（不可用）");
    lines.push("");
  }
  return lines.join("\n");
}

export function buildPreviewJson(preview: EnginePreview, cards: EnginePreviewShot[]): string {
  if (preview.workflow === "video") {
    return JSON.stringify({
      schema_version: "lvw.engine.preview/2",
      source: {
        type: "workflow_preview",
        profile_id: preview.profile_id,
        model: preview.model,
        workflow: preview.workflow,
        workflow_sha256: preview.workflow_sha256 || null,
        prompt_id: preview.prompt_id,
        submission_state: preview.submission_state,
        media_sha256: preview.media_sha256,
        input_copy_sha256: preview.input_copy_sha256,
        execution_state: preview.execution_state,
        cleanup_state: preview.cleanup_state,
        output_state: preview.output_state,
      },
      shots: cards.map((shot, position) => {
        const original = preview.shots?.[position];
        const provenance: Record<string, FieldProvenance> = {};
        for (const field of VISUAL_FIELDS) {
          provenance[field.name] = fieldProvenance(field.name,
            (shot[field.name] as string | null | undefined) ?? null, original);
        }
        return {
          index: shot.index,
          start_seconds: shot.start_seconds,
          end_seconds: shot.end_seconds,
          description: shot.description,
          video_prompt: shot.video_prompt,
          positive_prompt: shot.positive_prompt,
          negative_prompt: shot.negative_prompt,
          camera: shot.camera,
          uncertainties: shot.uncertainties,
          source: shot.source,
          shot_size: shot.shot_size ?? null,
          camera_move: shot.camera_move ?? null,
          subject_motion: shot.subject_motion ?? null,
          lighting: shot.lighting ?? null,
          style: shot.style ?? null,
          workflow_measurements: shot.workflow_measurements ?? null,
          provenance,
        };
      }),
      machine_original: {
        raw: preview.raw,
        shots: preview.shots,
        workflow_reports: preview.workflow_reports ?? null,
      },
      warnings: preview.warnings,
    }, null, 2);
  }
  return JSON.stringify({
    schema_version: "lvw.engine.preview/1",
    source: {
      type: "workflow_preview",
      profile_id: preview.profile_id,
      model: preview.model,
      workflow: preview.workflow,
      workflow_sha256: preview.workflow_sha256 || null,
      prompt_id: preview.prompt_id,
      submission_state: preview.submission_state,
      media_sha256: preview.media_sha256,
      input_copy_sha256: preview.input_copy_sha256,
      execution_state: preview.execution_state,
      cleanup_state: preview.cleanup_state,
      output_state: preview.output_state,
    },
    shots: cards.map((shot) => ({
      index: shot.index,
      start_seconds: shot.start_seconds,
      end_seconds: shot.end_seconds,
      description: shot.description,
      video_prompt: shot.video_prompt,
      positive_prompt: shot.positive_prompt,
      negative_prompt: shot.negative_prompt,
      camera: shot.camera,
      uncertainties: shot.uncertainties,
      source: shot.source,
    })),
    warnings: preview.warnings,
  }, null, 2);
}


// The label of the local Comfy service. A reachable service that this
// product does not own stays an external service; it is never presented as
// a service of this workbench.
const COMFY_STATE_LABELS: Record<ComfyRuntimeState, string> = {
  stopped: "未启动",
  starting: "启动中",
  ready: "运行中",
  stopping: "停止中",
  external: "外部服务",
  failed: "失败",
  unknown: "状态未知",
};

export function comfyRuntimeLabel(status: ComfyRuntimeStatus | null): string {
  if (!status) return "正在读取本机 Comfy 状态。";
  const state = COMFY_STATE_LABELS[status.service.state] ?? "状态未知";
  const owner = status.service.managed ? "由本工作台管理" : "不是本工作台启动的，不受本工作台控制";
  const reason = status.actions.reason ?? status.service.reason;
  return `${state} · ${owner}${reason ? `（${reason}）` : ""}`;
}


/** Why the environment of this page may not be switched right now. */
export function engineSwitchLockReason(options: {
  previewBusy: boolean; previewLocked: boolean; analyzing: boolean;
  ollamaAction: string; comfyAction: string;
}): string {
  if (options.previewBusy || options.previewLocked) return "工作流分析仍在执行或终态未确认，暂不能切换引擎。";
  if (options.analyzing) return "本次分析进行中，暂不能切换引擎。";
  if (options.ollamaAction) return "模型服务正在切换，暂不能切换引擎。";
  if (options.comfyAction) return "本机 Comfy 正在启停，暂不能切换引擎。";
  return "";
}

/** Why the configuration of the shown environment may not be edited right now. */
export function configLockReason(options: { engineSwitchBlocked: boolean; ollamaAction: string; comfyAction: string }): string {
  if (options.engineSwitchBlocked) return "环境操作仍在进行，请稍候。";
  if (options.ollamaAction) return "模型服务正在切换，暂不能修改配置。";
  if (options.comfyAction) return "本机 Comfy 正在启停，暂不能修改配置。";
  return "";
}

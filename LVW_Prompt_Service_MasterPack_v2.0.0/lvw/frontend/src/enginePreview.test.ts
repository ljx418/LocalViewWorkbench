import assert from "node:assert/strict";
import test from "node:test";
import {
  COMFY_PROFILE_ID, buildWorkflowReportText, buildPreviewJson, buildPreviewText, cleanupStateText, executionStateText,
  acceptConnection, acceptsObservation, analysisAllowedState, analysisRefusalText,
  classifyCreateOutcome, comfyEngineStatusText,
  comfyRuntimeLabel, configLockReason, engineSwitchLockReason, ollamaAdmissionLabel,
  ollamaAdmissionStateText, ollamaCheckNote, ollamaFactsText, ollamaModelRegisteredText,
  ollamaReachableFact,
  comfyParamsPending, createObservationGate,
  comfyRunReadiness, computeBusy, environmentView, fieldProvenance,
  decidePublication,
  holdsAdmission,
  isPollingFinished, isSettledRun, ollamaAnalysisAllowed, ollamaLocalState, ollamaReasonLabel,
  resolveEngine, runtimeObservation,
  isStaleResponse, isTerminalPhase, mayCreateRequest,
  previewErrorText, previewStatusText, shotPromptField, shotPromptText, shotTimeLabel,
  shotsToDraft,
  previewReadRetryDelayMs,
} from "./enginePreview";
import type { ComfyRuntimeStatus, EnginePreview, EnginePreviewShot, EnginePreviewStatus, RuntimeStatus } from "./types";

function shot(overrides: Partial<EnginePreviewShot> = {}): EnginePreviewShot {
  return {
    index: 0, description: "人物抬手", video_prompt: "人物缓慢抬手", positive_prompt: "",
    negative_prompt: "", camera: "", uncertainties: [], start_seconds: 0, end_seconds: 2,
    source: "comfy-workflow/comfy-minimax-h3-32b-v1/ReaVideoBreakdown", ...overrides,
  };
}

function preview(overrides: Partial<EnginePreview> = {}): EnginePreview {
  return {
    id: "prv_1", media_id: "med_1", media_sha256: "a".repeat(64), input_copy_sha256: null,
    profile_id: COMFY_PROFILE_ID, model: "qwen3vl_32b_heretic_minimax_h3_nvfp4.safetensors",
    workflow: "video", workflow_sha256: "c".repeat(64), phase: "succeeded",
    execution_state: "terminal", submission_state: "identified", prompt_id: "pid-1",
    shots: [shot()], raw: null, warnings: [], error: null, cleanup_state: "released",
    output_state: "verified", keyframes: [], created_at: 0, updated_at: 0, ...overrides,
  };
}

test("the profile is the one fixed value of the preview entry", () => {
  assert.equal(COMFY_PROFILE_ID, "comfy-minimax-h3-32b-v1");
});

test("only a terminal phase ends the wait of a run", () => {
  assert.equal(isTerminalPhase("succeeded"), true);
  assert.equal(isTerminalPhase("failed"), true);
  assert.equal(isTerminalPhase("cancelled"), true);
  assert.equal(isTerminalPhase("running"), false);
  assert.equal(isTerminalPhase("queued"), false);
});

test("a late answer of an older run is stale", () => {
  assert.equal(isStaleResponse(3, 3), false);
  assert.equal(isStaleResponse(3, 4), true);
});

test("a cancelled run stays unsettled while the remote execution is unknown", () => {
  const cancelled = preview({ phase: "cancelled", execution_state: "running",
    cleanup_state: "pending" });
  assert.equal(isSettledRun(cancelled), false);
  assert.equal(holdsAdmission(cancelled), true);
  const settled = preview({ phase: "cancelled", execution_state: "terminal",
    cleanup_state: "released" });
  assert.equal(isSettledRun(settled), true);
  assert.equal(holdsAdmission(settled), false);
  const unknown = preview({ phase: "failed", execution_state: "unknown",
    cleanup_state: "unknown" });
  assert.equal(isSettledRun(unknown), true);
  assert.equal(holdsAdmission(unknown), true);
});

test("the status text never claims a quality that was not measured", () => {
  assert.equal(previewStatusText(null), "还没有运行工作流预览。");
  assert.match(previewStatusText(preview({ phase: "queued" })), /排队/);
  assert.match(previewStatusText(preview({ phase: "running", execution_state: "running" })), /执行/);
  assert.match(previewStatusText(preview({ phase: "running", execution_state: "not_started" })), /准备/);
  assert.match(previewStatusText(preview({ phase: "succeeded" })), /已完成/);
  assert.match(previewStatusText(preview({ phase: "failed" })), /没有完成/);
});

test("a cancelled run never claims that the machine stopped", () => {
  const cancelled = preview({ phase: "cancelled", execution_state: "unknown",
    cleanup_state: "unknown" });
  assert.match(previewStatusText(cancelled), /未谎称已停止/);
  assert.match(previewStatusText(cancelled), /终态仍未确认/);
});

test("a failure keeps its code and the honest execution state", () => {
  const failed = preview({ phase: "failed", execution_state: "unknown", cleanup_state: "unknown",
    error: { code: "SUBMISSION_UNKNOWN", message: "提交结果未知", retryable: false, details: {} } });
  assert.equal(previewErrorText(failed), "提交结果未知（SUBMISSION_UNKNOWN）");
  assert.match(executionStateText(failed), /未知/);
  assert.match(cleanupStateText(failed), /未确认/);
  assert.equal(previewErrorText(preview()), "");
});

test("a withdrawn request publishes nothing at all", () => {
  const incoming = preview({ id: "prv_2", shots: [shot({ description: "晚到的答案" })] });
  const published = decidePublication(null, incoming, true);
  assert.equal(published.displayed, null);
  assert.equal(published.pending, null);
});

test("a new result never takes the identity of the result that is shown", () => {
  const shown = preview({ id: "prv_1", shots: [shot({ description: "旧结果" })] });
  const incoming = preview({ id: "prv_2", shots: [shot({ description: "新结果" })] });
  const published = decidePublication(shown, incoming, false);
  assert.equal(published.displayed?.id, "prv_1");
  assert.equal(published.pending?.record.id, "prv_2");
  assert.equal(published.pending?.shots[0].description, "新结果");
});

test("the first result of a run becomes the shown result", () => {
  const incoming = preview({ id: "prv_1" });
  const published = decidePublication(null, incoming, false);
  assert.equal(published.displayed?.id, "prv_1");
  assert.equal(published.pending, null);
});

test("a failed or withdrawn request without an execution ends the busy state", () => {
  const failed = preview({ phase: "failed", execution_state: "not_started",
    cleanup_state: "released" });
  assert.equal(isSettledRun(failed), true);
  assert.equal(holdsAdmission(failed), false);
  const cancelled = preview({ phase: "cancelled", execution_state: "not_started",
    cleanup_state: "released" });
  assert.equal(isSettledRun(cancelled), true);
  assert.equal(holdsAdmission(cancelled), false);
});

test("the shot card shows the workflow time or says that it is unknown", () => {
  assert.equal(shotTimeLabel(shot()), "0.00s – 2.00s");
  assert.equal(shotTimeLabel(shot({ start_seconds: null, end_seconds: null })), "时间未确认");
});

test("a photo card edits the positive prompt and a video card edits the video prompt", () => {
  assert.equal(shotPromptField("image"), "positive_prompt");
  assert.equal(shotPromptField("video"), "video_prompt");
  const photo = shot({ video_prompt: "", positive_prompt: "一个钴蓝色方块" });
  assert.equal(shotPromptText(photo, "image"), "一个钴蓝色方块");
  assert.equal(shotPromptText(photo, "video"), "");
  // A cleared field stays cleared and never falls back to another field.
  const cleared = shot({ video_prompt: "", positive_prompt: "一个钴蓝色方块" });
  assert.equal(shotPromptText(cleared, "image"), "一个钴蓝色方块");
  const video = shot({ video_prompt: "" });
  assert.equal(shotPromptText(video, "video"), "");
});

test("the adopted draft keeps the visible description and the prompt of every shot", () => {
  const cards = [
    shot({ description: "人物抬手", video_prompt: "缓慢抬手" }),
    shot({ index: 1, description: "人物放下手", video_prompt: "放下手臂", negative_prompt: "blur" }),
  ];
  const video = shotsToDraft(cards, "video");
  assert.equal(video.naturalZh, "人物抬手\n人物放下手");
  assert.equal(video.videoPrompt, "缓慢抬手\n放下手臂");
  assert.equal(video.negative, "blur");
  const photo = shotsToDraft([shot({ video_prompt: "", positive_prompt: "一个方块",
    description: "一只方块" })], "image");
  assert.equal(photo.imagePrompt, "一个方块");
  assert.equal(photo.videoPrompt, "");
});

test("the export carries the source of the run and every shot", () => {
  const current = preview({ warnings: ["工作流采样是近似分镜"] });
  const text = buildPreviewText(current, current.shots);
  assert.match(text, /prompt_id：pid-1/);
  assert.match(text, /工作流图指纹：c{64}/);
  assert.match(text, /镜头 1｜0.00s – 2.00s/);
  assert.match(text, /工作流采样是近似分镜/);
  const parsed = JSON.parse(buildPreviewJson(current, current.shots));
  // The video export is explicitly version two; the image export stays one.
  assert.equal(parsed.schema_version, "lvw.engine.preview/2");
  assert.equal(parsed.source.prompt_id, "pid-1");
  assert.equal(parsed.source.workflow_sha256, "c".repeat(64));
  assert.equal(parsed.source.execution_state, "terminal");
  assert.equal(parsed.source.output_state, "verified");
  assert.equal(parsed.shots.length, 1);
  assert.equal(parsed.shots[0].video_prompt, "人物缓慢抬手");
});

test("the read of a run ends only on a proven or explicitly unknown cleanup", () => {
  // The synthetic DOM case: a cancelled run whose cleanup is not settled yet
  // must keep the read going, so a later terminal state is still observed.
  const transient = preview({ phase: "cancelled", execution_state: "unknown",
    cleanup_state: "not_started" });
  assert.equal(isPollingFinished(transient), false);
  const pending = preview({ phase: "cancelled", execution_state: "unknown",
    cleanup_state: "pending" });
  assert.equal(isPollingFinished(pending), false);
  const released = preview({ phase: "cancelled", execution_state: "terminal",
    cleanup_state: "released" });
  assert.equal(isPollingFinished(released), true);
  const unknown = preview({ phase: "failed", execution_state: "unknown",
    cleanup_state: "unknown" });
  assert.equal(isPollingFinished(unknown), true);
});

test("an explicit failure ends the local stage at once", () => {
  assert.equal(computeBusy("idle", null, null), false);
  assert.equal(computeBusy("uploading", null, null), true);
  assert.equal(computeBusy("submitting", null, null), true);
  assert.equal(computeBusy("accepted", null, null), true);
  // A refused upload or create leaves the local stage, the error stays shown.
  assert.equal(computeBusy("idle", null, null), false);
  // A transport unknown follows the admission of the service.
  assert.equal(computeBusy("submitting_unknown", null, true), true);
  assert.equal(computeBusy("submitting_unknown", null, false), false);
  assert.equal(computeBusy("submitting_unknown", null, null), false);
});

test("a cancel during the upload withdraws the request that follows it", () => {
  assert.equal(mayCreateRequest(false), true);
  assert.equal(mayCreateRequest(true), false);
});

test("a lost create receipt is unknown even when the user had cancelled", () => {
  // The upload never left: the local request ends.
  assert.equal(classifyCreateOutcome("uploading", false), "idle");
  // An explicit refusal of the service ends the local request.
  assert.equal(classifyCreateOutcome("submitting", true), "idle");
  // A lost create receipt leaves the outcome unknown; a cancel does not turn
  // it into a proven refusal.
  assert.equal(classifyCreateOutcome("submitting", false), "unknown");
  assert.equal(classifyCreateOutcome("submitting_unknown", false), "unknown");
});

test("the page starts on Comfy and never falls back to the deferred engine", () => {
  // CHANGE-COMFY-PRIMARY-01 (ADR-25): the first start, the recommendation of
  // the service and an older stored choice all resolve to Comfy.
  assert.equal(resolveEngine(null, false, "comfy"), "comfy");
  assert.equal(resolveEngine(null, false, "ollama"), "comfy");
  // A stored choice of the deferred engine is not restored.
  assert.equal(resolveEngine("ollama", true, "comfy"), "comfy");
  assert.equal(resolveEngine("comfy", true, "ollama"), "comfy");
});

test("the top bar names the state of the Comfy engine on its own", () => {
  const online = {
    ...preview({}), service_state: "online", nodes_state: "complete",
    model_state: "registered", path_state: "configured", queue_busy: false,
    load_state: "on_demand",
  } as unknown as EnginePreviewStatus;
  assert.match(comfyEngineStatusText(null), /正在检查/);
  assert.match(comfyEngineStatusText({ ...online, service_state: "disabled" }), /已与本机 Comfy 断开/);
  assert.match(comfyEngineStatusText({ ...online, service_state: "offline" }), /未响应/);
  assert.match(comfyEngineStatusText({ ...online, path_state: "missing" }), /没有可用的 input 目录/);
  assert.match(comfyEngineStatusText({ ...online, model_state: "not_registered" }), /未登记固定 H3 32B 权重/);
  assert.match(comfyEngineStatusText({ ...online, queue_busy: true }), /队列忙/);
  assert.match(comfyEngineStatusText({ ...online, queue_busy: null }), /队列状态未知/);
  assert.match(comfyEngineStatusText({ ...online, admission_blocked: true }), /未确认/);
  assert.equal(comfyEngineStatusText(online), "Comfy可分析（按需加载）");
});

function statusOf(revision: number): EnginePreviewStatus {
  return {
    ...preview({}), connection: { root_id: "configured", endpoint: "http://127.0.0.1:8188",
      enabled: true, revision },
    connection_state: "enabled", recommended_engine: "comfy", service_state: "online",
    nodes_state: "complete", model_state: "registered", load_state: "on_demand",
    load_note: "驻留未知", path_state: "configured", state_source: "service",
    model_relative_paths: ["models/text_encoders/x"], model_file_found: null,
  } as unknown as EnginePreviewStatus;
}

function tuple(revision: number, port: number) {
  return { root_id: "local-comfy", endpoint: `http://127.0.0.1:${port}`, enabled: true, revision };
}

function statusWith(revision: number, port: number): EnginePreviewStatus {
  return { ...statusOf(revision), connection: tuple(revision, port) } as unknown as EnginePreviewStatus;
}

test("a delayed answer of an older connection never overwrites a newer one", () => {
  const older = statusWith(3, 8188);
  const newer = statusWith(4, 8189);
  const empty = { status: null, confirmed: null, revision: 0 };
  // The newer answer is taken.
  const taken = acceptConnection(empty, newer, null);
  assert.equal(taken.revision, 4);
  assert.equal(taken.status?.connection.revision, 4);
  assert.equal(taken.confirmed?.endpoint, "http://127.0.0.1:8189");
  // The delayed answer of the older connection is discarded.
  const late = acceptConnection(taken, older, null);
  assert.equal(late.revision, 4);
  assert.equal(late.status?.connection.revision, 4);
  assert.equal(late.status?.connection.endpoint, "http://127.0.0.1:8189");
  // The same revision may still refresh the state.
  const same = acceptConnection(taken, newer, null);
  assert.equal(same.status?.connection.revision, 4);
});

test("the confirmed tuple follows the newest accepted status and never regresses", () => {
  const empty = { status: null, confirmed: null, revision: 0 };
  // The page applies a root and 8188 explicitly.
  const applied = acceptConnection(empty, null, tuple(2, 8188));
  assert.equal(applied.confirmed?.endpoint, "http://127.0.0.1:8188");
  assert.equal(applied.revision, 2);
  // Another tab applies the same root with another endpoint. The page reads
  // the newer accepted status.
  const newer = acceptConnection(applied, statusWith(3, 18999), null);
  assert.equal(newer.confirmed?.endpoint, "http://127.0.0.1:18999");
  assert.equal(newer.revision, 3);
  // An older answer of an action must not move the tuple behind the highest
  // accepted revision, so the reconnect cannot revert the connection.
  const late = acceptConnection(newer, null, tuple(2, 8188));
  assert.equal(late.confirmed?.endpoint, "http://127.0.0.1:18999");
  assert.equal(late.revision, 3);
  // The initial locations answer is older as well and changes nothing.
  const initial = acceptConnection(late, null, tuple(1, 8188));
  assert.equal(initial.confirmed?.endpoint, "http://127.0.0.1:18999");
  assert.equal(initial.revision, 3);
});

test("the run needs the same effective readiness as the header", () => {
  const online = {
    ...statusOf(4), available_by_kind: { image: true, video: false },
    effective_readiness: { image: true, video: false },
  } as unknown as EnginePreviewStatus;
  assert.equal(comfyRunReadiness(online, "image").ready, true);
  // The kind whose nodes are missing is not ready, even when the other kind is.
  assert.equal(comfyRunReadiness(online, "video").ready, false);
  assert.match(comfyRunReadiness(online, "video").reason, /节点不齐/);
  // A missing directory is never readiness, even with an online registry.
  const noPath = { ...online, path_state: "missing" } as unknown as EnginePreviewStatus;
  assert.equal(comfyRunReadiness(noPath, "image").ready, false);
  assert.match(comfyRunReadiness(noPath, "image").reason, /input 目录/);
  // A model that is not registered is not readiness.
  const noModel = { ...online, model_state: "not_registered" } as unknown as EnginePreviewStatus;
  assert.equal(comfyRunReadiness(noModel, "image").ready, false);
  // A queue that cannot be read is not an idle queue.
  const unknownQueue = { ...online, queue_busy: null } as unknown as EnginePreviewStatus;
  assert.equal(comfyRunReadiness(unknownQueue, "image").ready, false);
  // A disabled connection is not readiness.
  const disabled = { ...online, service_state: "disabled" } as unknown as EnginePreviewStatus;
  assert.equal(comfyRunReadiness(disabled, "image").ready, false);
});

test("the top bar does not call an unread queue or a blocked machine ready", () => {
  const online = statusOf(4);
  assert.match(comfyEngineStatusText({ ...online, queue_busy: null } as never), /队列状态未知/);
  assert.match(comfyEngineStatusText({ ...online, admission_blocked: true } as never), /未确认/);
  assert.match(comfyEngineStatusText({ ...online, service_state: "disabled", load_state: "unknown" } as never), /断开/);
});

test("the environment summary is Chinese and never a raw token", () => {
  const comfy = { ...statusOf(4), service_state: "online", nodes_state: "complete",
    model_state: "registered", path_state: "configured", queue_busy: false,
    admission_blocked: false } as unknown as EnginePreviewStatus;
  const view = (overrides: Partial<Parameters<typeof environmentView>[0]>) => environmentView({
    engine: "comfy", kind: "image", comfy, comfyFailed: false, ollamaReady: null,
    ollamaReachable: null, ollamaReasonText: "", ollamaDisabled: false, analyzing: false,
    ...overrides });
  assert.equal(view({}).summary, "可以分析");
  // The residency stays truthful in the default surface.
  assert.match(view({}).detail, /按需加载/);
  assert.equal(view({ comfy: null }).summary, "正在检查");
  assert.equal(view({ analyzing: true }).summary, "正在分析");
  assert.equal(view({ comfy: { ...comfy, service_state: "disabled" } as unknown as EnginePreviewStatus }).summary,
    "环境未连接");
  assert.equal(view({ comfy: { ...comfy, model_state: "not_registered" } as unknown as EnginePreviewStatus }).summary,
    "模型不可用");
  assert.equal(view({ comfy: { ...comfy, queue_busy: true } as unknown as EnginePreviewStatus }).summary,
    "服务忙，请稍候");
  assert.equal(view({ comfy: { ...comfy, admission_blocked: true } as unknown as EnginePreviewStatus }).summary,
    "执行状态待确认");
  // A failed read is not a fresh observation, so the summary does not claim
  // readiness any more.
  assert.equal(view({ comfyFailed: true }).summary, "正在检查");
});

test("a reachable Ollama without the model is a missing model, not a missing service", () => {
  const view = (overrides: Partial<Parameters<typeof environmentView>[0]>) => environmentView({
    engine: "ollama", kind: "image", comfy: null, comfyFailed: false, ollamaReady: false,
    ollamaReachable: true, ollamaReasonText: ollamaReasonLabel("MODEL_NOT_INSTALLED"),
    ollamaDisabled: false, analyzing: false, ...overrides });
  assert.equal(view({}).summary, "模型不可用");
  assert.match(view({}).detail, /没有安装该视觉模型/);
  // The raw enum never reaches the default surface.
  assert.doesNotMatch(view({}).detail, /MODEL_NOT_INSTALLED/);
  // An unreachable service stays an unconnected environment.
  assert.equal(view({ ollamaReachable: false, ollamaReasonText: ollamaReasonLabel("OLLAMA_UNAVAILABLE") }).summary,
    "环境未连接");
  assert.equal(view({ ollamaReady: true, ollamaReachable: true }).summary, "可以分析");
  // A local disconnect is visible and does not claim a stopped service.
  assert.equal(view({ ollamaDisabled: true }).summary, "环境未连接");
  assert.match(view({ ollamaDisabled: true }).detail, /不停止本机服务/);
  // The reason labels stay Chinese.
  assert.equal(ollamaReasonLabel("OLLAMA_UNAVAILABLE"), "本机 Ollama 服务不可达");
  assert.match(ollamaReasonLabel("MODEL_NOT_INSTALLED"), /视觉模型/);
});

test("the Comfy form is pending until it is applied", () => {
  const confirmed = { root_id: "local-comfy", endpoint: "http://127.0.0.1:8188",
    enabled: true, revision: 2 };
  assert.equal(comfyParamsPending({ root_id: "local-comfy", endpoint: "http://127.0.0.1:8188" },
    confirmed), false);
  assert.equal(comfyParamsPending({ root_id: "local-comfy", endpoint: "http://127.0.0.1:8189" },
    confirmed), true);
  assert.equal(comfyParamsPending({ root_id: "configured", endpoint: "http://127.0.0.1:8188" },
    confirmed), true);
  // Nothing confirmed yet is pending as well.
  assert.equal(comfyParamsPending({ root_id: "local-comfy", endpoint: "http://127.0.0.1:8188" },
    null), true);
});

test("a refresh never undoes the local disconnect of the Ollama environment", () => {
  assert.equal(ollamaLocalState(false, "disconnect"), true);
  // A refresh or a poll changes nothing.
  assert.equal(ollamaLocalState(true, "none"), true);
  assert.equal(ollamaLocalState(false, "none"), false);
  // Only an explicit apply clears it.
  assert.equal(ollamaLocalState(true, "connect"), false);
  // The analysis of this page is guarded by it.
  assert.equal(ollamaAnalysisAllowed("ollama", true).allowed, false);
  assert.match(ollamaAnalysisAllowed("ollama", true).reason, /已断开/);
  assert.equal(ollamaAnalysisAllowed("ollama", false).allowed, true);
  assert.equal(ollamaAnalysisAllowed("comfy", true).allowed, true);
});

test("a failed metadata read is not a fresh observation", () => {
  // The Comfy summary and the run gate both refuse a stale ready state.
  const stale = { ...statusOf(4), service_state: "online", nodes_state: "complete",
    model_state: "registered", path_state: "configured", queue_busy: false,
    admission_blocked: false } as unknown as EnginePreviewStatus;
  const view = environmentView({ engine: "comfy", kind: "image", comfy: stale,
    comfyFailed: true, ollamaReady: null, ollamaReachable: null, ollamaReasonText: "",
    ollamaDisabled: false, analyzing: false });
  assert.equal(view.summary, "正在检查");
  assert.doesNotMatch(view.summary, /可以分析/);
});

test("a runtime read is an observation only when it succeeded", () => {
  const runtime = {
    protocol: "lvw.runtime/1", lvw: { state: "ready" },
    ollama: { state: "external", reachable: true, model: "gemma4:26b", model_ready: false,
      model_loaded: false, managed: false, pid: null, reason: "MODEL_NOT_INSTALLED",
      last_error: null },
    actions: { can_start: false, can_reset: false, can_stop: false },
  } as unknown as RuntimeStatus;
  const observation = runtimeObservation(runtime, false);
  assert.equal(observation.failed, false);
  assert.equal(observation.reachable, true);
  assert.equal(observation.ready, false);
  assert.match(observation.reasonText, /没有安装该视觉模型/);
  // A failed read is not an observation at all.
  const failed = runtimeObservation(runtime, true);
  assert.equal(failed.failed, true);
  assert.equal(failed.reachable, null);
  assert.equal(failed.ready, null);
  assert.equal(failed.runtime, runtime);
  // An unreachable service is reported as such. The reachability of the
  // service is the fact of the service; the reason never overrules it.
  const unreachable = runtimeObservation({ ...runtime, ollama: { ...runtime.ollama,
    reachable: false, reason: "OLLAMA_UNAVAILABLE" } } as unknown as RuntimeStatus, false);
  assert.equal(unreachable.reachable, false);
  assert.equal(unreachable.ready, false);
  // A reason that contradicts the fact of the service does not change it.
  const contradicted = runtimeObservation({ ...runtime, ollama: { ...runtime.ollama,
    reachable: true, reason: "OLLAMA_UNAVAILABLE" } } as unknown as RuntimeStatus, false);
  assert.equal(contradicted.reachable, true);
});

test("a late success after a newer failure does not restore the readiness", async () => {
  // The ordering owner of the observations, driven with deferred answers.
  const gate = createObservationGate();
  const state = { failed: false, ready: false };
  const read = async (answer: Promise<boolean>) => {
    const token = gate.issue();
    const ok = await answer;
    if (!gate.accepts(token)) return;
    state.failed = !ok;
    state.ready = ok;
  };
  let releasePoll: (value: boolean) => void = () => {};
  const poll = new Promise<boolean>((resolve) => { releasePoll = resolve; });
  const pollRead = read(poll);
  // A newer check fails first.
  await read(Promise.resolve(false));
  assert.equal(state.failed, true);
  assert.equal(state.ready, false);
  // The older success arrives afterwards and may not change anything.
  releasePoll(true);
  await pollRead;
  assert.equal(state.failed, true);
  assert.equal(state.ready, false);
  // A fresh accepted read recovers.
  await read(Promise.resolve(true));
  assert.equal(state.failed, false);
  assert.equal(state.ready, true);
});

test("a rejected lower revision may not clear the failed read state", () => {
  const decision = { status: null, confirmed: null, revision: 2 };
  const older = statusWith(1, 8188);
  assert.equal(acceptsObservation(decision, older), false);
  // The older status is not applied and the revision does not regress.
  const next = acceptConnection(decision, older, null);
  assert.equal(next.status, null);
  assert.equal(next.revision, 2);
  // A newer revision is accepted.
  assert.equal(acceptsObservation(decision, statusWith(3, 18999)), true);
});

test("a background tick does not issue a second read while one is in flight", () => {
  const gate = createObservationGate();
  const issueBackground = () => (gate.busy() ? null : gate.issue());
  const poll = issueBackground();
  assert.notEqual(poll, null);
  // The next background tick coalesces while the read is outstanding.
  assert.equal(issueBackground(), null);
  // A manual read supersedes the old poll.
  const manual = gate.issue();
  assert.equal(gate.accepts(manual), true);
  assert.equal(gate.accepts(poll as number), false);
  // The exact completion releases only itself.
  gate.settle(poll as number);
  assert.equal(gate.busy(), true);
  gate.settle(manual);
  assert.equal(gate.busy(), false);
});

test("a slow sole read can still finish and recover the readiness", async () => {
  const gate = createObservationGate();
  const state = { failed: true, ready: false };
  const read = async (answer: Promise<boolean>) => {
    const token = gate.issue();
    const ok = await answer;
    if (!gate.accepts(token)) return;
    state.failed = !ok;
    state.ready = ok;
    gate.settle(token);
  };
  let release: (value: boolean) => void = () => {};
  const slow = new Promise<boolean>((resolve) => { release = resolve; });
  const pending = read(slow);
  // No background tick supersedes the slow read.
  assert.equal(gate.busy(), true);
  release(true);
  await pending;
  assert.equal(state.failed, false);
  assert.equal(state.ready, true);
  assert.equal(gate.busy(), false);
});

test("a rejected old apply observation keeps the newer failure and its acknowledgement", () => {
  const decision = { status: null, confirmed: null, revision: 3 };
  const older = statusWith(2, 8188);
  assert.equal(acceptsObservation(decision, older), false);
  // The acknowledgement of the mutation still advances the confirmed tuple,
  // independently of the freshness of its status.
  const next = acceptConnection(decision, older, { root_id: "local-comfy",
    endpoint: "http://127.0.0.1:8188", enabled: true, revision: 4 });
  assert.equal(next.confirmed?.revision, 4);
  assert.equal(next.status, null);
  assert.equal(next.revision, 4);
});

test("a new analysis needs a fresh observation", () => {
  // A failed metadata read keeps a new analysis disabled.
  assert.equal(analysisAllowedState(true, true, false), false);
  // The local disconnect of this page keeps it disabled.
  assert.equal(analysisAllowedState(true, false, true), false);
  // A fresh ready observation allows it.
  assert.equal(analysisAllowedState(true, false, false), true);
  assert.equal(analysisAllowedState(false, false, false), false);
  assert.equal(analysisAllowedState(null, false, false), false);
});

test("an old success after a newer failure keeps the analysis disabled", async () => {
  // The enabled cleanup keeps its verdict, the held recheck is superseded and
  // the old success may not restore a newer failure.
  const gate = createObservationGate();
  let cleanupVerdict = "released";
  const state = { failed: false, ready: true };
  const read = async (answer: Promise<boolean>) => {
    const token = gate.issue();
    const ok = await answer;
    if (!gate.accepts(token)) return;
    state.failed = !ok;
    state.ready = ok;
    gate.settle(token);
  };
  // The cleanup returns its verdict and a status snapshot.
  cleanupVerdict = "released";
  // A recheck is held.
  let release: (value: boolean) => void = () => {};
  const held = new Promise<boolean>((resolve) => { release = resolve; });
  const heldRead = read(held);
  // A newer check fails.
  await read(Promise.resolve(false));
  assert.equal(state.failed, true);
  assert.equal(analysisAllowedState(state.ready, state.failed, false), false);
  // The old success arrives late.
  release(true);
  await heldRead;
  assert.equal(state.failed, true);
  assert.equal(analysisAllowedState(state.ready, state.failed, false), false);
  // The verdict of the cleanup is independent and survives.
  assert.equal(cleanupVerdict, "released");
});

test("a held cleanup owns its observation and a poll issues no second read", async () => {
  const gate = createObservationGate();
  // The cleanup takes exactly one identity before its POST.
  const token = gate.issue();
  assert.equal(gate.busy(), true);
  // While the cleanup is in flight the automatic poll issues no second read.
  const background = gate.busy() ? null : gate.issue();
  assert.equal(background, null);
  // A later allowed observation makes the snapshot of the cleanup stale.
  const later = gate.issue();
  assert.equal(gate.accepts(later), true);
  assert.equal(gate.accepts(token), false);
  // The stale snapshot may not change the observation.
  const state = { failed: true, ready: false };
  if (gate.accepts(token)) { state.failed = false; state.ready = true; }
  assert.equal(state.failed, true);
  assert.equal(analysisAllowedState(state.ready, state.failed, false), false);
  // The exact completion releases only itself.
  gate.settle(token);
  assert.equal(gate.busy(), true);
  gate.settle(later);
  assert.equal(gate.busy(), false);
});

test("the newest failed recheck closes the analysis, a stale one does not", () => {
  // The newest failed observation of the provider.
  assert.equal(analysisAllowedState(true, true, false), false);
  // A stale failure may not overwrite the state of a newer accepted response.
  const gate = createObservationGate();
  const stale = gate.issue();
  const newest = gate.issue();
  assert.equal(gate.accepts(stale), false);
  assert.equal(gate.accepts(newest), true);
});

// ---- WF-QUALITY-01: the fidelity of the original workflow output --------

function videoShot(overrides: Partial<EnginePreviewShot> = {}): EnginePreviewShot {
  return {
    index: 0, description: "A close-up of hands holding a phone.",
    video_prompt: "Close-up of hands holding a phone outdoors.", positive_prompt: "",
    negative_prompt: "", camera: "", uncertainties: [], start_seconds: 0, end_seconds: 9.125,
    source: "comfy-workflow/comfy-minimax-h3-32b-v1/ReaVideoBreakdown",
    shot_size: "close_up", camera_move: "Fixed frame with very slight handheld drift",
    subject_motion: "The thumb presses the green button.", lighting: "Natural daylight",
    style: "Clean instructional commercial style",
    workflow_measurements: { camera_label: "smooth_move", pan_px_per_s: 2, zoom_pct_per_s: 0.31,
      source: "workflow_reported_global_motion_estimate", verified: false },
    ...overrides,
  };
}

function videoPreview(overrides: Partial<EnginePreview> = {}): EnginePreview {
  return {
    ...preview({ workflow: "video" }), shots: [videoShot()], raw: '{"shots": []}',
    workflow_reports: { video_md: "# original md", prompts: "original prompts",
      summary: "original summary",
      source: { prompt_id: "pid-1", output_nodes: { video_md: "5", prompts: "7", summary: "8" } } },
    ...overrides,
  };
}

test("the provenance of a visual field names its origin", () => {
  const original = videoShot();
  assert.equal(fieldProvenance("shot_size", "close_up", original).kind, "model_output_unverified");
  assert.equal(fieldProvenance("camera_move", original.camera_move ?? null, original).kind,
    "model_estimate");
  assert.equal(fieldProvenance("shot_size", "close_up edited", original).kind, "human_edit");
  assert.equal(fieldProvenance("shot_size", "close_up edited", original).original_value, "close_up");
  // A reverted field is the model value again.
  assert.equal(fieldProvenance("shot_size", "close_up", original).kind, "model_output_unverified");
  // A known field that the user cleared is a human edit of the model value.
  assert.equal(fieldProvenance("lighting", null, original).kind, "human_edit");
  assert.equal(fieldProvenance("lighting", null, original).original_value, "Natural daylight");
  // Nothing was ever there and nothing is there now.
  assert.equal(fieldProvenance("lighting", null, undefined).kind, "unknown");
  assert.equal(fieldProvenance("lighting", null, undefined).original_value, null);
  // A nonempty user text with an unknown machine baseline is a human edit.
  assert.equal(fieldProvenance("style", "manually supplied style", undefined).kind, "human_edit");
  assert.equal(fieldProvenance("style", "manually supplied style", undefined).original_value, null);
  assert.equal(fieldProvenance("style", "manually supplied style",
    { ...original, style: null } as EnginePreviewShot).kind, "human_edit");
});

test("the video export is version two and keeps the machine original", () => {
  const current = videoPreview();
  const edited = [videoShot({ shot_size: "close_up edited" })];
  const parsed = JSON.parse(buildPreviewJson(current, edited));
  assert.equal(parsed.schema_version, "lvw.engine.preview/2");
  assert.equal(parsed.shots[0].shot_size, "close_up edited");
  assert.equal(parsed.shots[0].provenance.shot_size.kind, "human_edit");
  assert.equal(parsed.shots[0].provenance.shot_size.original_value, "close_up");
  assert.equal(parsed.shots[0].workflow_measurements.verified, false);
  assert.equal(parsed.shots[0].workflow_measurements.source, "workflow_reported_global_motion_estimate");
  assert.equal(parsed.machine_original.raw, current.raw);
  assert.equal(parsed.machine_original.shots[0].shot_size, "close_up");
  assert.equal(parsed.machine_original.workflow_reports.video_md, "# original md");
  assert.equal(parsed.shots[0].description, current.shots[0].description);
  assert.equal(parsed.shots[0].video_prompt, current.shots[0].video_prompt);
  assert.equal(parsed.source.prompt_id, current.prompt_id);
});

test("the image export stays version one", () => {
  const image = preview({ workflow: "image" });
  const parsed = JSON.parse(buildPreviewJson(image, image.shots));
  assert.equal(parsed.schema_version, "lvw.engine.preview/1");
  assert.equal(parsed.machine_original, undefined);
});

test("the text export names the visual fields, the provenance and the measurements", () => {
  const current = videoPreview();
  const edited = [videoShot({ lighting: "Soft indoor light" })];
  const text = buildPreviewText(current, edited);
  assert.match(text, /景别（shot_size）：close_up/);
  assert.match(text, /运镜（camera_move）：Fixed frame with very slight handheld drift/);
  assert.match(text, /光线（lighting）：Soft indoor light［人工修改］/);
  assert.match(text, /工作流报告的全局图像运动估计（只读/);
  assert.match(text, /pan_px_per_s=2/);
  assert.match(text, /prompt_id：pid-1/);
});

test("the original workflow report is exported as plaintext with its identity", () => {
  const current = videoPreview();
  const text = buildWorkflowReportText(current);
  assert.match(text, /原工作流报告，未包含人工编辑/);
  assert.match(text, /prompt_id：pid-1/);
  assert.match(text, /# original md/);
  assert.match(text, /original prompts/);
  assert.match(text, /original summary/);
  assert.equal(buildWorkflowReportText(videoPreview({ workflow_reports: null })), "");
});


function comfyRuntime(state: ComfyRuntimeStatus["service"]["state"], managed: boolean,
                      reason: string | null = null): ComfyRuntimeStatus {
  return {
    protocol: "lvw.comfy-runtime/1",
    service: { state, reachable: true, managed, pid: managed ? 4242 : null, root_id: "local-comfy",
               endpoint: "http://127.0.0.1:8188", reason, last_error: null },
    actions: { can_start: !managed, can_stop: managed, can_reset: managed, reason },
  };
}

test("the local Comfy service is labelled with its real state", () => {
  assert.match(comfyRuntimeLabel(comfyRuntime("ready", true)), /运行中/);
  assert.match(comfyRuntimeLabel(comfyRuntime("ready", true)), /由本工作台管理/);
  assert.match(comfyRuntimeLabel(comfyRuntime("starting", true)), /启动中/);
  assert.match(comfyRuntimeLabel(comfyRuntime("stopping", true)), /停止中/);
  assert.match(comfyRuntimeLabel(comfyRuntime("stopped", false)), /未启动/);
  assert.match(comfyRuntimeLabel(comfyRuntime("failed", false, "COMFY_EXITED_1")), /失败/);
  assert.match(comfyRuntimeLabel(comfyRuntime("unknown", false)), /状态未知/);
});

test("an external Comfy service is never presented as one of this workbench", () => {
  const label = comfyRuntimeLabel(comfyRuntime("external", false, "EXTERNAL_SERVICE"));
  assert.match(label, /外部服务/);
  assert.match(label, /不受本工作台控制/);
  assert.doesNotMatch(label, /由本工作台管理/);
});

test("an unread Comfy state never claims a service", () => {
  assert.match(comfyRuntimeLabel(null), /正在读取/);
});


test("a late read never overwrites the answer of an action", () => {
  const gate = createObservationGate();
  const read = gate.issue();
  // The action is newer than the read that was in flight.
  const action = gate.issue();
  assert.equal(gate.accepts(read), false);
  assert.equal(gate.accepts(action), true);
  // A read that is issued during the action is stale once the action
  // answered.
  const during = gate.issue();
  assert.equal(gate.accepts(during), true);
  gate.issue();
  assert.equal(gate.accepts(during), false);
});

test("the environment and the configuration lock name the Comfy action", () => {
  const idle = { previewBusy: false, previewLocked: false, analyzing: false,
                 ollamaAction: "", comfyAction: "" };
  assert.equal(engineSwitchLockReason(idle), "");
  assert.match(engineSwitchLockReason({ ...idle, comfyAction: "start" }), /Comfy/);
  assert.match(engineSwitchLockReason({ ...idle, ollamaAction: "reset" }), /模型服务/);
  assert.match(engineSwitchLockReason({ ...idle, analyzing: true }), /分析/);
  assert.match(engineSwitchLockReason({ ...idle, previewBusy: true }), /预览/);
  assert.equal(configLockReason({ engineSwitchBlocked: false, ollamaAction: "", comfyAction: "" }), "");
  assert.match(configLockReason({ engineSwitchBlocked: false, ollamaAction: "", comfyAction: "stop" }), /Comfy/);
  assert.match(configLockReason({ engineSwitchBlocked: true, ollamaAction: "", comfyAction: "" }), /环境操作/);
});


function ollamaStatus(overrides: Partial<RuntimeStatus["ollama"]> = {}): RuntimeStatus {
  return {
    protocol: "lvw.runtime/1",
    lvw: { state: "ready" },
    ollama: {
      state: "error", reachable: true, model: "gemma4:26b", model_registered: true,
      model_ready: false, model_loaded: false, managed: false, pid: null,
      reason: "RESOURCE_RELEASE_PENDING", admission_reason: "LEASE_RETAINED",
      last_error: null, ...overrides,
    },
    actions: { can_start: false, can_reset: false, can_stop: false },
  } as RuntimeStatus;
}

test("a closed admission is not described as a missing model", () => {
  const observation = runtimeObservation(ollamaStatus(), false);
  assert.equal(observation.reachable, true);
  assert.equal(observation.modelRegistered, true);
  assert.equal(observation.admissionReason, "LEASE_RETAINED");
  assert.match(observation.admissionText, /释放尚未确认/);
  const note = ollamaCheckNote(observation);
  assert.match(note, /服务可达且视觉模型已登记/);
  assert.doesNotMatch(note, /没有可用的视觉模型/);
});

test("the three facts of the environment stay apart", () => {
  const unreachable = runtimeObservation(ollamaStatus({ reachable: false,
    model_registered: false, reason: "OLLAMA_UNAVAILABLE", admission_reason: null }), false);
  assert.match(ollamaCheckNote(unreachable), /服务不可达/);
  const notRegistered = runtimeObservation(ollamaStatus({ model_registered: false,
    reason: "MODEL_NOT_INSTALLED", admission_reason: null }), false);
  assert.match(ollamaCheckNote(notRegistered), /没有登记该视觉模型/);
  assert.doesNotMatch(ollamaCheckNote(notRegistered), /资源准入/);
});

test("the concrete cause of an admission keeps its own wording", () => {
  assert.match(ollamaAdmissionLabel("LEASE_RETAINED"), /释放尚未确认/);
  assert.match(ollamaAdmissionLabel("NATIVE_CLEANUP_PENDING"), /清理终态/);
  assert.match(ollamaAdmissionLabel("NATIVE_TERMINAL_UNKNOWN"), /终态尚未证明/);
  assert.equal(ollamaAdmissionLabel(null), "");
});


test("the refusal of an analysis names the admission and not a missing model", () => {
  const text = analysisRefusalText(false, "RESOURCE_RELEASE_PENDING", "LEASE_RETAINED");
  assert.match(text, /资源准入尚未通过/);
  assert.match(text, /释放尚未确认/);
  assert.doesNotMatch(text, /没有可用的视觉模型/);
  assert.doesNotMatch(text, /已断开/);
  // A model that is really missing keeps its own wording.
  assert.match(analysisRefusalText(false, "MODEL_NOT_INSTALLED", null), /没有可用的视觉模型/);
});


test("the reachability is the fact of the service, not a guess from the reason", () => {
  // The real shape of an unreachable service that still carries the
  // summary of a blocked admission.
  const unreachable = runtimeObservation(ollamaStatus({ reachable: false,
    model_registered: null, model_ready: false, state: "error",
    reason: "RESOURCE_RELEASE_PENDING" }), false);
  assert.equal(unreachable.reachable, false);
  assert.equal(unreachable.modelRegistered, null);
  const note = ollamaCheckNote(unreachable);
  assert.match(note, /服务不可达/);
  assert.doesNotMatch(note, /可达且视觉模型已登记/);
  const refusal = analysisRefusalText(false, "RESOURCE_RELEASE_PENDING", null, false, null);
  assert.match(refusal, /服务不可达/);
  assert.doesNotMatch(refusal, /可达且视觉模型已登记/);
});

test("an old answer without the new fields stays unknown", () => {
  const old = { ...ollamaStatus(), ollama: { ...ollamaStatus().ollama,
    model_registered: undefined, admission_reason: undefined } } as unknown as RuntimeStatus;
  const observation = runtimeObservation(old, false);
  assert.equal(observation.modelRegistered, null);
  assert.equal(observation.admissionReason, null);
  // The admission of an older backend is unknown, never "not blocked".
  assert.equal(ollamaAdmissionStateText(old), "未知");
  assert.equal(ollamaModelRegisteredText(old), "未知");
  assert.match(ollamaCheckNote(observation), /状态未知/);
});

test("a failed read is not an observation", () => {
  const failed = runtimeObservation(ollamaStatus(), true);
  assert.equal(failed.failed, true);
  assert.equal(failed.reachable, null);
  assert.equal(failed.modelRegistered, null);
  assert.equal(ollamaModelRegisteredText(null), "未知");
  assert.equal(ollamaAdmissionStateText(null), "未知");
});

test("the known facts are the ones that are stated", () => {
  assert.equal(ollamaFactsText(true, true), "本机 Ollama 服务可达且视觉模型已登记");
  assert.equal(ollamaFactsText(true, false), "本机 Ollama 服务可达，但没有登记该视觉模型");
  assert.equal(ollamaFactsText(false, null), "本机 Ollama 服务不可达");
  assert.match(ollamaFactsText(null, null), /未知/);
});

test("preview status read retries back off and remain bounded", () => {
  assert.equal(previewReadRetryDelayMs(1), 1200);
  assert.equal(previewReadRetryDelayMs(2), 2400);
  assert.equal(previewReadRetryDelayMs(3), 4800);
  assert.equal(previewReadRetryDelayMs(4), 9600);
  assert.equal(previewReadRetryDelayMs(5), 15000);
  assert.equal(previewReadRetryDelayMs(1000), 15000);
  assert.equal(previewReadRetryDelayMs(Number.NaN), 1200);
});


test("a failed read shows the detail as unknown, not as the last known state", () => {
  const runtime = ollamaStatus({ admission_reason: null, model_registered: true });
  // Without a failed read the facts are shown.
  assert.equal(ollamaAdmissionStateText(runtime, false), "未阻断");
  assert.equal(ollamaModelRegisteredText(runtime, false), "true");
  // After a failed read the last known values are not the current state.
  assert.match(ollamaAdmissionStateText(runtime, true), /未知/);
  assert.match(ollamaModelRegisteredText(runtime, true), /未知/);
  assert.doesNotMatch(ollamaAdmissionStateText(runtime, true), /未阻断/);
});

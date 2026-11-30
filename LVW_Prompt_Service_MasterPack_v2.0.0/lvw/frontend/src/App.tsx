import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { applyEngineConnection, cancelJob, ApiError, cleanupResources, controlComfyRuntime, controlOllama, getComfyRuntimeStatus, getEngineLocations, getEnginePreviewStatus, getModelRun, getReadiness, getRuntimeStatus, startAnalysis, uploadMedia, waitForJob } from "./api";
import { cleanupMessage, sampleMessage } from "./cleanup";
import { adopt, asJson, asText, canAnalyze, emptyDraft, hasContent, type Draft } from "./domain";
import { acceptConnection, acceptsObservation, analysisAllowedState, analysisRefusalText,
  comfyParamsPending, createObservationGate, environmentView, observationIsNegative,
  comfyRuntimeLabel, configLockReason, engineSwitchLockReason, ollamaAnalysisAllowed,
  ollamaAdmissionLabel, ollamaAdmissionStateText, ollamaCheckNote, ollamaModelRegisteredText,
  ollamaReachableFact, ollamaLocalState, ollamaReasonLabel, resolveEngine, runtimeObservation,
  DEFERRED_ENGINE, DEFERRED_ENGINE_NOTE, PRIMARY_ENGINE,
  type ConnectionDecision, type RuntimeObservation } from "./enginePreview";
import { EnginePreview } from "./EnginePreview";
import type { CleanupResult, ComfyRuntimeStatus, ContentProfile, EngineConnection, EngineKind, EngineLocations, EnginePreviewStatus, Job, MediaRef, Mode, ModelRun, Readiness, RuntimeStatus } from "./types";

const modes: Array<{ value: Mode; label: string }> = [
  { value: "realistic", label: "写实" }, { value: "cinematic", label: "电影感" },
  { value: "documentary", label: "纪实" }, { value: "stylized", label: "风格化" },
  { value: "science", label: "科学图解" }, { value: "scifi", label: "科幻" },
];
const contentProfiles: Array<{ value: ContentProfile; label: string; hint: string }> = [
  { value: "standard", label: "标准分析", hint: "中性观察，适合普通图片" },
  { value: "faithful", label: "忠实描述", hint: "保留不寻常或不完美的可见细节" },
  { value: "adult-art", label: "艺术裸体／成人内容", hint: "客观描述成年人体、姿态、构图和风格" },
  { value: "medical", label: "医学与人体结构", hint: "使用中性解剖和医学视觉术语" },
];

type Phase = "idle" | "uploading" | "analyzing" | "ready" | "failed" | "cancelling";

function download(name: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const anchor = document.createElement("a");
  anchor.href = url; anchor.download = name; anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

function CopyButton({ value, label, accessibleName }: { value: string; label: string; accessibleName: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  async function copy() {
    try { await navigator.clipboard.writeText(value); setState("copied"); window.setTimeout(() => setState("idle"), 1200); }
    catch { setState("failed"); window.setTimeout(() => setState("idle"), 1800); }
  }
  return <button className="text-action" type="button" aria-label={accessibleName} onClick={copy} disabled={!value}>{state === "copied" ? "已复制" : state === "failed" ? "复制失败" : label}</button>;
}

export function App() {
  const [inputKind, setInputKind] = useState<"image" | "video">("image");
  const [engine, setEngine] = useState<EngineKind | null>(null);
  const engineChosen = useRef(false);
  const [locations, setLocations] = useState<EngineLocations | null>(null);
  const [comfyStatus, setComfyStatus] = useState<EnginePreviewStatus | null>(null);
  const [rootId, setRootId] = useState("");
  const [endpoint, setEndpoint] = useState("");
  const [connectionBusy, setConnectionBusy] = useState(false);
  // The connection that the service confirmed last. The reconnect uses it
  // and never the unsaved edits of the form.
  const [confirmed, setConfirmed] = useState<EngineConnection | null>(null);
  const revisionRef = useRef(0);
  const comfyStatusRef = useRef<EnginePreviewStatus | null>(null);
  const decisionRef = useRef<ConnectionDecision>({ status: null, confirmed: null, revision: 0 });
  const [engineSwitchNote, setEngineSwitchNote] = useState("");
  // The local connection of this page towards the Ollama service. Only an
  // explicit action changes it; a refresh or a poll never undoes it.
  const [ollamaLocalDisabled, setOllamaLocalDisabled] = useState(false);
  // The freshest observation of each environment. A failed read is not a
  // fresh observation, so the last known values stay in the details only.
  const [comfyReadFailed, setComfyReadFailed] = useState(false);
  const [ollamaReadFailed, setOllamaReadFailed] = useState(false);
  // The feedback of an action belongs to the provider it was issued for.
  const [feedback, setFeedback] = useState<{ provider: EngineKind; note: string; error: string }>(
    { provider: "comfy", note: "", error: "" });
  // A transient failure of a metadata read is a separate source: it is
  // cleared by the next accepted read of that provider, never by an unrelated
  // action.
  const [metadataAlert, setMetadataAlert] = useState<{ provider: EngineKind; message: string } | null>(null);
  // Every read of a provider takes a token before its request is issued. Only
  // the newest read may update the observation of that provider.
  const ollamaGate = useRef(createObservationGate());
  const comfyGate = useRef(createObservationGate());
  // The recommendation that arrived while an action owned the panel.
  const deferredEngine = useRef<EngineKind | null>(null);
  // The current selection, readable without waiting for a render.
  const engineRef = useRef<EngineKind | null>(null);
  // The current state of the environment, readable without a render.
  const ollamaReadFailedRef = useRef(false);
  const ollamaDisabledRef = useRef(false);
  const ollamaReadyRef = useRef<boolean | null>(null);
  const runtimeRef = useRef<RuntimeStatus | null>(null);
  // The invalidation generation. It rises on every authoritative negative
  // change: a failed observation, the local disconnect and a provider change.
  // A pending preparation that started before it may not create a job.
  const environmentInvalidation = useRef(0);
  // The guard of the common actions. It serializes them across the provider
  // selection and keeps an in flight action from undoing a later one.
  const [actionPending, setActionPending] = useState(false);
  const [previewBusy, setPreviewBusy] = useState(false);
  const [previewLocked, setPreviewLocked] = useState(false);
  const [adoptedRun, setAdoptedRun] = useState<ModelRun | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const jobId = useRef<string | null>(null);
  const cancelRequested = useRef(false);
  const submitted = useRef(false);
  const epoch = useRef(0);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [media, setMedia] = useState<MediaRef | null>(null);
  const [mode, setMode] = useState<Mode>("realistic");
  const [contentProfile, setContentProfile] = useState<ContentProfile>("standard");
  const [customGuidance, setCustomGuidance] = useState("");
  const [run, setRun] = useState<ModelRun | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string>("");
  const [draft, setDraft] = useState<Draft>(emptyDraft);
  const [dirty, setDirty] = useState(false);
  const [readiness, setReadiness] = useState<Readiness | null>(null);
  const [runtime, setRuntime] = useState<RuntimeStatus | null>(null);
  // The lifecycle of the local Comfy service. It is read on its own and it
  // never shares the observation of the Ollama service.
  const [comfyRuntime, setComfyRuntime] = useState<ComfyRuntimeStatus | null>(null);
  const [comfyRuntimeAction, setComfyRuntimeAction] = useState<string>("");
  const [comfyRuntimeError, setComfyRuntimeError] = useState<string>("");
  const comfyRuntimePending = useRef(false);
  // One observation identity for the lifecycle of the local Comfy service.
  // A read that is older than an action never overwrites its answer.
  const comfyRuntimeGate = useRef(createObservationGate());
  const [runtimeAction, setRuntimeAction] = useState<string>("");
  const [runtimeError, setRuntimeError] = useState<string>("");
  const [cleanupResult, setCleanupResult] = useState<CleanupResult | null>(null);
  const [cleanupError, setCleanupError] = useState("");
  const [cleanupStatusError, setCleanupStatusError] = useState("");
  const runtimePending = useRef(false);
  const controller = useRef<AbortController | null>(null);

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);
  // The registered local locations and the engine that the service suggests.
  // A manual choice is never taken back by a later probe.
  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const value = await getEngineLocations();
        if (!active) return;
        setLocations(value);
        applyConnectionState(null, value.current);
        setRootId((current) => current || value.current.root_id || value.locations[0]?.id || "");
        setEndpoint((current) => current || value.current.endpoint);
        const recommended = value.recommended_engine === "comfy" ? "comfy" : "ollama";
        if (actionPending) {
          // An action owns the panel, so the recommendation waits for it.
          deferredEngine.current = recommended;
        } else {
          const next = resolveEngine(engineRef.current, engineChosen.current, recommended);
          selectEngine(next);
        }
      } catch (caught) {
        if (!active) return;
        // The initialization failed. The primary route stays: a failed read
        // never falls back to the deferred engine.
        const current = engineRef.current;
        if (!current) selectEngine(PRIMARY_ENGINE);
        // The initialization failure is a transient metadata problem, not a
        // connection failure of one provider and not an action feedback.
        setMetadataAlert({ provider: current ?? PRIMARY_ENGINE,
          message: (caught as ApiError).message ?? "无法读取本机引擎位置；可稍后重试，当前选择仍然可用。" });
      }
    }
    void load();
    return () => { active = false; };
  }, []);
  // The state of the Comfy service is owned here and handed to the preview,
  // so the top bar and the preview never reach different conclusions.
  useEffect(() => {
    if (engine !== "comfy") return;
    let active = true;
    async function check() {
      // A background tick never issues a second read while an observation of
      // this provider is in flight.
      if (comfyGate.current.busy()) return;
      const token = comfyGate.current.issue();
      try {
        const next = await getEnginePreviewStatus();
        if (!active || !comfyGate.current.accepts(token)) return;
        // A rejected revision keeps the newer observation: it may not clear a
        // newer failure.
        const accepted = acceptsObservation(decisionRef.current, next);
        applyStatus(next);
        if (accepted) {
          setComfyReadFailed(false);
          setMetadataAlert((current) => current?.provider === "comfy" ? null : current);
        }
      } catch (caught) {
        if (!active || !comfyGate.current.accepts(token)) return;
        setComfyReadFailed(true);
        setMetadataAlert({ provider: "comfy",
          message: (caught as ApiError).message ?? "无法读取本机 Comfy 状态。" });
      } finally {
        comfyGate.current.settle(token);
      }
    }
    void check();
    const timer = window.setInterval(check, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, [engine]);
  useEffect(() => () => { controller.current?.abort(); if (jobId.current) void cancelJob(jobId.current).catch(() => {}); }, []);
  // The workflow preview path never reads or starts the Ollama service, so the
  // automatic status probe of Ollama stops while that engine is selected.
  useEffect(() => {
    if (engine !== "ollama") return;
    let active = true;
    async function check() {
      // A background tick never issues a second read while an observation of
      // this provider is in flight.
      if (ollamaGate.current.busy()) return;
      const token = ollamaGate.current.issue();
      try {
        const next = await getRuntimeStatus();
        if (!active || !ollamaGate.current.accepts(token)) return;
        applyRuntimeObservation(next, false, token);
        setMetadataAlert((current) => current?.provider === "ollama" ? null : current);
      } catch (caught) {
        if (!active || !ollamaGate.current.accepts(token)) return;
        const value = caught as ApiError;
        const message = value.code === "ENDPOINT_NOT_FOUND"
          ? "当前页面连接到了旧版 LVW 后端。请关闭旧启动窗口，再重新运行 START_LVW.cmd。"
          : "无法读取本地后端状态，页面会自动重试。";
        applyRuntimeObservation(null, true, token, message);
        setMetadataAlert({ provider: "ollama", message });
      } finally {
        ollamaGate.current.settle(token);
      }
    }
    void check();
    const timer = window.setInterval(check, 3000);
    return () => { active = false; window.clearInterval(timer); };
  }, [engine]);
  // The lifecycle of the local Comfy service is read while the Comfy engine
  // is selected. It never starts or stops anything by itself.
  useEffect(() => {
    if (engine !== "comfy") return;
    let active = true;
    // The reads of the previous environment are older than this one.
    comfyRuntimeGate.current.issue();
    async function check() {
      if (comfyRuntimePending.current) return;
      const token = comfyRuntimeGate.current.issue();
      try {
        const next = await getComfyRuntimeStatus();
        if (!active || !comfyRuntimeGate.current.accepts(token)) return;
        setComfyRuntime(next);
      } catch {
        if (!active || !comfyRuntimeGate.current.accepts(token)) return;
        setComfyRuntime(null);
      }
    }
    void check();
    const timer = window.setInterval(check, 4000);
    return () => { active = false; window.clearInterval(timer); };
  }, [engine]);
  const busy = ["uploading", "analyzing", "cancelling"].includes(phase);
  const spec = phase === "ready" ? run?.parsed_spec ?? null : null;
  const draftHasContent = useMemo(() => hasContent(draft), [draft]);
  function applyConnectionState(status: EnginePreviewStatus | null, tuple: EngineConnection | null) {
    // The shown status and the confirmed connection tuple move together and
    // only forward. A stale status, a stale action answer or the initial
    // locations can never roll the tuple back.
    const decision = acceptConnection(decisionRef.current, status, tuple);
    decisionRef.current = decision;
    revisionRef.current = decision.revision;
    if (decision.status) { comfyStatusRef.current = decision.status; setComfyStatus(decision.status); }
    if (decision.confirmed) {
      setConfirmed(decision.confirmed);
      setLocations((value) => value ? { ...value, current: decision.confirmed! } : value);
    }
  }

  function applyStatus(next: EnginePreviewStatus | null) {
    if (!next) return;
    applyConnectionState(next, null);
  }

  const previewStateChange = useCallback((state: { busy: boolean; locked: boolean }) => {
    setPreviewBusy(state.busy);
    setPreviewLocked(state.locked);
  }, []);
  // CHANGE-COMFY-PRIMARY-01: the deferred engine is shown only when it was
  // really selected. An unresolved selection is the primary route already,
  // so the page never shows the Ollama surface while it waits.
  const engineUsesOllama = engine === DEFERRED_ENGINE;
  const resourceLocked = !engineUsesOllama || previewBusy || previewLocked;

  // A generation of this product that is kept while its original wrapper is
  // gone can still be reconciled through the stop of this runtime. The entry
  // is the existing one; only its name says what it does.
  const reconcileStop = Boolean(runtime && !runtime.ollama.managed
    && runtime.actions.can_stop && runtime.ollama.admission_reason);
  const ollamaBlockedReason = !runtime ? "正在检查本机 Ollama 状态。"
    : busy ? "本次分析进行中，受控按钮暂时不可用。"
    : previewBusy || previewLocked ? "工作流预览正在占用本机资源，旧引擎的受控按钮暂时不可用。"
    : reconcileStop ? "本轮服务仍被本工作台持有但终态未核对，可用「核对并停止服务」让原所有者核对并结清。"
    : !runtime.actions.can_start && !runtime.ollama.managed ? "服务不是由 LVW 启动的，启停按钮不适用；外部进程不受本工作台控制。"
    : "";

  const engineSwitchReason = engineSwitchLockReason({
    previewBusy, previewLocked, analyzing: busy,
    ollamaAction: runtimeAction, comfyAction: comfyRuntimeAction,
  });
  const engineSwitchBlocked = Boolean(engineSwitchReason);
  const ollamaReady = runtime ? runtime.ollama.model_ready : null;
  const ollamaReason = runtime?.ollama.reason ?? null;
  // The reachability is the fact of the service, not a guess from the
  // summary of the reason.
  const ollamaReachable = runtime ? ollamaReachableFact(runtime.ollama) : null;
  const environmentState = environmentView({
    engine: engineUsesOllama ? "ollama" : "comfy", kind: inputKind, comfy: comfyStatus,
    // A failed read is not a fresh observation.
    comfyFailed: comfyReadFailed,
    ollamaReady: ollamaReadFailed ? null : ollamaReady,
    ollamaReachable: ollamaReadFailed ? null : ollamaReachable,
    ollamaReasonText: ollamaReasonLabel(ollamaReason),
    ollamaDisabled: ollamaLocalDisabled, analyzing: busy,
  });
  // A new analysis needs a fresh observation. A failed metadata read or the
  // local disconnect keeps it disabled, and the button and the handler use
  // the same value.
  const analysisAllowed = analysisAllowedState(readiness?.ready ?? null, ollamaReadFailed,
    ollamaLocalDisabled);
  const paramsPending = engineUsesOllama
    ? false
    : comfyParamsPending({ root_id: rootId, endpoint }, confirmed);
  const configLocked = engineSwitchBlocked || actionPending || Boolean(comfyRuntimeAction);
  // The common actions stay guarded until the initial selection resolved.
  const selectionPending = engine === null;
  const shownProvider: EngineKind = engineUsesOllama ? "ollama" : "comfy";
  // A small marker derived from the existing feedback of the shown provider.
  const environmentNotice = Boolean((feedback.provider === shownProvider && feedback.error)
    || (metadataAlert && metadataAlert.provider === shownProvider));
  // The header carries a plain status summary. The navigation of the
  // environments lives in the panel below.
  const statusText = phase === "cancelling" ? "正在取消并等待资源释放"
    : phase === "ready" ? "分析完成，等待你采纳" : phase === "failed" ? "本次分析未完成"
    : runtimeAction ? "模型服务切换中，完成后可继续分析"
    : environmentState.summary + (environmentState.detail ? ` · ${environmentState.detail}` : "");

  function chooseEngine(next: EngineKind) {
    // CHANGE-COMFY-PRIMARY-01: the deferred engine is not selectable. The
    // option in the panel is disabled and a programmatic request is refused
    // with the same words, so the page never enters the deferred route.
    if (next === DEFERRED_ENGINE) {
      setEngineSwitchNote("Ollama " + DEFERRED_ENGINE_NOTE + "；本页当前使用 ComfyUI。");
      return;
    }
    // A switch is refused while either engine owns the machine. The reason is
    // shown instead of a silent no-op.
    if (engineSwitchBlocked) { setEngineSwitchNote(engineSwitchReason); return; }
    // A common action of the panel is still running, so the provider of that
    // answer is not changed under it.
    if (actionPending) {
      setEngineSwitchNote("环境操作仍在进行，请等它结束后再切换运行环境。");
      return;
    }
    // A manual choice stays: no later probe takes it back.
    engineChosen.current = true;
    // A provider change invalidates a preparation that is still pending.
    environmentInvalidation.current += 1;
    selectEngine(next);
    setEngineSwitchNote("");
    // The feedback of the previous provider does not follow the selection.
    setFeedback({ provider: next, note: "", error: "" });
  }

  async function applyConnection(enabled: boolean, useConfirmed = false) {
    // Only an explicit apply uses the form. The disconnect and the reconnect
    // act on the connection that the service confirmed last.
    const target = useConfirmed
      ? { root_id: confirmed?.root_id ?? null, endpoint: confirmed?.endpoint ?? "" }
      : { root_id: rootId, endpoint: endpoint.trim() };
    if (useConfirmed && !target.root_id) {
      // Without a confirmed directory there is nothing to reconnect or to
      // disconnect. The unsaved form is never applied silently.
      setFeedback({ provider: "comfy", note: "",
        error: "还没有已确认的本机目录。请先用「应用配置并连接」确认一次。" });
      return;
    }
    if (!target.root_id || !target.endpoint.trim()) {
      setFeedback({ provider: "comfy", note: "", error: "请先选择本机目录并填写 loopback 连接地址。" });
      return;
    }
    setConnectionBusy(true);
    setFeedback({ provider: "comfy", note: "", error: "" });
    // The identity of this status bearing action is taken before the request
    // is sent.
    const token = comfyGate.current.issue();
    try {
      const result = await applyEngineConnection(target.root_id, target.endpoint.trim(), enabled);
      // The answer of the action and the status it carries move the confirmed
      // tuple together; an older answer of the action cannot move it back.
      // That acknowledgement of the mutation is independent of the freshness.
      applyConnectionState(result.status, result.current);
      // The freshness is cleared only by the newest accepted observation.
      if (comfyGate.current.accepts(token)
          && acceptsObservation(decisionRef.current, result.status)) {
        setComfyReadFailed(false);
        setMetadataAlert((current) => current?.provider === "comfy" ? null : current);
      }
      // The configuration was applied. That is not a claim that the service is
      // connected, that the model is loaded or that an inference is ready.
      const online = result.status?.service_state === "online";
      setFeedback({ provider: "comfy", note: enabled
        ? (online ? "配置已应用，本机 Comfy 已连接（连接不代表模型已加载或可以推理）。"
                  : "配置已应用，但本机 Comfy 当前未连接。")
        : "已断开本项目的连接；共享的 Comfy 服务没有被停止。", error: "" });
    } catch (caught) {
      const value = caught as ApiError;
      // A failed change keeps the confirmed connection and the dirty form.
      setFeedback({ provider: "comfy", note: "",
        error: `${value.message}${value.code ? `（${value.code}）` : ""}` });
    } finally { comfyGate.current.settle(token); setConnectionBusy(false); }
  }

  /**
   * The one update of the runtime observation.
   *
   * The automatic poll, the manual check and the common action all use it, so
   * a successful read always clears the failure and a failed read always
   * marks it. A failed read keeps the last known values for the details and
   * never clears the local disconnect.
   */
  function applyRuntimeObservation(next: RuntimeStatus | null, failed: boolean, token: number,
                                   message?: string) {
    // An older read may not change the observation of the provider.
    if (!ollamaGate.current.accepts(token)) return;
    if (!failed && next) {
      setRuntime(next);
      runtimeRef.current = next;
      if (observationIsNegative(next)) {
        // An accepted answer that says the provider is unreachable or that
        // the model is not ready is an authoritative negative change, exactly
        // like a failed read. It invalidates the pending preparation before
        // the current readiness is updated.
        environmentInvalidation.current += 1;
        ollamaReadyRef.current = false;
      } else {
        ollamaReadyRef.current = Boolean(next.ollama.model_ready);
      }
      ollamaReadFailedRef.current = false;
      setOllamaReadFailed(false);
      setRuntimeError("");
      setReadiness({ ready: next.ollama.model_ready, model: next.ollama.model,
        reason: next.ollama.reason, loaded: next.ollama.model_loaded });
      return;
    }
    // A failed observation is an authoritative negative change.
    ollamaReadFailedRef.current = true;
    ollamaReadyRef.current = null;
    environmentInvalidation.current += 1;
    setOllamaReadFailed(true);
    setReadiness({ ready: false, model: "gemma4:26b", reason: "SERVICE_UNAVAILABLE", loaded: false });
    setRuntimeError(message ?? "无法读取本地后端状态，页面会自动重试。");
  }

  async function refreshRuntime(): Promise<RuntimeObservation | null> {
    const token = ollamaGate.current.issue();
    try {
      const next = await getRuntimeStatus();
      if (!ollamaGate.current.accepts(token)) return null;
      applyRuntimeObservation(next, false, token);
      setMetadataAlert((current) => current?.provider === "ollama" ? null : current);
      return runtimeObservation(next, false);
    } catch (caught) {
      if (!ollamaGate.current.accepts(token)) return null;
      const value = caught as ApiError;
      const message = value.code === "ENDPOINT_NOT_FOUND"
        ? "当前页面连接到了旧版 LVW 后端。请关闭旧启动窗口，再重新运行 START_LVW.cmd。"
        : "无法读取本地后端状态，页面会自动重试。";
      applyRuntimeObservation(null, true, token, message);
      setMetadataAlert({ provider: "ollama", message });
      return runtimeObservation(null, true);
    } finally {
      ollamaGate.current.settle(token);
    }
  }

  /** Whether a new analysis may run, read from the current state. */
  function currentAnalysisAllowed(): boolean {
    if (engineRef.current !== "ollama") return true;
    if (ollamaDisabledRef.current) return false;
    if (ollamaReadFailedRef.current) return false;
    return ollamaReadyRef.current === true;
  }

  function selectEngine(next: EngineKind | null) {
    engineRef.current = next;
    setEngine(next);
  }

  async function checkConnection() {
    const token = comfyGate.current.issue();
    setConnectionBusy(true);
    setFeedback({ provider: "comfy", note: "", error: "" });
    try {
      const next = await getEnginePreviewStatus();
      if (!comfyGate.current.accepts(token)) {
        setFeedback({ provider: "comfy",
          note: "本次检查的结果已被更新的状态取代，以上不是一次新的检查结果。", error: "" });
        return;
      }
      const accepted = acceptsObservation(decisionRef.current, next);
      applyStatus(next);
      if (!accepted) return;
      setComfyReadFailed(false);
      setMetadataAlert((current) => current?.provider === "comfy" ? null : current);
      setFeedback({ provider: "comfy", note: next.service_state === "disabled"
        ? "本项目已断开与本机 Comfy 的连接；共享的 Comfy 服务没有被停止。"
        : next.service_state === "online"
          ? "本机 Comfy 服务可达；节点与模型登记见详情，权重驻留未知，推理时按需加载。"
          : "本机 Comfy 服务当前未响应，配置已保留。", error: "" });
    } catch (caught) {
      if (!comfyGate.current.accepts(token)) return;
      const value = caught as ApiError;
      setComfyReadFailed(true);
      // A failed read is a transient metadata problem. It is not duplicated
      // into the persistent feedback of an action.
      setMetadataAlert({ provider: "comfy", message: `无法读取本机 Comfy 状态：${value.message}` });
    } finally { comfyGate.current.settle(token); setConnectionBusy(false); }
  }

  function releaseDeferredEngine() {
    if (!deferredEngine.current || engineChosen.current) return;
    // The recommendation of the service never moves the page away from the
    // primary route, not even when it arrives late.
    deferredEngine.current = null;
    selectEngine(PRIMARY_ENGINE);
  }

  async function checkEnvironment() {
    const provider = engineUsesOllama ? "ollama" : "comfy";
    setFeedback({ provider, note: "", error: "" });
    if (selectionPending) {
      setFeedback({ provider, note: "", error: "正在确定运行环境，请稍候。" });
      return;
    }
    if (configLocked) { setFeedback({ provider, note: "", error: engineSwitchReason }); return; }
    if (actionPending) {
      setFeedback({ provider, note: "", error: "上一项环境操作仍在进行，请稍候。" });
      return;
    }
    setActionPending(true);
    try {
      if (engineUsesOllama) {
        // The description uses the observation that was just read, never the
        // value that was captured before the read.
        const observation = await refreshRuntime();
        if (!observation) {
          setFeedback({ provider: "ollama",
            note: "本次检查的结果已被更新的状态取代，以上不是一次新的检查结果。", error: "" });
          return;
        }
        if (observation.failed) {
          // The transient channel already shows the failed read.
        } else if (observation.reachable === false) {
          setFeedback({ provider: "ollama", note: "本机 Ollama 服务不可达：" + (observation.reasonText || "请在高级管理中启动服务。"), error: "" });
        } else if (!observation.ready) {
          // The service, the model and the admission are three facts. A
          // closed admission is never described as a missing model.
          setFeedback({ provider: "ollama", note: ollamaCheckNote(observation), error: "" });
        } else {
          setFeedback({ provider: "ollama", note: "本机 Ollama 服务可达，视觉模型已就绪。", error: "" });
        }
        return;
      }
      await checkConnection();
    } finally { setActionPending(false); }
  }

  async function applyEnvironment() {
    const provider = engineUsesOllama ? "ollama" : "comfy";
    setFeedback({ provider, note: "", error: "" });
    if (selectionPending) { setFeedback({ provider, note: "", error: "正在确定运行环境，请稍候。" }); return; }
    if (configLocked) { setFeedback({ provider, note: "", error: engineSwitchReason }); return; }
    if (actionPending) {
      setFeedback({ provider, note: "", error: "上一项环境操作仍在进行，请稍候。" });
      return;
    }
    setActionPending(true);
    try { await applyEnvironmentInner(); } finally { setActionPending(false); releaseDeferredEngine(); }
  }

  async function applyEnvironmentInner() {
    if (engineUsesOllama) {
      // The server configuration of Ollama is read only. Applying confirms it
      // by reading it again; it never starts, generates or changes it.
      const observation = await refreshRuntime();
      if (!observation) return;   // a newer read owns the state
      if (!observation.failed && observation.ready) {
        ollamaDisabledRef.current = false;
        setOllamaLocalDisabled((current) => ollamaLocalState(current, "connect"));
        setFeedback({ provider: "ollama", note: "已确认本机 Ollama 的服务启动配置，本页可以使用该环境。", error: "" });
      } else {
        setFeedback({ provider: "ollama", note: "",
          error: "未能连接本机 Ollama：请先在「高级管理」中启动由本工作台管理的服务，或确认外部服务已就绪。" });
      }
      return;
    }
    await applyConnection(true);
  }

  async function disconnectEnvironment() {
    const provider = engineUsesOllama ? "ollama" : "comfy";
    setFeedback({ provider, note: "", error: "" });
    if (selectionPending) { setFeedback({ provider, note: "", error: "正在确定运行环境，请稍候。" }); return; }
    if (configLocked) { setFeedback({ provider, note: "", error: engineSwitchReason }); return; }
    if (actionPending) {
      setFeedback({ provider, note: "", error: "上一项环境操作仍在进行，请稍候。" });
      return;
    }
    setActionPending(true);
    try { await disconnectEnvironmentInner(); } finally { setActionPending(false); releaseDeferredEngine(); }
  }

  async function disconnectEnvironmentInner() {
    if (engineUsesOllama) {
      // Only this page is disconnected. The service on the machine keeps running.
      ollamaDisabledRef.current = true;
      environmentInvalidation.current += 1;
      setOllamaLocalDisabled((current) => ollamaLocalState(current, "disconnect"));
      setFeedback({ provider: "ollama", note: "本页已断开，不停止本机服务。", error: "" });
      return;
    }
    await applyConnection(false, true);
  }

  function adoptPreview(partial: Partial<Draft>) {
    // The manual draft now mixes sources, so the previous single run
    // attribution is cleared instead of being carried over.
    setDraft((current) => ({ ...current, ...partial }));
    setAdoptedRun(null);
    setDirty(true);
  }

  async function runRuntimeAction(action: "start" | "reset" | "stop") {
    if (busy || runtimePending.current) return;
    runtimePending.current = true;
    setRuntimeAction(action); setRuntimeError("");
    // The identity of this status bearing action is taken before the request.
    const token = ollamaGate.current.issue();
    try {
      const next = await controlOllama(action);
      // The answer is owned like every other read of the provider.
      applyRuntimeObservation(next, false, token);
      if (ollamaGate.current.accepts(token)) {
        setMetadataAlert((current) => current?.provider === "ollama" ? null : current);
      }
    } catch (caught) {
      const value = caught as ApiError;
      setRuntimeError(`${value.message}${value.code ? `（${value.code}）` : ""}`);
    } finally {
      ollamaGate.current.settle(token);
      setRuntimeAction(""); runtimePending.current = false;
    }
  }

  async function runComfyRuntimeAction(action: "start" | "stop" | "reset") {
    if (comfyRuntimePending.current) return;
    comfyRuntimePending.current = true;
    setComfyRuntimeAction(action); setComfyRuntimeError("");
    // The reads that are in flight are older than this action.
    comfyRuntimeGate.current.issue();
    try {
      const next = await controlComfyRuntime(action);
      setComfyRuntime(next);
      // The reads that were issued during the action are stale now.
      comfyRuntimeGate.current.issue();
    } catch (caught) {
      const value = caught as ApiError;
      setComfyRuntimeError(`${value.message}${value.code ? `（${value.code}）` : ""}`);
    } finally {
      setComfyRuntimeAction(""); comfyRuntimePending.current = false;
    }
  }

  async function cleanResources() {
    if (busy || runtimePending.current) return;
    runtimePending.current = true;
    setRuntimeAction("cleanup"); setCleanupError(""); setCleanupStatusError(""); setCleanupResult(null);
    // Exactly one observation identity for this action, taken before the POST
    // and settled in the outer finally, also when there is no snapshot.
    const token = ollamaGate.current.issue();
    try {
      const result = await cleanupResources();
      // The verdict of the cleanup is an independent result and is kept even
      // when its status snapshot is stale or rejected.
      setCleanupResult(result);
      if (result.runtime && ollamaGate.current.accepts(token)) {
        applyRuntimeObservation(result.runtime, false, token);
      }
    }
    catch (caught) {
      const value = caught as ApiError;
      setCleanupError(value.code === "ENDPOINT_NOT_FOUND"
        ? "当前后端尚不支持资源清理。请关闭旧启动窗口，再双击启动 LVW。"
        : `资源清理未完成：${value.message}${value.code ? `（${value.code}）` : ""}`);
    } finally {
      ollamaGate.current.settle(token);
      setRuntimeAction(""); runtimePending.current = false;
    }
    // Refresh is independent of the cleanup verdict; a status failure must not erase it.
    await recheckCleanupStatus();
  }

  async function recheckCleanupStatus() {
    // The identity is taken before the request, not on its answer.
    const token = ollamaGate.current.issue();
    try {
      const next = await getRuntimeStatus();
      if (!ollamaGate.current.accepts(token)) return;
      applyRuntimeObservation(next, false, token);
      setCleanupStatusError("");
    } catch {
      // A stale failure may not overwrite the state of a newer accepted
      // response. A newest failure closes the summary and the analysis.
      if (!ollamaGate.current.accepts(token)) return;
      applyRuntimeObservation(null, true, token, "服务状态检查失败，请确认启动窗口仍在运行。");
      setCleanupStatusError("服务状态检查失败，请确认启动窗口仍在运行。");
    } finally { ollamaGate.current.settle(token); }
  }

  function choose(next: File | null) {
    if (busy || previewBusy) return;
    epoch.current++;
    controller.current?.abort();
    const kind = next && /\.(mp4|mov)$/i.test(next.name) ? "video" : inputKind;
    const limit = kind === "video" ? 256 * 1024 * 1024 : 20 * 1024 * 1024;
    setMedia(null); setRun(null); setJob(null); setError(""); setPhase("idle");
    jobId.current = null;
    if (next && (next.size === 0 || next.size > limit)) {
      setFile(null); setPreview(null); setPhase("failed");
      setError(next.size === 0 ? "文件为空（MEDIA_INVALID）" : `文件超过${kind === "video" ? "256" : "20"} MiB（MEDIA_LIMIT_EXCEEDED）`);
      return;
    }
    setInputKind(kind); setFile(next);
    setPreview(next ? URL.createObjectURL(next) : null);
  }

  async function analyze() {
    if (!file || busy || runtimeAction) return;
    // The current state decides, not the values of the render that started
    // the work. The generation rises on every authoritative negative change.
    const invalidation = environmentInvalidation.current;
    if (engineUsesOllama && !currentAnalysisAllowed()) {
      setError(analysisRefusalText(ollamaReadFailed, runtimeRef.current?.ollama.reason ?? null,
        runtimeRef.current?.ollama.admission_reason ?? null,
        runtimeRef.current?.ollama.reachable ?? null,
        runtimeRef.current?.ollama.model_registered ?? null));
      setPhase("failed");
      return;
    }
    const allowed = ollamaAnalysisAllowed(engineUsesOllama ? "ollama" : "comfy", ollamaLocalDisabled);
    if (!allowed.allowed) {
      // The analysis of this page stays guarded, also when the handler is
      // reached directly.
      setError(allowed.reason);
      setPhase("failed");
      return;
    }
    controller.current?.abort();
    const abort = new AbortController(); controller.current = abort;
    const generation = ++epoch.current;
    cancelRequested.current = false; submitted.current = false; jobId.current = null;
    setError(""); setPhase("uploading"); setRun(null); setJob(null);
    try {
      const ready = await getReadiness(abort.signal);
      if (generation !== epoch.current) return;
      // After the readiness answer the current state decides again: an older
      // ready answer may not re-enable an analysis and may not create a job.
      if (environmentInvalidation.current !== invalidation || !currentAnalysisAllowed()) {
        throw new ApiError("MODEL_UNAVAILABLE",
          environmentInvalidation.current !== invalidation
            ? "环境状态在准备期间发生变化，本次分析未创建。"
            : analysisRefusalText(ollamaReadFailedRef.current, runtimeRef.current?.ollama.reason ?? null,
              runtimeRef.current?.ollama.admission_reason ?? null,
              runtimeRef.current?.ollama.reachable ?? null,
              runtimeRef.current?.ollama.model_registered ?? null), true);
      }
      setReadiness(ready);
      if (!ready.ready) throw new ApiError("MODEL_UNAVAILABLE", `本地模型未就绪：${ready.reason ?? "UNKNOWN"}`, true);
      const uploaded = await uploadMedia(file, abort.signal);
      if (generation !== epoch.current) return;
      // The upload is not a creation either: the current state decides again.
      if (environmentInvalidation.current !== invalidation || !currentAnalysisAllowed()) {
        throw new ApiError("MODEL_UNAVAILABLE",
          environmentInvalidation.current !== invalidation
            ? "环境状态在上传期间发生变化，本次分析未创建。"
            : analysisRefusalText(ollamaReadFailedRef.current, runtimeRef.current?.ollama.reason ?? null,
              runtimeRef.current?.ollama.admission_reason ?? null,
              runtimeRef.current?.ollama.reachable ?? null,
              runtimeRef.current?.ollama.model_registered ?? null), true);
      }
      setMedia(uploaded);
      if (cancelRequested.current) return;
      // Immediately before the creation the current state has the last word.
      if (environmentInvalidation.current !== invalidation || !currentAnalysisAllowed()) {
        throw new ApiError("MODEL_UNAVAILABLE", "环境状态在创建前发生变化，本次分析未创建。", true);
      }
      submitted.current = true; setPhase("analyzing");
      const initial = await startAnalysis(uploaded.id, mode, contentProfile,
        customGuidance.trim(), abort.signal);
      if (generation !== epoch.current) { void cancelJob(initial.id).catch(() => {}); return; }
      jobId.current = initial.id; setJob(initial);
      if (cancelRequested.current) await cancelJob(initial.id);
      const finished = await waitForJob(initial, abort.signal, next => {
        if (generation !== epoch.current) return;
        setJob(next);
        if (next.status === "cancelling") setPhase("cancelling");
      });
      if (generation !== epoch.current) return;
      setJob(finished); jobId.current = null;
      if (cancelRequested.current || finished.status === "cancelled") {
        setPhase("idle"); setError(finished.status !== "cancelled"
          ? `后端终态为${finished.status}；已按你的取消意图丢弃建议，人工稿没有改变。资源：${finished.resource_state}`
          : finished.resource_state === "released"
          ? "本轮已取消，资源已确认释放；人工稿没有改变。"
          : "本轮已取消，资源释放未确认；请先导出再重置本轮服务。");
        return;
      }
      if (finished.result_ref) {
        const result = await getModelRun(finished.result_ref, abort.signal);
        if (generation !== epoch.current) return;
        setRun(result);
      }
      if (finished.status !== "succeeded" || !finished.result_ref) {
        const code = finished.error_code ?? "ANALYSIS_FAILED";
        const messages: Record<string,string> = {
          MODEL_REFUSAL: "本地模型拒绝分析。可调整内容预设；模型自身仍可能拒答。",
          PARSE_PARTIAL: "模型输出不符合结构化格式。原始响应如有返回会保留在下方。",
          RESOURCE_RELEASE_PENDING: "资源释放未确认。请先导出人工稿，再重置本轮模型服务。",
          RESOURCE_BUSY: "本机资源正被占用或触及边界，本轮未产生可用建议。",
        };
        throw new ApiError(code, messages[code] ?? "本地模型没有返回可用结果");
      }
      setPhase("ready");
    } catch (caught) {
      if (generation !== epoch.current) return;
      if ((caught as Error).name === "AbortError") {
        setPhase("idle"); setError("上传或等待已取消，人工稿没有改变。"); return;
      }
      const value = caught as ApiError;
      setError(`${value.message}${value.code ? `（${value.code}）` : ""}`); setPhase("failed");
    } finally { if (generation === epoch.current) submitted.current = false; }
  }

  async function cancelAnalysis() {
    cancelRequested.current = true; setPhase("cancelling");
    if (jobId.current) {
      try { setJob(await cancelJob(jobId.current)); }
      catch (caught) { setError(`取消请求未确认：${(caught as Error).message}。仍在等待后端终态。`); }
    } else if (!submitted.current) {
      controller.current?.abort(); setPhase("idle");
    }
  }

  function change(field: keyof Draft, value: string) { setDraft((current) => ({ ...current, [field]: value })); setDirty(true); }
  function adoptSuggestion() {
    if (!spec) return;
    if ((dirty || draftHasContent) && !window.confirm("当前人工稿有未导出的修改。确定用机器建议替换吗？")) return;
    setDraft(adopt(spec)); setAdoptedRun(run); setDirty(false);
  }

  return <div className="shell">
    <header className="topbar">
      <div><span className="mark" aria-hidden="true">LVW</span><h1>本地图文与视频提示词工作台</h1></div>
      <div className={`status status-${phase}`} data-testid="header-status">
        <span aria-hidden="true" />{statusText}</div>
    </header>

    <details className="environment-panel" data-testid="environment-panel">
      <summary className="environment-head" data-testid="environment-toggle">
        <h2 id="environment-title">本地模型环境</h2>
        <span className="environment-current" data-testid="environment-current">
          {/* The badge shares the effective judgment of the page, so the first
              screen never names the deferred engine while the selection is
              still unresolved. */}
          {engineUsesOllama ? "Ollama" : "ComfyUI"}
        </span>
        <span className="environment-summary" role="status" data-testid="environment-summary">
          {environmentState.summary}{environmentState.detail ? ` · ${environmentState.detail}` : ""}
        </span>
        {environmentNotice && <span className="environment-badge" data-testid="environment-badge">有提示</span>}
        <span className="environment-chevron" aria-hidden="true">▾</span>
        <span className="env-visually-hidden">展开或收起本地模型环境</span>
      </summary>
      <div className="environment-body">

      <div className="environment-grid">
        <label>运行环境
          <select data-testid="environment-select" value={engine ?? "comfy"}
            disabled={engineSwitchBlocked || actionPending}
            title={engineSwitchBlocked ? engineSwitchReason : (actionPending ? "环境操作仍在进行，请稍候。" : "")}
            onChange={(event) => chooseEngine(event.target.value as EngineKind)}>
            <option value="comfy">ComfyUI</option>
            <option value="ollama" disabled>Ollama（{DEFERRED_ENGINE_NOTE}）</option>
          </select>
        </label>
        {engineUsesOllama ? <>
          <label>连接地址<span className="env-readonly">使用服务启动配置（本页只读）</span></label>
          <label>本机目录<span className="env-readonly">无需指定 Comfy 安装目录</span></label>
          <label>视觉模型<span className="env-readonly">{runtime?.ollama.model ?? "使用服务启动配置（本页只读）"}</span></label>
        </> : <>
          <label>连接地址
            <input data-testid="comfy-endpoint" value={endpoint}
              disabled={connectionBusy || configLocked}
              onChange={(event) => setEndpoint(event.target.value)} placeholder="http://127.0.0.1:8188" />
          </label>
          <label>本机目录
            <select data-testid="comfy-root" value={rootId} disabled={connectionBusy || configLocked}
              onChange={(event) => setRootId(event.target.value)}>
              {locations?.locations.map((item) => <option key={item.id} value={item.id}>
                {item.label}{item.available ? "" : "（未检测到 input 目录）"}</option>)}
            </select>
          </label>
          <label>视觉模型
            <span className="env-readonly">{comfyStatus?.model ?? "Qwen3.5-9B-abliterated_int8_convrot.safetensors"}</span>
          </label>
        </>}
      </div>

      <div className="environment-actions">
        <button data-testid="env-check" type="button" onClick={() => void checkEnvironment()}
          disabled={connectionBusy || actionPending || busy || selectionPending}>检查环境</button>
        <button data-testid="env-apply" type="button" onClick={() => void applyEnvironment()}
          disabled={connectionBusy || configLocked || selectionPending}>应用配置并连接</button>
        <button data-testid="env-disconnect" type="button" onClick={() => void disconnectEnvironment()}
          disabled={connectionBusy || configLocked || selectionPending}>断开连接</button>
      </div>

      {selectionPending && <p className="environment-note" role="status" data-testid="environment-selecting">
        正在确定运行环境，请稍候。</p>}
      {configLocked && <p className="environment-note" role="status" data-testid="environment-locked">
        {actionPending && !engineSwitchBlocked ? "环境操作仍在进行，请稍候。" : engineSwitchReason}</p>}
      {engineSwitchNote && <p className="environment-note" role="status">{engineSwitchNote}</p>}
      {paramsPending && <p className="environment-note" role="status" data-testid="env-pending">配置尚未应用：表单与已确认的连接不同，需要显式应用。</p>}
      {feedback.provider === shownProvider && feedback.note &&
        <p className="environment-note" role="status" data-testid="env-note">{feedback.note}</p>}
      {feedback.provider === shownProvider && feedback.error &&
        <p className="environment-error" role="alert" data-testid="env-error">{feedback.error}</p>}
      {metadataAlert && metadataAlert.provider === shownProvider &&
        <p className="environment-error" role="alert" data-testid="env-metadata-alert">{metadataAlert.message}</p>}

      <details className="environment-details">
        <summary>高级管理</summary>
        {engineUsesOllama ? <div className="environment-advanced">
          <p>以下按钮只控制由本工作台启动的 Ollama，不会结束外部进程，也不改变服务启动配置。</p>
          <div className="runtime-actions">
            <button data-testid="runtime-start" type="button" onClick={() => runRuntimeAction("start")} disabled={busy || resourceLocked || !runtime?.actions.can_start || Boolean(runtimeAction)}>{runtimeAction === "start" ? "启动中…" : "启动模型服务"}</button>
            <button data-testid="runtime-reset" type="button" onClick={() => runRuntimeAction("reset")} disabled={busy || resourceLocked || !runtime?.actions.can_reset || Boolean(runtimeAction)}>{runtimeAction === "reset" ? "重置中…" : "重置"}</button>
            <button data-testid="runtime-stop" type="button" onClick={() => runRuntimeAction("stop")} disabled={busy || resourceLocked || !runtime?.actions.can_stop || Boolean(runtimeAction)}>{runtimeAction === "stop" ? "关闭中…" : reconcileStop ? "核对并停止服务" : "关闭"}</button>
            <button data-testid="resource-cleanup" type="button" onClick={cleanResources} disabled={busy || resourceLocked || !runtime || Boolean(runtimeAction)}>{runtimeAction === "cleanup" ? "清理中…" : "资源清理"}</button>
          </div>
          {ollamaBlockedReason && <p className="profile-hint" role="status" data-testid="ollama-blocked-reason">{ollamaBlockedReason}</p>}
          {runtimeError && <p className="runtime-error" role="alert">{runtimeError}</p>}
          <div className="cleanup-result" aria-live="polite" data-testid="cleanup-result">
            <p>资源清理会关闭由本轮 LVW 启动的模型服务；下次分析前请重新启动。不删除人工稿、媒体或模型文件。分析中请先取消并等待释放。</p>
            {cleanupResult && <><p>{cleanupMessage(cleanupResult)}{cleanupResult.reason ? `（${cleanupResult.reason}）` : ""}</p>
              <p>清理前：{sampleMessage(cleanupResult.before)}</p><p>清理后：{sampleMessage(cleanupResult.after)}</p>
              <p>以上是整机观察值，其他程序仍可能占用 GPU 和内存。</p></>}
            {cleanupError && <p role="alert">{cleanupError}</p>}
            {cleanupStatusError && <p role="alert">{cleanupStatusError}</p>}
            {(cleanupResult || cleanupError) && <button type="button" disabled={Boolean(runtimeAction)} onClick={() => void recheckCleanupStatus()}>再次检查服务</button>}
          </div>
        </div> : <div className="environment-advanced">
          <p>本机 Comfy 由本工作台在需要时启动，并且只停止本工作台自己创建的那一个进程树。
            已经在运行的外部 Comfy 依然可以连接和分析，但不会被接管，也不会被这里的按钮结束。
            断开连接只是断开本项目与它的连接，服务本身继续运行。</p>
          <div className="runtime-actions">
            <button data-testid="comfy-runtime-start" type="button"
              onClick={() => void runComfyRuntimeAction("start")}
              disabled={busy || previewBusy || previewLocked || !comfyRuntime?.actions.can_start || Boolean(comfyRuntimeAction)}>
              {comfyRuntimeAction === "start" ? "启动中…" : "启动服务"}</button>
            <button data-testid="comfy-runtime-reset" type="button"
              onClick={() => void runComfyRuntimeAction("reset")}
              disabled={busy || previewBusy || previewLocked || !comfyRuntime?.actions.can_reset || Boolean(comfyRuntimeAction)}>
              {comfyRuntimeAction === "reset" ? "重启中…" : "重启服务"}</button>
            <button data-testid="comfy-runtime-stop" type="button"
              onClick={() => void runComfyRuntimeAction("stop")}
              disabled={busy || previewBusy || previewLocked || !comfyRuntime?.actions.can_stop || Boolean(comfyRuntimeAction)}>
              {comfyRuntimeAction === "stop" ? "停止中…" : "停止服务"}</button>
          </div>
          <p className="profile-hint" role="status" data-testid="comfy-runtime-state">
            {comfyRuntimeLabel(comfyRuntime)}
          </p>
          {comfyRuntimeError && <p className="runtime-error" role="alert" data-testid="comfy-runtime-error">{comfyRuntimeError}</p>}
        </div>}
      </details>

      <details className="environment-details">
        <summary>查看详情</summary>
        {(comfyReadFailed || ollamaReadFailed) && <p className="environment-note" role="status">
          最近一次读取失败，下面是上次已知的值，不代表当前状态。</p>}
        <dl className="engine-facts" data-testid="environment-details">
          {engineUsesOllama ? <>
            <div><dt>服务状态</dt><dd>{runtime?.ollama.state ?? "未知"}</dd></div>
            <div><dt>视觉模型</dt><dd>{runtime?.ollama.model ?? "未知"}</dd></div>
            <div><dt>模型登记</dt><dd>{ollamaModelRegisteredText(runtime, ollamaReadFailed)}</dd></div>
            <div><dt>资源准入</dt><dd>{ollamaAdmissionStateText(runtime, ollamaReadFailed)}</dd></div>
            <div><dt>模型可用</dt><dd>{String(runtime?.ollama.model_ready ?? false)}</dd></div>
            <div><dt>模型装载</dt><dd>{String(runtime?.ollama.model_loaded ?? false)}</dd></div>
            <div><dt>进程归属</dt><dd>{runtime?.ollama.managed ? "LVW 管理" : runtime?.ollama.state === "external" ? "外部服务" : "无"}</dd></div>
            <div><dt>本页连接</dt><dd>{ollamaLocalDisabled ? "已断开" : "使用中"}</dd></div>
            <div><dt>原因</dt><dd>{runtime?.ollama.reason ?? "无"}</dd></div>
          </> : <>
            <div><dt>服务</dt><dd>{comfyStatus?.service_state ?? "未知"}</dd></div>
            <div><dt>节点</dt><dd>{comfyStatus?.nodes_state ?? "未知"}</dd></div>
            <div><dt>模型登记</dt><dd>{comfyStatus?.model_state ?? "未知"}</dd></div>
            <div><dt>权重驻留</dt><dd>{comfyStatus?.load_state ?? "未知"}</dd></div>
            <div><dt>队列</dt><dd>{comfyStatus === null || comfyStatus.queue_busy === null ? "未知" : comfyStatus.queue_busy ? "忙" : "空闲"}</dd></div>
            <div><dt>目录</dt><dd>{comfyStatus?.path_state ?? "未知"}</dd></div>
            <div><dt>连接地址</dt><dd>{comfyStatus?.endpoint ?? "未知"}</dd></div>
            <div><dt>连接版本</dt><dd>{comfyStatus?.connection?.revision ?? 0}</dd></div>
            <div><dt>权重相对位置</dt><dd>{(comfyStatus?.model_relative_paths ?? []).join(" 或 ") || "未知"}</dd></div>
            <div><dt>权重文件存在</dt><dd>{comfyStatus?.model_file_found === null || comfyStatus?.model_file_found === undefined ? "未知" : String(comfyStatus.model_file_found)}</dd></div>
            <div><dt>准入</dt><dd>{comfyStatus?.admission_blocked ? (comfyStatus.admission_note ?? "被占用") : "空闲"}</dd></div>
            <div><dt>说明</dt><dd>{comfyStatus?.load_note ?? ""}</dd></div>
          </>}
        </dl>
      </details>
      </div>
    </details>

    <main className="workspace">
      <section className="light-table" aria-labelledby="input-title">
        <div className="section-head"><div><h2 id="input-title">选择观察素材</h2><p>图片与视频只在本机处理，切换素材不会清空人工稿。</p></div><span className="step">输入</span></div>
        <div className="media-tabs" role="group" aria-label="素材类型">
          <button type="button" aria-pressed={inputKind === "image"} disabled={busy || previewBusy} onClick={() => { choose(null); setInputKind("image"); }}>图片</button>
          <button type="button" aria-pressed={inputKind === "video"} disabled={busy || previewBusy} onClick={() => { choose(null); setInputKind("video"); }}>视频</button>
        </div>
        <p className="profile-hint">{engineUsesOllama
          ? "使用本机 Ollama 视觉模型；这条路径保持不变。"
          : "使用本机 Comfy 的固定工作流；不会读取、加载或启动 Ollama，两条路径不并行。预览准入：短视频不超过60秒，分析副本8fps、最长边640、最多480帧。"}</p>
        <div className={`frame ${preview ? "has-image" : ""}`} onDragOver={event => event.preventDefault()}
          onDrop={event => { event.preventDefault(); if (busy || previewBusy) return; choose(event.dataTransfer.files[0] ?? null); }}>
          <input id="media-file" data-testid={inputKind === "video" ? "video-input" : "image-input"} type="file"
            disabled={busy || previewBusy} accept={inputKind === "video" ? ".mp4,.mov" : "image/jpeg,image/png,image/webp"}
            onChange={event => { choose(event.target.files?.[0] ?? null); event.target.value = ""; }} />
          {preview ? inputKind === "video" ? <video src={preview} controls preload="metadata" aria-label="待分析视频预览" />
            : <img src={preview} alt="待分析图片预览" />
            : <div className="empty-frame"><strong>选择或拖入{inputKind === "video" ? "一段短视频" : "一张图片"}</strong><span>{inputKind === "video"
              ? engineUsesOllama ? "MP4 / MOV · 最大256 MiB / 60秒 · 默认四帧" : "MP4 / MOV · 最大256 MiB / 60秒 · 预览分析副本 8fps"
              : "JPEG / PNG / WebP · 最大20 MiB"}</span></div>}
          <i className="corner corner-a"/><i className="corner corner-b"/><i className="corner corner-c"/><i className="corner corner-d"/>
        </div>
        <label className="file-select" htmlFor="media-file">{file ? "更换文件" : "选择本地文件"}</label>
        {engineUsesOllama ? <div className="input-controls">
          <div className="analysis-options">
            <label>视觉表达方式<select disabled={busy} value={mode} onChange={(event) => setMode(event.target.value as Mode)}>{modes.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
            <label>内容处理<select disabled={busy} data-testid="content-profile" value={contentProfile} onChange={(event) => setContentProfile(event.target.value as ContentProfile)}>{contentProfiles.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
          </div>
          <button data-testid="analyze" className="primary" type="button" onClick={analyze} disabled={Boolean(runtimeAction) || previewLocked || !canAnalyze(Boolean(file), phase, analysisAllowed)}>{runtimeAction ? "等待服务切换完成" : previewLocked ? "工作流预览占用中" : engineUsesOllama && ollamaLocalDisabled ? "本页已断开 Ollama" : ollamaReadFailed ? "本机状态读取失败" : busy ? "处理中…" : inputKind === "video" ? "分析这段视频" : "分析这张图片"}</button>
        </div> : null}
        {engineUsesOllama ? <label className="custom-guidance" htmlFor="custom-guidance">
          <span>附加分析要求 <small>{customGuidance.length}/800</small></span>
          <textarea id="custom-guidance" data-testid="custom-guidance" maxLength={800}
            disabled={busy} value={customGuidance} onChange={(event) => setCustomGuidance(event.target.value)}
            placeholder="例如：重点描述布光、镜头视角和油画笔触；不要美化皮肤质感。" />
          <small>只作为分析偏好；不能修改固定输出结构或事实／推断边界。</small>
        </label> : null}
        <div className={engine === "comfy" ? "engine-preview-host" : "engine-preview-host hidden"}>
          <EnginePreview file={file} mediaKind={inputKind} disabled={busy || previewBusy}
            status={comfyStatus} statusFailed={comfyReadFailed}
            draftHasContent={draftHasContent} onAdopt={adoptPreview}
            onStateChange={previewStateChange} />
        </div>
        {busy && engineUsesOllama && <button className="cancel-action" type="button" onClick={cancelAnalysis} disabled={phase === "cancelling"}>取消本次分析</button>}
        {job && <p className="job-status" role="status">任务：{job.status} · 进度{job.progress_done ?? 0}/{job.progress_total ?? 1} · 资源：{job.resource_state}</p>}
        {engineUsesOllama && <p className="profile-hint">{contentProfiles.find((item) => item.value === contentProfile)?.hint}</p>}
        {readiness && !readiness.ready && engineUsesOllama && <div className="error" role="status"><strong>本地模型尚未就绪</strong><p>{readiness.model}：{readiness.reason}</p><span>页面会自动重试；人工编辑与导出仍可使用。</span></div>}
        {media && <dl className="media-facts"><div><dt>原始尺寸</dt><dd>{media.width} × {media.height}</dd></div><div><dt>文件</dt><dd>{media.display_name}</dd></div><div><dt>内容指纹</dt><dd>{media.sha256.slice(0, 12)}</dd></div></dl>}
        {media?.kind === "video" && <p className="sampling-note">时长{media.duration_seconds?.toFixed(3)}秒；只观察默认四个采样时间点，不保证连续运动或未采样事件。</p>}
        {run?.frames?.length ? <div className="sampling-note"><strong>实际生产采样：{run.frames.length}帧</strong><ul>{run.frames.map(frame => <li key={frame.index}>目标{frame.target_seconds.toFixed(4)}秒 · 实际源PTS {frame.source_pts} × {frame.time_base_num}/{frame.time_base_den} · SHA {frame.sha256.slice(0,12)}</li>)}</ul></div> : null}
        {error && <div className="error" role="alert"><strong>没有完成分析</strong><p>{error}</p><span>你的人工稿没有改变，可以继续编辑或重新尝试。</span></div>}
      </section>

      <section className="analysis" aria-labelledby="analysis-title">
        <div className="section-head"><div><h2 id="analysis-title">拆解与表达</h2><p>先看事实，再决定是否采纳机器建议。</p></div><span className="step">结果</span></div>
        <div className="evidence-grid">
          <article><h3>看见的事实</h3>{spec?.domains.observation.length ? <ul>{spec.domains.observation.map((item) => <li key={item}>{item}</li>)}</ul> : <p className="empty-copy">分析后显示可见主体、环境、构图与光线。</p>}</article>
          <article><h3>可能的推断</h3>{spec?.domains.inference.length ? <ul>{spec.domains.inference.map((item) => <li key={item}>{item}</li>)}</ul> : <p className="empty-copy">推断会与可见事实分开，不冒充确定信息。</p>}</article>
          <article><h3>仍不确定</h3>{spec?.domains.unknowns.length ? <ul>{spec.domains.unknowns.map((item) => <li key={item}>{item}</li>)}</ul> : <p className="empty-copy">无法从图像确认的信息会保留在这里。</p>}</article>
        </div>

        {spec && <article className="machine-prompts" data-testid="machine-suggestion">
          <h3>本次机器建议</h3><p>这里只展示建议，不会改动下方人工稿。</p>
          <h4>中文描述</h4><p>{spec.text_zh || "模型没有提供中文，不会自动补写。"}</p>
          <h4>English description</h4><p>{spec.text_en || "未提供"}</p>
          {run?.frames?.length ? <><h4>采样变化与运动局限</h4><p>外观描述与采样变化分别提供；镜头和连续动作需结合视频预览确认。</p><p>{spec.technical?.camera_motion || "未确认"}</p><p>{spec.technical?.subject_action || "未确认"}</p></> : null}
          <p>标签：{spec.tags.join("，")}</p>
        </article>}
        <div className="suggestion-bar">
          <div><strong>机器建议不会自动改稿</strong><span>{spec ? "结果已就绪，你可以检查后显式采纳。" : "即使模型不可用，下方人工稿仍能编辑和导出。"}</span></div>
          <button type="button" className="secondary" onClick={adoptSuggestion} disabled={!spec}>采纳到人工稿</button>
        </div>

        <div className="draft-head"><div><h3>人工工作稿</h3><span>{dirty ? "有未导出的修改" : draftHasContent ? "已采纳，可继续编辑" : "可直接手写"}</span></div><div className="export-actions"><button type="button" onClick={() => download("lvw-prompt.txt", asText(draft), "text/plain;charset=utf-8")}>导出 TXT</button><button type="button" onClick={() => download("lvw-prompt.json", asJson(draft, adoptedRun), "application/json")}>导出 JSON</button></div></div>
        <div className="draft-grid">
          <div className="draft-field"><div className="field-label"><label htmlFor="draft-natural-zh">中文提示词</label><CopyButton value={draft.naturalZh} label="复制" accessibleName="复制中文提示词" /></div><textarea id="draft-natural-zh" value={draft.naturalZh} onChange={(event) => change("naturalZh", event.target.value)} placeholder="可直接输入中文创作描述" /></div>
          <div className="draft-field"><div className="field-label"><label htmlFor="draft-natural-en">English prompt</label><CopyButton value={draft.naturalEn} label="复制" accessibleName="复制 English prompt" /></div><textarea id="draft-natural-en" value={draft.naturalEn} onChange={(event) => change("naturalEn", event.target.value)} placeholder="English generation prompt" /></div>
          <div className="draft-field"><div className="field-label"><label htmlFor="draft-image-prompt">图像生成提示词</label><CopyButton value={draft.imagePrompt} label="复制" accessibleName="复制图像生成提示词" /></div><textarea id="draft-image-prompt" value={draft.imagePrompt} onChange={(event) => change("imagePrompt", event.target.value)} placeholder="面向图像模型的最终提示词" /></div>
          <div className="draft-field"><div className="field-label"><label htmlFor="draft-video-prompt">视频生成提示词</label><CopyButton value={draft.videoPrompt} label="复制" accessibleName="复制视频生成提示词" /></div><textarea id="draft-video-prompt" value={draft.videoPrompt} onChange={event => change("videoPrompt", event.target.value)} placeholder="采样画面支持的主体、场景和变化；可继续手写" /></div>
          <div className="draft-field"><div className="field-label"><label htmlFor="draft-negative">负向提示词</label><CopyButton value={draft.negative} label="复制" accessibleName="复制负向提示词" /></div><textarea id="draft-negative" value={draft.negative} onChange={(event) => change("negative", event.target.value)} placeholder="负向约束由模型建议，仍可人工修改" /></div>
        </div>
        <label className="tag-field"><span>标签</span><input value={draft.tags} onChange={(event) => change("tags", event.target.value)} placeholder="用逗号分隔" /></label>
        {run && <details className="raw"><summary>查看模型原始响应</summary><button type="button" onClick={() => download("lvw-model-run.json", JSON.stringify(run, null, 2), "application/json")}>保存本次分析原始 JSON</button><pre>{run.raw_response}</pre></details>}
      </section>
    </main>
    <footer><span>R1 图文与视频统一切片</span><span>当前内容只保存在本次页面会话中，请及时导出。</span></footer>
  </div>;
}

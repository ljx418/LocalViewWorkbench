import type { EditorFields, WorkbenchDocument, CompileTarget, CompileRendering, CompileResult, PromptSpec, Evidence } from "./types";
import { canStartAnalysis, canSwitchDocument, currentCopyContext, emptyActiveContext, historyBinding, historyBindingIsLive, mergeSaveOutcome, provenanceOf, type ActiveContext, type HistoryBinding, type SaveState } from "./workbench-state";
import { adoptionIntent, liveCapture, manualIntent, operationFingerprint, requestSource, restoredIntent, specFor } from "./domain";
import { compilePrompt, importV0Document, getComfySource, getWorkbenchDocument, listWorkbenchDocuments, listWorkbenchRevisions, saveWorkbenchDocument, MAX_V0_IMPORT_FILE_BYTES } from "./api";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { applyEngineConnection, cancelJob, ApiError, cleanupResources, controlComfyRuntime, controlOllama, getComfyRuntimeStatus, getEngineLocations, getEnginePreviewStatus, getModelRun, getReadiness, getRuntimeStatus, startAnalysis, uploadMedia, waitForJob } from "./api";
import { cleanupMessage, sampleMessage } from "./cleanup";
import { adopt, adoptWithLocks, adoptionMessage, manualSpecError, specLockFields, specLockLabels, asJson, asText, canAnalyze, emptyDraft, hasContent, type Draft } from "./domain";
import { acceptConnection, acceptsObservation, analysisAllowedState, analysisRefusalText,
  comfyParamsPending, createObservationGate, environmentView, observationIsNegative,
  comfyRuntimeLabel, configLockReason, engineSwitchLockReason, ollamaAnalysisAllowed,
  ollamaAdmissionLabel, ollamaAdmissionStateText, ollamaCheckNote, ollamaModelRegisteredText,
  ollamaReachableFact, ollamaLocalState, ollamaReasonLabel, resolveEngine, runtimeObservation,
  DEFERRED_ENGINE, DEFERRED_ENGINE_NOTE, PRIMARY_ENGINE,
  type ConnectionDecision, type RuntimeObservation } from "./enginePreview";
import { EnginePreview } from "./EnginePreviewPanel";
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

function shortVersion(id: string | null): string {
  // A stable short version identity that the user can read and that
  // does not need an API or an index to be understood.
  if (!id) return "";
  return id.replace(/^rev_/, "").slice(0, 8);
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

  const [context, setContext] = useState<ActiveContext>(
    () => emptyActiveContext("realistic", emptyDraft(), manualIntent(0)));
  const [documents, setDocuments] = useState<WorkbenchDocument[]>([]);
  const [documentCursor, setDocumentCursor] = useState<string | null>(null);
  const [history, setHistory] = useState<WorkbenchDocument[]>([]);
  const [historyCursor, setHistoryCursor] = useState<string | null>(null);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [saveError, setSaveError] = useState("");
  const [savedDocument, setSavedDocument] = useState<WorkbenchDocument | null>(null);
  const [compileTarget, setCompileTarget] = useState<CompileTarget>("natural");
  const [compileRendering, setCompileRendering] = useState<CompileRendering>("natural");
  const [compiled, setCompiled] = useState<{ result: CompileResult; basis: string } | null>(null);
  const [compiling, setCompiling] = useState(false);
  const [compileError, setCompileError] = useState("");
  const [adoptionNote, setAdoptionNote] = useState("");
  const compileOwner = useRef(0);
  const pendingImport = useRef<{ fingerprint: string; key: string } | null>(null);
  // The explicit recovery target of a stale document and the document
  // that the visible history belongs to.  They are NOT the active
  // document: the history of a stale document never becomes the save
  // target of another one.
  const [recovery, setRecovery] = useState<{ shotId: string; reason: string } | null>(null);
  const [historyTarget, setHistoryTarget] = useState<string | null>(null);
  // The identity of the explicit source intents.  A new intent is never
  // confused with the ordinary typing that follows an earlier one.
  const intentId = useRef(0);
  const nextIntentId = (): number => ++intentId.current;
  // The generations: a delayed answer of an older request may never
  // overwrite a newer local edit or a different document.
  const editGen = useRef(0);
  const requestGen = useRef(0);
  // The pending operation: an ambiguous answer keeps its key, and an
  // unchanged retry replays it instead of creating a second document.
  const pendingSave = useRef<{ key: string; fingerprint: string; target: string | null } | null>(null);
  // The binding of the history: the target document and the generation
  // of the context are captured together and a late page of an old
  // target is discarded.
  const historyToken = useRef(0);
  const historyOwner = useRef<HistoryBinding | null>(null);
  const documentListToken = useRef(0);
  // The semantic state of the page, mirrored for the handlers that run
  // later: the guard of a history action must read the CURRENT state and
  // never an obsolete closure of a former render.
  const semantic = useRef<{ phase: Phase; saveState: SaveState }>({ phase: "idle", saveState: "idle" });
  useEffect(() => { semantic.current = { phase: previewBusy || previewLocked ? "analyzing" : phase, saveState }; });

  const draft = context.editor;
  const adoptionPending = useRef(false);
  useEffect(() => { void loadDocumentList(); }, []);
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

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
  const maySwitchDocument = canSwitchDocument(previewBusy || previewLocked ? "analyzing" : phase, saveState);
  const mayStartAnalysis = canStartAnalysis(saveState);
  const draftStatus = dirty ? "有未保存的修改" : saveState === "saved" ? "已保存到本机数据库" : "可编辑并保存到本机";
  const spec = phase === "ready" ? run?.parsed_spec ?? null : null;
  const draftHasContent = useMemo(() => hasContent(draft), [draft]);
  const { run: originRun, modelRunId: originModelRunId } = provenanceOf(context);
  // The structured tags of the export come from the ACTIVE canonical base
  // of the draft and never from the saved head or from another run.
  const exportBase = context.spec;
  const exportMeta = {
    revisionId: dirty ? null : context.revisionId,
    revisionAuthor: dirty ? null : (savedDocument?.revision.author ?? null),
    revisionCreatedAt: dirty ? null : (savedDocument?.revision.created_at ?? null),
    originModelRunId,
    importedSource: context.capture?.imported_source ?? null,
    savedAt: savedDocument?.updated_at ?? null,
  };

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
    : previewBusy || previewLocked ? "工作流分析正在占用本机资源，旧引擎的受控按钮暂时不可用。"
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

  async function adoptPreview(partial: Partial<Draft>, previewId: string) {
    if (adoptionPending.current || !maySwitchDocument) return;
    adoptionPending.current = true;
    const edit = editGen.current;
    const generation = requestGen.current;
    setSaveState("loading"); setSaveError("");
    try {
      const source = await getComfySource(previewId);
      if (generation !== requestGen.current || edit !== editGen.current) {
        setSaveError("读取来源期间文稿已改变，本次没有替换人工稿；请重新采纳。");
        setSaveState("conflict"); return;
      }
      editGen.current++;
      const spec = source.model_run.parsed_spec;
      if (!spec) throw new ApiError("SOURCE_BINDING_INVALID", "工作流来源缺少原始结构化结果");
      const merged = adoptWithLocks(specFor(context.editor, context.spec, context.mode), context.editor,
        spec, { ...source.engine_execution.editor, ...partial });
      const intent = adoptionIntent(nextIntentId(), source.model_run.id);
      setContext(current => ({ ...current, editor: merged.editor,
        spec: merged.spec, mode: merged.spec.mode, mediaRefId: source.engine_execution.media_ref_id,
        capture: { origin_revision_id: null, model_run: source.model_run, job: source.job,
          snapshot_sha256: null, engine_execution: source.engine_execution },
        intent, restoreSelection: null }));
      setMode(merged.spec.mode); setDirty(true); setSaveState("idle");
      setAdoptionNote(adoptionMessage(merged.retained));
    } catch (caught) {
      const error = caught as ApiError;
      setSaveError(`${error.message}${error.code ? `（${error.code}）` : ""}`); setSaveState("error");
    } finally {
      adoptionPending.current = false;
    }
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
    if (busy || previewBusy || !mayStartAnalysis) return;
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
    if (!file || busy || runtimeAction || !mayStartAnalysis) return;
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

  function change(field: keyof EditorFields, value: string) {
    setAdoptionNote("");
    editGen.current++;
    setContext((current) => ({ ...current, editor: { ...current.editor, [field]: value } }));
    setDirty(true);
  }

  function changeSpecification(update: (spec: PromptSpec) => PromptSpec) {
    setAdoptionNote("");
    editGen.current++;
    setContext(current => ({ ...current, spec: update(specFor(current.editor, current.spec, current.mode)) }));
    setDirty(true);
  }

  function updateEvidence(index: number, patch: Partial<Evidence>) {
    changeSpecification(base => ({ ...base, domains: { ...base.domains,
      user_evidence: base.domains.user_evidence.map((item, at) => at === index ? { ...item, ...patch } : item) } }));
  }

  function adoptSuggestion() {
    if (!spec) return;
    if ((dirty || draftHasContent) && !window.confirm("当前人工稿有未保存的修改。确定用机器建议替换吗？")) return;
    // An explicit adoption selects the suggestion of the analysis FOR
    // the document: its specification, its media and its source.  It is
    // the only path from an analysis to the editor.  The trusted
    // capture of the ACTIVE draft becomes the live run that was
    // adopted, and a historical selection is cleared: the adoption is
    // a new explicit choice.
    let merged;
    try { merged = adoptWithLocks(specFor(context.editor, context.spec, context.mode), context.editor, spec, adopt(spec)); }
    catch (error) { setAdoptionNote((error as Error).message); return; }
    editGen.current++;
    setContext((current) => ({
      ...current,
      editor: merged.editor,
      spec: merged.spec,
      mediaRefId: media?.id ?? current.mediaRefId,
      capture: liveCapture(run),
      intent: adoptionIntent(nextIntentId(), run?.id ?? null),
      restoreSelection: null,
      mode: merged.spec.mode,
    }));
    setDirty(true);
    setAdoptionNote(adoptionMessage(merged.retained));
  }

  // -- the workbench: the documents of the user on the local database ----
  function confirmDiscard(): boolean {
    if (!dirty) return true;
    return window.confirm("当前文稿有未保存的修改。确定放弃这些修改吗？");
  }

  function applyDocument(next: WorkbenchDocument) {
    setAdoptionNote("");
    setContext({
      shotId: next.shot.id,
      etag: next.etag,
      title: next.shot.title,
      spec: next.shot.spec,
      editor: next.editor,
      mediaRefId: next.shot.media_ref_id,
      // The next save of this document is a manual continuation: the
      // server keeps the verified origin of the document and the media
      // of the document may not change without an explicit adoption.
      // The TRUSTED capture of the document is kept for the export and
      // it is never the capture of another document.
      intent: manualIntent(nextIntentId()),
      capture: next.source,
      restoreSelection: null,
      revisionId: next.revision.id,
      mode: next.shot.spec.mode,
    });
    setSavedDocument(next);
    setDirty(false);
    setSaveState("saved");
    setSaveError("");
  }

  async function loadDocumentList(cursor?: string | null) {
    const token = ++documentListToken.current;
    try {
      const page = await listWorkbenchDocuments(30, cursor ?? undefined);
      if (token !== documentListToken.current) return;
      setDocuments((current) => (cursor ? [...current, ...page.items] : page.items));
      setDocumentCursor(page.next_cursor);
    } catch (caught) {
      if (token !== documentListToken.current) return;
      const value = caught as ApiError;
      setSaveError(`记录列表读取失败：${value.message}`);
    }
  }

  function invalidateHistory() {
    // A new destination has no committed history before its own save: the
    // owner of the old history is dropped and a pending page of the old
    // target can never publish.
    historyOwner.current = null;
    historyToken.current++;
    setHistory([]); setHistoryCursor(null); setHistoryTarget(null);
  }

  async function loadHistory(id: string, generation: number, cursor?: string | null) {
    // A stale continuation must not acquire ownership before it awaits.
    if (generation !== requestGen.current) return;
    const binding = historyBinding(id, generation, ++historyToken.current);
    historyOwner.current = binding;
    try {
      const page = await listWorkbenchRevisions(id, 30, cursor ?? undefined);
      // The history of a document that is no longer the active one is
      // never published: the binding of this request must still be the
      // live one, so a late page of an old target can never append under
      // a newer document, retarget its history or replace its draft.
      if (!historyBindingIsLive(historyOwner.current, binding)) return;
      if (generation !== requestGen.current) return;
      setHistory((current) => (cursor ? [...current, ...page.items] : page.items));
      setHistoryCursor(page.next_cursor);
      setHistoryTarget(id);
    } catch (caught) {
      const value = caught as ApiError;
      if (!historyBindingIsLive(historyOwner.current, binding)) return;
      if (generation !== requestGen.current) return;
      setSaveError(`历史版本读取失败：${value.message}`);
    }
  }

  async function openDocument(id: string) {
    // The switching of the document is refused while the analysis owns
    // the page or while a load or a save is pending: the disabled
    // control and this guard are the same rule and the guard reads the
    // CURRENT semantic state.
    if (!canSwitchDocument(semantic.current.phase, semantic.current.saveState)) return;
    if (!confirmDiscard()) return;
    const generation = ++requestGen.current;
    const edit = editGen.current;
    // The pending operation of the previous context is dropped with it.
    // The analysis generation is NOT invalidated here: a failed or a
    // stale opening must never strand a live analysis in its phase.
    pendingSave.current = null;
    setSaveState("loading"); setSaveError("");
    try {
      const next = await getWorkbenchDocument(id);
      if (generation !== requestGen.current) return;
      if (edit !== editGen.current) {
        // The user typed while the document was loading: the local
        // draft and its dirty state stay and the document is not
        // applied silently.  A fresh explicit decision opens it.
        setSaveState("conflict");
        setSaveError("读取期间有新的修改，当前文稿未被替换；请重新选择要打开的文稿。");
        return;
      }
      // The document IS opened: the analysis of a file does not belong
      // to it, so its generation is invalidated here and its late
      // result can never be published under the new document.
      epoch.current++;
      applyDocument(next);
      setRecovery(null);
      setRun(null); setMedia(null); setPhase("idle");
      invalidateHistory();
      await loadHistory(id, generation);
    } catch (caught) {
      if (generation !== requestGen.current) return;
      const value = caught as ApiError;
      if (value.code === "WORKBENCH_STATE_STALE") {
        // The document was changed by another entry: its real history
        // and the explicit recovery are offered, the local draft is
        // never cleared and the stale document never becomes the save
        // target of another one.
        setSaveState("conflict");
        setSaveError(`${value.message}（${value.code}）：可以查看历史版本并复制为新文稿。`);
        setRecovery({ shotId: id, reason: value.message });
        setHistory([]); setHistoryCursor(null);
        await loadHistory(id, generation);
      } else {
        setSaveState("error");
        setSaveError(`${value.message}（${value.code}）`);
      }
    }
  }

  function newDocument() {
    if (!canSwitchDocument(semantic.current.phase, semantic.current.saveState)) return;
    if (!confirmDiscard()) return;
    setAdoptionNote("");
    requestGen.current++;
    epoch.current++;
    // A new document intent is a new operation: the pending key of the
    // previous ambiguous create is never reused.
    pendingSave.current = null;
    setRecovery(null);
    invalidateHistory();
    // The new document has its own context and no inherited analysis.
    setContext(emptyActiveContext(mode, emptyDraft(), manualIntent(nextIntentId())));
    setSavedDocument(null);
    setHistory([]); setHistoryCursor(null);
    setRun(null); setMedia(null); setPhase("idle");
    setDirty(false); setSaveState("idle"); setSaveError("");
  }

  function copyVersionAsNew(item: WorkbenchDocument) {
    // The explicit recovery of a stale document: the selected history
    // becomes a NEW document and the stale token is never used.
    if (!canSwitchDocument(semantic.current.phase, semantic.current.saveState)) return;
    if (!window.confirm("将这个历史版本复制为一个新的文稿？当前文稿的未保存修改会被替换。")) return;
    setAdoptionNote("");
    editGen.current++;
    pendingSave.current = null;
    // The DESTINATION changes: the generation advances and the history of
    // the donor is invalidated.
    requestGen.current++;
    invalidateHistory();
    setContext((current) => ({
      ...current,
      shotId: null, etag: null, revisionId: null,
      editor: item.editor,
      spec: item.shot.spec,
      title: item.shot.title,
      mediaRefId: item.shot.media_ref_id,
      mode: item.shot.spec.mode,
      // The copy carries the capture of the selected revision and the
      // server rebases the model adoption of it into the new document.
      intent: restoredIntent(nextIntentId(), item.source),
      capture: item.source,
      restoreSelection: item.revision.id,
    }));
    setSavedDocument(null);
    setRecovery(null);
    setDirty(true); setSaveState("idle"); setSaveError("");
  }

  function restoreVersion(item: WorkbenchDocument) {
    if (!canSwitchDocument(semantic.current.phase, semantic.current.saveState)) return;
    if (dirty && !window.confirm("当前文稿有未保存的修改。确定用这个历史版本替换吗？")) return;
    setAdoptionNote("");
    // The restore selects the COMPLETE historical content as a draft:
    // its editor, its specification, its title, its media and its
    // origin.  The selection is EXPLICIT: the server resolves the
    // immutable snapshot of the revision and it verifies its media and
    // its source.  The next save creates a NEW revision of the current
    // document and rewrites nothing.
    editGen.current++;
    setContext((current) => ({
      ...current,
      editor: item.editor,
      spec: item.shot.spec,
      title: item.shot.title,
      mediaRefId: item.shot.media_ref_id,
      mode: item.shot.spec.mode,
      intent: restoredIntent(nextIntentId(), item.source),
      capture: item.source,
      restoreSelection: item.revision.id,
    }));
    setDirty(true); setSaveState("idle"); setSaveError("");
  }

  function copyCurrentAsNew() {
    // The explicit copy of the CURRENT draft: the six fields, the whole
    // specification, the title, the media and the trusted source are
    // kept as they are and they become a NEW document.  The old
    // document is not touched and the local changes are not replaced by
    // a history version.
    if (!canSwitchDocument(semantic.current.phase, semantic.current.saveState)) return;
    if (!window.confirm("把当前未保存的文稿另存为一个新的文稿？原来的文稿不会被改动。")) return;
    setAdoptionNote("");
    editGen.current++;
    pendingSave.current = null;
    // The DESTINATION changes: the generation advances and the history of
    // the donor is invalidated, so a pending page of the donor can never
    // publish under the new document.
    requestGen.current++;
    invalidateHistory();
    // The DESTINATION decides the source intent: a new document may not
    // inherit the continuation intent of a PUT.  The trusted capture of
    // the current draft is kept and the intent is derived from it.
    setContext((current) => currentCopyContext(current, nextIntentId()));
    setSavedDocument(null);
    setRecovery(null);
    setDirty(true); setSaveState("idle"); setSaveError("");
  }

  async function saveDocument() {
    if (saveState === "saving" || saveState === "loading") return;
    const problem = manualSpecError(specFor(context.editor, context.spec, context.mode));
    if (problem) { setSaveError(problem); setSaveState("error"); return; }
    const generation = ++requestGen.current;
    const edit = editGen.current;
    const target = context.shotId;
    // The intent that this request carries.  It is kept so that the
    // answer of this save can bind its actual origin to THAT intent and
    // never to a newer one.
    const used = context.intent;
    // The historical selection is EXPLICIT and it is part of the
    // request only when there is one: a request without a selection
    // stays exactly a request of the first version.
    const request = {
      title: context.title.trim() || "未命名文稿",
      media_ref_id: context.mediaRefId,
      spec: specFor(context.editor, context.spec, context.mode),
      editor: context.editor,
      source: requestSource(used),
      ...(context.restoreSelection ? { restore_from_revision_id: context.restoreSelection } : {}),
    };
    // An ambiguous answer keeps its operation key: an unchanged retry
    // replays it and a changed draft is a new operation.
    const fingerprint = operationFingerprint(request, target);
    const key = pendingSave.current && pendingSave.current.fingerprint === fingerprint
      ? pendingSave.current.key
      : `workbench-${crypto.randomUUID()}`;
    pendingSave.current = { key, fingerprint, target };
    setSaveState("saving"); setSaveError("");
    try {
      const saved = await saveWorkbenchDocument(request, {
        id: target, ifMatch: context.etag, idempotencyKey: key,
      });
      if (generation !== requestGen.current) return;
      pendingSave.current = null;
      // The token and the baseline may advance, but the text that the
      // user entered after the request started stays and the draft
      // stays dirty.  The full draft state of a newer explicit choice
      // stays as a unit: only the safe baseline of the document
      // advances.  The origin of an adoption is the ACTUAL origin that
      // the server returned, bound to the intent that produced this
      // request and never to a newer explicit intent.
      const edited = edit !== editGen.current;
      setContext((current) => mergeSaveOutcome(current, used, saved, edited));
      setSavedDocument(saved);
      setDirty(edited);
      setSaveState("saved");
      await loadDocumentList();
      if (generation !== requestGen.current) return;
      await loadHistory(saved.shot.id, generation);
    } catch (caught) {
      if (generation !== requestGen.current) return;
      const value = caught as ApiError;
      const ambiguous = value.code === "NETWORK_ERROR" || value.code === "INVALID_RESPONSE";
      // An ambiguous answer keeps the pending operation: the retry
      // replays it instead of creating a second document.
      if (!ambiguous) pendingSave.current = null;
      setSaveState(value.code === "WORKBENCH_STATE_STALE" || value.code === "ETAG_MISMATCH"
        ? "conflict" : "error");
      setSaveError(`${value.message}（${value.code}）`);
    }
  }

  const compileSpec = specFor(context.editor, context.spec, context.mode);
  const compileBasis = JSON.stringify({ spec: compileSpec, target: compileTarget, rendering: compileRendering });
  const compileCurrent = compiled?.basis === compileBasis;

  async function compileCurrentDraft() {
    if (compiling || saveState === "loading" || saveState === "saving") return;
    const problem = manualSpecError(compileSpec);
    if (problem) { setCompileError(problem); return; }
    const token = ++compileOwner.current;
    const generation = requestGen.current, edit = editGen.current;
    const basis = compileBasis;
    setCompiling(true); setCompileError("");
    try {
      const result = await compilePrompt(compileSpec, compileTarget, compileRendering);
      if (token !== compileOwner.current || generation !== requestGen.current || edit !== editGen.current) return;
      setCompiled({ result, basis });
    } catch (caught) {
      if (token !== compileOwner.current || generation !== requestGen.current || edit !== editGen.current) return;
      const error = caught as ApiError;
      setCompileError(`${error.message}（${error.code}）`);
    } finally {
      if (token === compileOwner.current) setCompiling(false);
    }
  }

  function exportCurrentJson() {
    const problem = manualSpecError(compileSpec);
    if (problem) { setSaveError(problem); return; }
    download("lvw-prompt.json", asJson(draft, originRun, exportMeta, exportBase), "application/json");
  }

  async function importOldJson(file: File) {
    if (!canSwitchDocument(semantic.current.phase, semantic.current.saveState) || !confirmDiscard()) return;
    const generation = ++requestGen.current, edit = editGen.current;
    setSaveState("loading"); setSaveError("");
    try {
      if (file.size > MAX_V0_IMPORT_FILE_BYTES) throw new ApiError("MEDIA_LIMIT_EXCEEDED", "旧JSON超过1MiB");
      const bytes = await file.arrayBuffer();
      let raw: string;
      try {
        // Keep a BOM visible so the browser and CLI reject it consistently.
        // Fatal decoding never silently replaces original input bytes.
        raw = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes);
        if (raw.startsWith("\uFEFF")) throw new Error("BOM");
      } catch {
        throw new ApiError("PACKAGE_INVALID", "旧JSON必须为无BOM的有效UTF-8，未修改原文件字节");
      }
      if (generation !== requestGen.current) return;
      const title = file.name.replace(/\.json$/i, "") || "旧版导入";
      const fingerprint = JSON.stringify({ title, raw });
      const key = pendingImport.current?.fingerprint === fingerprint
        ? pendingImport.current.key : `v0-import-${crypto.randomUUID()}`;
      pendingImport.current = { fingerprint, key };
      const next = await importV0Document(title, raw, key);
      if (generation !== requestGen.current) return;
      pendingImport.current = null;
      if (edit !== editGen.current) {
        setSaveState("conflict");
        setSaveError("旧JSON已作为新文稿导入；读取期间的新编辑已保留，请从记录列表打开导入稿。");
        await loadDocumentList();
        return;
      }
      epoch.current++;
      applyDocument(next); setRecovery(null);
      setRun(null); setMedia(null); setPhase("idle"); invalidateHistory();
      await loadDocumentList();
      if (generation !== requestGen.current) return;
      await loadHistory(next.shot.id, generation);
    } catch (caught) {
      if (generation !== requestGen.current) return;
      const error = caught as ApiError;
      setSaveState("error"); setSaveError(`${error.message || "导入失败"}${error.code ? `（${error.code}）` : ""}；当前人工稿保留。`);
    }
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
          onDrop={event => { event.preventDefault(); if (busy || previewBusy || !mayStartAnalysis) return; choose(event.dataTransfer.files[0] ?? null); }}>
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
          <button data-testid="analyze" className="primary" type="button" onClick={analyze} disabled={!mayStartAnalysis || Boolean(runtimeAction) || previewLocked || !canAnalyze(Boolean(file), phase, analysisAllowed)}>{runtimeAction ? "等待服务切换完成" : previewLocked ? "工作流分析占用中" : engineUsesOllama && ollamaLocalDisabled ? "本页已断开 Ollama" : ollamaReadFailed ? "本机状态读取失败" : busy ? "处理中…" : inputKind === "video" ? "分析这段视频" : "分析这张图片"}</button>
        </div> : null}
        {engineUsesOllama ? <label className="custom-guidance" htmlFor="custom-guidance">
          <span>附加分析要求 <small>{customGuidance.length}/800</small></span>
          <textarea id="custom-guidance" data-testid="custom-guidance" maxLength={800}
            disabled={busy} value={customGuidance} onChange={(event) => setCustomGuidance(event.target.value)}
            placeholder="例如：重点描述布光、镜头视角和油画笔触；不要美化皮肤质感。" />
          <small>只作为分析偏好；不能修改固定输出结构或事实／推断边界。</small>
        </label> : null}
        <div className={engine === "comfy" ? "engine-preview-host" : "engine-preview-host hidden"}>
          <EnginePreview file={file} mediaKind={inputKind} disabled={busy || previewBusy || previewLocked || !mayStartAnalysis}
            status={comfyStatus} statusFailed={comfyReadFailed}
            draftHasContent={dirty || draftHasContent} onAdopt={adoptPreview}
            onStateChange={previewStateChange} />
        </div>
        {busy && engineUsesOllama && <button className="cancel-action" type="button" onClick={cancelAnalysis} disabled={phase === "cancelling"}>取消本次分析</button>}
        {job && <p className="job-status" role="status">任务：{job.status} · 进度{job.progress_done ?? 0}/{job.progress_total ?? 1} · 资源：{job.resource_state}</p>}
        {engineUsesOllama && <p className="profile-hint">{contentProfiles.find((item) => item.value === contentProfile)?.hint}</p>}
        {readiness && !readiness.ready && engineUsesOllama && <div className="error" role="status"><strong>本地模型尚未就绪</strong><p>{readiness.model}：{readiness.reason}</p><span>页面会自动重试；人工编辑与导出仍可使用。</span></div>}
        {media && <dl className="media-facts"><div><dt>原始尺寸</dt><dd>{media.width} × {media.height}</dd></div><div><dt>文件</dt><dd>{media.display_name}</dd></div><div><dt>内容指纹</dt><dd>{media.sha256.slice(0, 12)}</dd></div></dl>}
        {media?.kind === "video" && <p className="sampling-note">时长{media.duration_seconds?.toFixed(3)}秒；{engineUsesOllama
          ? "只观察默认四个采样时间点"
          : "分析副本按8fps重采样、最长边640、最多480帧，再按镜头切分并对采样图片逐帧记录"}，不保证连续运动或未采样事件。</p>}
        {run?.frames?.length ? <div className="sampling-note"><strong>实际生产采样：{run.frames.length}帧</strong><ul>{run.frames.map(frame => <li key={frame.index}>目标{frame.target_seconds.toFixed(4)}秒 · 实际源PTS {frame.source_pts} × {frame.time_base_num}/{frame.time_base_den} · SHA {frame.sha256.slice(0,12)}</li>)}</ul></div> : null}
        {error && <div className="error" role="alert"><strong>没有完成分析</strong><p>{error}</p><span>你的人工稿没有改变，可以继续编辑或重新尝试。</span></div>}
      </section>

      <section className="analysis" aria-labelledby="analysis-title">
        <div className="section-head"><div><h2 id="analysis-title">拆解与表达</h2><p>先看事实，再决定是否采纳机器建议。</p></div><span className="step">结果</span></div>
        <div className="document-panel" aria-labelledby="document-title">
          <div className="document-controls">
            <label>文稿标题<input data-testid="document-title" value={context.title}
              onChange={(event) => { setAdoptionNote(""); editGen.current++; setContext((current) => ({ ...current, title: event.target.value })); setDirty(true); }}
              placeholder="例如：产品静物图" /></label>
            <button data-testid="document-save" type="button" className="primary" onClick={saveDocument}
              disabled={saveState === "saving" || saveState === "loading"}>{saveState === "saving" ? "保存中…" : "保存到本机"}</button>
            <button data-testid="document-copy-new" type="button" onClick={copyCurrentAsNew}
              disabled={!maySwitchDocument || (!dirty && !context.shotId)}>另存当前稿</button>
            <button data-testid="document-new" type="button" onClick={newDocument} disabled={!maySwitchDocument}>新建文稿</button>
            <label>导入旧版JSON<input data-testid="v0-import" type="file" accept=".json,application/json"
              disabled={!maySwitchDocument} onChange={event => {
                const selected = event.target.files?.[0]; event.target.value = "";
                if (selected) void importOldJson(selected);
              }} /></label>
          </div>
          <p className="document-state" role="status" data-testid="document-state">
            {saveState === "loading" ? "正在读取文稿" : saveState === "saving" ? "正在保存文稿"
              : saveState === "conflict" ? "存在冲突：未保存的修改仍保留在本页"
              : saveState === "error" ? "保存失败：未保存的修改仍保留在本页"
              : draftStatus}</p>
          {saveError && <p className="error" role="alert">{saveError}</p>}
          <div className="document-list" data-testid="document-list">
            <h3>记录列表</h3>
            {documents.length === 0 ? <p className="empty-copy">还没有保存过的文稿。</p>
              : <ul>{documents.map((item) => <li key={item.shot.id}>
                <button type="button" disabled={!maySwitchDocument} onClick={() => void openDocument(item.shot.id)}>{item.shot.title}</button>
                <span>{new Date(item.updated_at).toLocaleString()}</span>
              </li>)}</ul>}
            {documentCursor && <button type="button" onClick={() => void loadDocumentList(documentCursor)}>加载更多记录</button>}
          </div>
          {historyTarget && <div className="history" data-testid="document-history">
            <h3>历史版本{recovery ? "（需要恢复的文稿）" : ""}</h3>
            {recovery && <p className="empty-copy">该文稿已被其他入口修改，当前版本不能直接保存；可以复制一个历史版本为新的文稿。</p>}
            {history.length === 0 ? <p className="empty-copy">这个文稿还没有历史版本。</p>
              : <ul>{history.map((item) => <li key={item.revision.id}>
                <button type="button" disabled={!maySwitchDocument} onClick={() => (recovery ? copyVersionAsNew(item) : restoreVersion(item))}>
                  {item.revision.author === "model_adopted" ? "模型采纳" : item.revision.author === "imported" ? "旧版导入" : "人工修订"}
                  {" · "}v{shortVersion(item.revision.id)}
                  {item.revision.id === context.revisionId ? " · 当前" : ""}
                  {item.source?.model_run?.id ? " · 来自模型" : ""}
                  {" · "}{new Date(item.revision.created_at).toLocaleString()}
                </button>
              </li>)}</ul>}
            {historyCursor && <button type="button" disabled={!maySwitchDocument} onClick={() => {
              // The same rule as the control, read from the CURRENT
              // semantic state and not from a former render.
              if (!canSwitchDocument(semantic.current.phase, semantic.current.saveState)) return;
              void loadHistory(historyTarget, requestGen.current, historyCursor);
            }}>加载更多版本</button>}
          </div>}
        </div>
        {context.capture?.imported_source && <details className="raw" data-testid="import-source">
          <summary>旧版导入来源（历史声明，未重新核实）</summary>
          <p>原文件内容未修改，媒体路径未绑定或读取，旧采样时间未升级为精确PTS。</p>
          <p>SHA256：{context.capture.imported_source.sha256}</p>
          <button type="button" onClick={() => download("v0-original.json", context.capture!.imported_source!.v0_json, "application/json;charset=utf-8")}>下载原始JSON</button>
          <pre>{context.capture.imported_source.v0_json}</pre>
        </details>}
        <details className="raw" data-testid="compile-panel">
          <summary>格式编译（纯CPU，不调用模型）</summary>
          <label>表达模式<select data-testid="compile-mode" value={context.mode} disabled={!maySwitchDocument}
            onChange={event => {
              const mode = event.target.value as Mode; setAdoptionNote(""); editGen.current++;
              setContext(current => ({ ...current, mode,
                spec: { ...specFor(current.editor, current.spec, mode), mode } }));
              setDirty(true);
            }}>{modes.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
          <label>目标<select data-testid="compile-target" value={compileTarget} onChange={event => {
            const target = event.target.value as CompileTarget;
            setCompileTarget(target); setCompileRendering(target === "edit" || target === "motion" ? "generic" : "natural");
          }}><option value="natural">自然描述</option><option value="image">图片提示</option><option value="edit">编辑指令</option><option value="motion">视频动作设计</option></select></label>
          {compileTarget === "image" && <label>图片格式<select data-testid="compile-rendering" value={compileRendering}
            onChange={event => setCompileRendering(event.target.value as CompileRendering)}>
            <option value="natural">自然语言</option><option value="sd_tags">SD标签</option></select></label>}
          <button data-testid="compile-run" type="button" onClick={() => void compileCurrentDraft()}
            disabled={compiling || saveState === "loading" || saveState === "saving"}>{compiling ? "正在编译…" : "编译当前稿"}</button>
          {compileError && <p role="alert">{compileError}</p>}
          {compiled && <div data-testid="compiled-result">
            {!compileCurrent && <p role="status">文稿或选项已改变，下面是旧编译结果，请重新编译。</p>}
            <pre>{compiled.result.text}</pre><p>模板：{compiled.result.template_version}</p>
            <ul>{compiled.result.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>
            <button type="button" disabled={!compileCurrent} onClick={() => download("compiled.txt", compiled.result.text, "text/plain;charset=utf-8")}>下载编译TXT</button>
          </div>}
        </details>
        <details className="manual-spec" data-testid="manual-spec-panel">
          <summary>人工规格与字段锁定</summary>
          <p>这里编辑当前人工稿，模型原始建议保持只读。每行一项；观察、推断和创作设定分别保存。镜头与动作填写的是你的描述或意图，不代表本次已核验。</p>
          <div className="spec-grid">
            {([["observation", "观察记录"], ["inference", "可能的推断"], ["creative_intent", "创作与编辑意图"], ["unknowns", "未知与待确认"]] as const).map(([key, label]) =>
              <label key={key}>{label}<textarea data-testid={`spec-${key}`} value={compileSpec.domains[key].join("\n")}
                onChange={event => { const value = event.target.value; changeSpecification(base => ({ ...base,
                  domains: { ...base.domains, [key]: value === "" ? [] : value.split("\n") } })); }} /></label>)}
          </div>
          <fieldset><legend>用户提供的依据（声明，不是机器核验）</legend>
            {compileSpec.domains.user_evidence.map((item, index) => <div className="evidence-item" key={index}>
              <label>依据编号（1–128个字符）<input data-testid={`evidence-${index}-id`} value={item.id}
                aria-invalid={Array.from(item.id).length < 1 || Array.from(item.id).length > 128}
                onChange={event => updateEvidence(index, { id: event.target.value })} /></label>
              <label>来源类型<select data-testid={`evidence-${index}-type`} value={item.source_type}
                onChange={event => updateEvidence(index, { source_type: event.target.value as Evidence["source_type"] })}>
                <option value="user">用户说明</option><option value="reference">参考资料</option><option value="media">媒体记录</option><option value="navia">Navia来源声明</option>
              </select></label>
              <label>来源说明<input data-testid={`evidence-${index}-ref`} value={item.source_ref} onChange={event => updateEvidence(index, { source_ref: event.target.value })} /></label>
              <label>依据内容<textarea data-testid={`evidence-${index}-excerpt`} value={item.excerpt} onChange={event => updateEvidence(index, { excerpt: event.target.value })} /></label>
              <label>确认情况<select data-testid={`evidence-${index}-verification`} value={item.verification}
                onChange={event => updateEvidence(index, { verification: event.target.value as Evidence["verification"] })}>
                <option value="unverified">尚未确认</option><option value="user_supplied">用户提供</option>
              </select></label>
              <label>使用范围<input data-testid={`evidence-${index}-scope`} value={item.permission_scope} onChange={event => updateEvidence(index, { permission_scope: event.target.value })} /></label>
              <button type="button" data-testid={`evidence-${index}-remove`} onClick={() => changeSpecification(base => ({ ...base,
                domains: { ...base.domains, user_evidence: base.domains.user_evidence.filter((_, at) => at !== index) } }))}>移除此条依据</button>
            </div>)}
            <button type="button" data-testid="evidence-add" onClick={() => {
              const id = `user-${nextIntentId()}`;
              changeSpecification(base => ({ ...base, domains: { ...base.domains, user_evidence: [...base.domains.user_evidence,
                { id, source_type: "user", source_ref: "", excerpt: "", verification: "user_supplied", permission_scope: "" }] } }));
            }}>添加依据</button>
          </fieldset>
          <fieldset><legend>视觉与镜头意图</legend><div className="spec-grid">
            {([["composition", "构图"], ["lighting", "光线"], ["style_notes", "风格"], ["aspect_ratio", "画幅"],
              ["subject_action", "主体动作描述或设计"], ["camera_motion", "镜头变化描述或设计"]] as const).map(([key, label]) =>
              <label key={key}>{label}<textarea data-testid={`technical-${key}`} value={compileSpec.technical[key]}
                onChange={event => { const value = event.target.value; changeSpecification(base => ({ ...base,
                  technical: { ...base.technical, [key]: value } })); }} /></label>)}
            <label>节拍（每行一项）<textarea data-testid="technical-beats" value={compileSpec.technical.beats.join("\n")}
              onChange={event => { const value = event.target.value; changeSpecification(base => ({ ...base,
                technical: { ...base.technical, beats: value === "" ? [] : value.split("\n") } })); }} /></label>
            {([["duration_seconds", "时长意图（秒，可空）"], ["fps_intent", "帧率意图（可空）"]] as const).map(([key, label]) =>
              <label key={key}>{label}<input type="number" step="any" data-testid={`technical-${key}`} value={compileSpec.technical[key] ?? ""}
                onChange={event => {
                  const value = event.target.value === "" ? null : Number(event.target.value);
                  if (value !== null && (!Number.isFinite(value) || (key === "duration_seconds" && (value <= 0 || value > 7200)))) return;
                  changeSpecification(base => ({ ...base, technical: { ...base.technical, [key]: value } }));
                }} /></label>)}
          </div></fieldset>
          <fieldset><legend>防止模型采纳覆盖的字段</legend>
            <p>勾选后仍能手动编辑；下一次采纳保留这些值。取消勾选才允许模型建议替换。</p>
            <div className="lock-grid">{specLockFields.map(key => <label key={key}>
              <input type="checkbox" data-testid={`lock-${key}`} checked={compileSpec.locked_fields.includes(key)}
                onChange={event => { const checked = event.target.checked; changeSpecification(base => ({ ...base,
                  locked_fields: checked ? [...new Set([...base.locked_fields, key])] : base.locked_fields.filter(value => value !== key) })); }} />
              {specLockLabels[key]}
            </label>)}</div>
            {compileSpec.locked_fields.filter(key => !(specLockFields as readonly string[]).includes(key)).map(key =>
              <p key={key}>旧锁定字段：{key}（未解释，采纳将停止）<button type="button" onClick={() => {
                if (window.confirm(`确认解除旧锁定字段 ${key}？`)) changeSpecification(base => ({ ...base, locked_fields: base.locked_fields.filter(value => value !== key) }));
              }}>确认解除</button></p>)}
          </fieldset>
          {manualSpecError(compileSpec) && <p role="alert" data-testid="manual-spec-error">{manualSpecError(compileSpec)}</p>}
          {adoptionNote && <p role="status" data-testid="adoption-note">{adoptionNote}</p>}
        </details>
        <div className="evidence-grid">
          <article><h3>模型观察（待核实）</h3>{spec?.domains.observation.length ? <ul>{spec.domains.observation.map((item) => <li key={item}>{item}</li>)}</ul> : <p className="empty-copy">分析后显示可见主体、环境、构图与光线。</p>}</article>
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

        {context.capture?.engine_execution && <details className="raw">
          <summary>已采纳工作流来源与原始响应</summary>
          <p>模型观察未经核实；本次工件已清理不代表共享模型已卸载。时间为分析副本近似秒。</p>
          <button type="button" onClick={() => download("lvw-workflow-source.json", JSON.stringify(context.capture, null, 2), "application/json")}>导出工作流来源</button>
          <pre>{context.capture.model_run?.raw_response}</pre>
        </details>}
        <div className="draft-head"><div><h3>人工工作稿</h3><span>{draftStatus}</span></div><div className="export-actions"><button type="button" onClick={() => download("lvw-prompt.txt", asText(draft), "text/plain;charset=utf-8")}>导出 TXT</button><button type="button" onClick={exportCurrentJson}>导出 JSON</button></div></div>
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
    <footer><span>R1 图文与视频统一切片</span><span>文稿可保存到本机数据库并重新打开；未保存的预览仍为会话级。</span></footer>
  </div>;
}

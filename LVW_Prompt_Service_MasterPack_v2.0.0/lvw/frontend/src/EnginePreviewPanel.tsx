import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, cancelEnginePreview, getEnginePreviewBounded, startEnginePreview, uploadMedia } from "./api";
import {
  COMFY_PROFILE_ID, PROVENANCE_LABELS, VISUAL_FIELDS, buildPreviewJson, buildPreviewText,
  buildWorkflowReportText, cleanupStateText, computeBusy, classifyCreateOutcome, previewReadRetryDelayMs,
  comfyRunReadiness, decidePublication, executionStateText, fieldProvenance, holdsAdmission,
  isPollingFinished, isSettledRun, isStaleResponse, isTerminalPhase, mayCreateRequest,
  previewErrorText, previewStatusText, shotPromptField, shotPromptText, shotTimeLabel,
  shotsToDraft, type LocalPhase, type TrackedRun,
} from "./enginePreview";
import type { Draft } from "./domain";
import type { EnginePreview, EnginePreviewShot, EnginePreviewStatus } from "./types";


/** The fields the user may change inside a shot card. */
type EditableField = "description" | "positive_prompt" | "video_prompt"
  | "shot_size" | "camera_move" | "subject_motion" | "lighting" | "style";
// The cancel command carries its own deadline so that a hanging command
// never blocks the read of the run it belongs to.
const CANCEL_COMMAND_TIMEOUT_MS = 15000;

interface EnginePreviewProps {
  file: File | null;
  mediaKind: "image" | "video";
  disabled: boolean;
  /** The state of the local service. The page owns it, so the top bar and
   *  this component never reach different conclusions. */
  status: EnginePreviewStatus | null;
  /** The last read of that state failed. The shown values are then the last
   *  known ones and never a fresh observation. */
  statusFailed?: boolean;
  draftHasContent: boolean;
  onAdopt: (draft: Partial<Draft>, previewId: string) => void;
  onStateChange: (state: { busy: boolean; locked: boolean }) => void;
}

function download(name: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const anchor = document.createElement("a");
  anchor.href = url; anchor.download = name; anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

function CopyButton({ value, label }: { value: string; label: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  async function copy() {
    try { await navigator.clipboard.writeText(value); setState("copied"); window.setTimeout(() => setState("idle"), 1200); }
    catch { setState("failed"); window.setTimeout(() => setState("idle"), 1800); }
  }
  return <button className="text-action" type="button" onClick={copy} disabled={!value}>
    {state === "copied" ? "已复制" : state === "failed" ? "复制失败" : label}</button>;
}

/** The part of a run that is tracked, without any result of that run. */
function trackedOf(preview: EnginePreview): TrackedRun {
  return { id: preview.id, phase: preview.phase, execution_state: preview.execution_state,
    cleanup_state: preview.cleanup_state, prompt_id: preview.prompt_id,
    error: preview.error, warnings: preview.warnings };
}

export function EnginePreview({ file, mediaKind, disabled, status, statusFailed, draftHasContent, onAdopt, onStateChange }: EnginePreviewProps) {
  const [statusError, setStatusError] = useState("");
  // The request that is tracked. It never carries a result of that request.
  const [tracked, setTracked] = useState<TrackedRun | null>(null);
  // The result that the page shows. Cards, raw and every export source
  // always belong to this one record.
  const [displayed, setDisplayed] = useState<EnginePreview | null>(null);
  const [cards, setCards] = useState<EnginePreviewShot[]>([]);
  const [pending, setPending] = useState<{ record: EnginePreview; shots: EnginePreviewShot[] } | null>(null);
  const [edited, setEdited] = useState(false);
  const [localPhase, setLocalPhase] = useState<LocalPhase>("idle");
  const [cancelRequested, setCancelRequested] = useState(false);
  const [cancelNote, setCancelNote] = useState("");
  const [error, setError] = useState("");
  const [readFailed, setReadFailed] = useState(false);
  const [resumeTick, setResumeTick] = useState(0);
  const epoch = useRef(0);
  const cardsRef = useRef<EnginePreviewShot[]>([]);
  const editedRef = useRef(false);
  const displayedRef = useRef<EnginePreview | null>(null);
  const acceptedId = useRef<string | null>(null);
  const cancelIntent = useRef(false);
  const cancelRequestedRef = useRef(false);
  const localPhaseRef = useRef<LocalPhase>("idle");
  const readFailures = useRef(0);
  const statusRef = useRef<EnginePreviewStatus | null>(null);
  const trackedRef = useRef<TrackedRun | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const previewReadAbortRef = useRef<AbortController | null>(null);

  function setCardsBoth(next: EnginePreviewShot[]) {
    cardsRef.current = next;
    setCards(next);
  }
  function setEditedBoth(next: boolean) {
    editedRef.current = next;
    setEdited(next);
  }
  function setDisplayedBoth(next: EnginePreview | null) {
    displayedRef.current = next;
    setDisplayed(next);
  }
  function setTrackedBoth(next: TrackedRun | null) {
    trackedRef.current = next;
    setTracked(next);
  }
  function setLocalPhaseBoth(next: LocalPhase) {
    localPhaseRef.current = next;
    setLocalPhase(next);
  }

  // The parent state is recomputed from the latest tracked run, the latest
  // local stage and the latest status. A status that reports no lock clears
  // an older lock.
  const report = useCallback(() => {
    const run = trackedRef.current;
    const stage = localPhaseRef.current;
    const busyState = computeBusy(stage, run, statusRef.current?.admission_blocked ?? null);
    const lockedState = holdsAdmission(run) || statusRef.current?.admission_blocked === true;
    onStateChange({ busy: busyState, locked: lockedState });
  }, [onStateChange]);

  // A new file starts a new request. The result that is displayed keeps its
  // own source and its own kind until it is explicitly replaced.
  useEffect(() => {
    epoch.current += 1;
    acceptedId.current = null;
    previewReadAbortRef.current?.abort();
    previewReadAbortRef.current = null;
    cancelIntent.current = false;
    cancelRequestedRef.current = false;
    readFailures.current = 0;
    abortRef.current?.abort();
    abortRef.current = null;
    setTrackedBoth(null);
    setPending(null);
    setEditedBoth(false);
    setReadFailed(false);
    setCancelRequested(false); setCancelNote("");
    setError(""); setLocalPhaseBoth("idle");
    report();
  }, [file, report]);

  // The page owns the state of the service; this component only follows it.
  useEffect(() => {
    statusRef.current = status;
    report();
  }, [status, report]);

  // The read of one accepted request is bound to its id. A transient read
  // failure is retried inside a bound and never stops the tracking silently.
  useEffect(() => {
    const id = acceptedId.current;
    if (!id) return;
    let active = true;
    const pollEpoch = epoch.current;
    let timer = 0;
    let controller: AbortController | null = null;
    const tick = async () => {
      controller = new AbortController();
      previewReadAbortRef.current = controller;
      try {
        const next = await getEnginePreviewBounded(id, controller.signal);
        if (!active || pollEpoch !== epoch.current) return;
        readFailures.current = 0;
        setReadFailed(false);
        applyPreview(next);
        if (!isPollingFinished(trackedOf(next))) timer = window.setTimeout(() => { void tick(); }, 1200);
      } catch {
        if (!active || pollEpoch !== epoch.current) return;
        readFailures.current += 1;
        setReadFailed(true);
        timer = window.setTimeout(() => { void tick(); },
          previewReadRetryDelayMs(readFailures.current));
      } finally {
        if (previewReadAbortRef.current === controller) previewReadAbortRef.current = null;
      }
    };
    timer = window.setTimeout(() => { void tick(); }, 600);
    return () => {
      active = false;
      window.clearTimeout(timer);
      controller?.abort();
      if (previewReadAbortRef.current === controller) previewReadAbortRef.current = null;
    };
  }, [resumeTick, file]);

  function applyPreview(next: EnginePreview) {
    // Clearing or replacing the accepted id invalidates every late response
    // from the previous request. A null current id is never permission to
    // publish an old result.
    if (!acceptedId.current || next.id !== acceptedId.current) return;
    // The physical execution is always tracked.
    setTrackedBoth(trackedOf(next));
    if (isSettledRun(trackedOf(next))) setLocalPhaseBoth("idle");
    report();
    if (cancelIntent.current) {
      // A withdrawn request publishes nothing: no cards, no raw answer and no
      // success state of that request.
      return;
    }
    const publication = decidePublication(displayedRef.current, next, false);
    if (publication.pending) {
      // The result that is shown keeps its own source until the user
      // replaces it on purpose.
      setPending(publication.pending);
    } else if (publication.displayed !== displayedRef.current) {
      setDisplayedBoth(publication.displayed);
      setCardsBoth(publication.displayed ? publication.displayed.shots : []);
    }
  }

  async function run() {
    if (!file || disabled) return;
    if (statusFailed) {
      // The handler honours the same guard as the button: the last known
      // values are not a fresh observation.
      setError("上次读取本机 Comfy 状态失败，正在重新检查，请稍候再运行。");
      return;
    }
    const current = ++epoch.current;
    acceptedId.current = null;
    previewReadAbortRef.current?.abort();
    previewReadAbortRef.current = null;
    cancelIntent.current = false;
    cancelRequestedRef.current = false;
    readFailures.current = 0;
    setCancelRequested(false); setCancelNote("");
    setError(""); setReadFailed(false);
    setLocalPhaseBoth("uploading");
    setTrackedBoth(null);
    report();
    const abort = new AbortController();
    abortRef.current = abort;
    try {
      const uploaded = await uploadMedia(file, abort.signal);
      if (isStaleResponse(current, epoch.current)) return;
      if (!mayCreateRequest(cancelRequestedRef.current)) {
        // The upload was cancelled. No request is created.
        setLocalPhaseBoth("idle");
        setCancelNote("上传已取消，本次没有创建工作流分析。");
        report();
        return;
      }
      setLocalPhaseBoth("submitting");
      report();
      const started = await startEnginePreview(uploaded.id, COMFY_PROFILE_ID);
      if (isStaleResponse(current, epoch.current)) return;
      acceptedId.current = started.id;
      setLocalPhaseBoth("accepted");
      setTrackedBoth(trackedOf(started));
      report();
      // The read of this identity starts at once and runs on its own. It is
      // never blocked by the cancel command.
      setResumeTick((value) => value + 1);
      if (cancelRequestedRef.current) {
        // The create request was already sent. Its identity is kept and the
        // publication of that identity is withdrawn in parallel. The receipt
        // of the command only confirms the command; it never moves the
        // physical state.
        setCancelNote("创建请求已发出，已对其撤销结果发布并继续跟踪终态。");
        void sendCancelCommand(started.id, current);
      }
    } catch (caught) {
      if (isStaleResponse(current, epoch.current)) return;
      const value = caught as ApiError;
      const explicit = value instanceof ApiError;
      const outcome = classifyCreateOutcome(localPhaseRef.current, explicit);
      if (outcome === "idle") {
        // Nothing is outstanding: the upload never left, or the service
        // refused the request explicitly.
        setLocalPhaseBoth("idle");
        if (explicit) {
          setError(`${value.message}${value.code ? `（${value.code}）` : ""}`);
        } else {
          setCancelNote("上传已取消，本次没有创建工作流分析。");
        }
      } else {
        // The create receipt was lost. The service may still work, so the
        // outcome stays unknown and the admission of the service protects
        // the machine. A cancel does not turn that into a proven refusal.
        setLocalPhaseBoth("submitting_unknown");
        setError("创建回包未收到，远端可能仍在处理；结果未知，请等待服务状态确认后再重跑。");
      }
      report();
    } finally {
      abortRef.current = null;
    }
  }

  async function cancel() {
    const current = epoch.current;
    cancelIntent.current = true;
    cancelRequestedRef.current = true;
    setCancelRequested(true);
    const stage = localPhaseRef.current;
    if (stage === "uploading") {
      // Only the local upload is stopped. Nothing was sent yet, so no request
      // is created and no id is lost.
      abortRef.current?.abort();
      abortRef.current = null;
      setLocalPhaseBoth("idle");
      setCancelNote("上传已取消，本次没有创建工作流分析。");
      report();
      return;
    }
    if (stage === "submitting") {
      // The create request is already sent. Its identity is kept; the
      // publication is withdrawn as soon as the id is known.
      setCancelNote("创建请求已发出，等待其标识后将立即撤销结果发布并继续跟踪。");
      report();
      return;
    }
    const id = acceptedId.current;
    if (!id) { report(); return; }
    void sendCancelCommand(id, current);
  }

  /**
   * The cancel command runs on its own and carries its own deadline. It only
   * confirms the command: the physical state of the run comes from the read
   * alone, so a late or missing receipt never moves the state.
   */
  async function sendCancelCommand(id: string, current: number) {
    const controller = new AbortController();
    const deadline = window.setTimeout(() => controller.abort(), CANCEL_COMMAND_TIMEOUT_MS);
    try {
      await cancelEnginePreview(id, controller.signal);
      if (isStaleResponse(current, epoch.current)) return;
      setCancelNote("已撤销本次结果发布；远端执行仍在跟踪。");
    } catch (caught) {
      if (isStaleResponse(current, epoch.current)) return;
      setError(`取消请求未确认：${(caught as ApiError).message ?? "无回包"}。仍在跟踪本次执行。`);
    } finally {
      window.clearTimeout(deadline);
    }
  }

  function updateCard(index: number, field: EditableField, value: string) {
    const next = cardsRef.current.map((card, position) => position === index ? { ...card, [field]: value } : card);
    setCardsBoth(next);
    setEditedBoth(true);
  }

  function adoptPending() {
    if (!pending) return;
    setDisplayedBoth(pending.record);
    setCardsBoth(pending.shots);
    setPending(null);
    setEditedBoth(false);
  }

  function clearDisplayed() {
    if (!window.confirm("确定清空上一次展示的工作流结果吗？人工稿不受影响。")) return;
    setDisplayedBoth(null);
    setCardsBoth([]);
    setPending(null);
    setEditedBoth(false);
  }

  function adoptToDraft() {
    if (disabled || !cards.length || !displayed) return;
    if (draftHasContent && !window.confirm("当前人工稿已有内容。确定用工作流分析结果替换吗？")) return;
    onAdopt(shotsToDraft(cards, displayed.workflow), displayed.id);
  }

  const busy = computeBusy(localPhase, tracked, status?.admission_blocked ?? null);
  const localBusy = localPhase === "uploading" || localPhase === "submitting" || localPhase === "accepted";
  const locked = holdsAdmission(tracked) || status?.admission_blocked === true;
  // The run and the header use the same effective readiness.
  // A failed read is not a fresh observation, so the run stays disabled.
  const readiness = statusFailed
    ? { ready: false, reason: "上次读取本机 Comfy 状态失败，正在重新检查" }
    : comfyRunReadiness(status, mediaKind);
  // The cards belong to the displayed record, so their kind never follows the
  // kind of the file that is currently selected.
  const shownWorkflow = displayed?.workflow ?? mediaKind;
  const promptField = shotPromptField(shownWorkflow);
  const statusLine = cancelRequested
    ? "已请求取消本次结果发布；远端执行仍在跟踪，未谎称已停止。"
    : previewStatusText(tracked);

  return <section className="engine-preview" aria-labelledby="engine-preview-title">
    <div className="section-head">
      <div><h3 id="engine-preview-title">工作流分析（Comfy 主路线）</h3>
        <p>使用本机 Comfy 的固定 Qwen3.5-9B（type=minimax）工作流；与 Ollama 路径互斥，不会同时调用。</p></div>
      <span className="step">预览</span>
    </div>

    {status && <dl className="engine-facts">
      <div><dt>profile</dt><dd>{status.profile_id}</dd></div>
      <div><dt>模型</dt><dd>{status.model}</dd></div>
      <div><dt>本轮类型</dt><dd>{readiness.ready ? "可用" : `不可用（${readiness.reason}）`}</dd></div>
      <div><dt>队列</dt><dd>{status.queue_busy === null ? "未知" : status.queue_busy ? "忙" : "空闲"}</dd></div>
    </dl>}
    {!readiness.ready && status && <p className="engine-note" role="status" data-testid="engine-readiness-note">
      当前不能创建工作流分析：{readiness.reason}。
      {status.message ? ` ${status.message}` : ""}
    </p>}
    {locked && <p className="engine-note" role="alert">
      本轮的执行终态或清理未确认，重负载保持禁用：{status?.admission_note ?? "未知终态，未谎称已停止"}
    </p>}
    {statusError && <p className="engine-error" role="alert">{statusError}</p>}

    <div className="engine-actions">
      <button data-testid="engine-preview-run" className="primary" type="button" onClick={run}
        disabled={!file || busy || disabled || locked || !readiness.ready}
        title={readiness.reason}>
        {localPhase === "uploading" ? "正在上传素材…" : localPhase === "submitting" ? "正在创建工作流分析…"
          : localPhase === "submitting_unknown" ? "等待服务确认本次请求…"
          : busy ? "工作流执行中…" : "运行工作流分析"}</button>
      {(tracked !== null || localBusy) && !cancelRequested &&
        <button className="cancel-action" type="button" onClick={cancel}>取消本次预览</button>}
      {tracked && <span className="engine-phase" role="status">{statusLine}</span>}
    </div>

    {cancelNote && <p className="engine-note" role="status">{cancelNote}</p>}

    {readFailed && <div className="engine-note" role="alert">
      <p>读取本轮状态暂时失败（{readFailures.current} 次）；页面会继续自动读取本次执行，不会重复提交推理。</p>
      <button type="button" onClick={() => { setReadFailed(false); setResumeTick((value) => value + 1); }}>立即重试读取</button>
    </div>}

    {error && <div className="error" role="alert"><strong>工作流分析未完成</strong><p>{error}</p></div>}
    {tracked?.error && <div className="error" role="alert">
      <strong>本次预览失败</strong><p>{previewErrorText(tracked)}</p>
      <span>{executionStateText(tracked)}；{cleanupStateText(tracked)}。</span></div>}

    {displayed && <dl className="engine-facts">
      <div><dt>结果来源</dt><dd>{displayed.id}</dd></div>
      <div><dt>prompt_id</dt><dd>{displayed.prompt_id ?? "未确认"}</dd></div>
      <div><dt>图指纹</dt><dd>{displayed.workflow_sha256?.slice(0, 12) ?? "未记录"}</dd></div>
      <div><dt>媒体指纹</dt><dd>{displayed.media_sha256.slice(0, 12)}</dd></div>
    </dl>}

    {displayed?.warnings?.length ? <ul className="engine-warnings">
      {displayed.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul> : null}
    {tracked?.warnings?.length && !displayed ? <ul className="engine-warnings">
      {tracked.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul> : null}

    {pending && <div className="engine-note" role="status">
      <p>本次有新的结果（{pending.record.id}）。当前展示的结果保留自己的来源，需要显式替换。
        {edited ? "你改过的文字没有被覆盖。" : ""}</p>
      <button type="button" onClick={adoptPending}>用新结果替换</button>
    </div>}

    {cards.length && displayed ? <div className="shot-cards">
      {cards.map((card, position) => <article className="shot-card" key={card.index}>
        <div className="shot-head"><strong>镜头 {card.index + 1}</strong><span>{shotTimeLabel(card)}</span></div>
        {card.structured === false && <p className="engine-note">本次该镜头只返回了原始文字，没有结构化字段；下面的描述是模型原文，未按分镜解析。</p>}
        <label>描述
          <textarea value={card.description} onChange={(event) => updateCard(card.index, "description", event.target.value)} />
        </label>
        <label>{promptField === "video_prompt" ? "视频提示词" : "正向提示词"}
          <textarea value={shotPromptText(card, shownWorkflow)}
            onChange={(event) => updateCard(card.index, promptField, event.target.value)} />
        </label>
        {shownWorkflow === "video" ? <div className="visual-fields">
          {VISUAL_FIELDS.map((field) => {
            const value = (card[field.name] as string | null | undefined) ?? null;
            const original = displayed?.shots?.[position];
            const provenance = fieldProvenance(field.name, value, original);
            return <label key={field.name}>
              <span className="visual-label">{field.label}
                <em className={`provenance provenance-${provenance.kind}`}>{PROVENANCE_LABELS[provenance.kind]}</em>
              </span>
              <textarea value={value ?? ""} placeholder="未知"
                onChange={(event) => updateCard(card.index, field.name, event.target.value)} />
              <CopyButton value={value ?? ""} label={`复制${field.label}`} />
            </label>;
          })}
          {card.workflow_measurements ? <div className="workflow-measurements" data-testid="workflow-measurements">
            <p>工作流报告的全局图像运动估计（只读；确切来源未经验证，
              不是独立测量，也不是真实摄影机运动）</p>
            <dl>
              <div><dt>camera_label</dt><dd>{card.workflow_measurements.camera_label ?? "未知"}</dd></div>
              <div><dt>pan_px_per_s</dt><dd>{card.workflow_measurements.pan_px_per_s ?? "未知"}</dd></div>
              <div><dt>zoom_pct_per_s</dt><dd>{card.workflow_measurements.zoom_pct_per_s ?? "未知"}</dd></div>
            </dl>
          </div> : null}
        </div> : null}
        <div className="shot-actions">
          <CopyButton value={shotPromptText(card, shownWorkflow)} label="复制提示词" />
          <CopyButton value={card.description} label="复制描述" />
        </div>
        {card.uncertainties.length ? <p className="shot-note">不确定：{card.uncertainties.join("；")}</p> : null}
        <p className="shot-source">来源：{card.source}</p>
      </article>)}
      <div className="engine-actions">
        <button type="button" className="secondary" onClick={adoptToDraft} disabled={disabled}>采纳到人工稿</button>
        <button type="button" onClick={() => download("lvw-engine-preview.txt", buildPreviewText(displayed, cards), "text/plain;charset=utf-8")}>导出 TXT</button>
        <button type="button" onClick={() => download("lvw-engine-preview.json", buildPreviewJson(displayed, cards), "application/json")}>导出 JSON</button>
        <button type="button" onClick={clearDisplayed}>清空这次展示</button>
      </div>
    </div> : null}

    {displayed?.workflow_reports ? <section className="workflow-reports" data-testid="workflow-reports">
      <h4>原工作流报告</h4>
      <p className="profile-hint">原工作流报告，未包含人工编辑。来源 prompt_id：
        {displayed.workflow_reports.source.prompt_id ?? "未确认"}；
        输出节点 {displayed.workflow_reports.source.output_nodes.video_md} /
        {displayed.workflow_reports.source.output_nodes.prompts} /
        {displayed.workflow_reports.source.output_nodes.summary}。</p>
      <div className="report-block"><strong>video_md</strong>
        <pre>{displayed.workflow_reports.video_md ?? "（不可用）"}</pre></div>
      <div className="report-block"><strong>prompts</strong>
        <pre>{displayed.workflow_reports.prompts ?? "（不可用）"}</pre></div>
      <div className="report-block"><strong>summary</strong>
        <pre>{displayed.workflow_reports.summary ?? "（不可用）"}</pre></div>
      <div className="shot-actions">
        <CopyButton value={buildWorkflowReportText(displayed)} label="复制原工作流报告" />
        <button type="button" onClick={() => download("lvw-engine-workflow-reports.txt",
          buildWorkflowReportText(displayed), "text/plain;charset=utf-8")}>下载原报告 TXT</button>
      </div>
    </section> : null}

    {displayed?.raw ? <details className="raw"><summary>查看工作流原始回答</summary><pre>{displayed.raw}</pre></details> : null}

    <p className="engine-note">本次预览只保存在当前页面会话中，刷新页面不会恢复；请及时导出。
      预览准入：短视频源不超过 60 秒，分析副本为 8fps、最长边 640、最多 480 帧。</p>
  </section>;
}

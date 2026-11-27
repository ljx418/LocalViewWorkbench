import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, cancelEnginePreview, getEnginePreview, getEnginePreviewStatus, startEnginePreview, uploadMedia } from "./api";
import {
  COMFY_PROFILE_ID, buildPreviewJson, buildPreviewText, cleanupStateText, decidePublication,
  executionStateText, holdsAdmission, isSettledRun, isStaleResponse, isTerminalPhase,
  previewErrorText, previewStatusText, shotPromptField, shotPromptText, shotTimeLabel,
  shotsToDraft, type TrackedRun,
} from "./enginePreview";
import type { Draft } from "./domain";
import type { EnginePreview, EnginePreviewShot, EnginePreviewStatus } from "./types";

const MAX_READ_FAILURES = 5;

interface EnginePreviewProps {
  file: File | null;
  mediaKind: "image" | "video";
  disabled: boolean;
  draftHasContent: boolean;
  onAdopt: (draft: Partial<Draft>) => void;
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

export function EnginePreview({ file, mediaKind, disabled, draftHasContent, onAdopt, onStateChange }: EnginePreviewProps) {
  const [status, setStatus] = useState<EnginePreviewStatus | null>(null);
  const [statusError, setStatusError] = useState("");
  // The request that is tracked. It never carries a result of that request.
  const [tracked, setTracked] = useState<TrackedRun | null>(null);
  // The result that the page shows. Cards, raw and every export source
  // always belong to this one record.
  const [displayed, setDisplayed] = useState<EnginePreview | null>(null);
  const [cards, setCards] = useState<EnginePreviewShot[]>([]);
  const [pending, setPending] = useState<{ record: EnginePreview; shots: EnginePreviewShot[] } | null>(null);
  const [edited, setEdited] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [readFailed, setReadFailed] = useState(false);
  const [resumeTick, setResumeTick] = useState(0);
  const epoch = useRef(0);
  const cardsRef = useRef<EnginePreviewShot[]>([]);
  const editedRef = useRef(false);
  const displayedRef = useRef<EnginePreview | null>(null);
  const acceptedId = useRef<string | null>(null);
  const cancelIntent = useRef(false);
  const readFailures = useRef(0);
  const statusRef = useRef<EnginePreviewStatus | null>(null);
  const trackedRef = useRef<TrackedRun | null>(null);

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

  // The parent state is recomputed from the latest tracked run and the latest
  // status. A status that reports no lock clears an older lock.
  const report = useCallback(() => {
    const run = trackedRef.current;
    const busyState = run ? !isSettledRun(run) : false;
    const lockedState = holdsAdmission(run) || statusRef.current?.admission_blocked === true;
    onStateChange({ busy: busyState, locked: lockedState });
  }, [onStateChange]);

  // A new file starts a new request. The result that is displayed keeps its
  // own source and its own kind until it is explicitly replaced.
  useEffect(() => {
    epoch.current += 1;
    acceptedId.current = null;
    cancelIntent.current = false;
    readFailures.current = 0;
    setTrackedBoth(null);
    setPending(null);
    setEditedBoth(false);
    setReadFailed(false);
    setError(""); setRunning(false);
    report();
  }, [file, report]);

  useEffect(() => {
    let active = true;
    async function check() {
      try {
        const next = await getEnginePreviewStatus();
        if (!active) return;
        setStatus(next); statusRef.current = next; setStatusError("");
        report();
      } catch (caught) {
        if (active) setStatusError((caught as ApiError).message ?? "无法读取本机引擎状态。");
      }
    }
    void check();
    const timer = window.setInterval(check, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, [report]);

  // The read of one accepted request is bound to its id. A transient read
  // failure is retried inside a bound and never stops the tracking silently.
  useEffect(() => {
    const id = acceptedId.current;
    if (!id) return;
    let active = true;
    let timer = 0;
    const tick = async () => {
      try {
        const next = await getEnginePreview(id);
        if (!active) return;
        readFailures.current = 0;
        setReadFailed(false);
        applyPreview(next);
        if (!isSettledRun(trackedOf(next))) timer = window.setTimeout(() => { void tick(); }, 1200);
      } catch {
        if (!active) return;
        readFailures.current += 1;
        if (readFailures.current < MAX_READ_FAILURES) {
          timer = window.setTimeout(() => { void tick(); }, 1200);
          return;
        }
        setReadFailed(true);
      }
    };
    timer = window.setTimeout(() => { void tick(); }, 600);
    return () => { active = false; window.clearTimeout(timer); };
  }, [resumeTick]);

  function applyPreview(next: EnginePreview) {
    if (acceptedId.current && next.id !== acceptedId.current) return;
    // The physical execution is always tracked.
    setTrackedBoth(trackedOf(next));
    if (isSettledRun(trackedOf(next))) setRunning(false);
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
    if (!file || running) return;
    const current = ++epoch.current;
    acceptedId.current = null;
    cancelIntent.current = false;
    readFailures.current = 0;
    setRunning(true); setError(""); setReadFailed(false);
    setTrackedBoth({ id: "", phase: "queued", execution_state: "not_started",
      cleanup_state: "not_started", prompt_id: null, error: null, warnings: [] });
    report();
    try {
      const uploaded = await uploadMedia(file);
      if (isStaleResponse(current, epoch.current)) return;
      const started = await startEnginePreview(uploaded.id, COMFY_PROFILE_ID);
      if (isStaleResponse(current, epoch.current)) return;
      acceptedId.current = started.id;
      setTrackedBoth(trackedOf(started));
      report();
      setResumeTick((value) => value + 1);
    } catch (caught) {
      if (isStaleResponse(current, epoch.current)) return;
      const value = caught as ApiError;
      setError(`${value.message}${value.code ? `（${value.code}）` : ""}`);
      setRunning(false);
      report();
    }
  }

  async function cancel() {
    const id = acceptedId.current;
    // The publication of this request is withdrawn synchronously. A late
    // answer can no longer reach the cards, the raw answer or the state.
    cancelIntent.current = true;
    setPending(null);
    if (!id) { setRunning(false); report(); return; }
    try {
      const next = await cancelEnginePreview(id);
      if (isStaleResponse(epoch.current, epoch.current)) return;
      if (acceptedId.current && next.id !== acceptedId.current) return;
      setTrackedBoth(trackedOf(next));
      report();
    } catch (caught) {
      setError(`取消请求未确认：${(caught as ApiError).message}。仍在跟踪本次执行。`);
    }
  }

  function updateCard(index: number, field: "description" | "positive_prompt" | "video_prompt",
                      value: string) {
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
    if (!cards.length || !displayed) return;
    if (draftHasContent && !window.confirm("当前人工稿已有内容。确定用工作流预览结果替换吗？")) return;
    onAdopt(shotsToDraft(cards, displayed.workflow));
  }

  const busy = running || (tracked !== null && !isSettledRun(tracked));
  const locked = holdsAdmission(tracked) || status?.admission_blocked === true;
  const kindAvailable = status ? status.available_by_kind?.[mediaKind] !== false : true;
  // The cards belong to the displayed record, so their kind never follows the
  // kind of the file that is currently selected.
  const shownWorkflow = displayed?.workflow ?? mediaKind;
  const promptField = shotPromptField(shownWorkflow);

  return <section className="engine-preview" aria-labelledby="engine-preview-title">
    <div className="section-head">
      <div><h3 id="engine-preview-title">工作流预览（可选）</h3>
        <p>使用本机 Comfy 的固定 Qwen3.5-9B 工作流；与 Ollama 路径互斥，不会同时调用。</p></div>
      <span className="step">预览</span>
    </div>

    {status && <dl className="engine-facts">
      <div><dt>profile</dt><dd>{status.profile_id}</dd></div>
      <div><dt>模型</dt><dd>{status.model}</dd></div>
      <div><dt>本轮类型</dt><dd>{kindAvailable ? "可用" : `不可用（${status.reason ?? "未知"}）`}</dd></div>
      <div><dt>队列</dt><dd>{status.queue_busy === null ? "未知" : status.queue_busy ? "忙" : "空闲"}</dd></div>
    </dl>}
    {status && !kindAvailable && <p className="engine-note" role="status">
      当前素材类型的工作流不可用：{status.message ?? status.reason}。
      {status.comfy_root_configured ? "" : " 请在启动环境中配置本机 Comfy 根目录后重启工作台。"}
    </p>}
    {locked && <p className="engine-note" role="alert">
      本轮的执行终态或清理未确认，重负载保持禁用：{status?.admission_note ?? "未知终态，未谎称已停止"}
    </p>}
    {statusError && <p className="engine-error" role="alert">{statusError}</p>}

    <div className="engine-actions">
      <button data-testid="engine-preview-run" className="primary" type="button" onClick={run}
        disabled={!file || busy || disabled || locked || !kindAvailable}>
        {busy ? "工作流执行中…" : "运行工作流预览"}</button>
      {tracked && !isTerminalPhase(tracked.phase) &&
        <button className="cancel-action" type="button" onClick={cancel}>取消本次预览</button>}
      {tracked && <span className="engine-phase" role="status">{previewStatusText(tracked)}</span>}
    </div>

    {readFailed && <div className="engine-note" role="alert">
      <p>读取本轮状态连续失败，本页已停止自动读取，但本次执行仍在后台被跟踪。</p>
      <button type="button" onClick={() => { readFailures.current = 0; setReadFailed(false); setResumeTick((value) => value + 1); }}>继续读取状态</button>
    </div>}

    {error && <div className="error" role="alert"><strong>工作流预览未完成</strong><p>{error}</p></div>}
    {tracked?.error && <div className="error" role="alert">
      <strong>本次预览失败</strong><p>{previewErrorText(tracked)}</p>
      <span>{executionStateText(tracked)}；{cleanupStateText(tracked)}。</span></div>}

    {displayed && <dl className="engine-facts">
      <div><dt>结果来源</dt><dd>{displayed.id}</dd></div>
      <div><dt>prompt_id</dt><dd>{displayed.prompt_id ?? "未确认"}</dd></div>
      <div><dt>图指纹</dt><dd>{displayed.workflow_sha256?.slice(0, 12) ?? "未记录"}</dd></div>
      <div><dt>媒体指纹</dt><dd>{displayed.media_sha256.slice(0, 12)}</dd></div>
    </dl>}

    {tracked && !displayed && tracked.phase !== "succeeded" && <ul className="engine-warnings">
      {(tracked.warnings ?? []).map((warning: string) => <li key={warning}>{warning}</li>)}</ul>}

    {pending && <div className="engine-note" role="status">
      <p>本次有新的结果（{pending.record.id}）。当前展示的结果保留自己的来源，需要显式替换。
        {edited ? "你改过的文字没有被覆盖。" : ""}</p>
      <button type="button" onClick={adoptPending}>用新结果替换</button>
    </div>}

    {cards.length && displayed ? <div className="shot-cards">
      {cards.map((card) => <article className="shot-card" key={card.index}>
        <div className="shot-head"><strong>镜头 {card.index + 1}</strong><span>{shotTimeLabel(card)}</span></div>
        <label>描述
          <textarea value={card.description} onChange={(event) => updateCard(card.index, "description", event.target.value)} />
        </label>
        <label>{promptField === "video_prompt" ? "视频提示词" : "正向提示词"}
          <textarea value={shotPromptText(card, shownWorkflow)}
            onChange={(event) => updateCard(card.index, promptField, event.target.value)} />
        </label>
        <div className="shot-actions">
          <CopyButton value={shotPromptText(card, shownWorkflow)} label="复制提示词" />
          <CopyButton value={card.description} label="复制描述" />
        </div>
        {card.uncertainties.length ? <p className="shot-note">不确定：{card.uncertainties.join("；")}</p> : null}
        <p className="shot-source">来源：{card.source}</p>
      </article>)}
      <div className="engine-actions">
        <button type="button" className="secondary" onClick={adoptToDraft}>采纳到人工稿</button>
        <button type="button" onClick={() => download("lvw-engine-preview.txt", buildPreviewText(displayed, cards), "text/plain;charset=utf-8")}>导出 TXT</button>
        <button type="button" onClick={() => download("lvw-engine-preview.json", buildPreviewJson(displayed, cards), "application/json")}>导出 JSON</button>
        <button type="button" onClick={clearDisplayed}>清空这次展示</button>
      </div>
    </div> : null}

    {displayed?.raw ? <details className="raw"><summary>查看工作流原始回答</summary><pre>{displayed.raw}</pre></details> : null}

    <p className="engine-note">本次预览只保存在当前页面会话中，刷新页面不会恢复；请及时导出。
      预览准入：短视频源不超过 10 秒，分析副本为 8fps、最长边 640、最多 80 帧。</p>
  </section>;
}

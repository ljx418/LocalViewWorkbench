import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, cancelEnginePreview, getEnginePreview, getEnginePreviewStatus, startEnginePreview, uploadMedia } from "./api";
import {
  COMFY_PROFILE_ID, buildPreviewJson, buildPreviewText, cleanupStateText, executionStateText,
  holdsAdmission, isSettledRun, isStaleResponse, isTerminalPhase, mergePreviewShots,
  previewErrorText, previewStatusText, shotPromptField, shotPromptText, shotTimeLabel,
  shotsToDraft,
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

export function EnginePreview({ file, mediaKind, disabled, draftHasContent, onAdopt, onStateChange }: EnginePreviewProps) {
  const [status, setStatus] = useState<EnginePreviewStatus | null>(null);
  const [statusError, setStatusError] = useState("");
  const [preview, setPreview] = useState<EnginePreview | null>(null);
  const [cards, setCards] = useState<EnginePreviewShot[]>([]);
  const [pending, setPending] = useState<EnginePreviewShot[] | null>(null);
  const [edited, setEdited] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [readFailed, setReadFailed] = useState(false);
  const [resumeTick, setResumeTick] = useState(0);
  const epoch = useRef(0);
  const cardsRef = useRef<EnginePreviewShot[]>([]);
  const editedRef = useRef(false);
  const acceptedId = useRef<string | null>(null);
  const cancelIntent = useRef(false);
  const readFailures = useRef(0);
  const busyRef = useRef(false);
  const lockedRef = useRef(false);
  const statusRef = useRef<EnginePreviewStatus | null>(null);

  function setCardsBoth(next: EnginePreviewShot[]) {
    cardsRef.current = next;
    setCards(next);
  }
  function setEditedBoth(next: boolean) {
    editedRef.current = next;
    setEdited(next);
  }
  const report = useCallback((busy: boolean, locked: boolean) => {
    busyRef.current = busy;
    lockedRef.current = locked;
    onStateChange({ busy, locked });
  }, [onStateChange]);

  // A new file starts a new session. The cards of the previous run are kept
  // until the user replaces them on purpose.
  useEffect(() => {
    epoch.current += 1;
    acceptedId.current = null;
    cancelIntent.current = false;
    readFailures.current = 0;
    setPreview(null); setPending(null); setEditedBoth(false); setReadFailed(false);
    setError(""); setRunning(false);
    report(false, false);
  }, [file, report]);

  useEffect(() => {
    let active = true;
    async function check() {
      try {
        const next = await getEnginePreviewStatus();
        if (active) { setStatus(next); statusRef.current = next; setStatusError(""); }
      } catch (caught) {
        if (active) setStatusError((caught as ApiError).message ?? "无法读取本机引擎状态。");
      }
    }
    void check();
    const timer = window.setInterval(check, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  // The read of one accepted run is bound to its id. A transient read failure
  // is retried inside a bound and never stops the tracking silently.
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
        if (!isSettledRun(next)) timer = window.setTimeout(() => { void tick(); }, 1200);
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resumeTick]);

  function applyPreview(next: EnginePreview) {
    if (acceptedId.current && next.id !== acceptedId.current) return;
    setPreview(next);
    if (next.phase === "succeeded" && next.shots.length && !cancelIntent.current) {
      const merged = mergePreviewShots(cardsRef.current, next.shots, editedRef.current);
      if (merged.pending) setPending(merged.pending);
      else setCardsBoth(merged.cards);
    }
    const settled = isSettledRun(next);
    if (settled) setRunning(false);
    report(!settled, holdsAdmission(next) || statusRef.current?.admission_blocked === true);
  }

  async function run() {
    if (!file || busyRef.current) return;
    const current = ++epoch.current;
    acceptedId.current = null;
    cancelIntent.current = false;
    readFailures.current = 0;
    setRunning(true); setError(""); setReadFailed(false);
    report(true, lockedRef.current);
    try {
      const uploaded = await uploadMedia(file);
      if (isStaleResponse(current, epoch.current)) return;
      const started = await startEnginePreview(uploaded.id, COMFY_PROFILE_ID);
      if (isStaleResponse(current, epoch.current)) return;
      acceptedId.current = started.id;
      setPreview(started);
      setResumeTick((value) => value + 1);
    } catch (caught) {
      if (isStaleResponse(current, epoch.current)) return;
      const value = caught as ApiError;
      setError(`${value.message}${value.code ? `（${value.code}）` : ""}`);
      setRunning(false);
      report(false, lockedRef.current);
    }
  }

  async function cancel() {
    const id = acceptedId.current;
    // The publication is withdrawn synchronously. A late answer of this run
    // can no longer fill the cards.
    cancelIntent.current = true;
    setPending(null);
    if (!id) { setRunning(false); report(false, lockedRef.current); return; }
    try {
      const next = await cancelEnginePreview(id);
      if (acceptedId.current && next.id !== acceptedId.current) return;
      setPreview(next);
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
    setCardsBoth(pending);
    setPending(null);
    setEditedBoth(false);
  }

  function adoptToDraft() {
    if (!cards.length) return;
    if (draftHasContent && !window.confirm("当前人工稿已有内容。确定用工作流预览结果替换吗？")) return;
    onAdopt(shotsToDraft(cards, preview?.workflow ?? mediaKind));
  }

  const settled = isSettledRun(preview);
  const busy = running || (preview !== null && !settled);
  const locked = holdsAdmission(preview) || status?.admission_blocked === true;
  const kindAvailable = status ? status.available_by_kind?.[mediaKind] !== false : true;
  const promptField = shotPromptField(preview?.workflow ?? mediaKind);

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
      本轮预览的执行终态或清理未确认，重负载保持禁用：{status?.admission_note ?? "未知终态，未谎称已停止"}
    </p>}
    {statusError && <p className="engine-error" role="alert">{statusError}</p>}

    <div className="engine-actions">
      <button data-testid="engine-preview-run" className="primary" type="button" onClick={run}
        disabled={!file || busy || disabled || locked || !kindAvailable}>
        {busy ? "工作流执行中…" : "运行工作流预览"}</button>
      {preview && !isTerminalPhase(preview.phase) &&
        <button className="cancel-action" type="button" onClick={cancel}>取消本次预览</button>}
      {preview && <span className="engine-phase" role="status">{previewStatusText(preview)}</span>}
    </div>

    {readFailed && <div className="engine-note" role="alert">
      <p>读取本轮状态连续失败，本页已停止自动读取，但本次执行仍在后台被跟踪。</p>
      <button type="button" onClick={() => { readFailures.current = 0; setReadFailed(false); setResumeTick((value) => value + 1); }}>继续读取状态</button>
    </div>}

    {error && <div className="error" role="alert"><strong>工作流预览未完成</strong><p>{error}</p></div>}
    {preview?.error && <div className="error" role="alert">
      <strong>本次预览失败</strong><p>{previewErrorText(preview)}</p>
      <span>{executionStateText(preview)}；{cleanupStateText(preview)}。</span></div>}

    {preview && <dl className="engine-facts">
      <div><dt>prompt_id</dt><dd>{preview.prompt_id ?? "未确认"}</dd></div>
      <div><dt>推理终态</dt><dd>{preview.execution_state}</dd></div>
      <div><dt>清理</dt><dd>{preview.cleanup_state}</dd></div>
    </dl>}

    {preview?.warnings?.length ? <ul className="engine-warnings">
      {preview.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul> : null}

    {pending && <div className="engine-note" role="status">
      <p>本次有新的结果。你改过的文字没有被覆盖，需要显式替换。</p>
      <button type="button" onClick={adoptPending}>用新结果替换</button>
    </div>}

    {cards.length ? <div className="shot-cards">
      {cards.map((card) => <article className="shot-card" key={card.index}>
        <div className="shot-head"><strong>镜头 {card.index + 1}</strong><span>{shotTimeLabel(card)}</span></div>
        <label>描述
          <textarea value={card.description} onChange={(event) => updateCard(card.index, "description", event.target.value)} />
        </label>
        <label>{promptField === "video_prompt" ? "视频提示词" : "正向提示词"}
          <textarea value={shotPromptText(card, preview?.workflow ?? mediaKind)}
            onChange={(event) => updateCard(card.index, promptField, event.target.value)} />
        </label>
        <div className="shot-actions">
          <CopyButton value={shotPromptText(card, preview?.workflow ?? mediaKind)} label="复制提示词" />
          <CopyButton value={card.description} label="复制描述" />
        </div>
        {card.uncertainties.length ? <p className="shot-note">不确定：{card.uncertainties.join("；")}</p> : null}
        <p className="shot-source">来源：{card.source}</p>
      </article>)}
      <div className="engine-actions">
        <button type="button" className="secondary" onClick={adoptToDraft}>采纳到人工稿</button>
        <button type="button" onClick={() => { if (preview) download("lvw-engine-preview.txt", buildPreviewText(preview, cards), "text/plain;charset=utf-8"); }}>导出 TXT</button>
        <button type="button" onClick={() => { if (preview) download("lvw-engine-preview.json", buildPreviewJson(preview, cards), "application/json"); }}>导出 JSON</button>
      </div>
    </div> : null}

    {preview?.raw ? <details className="raw"><summary>查看工作流原始回答</summary><pre>{preview.raw}</pre></details> : null}

    <p className="engine-note">本次预览只保存在当前页面会话中，刷新页面不会恢复；请及时导出。
      预览准入：短视频源不超过 10 秒，分析副本为 8fps、最长边 640、最多 80 帧。</p>
  </section>;
}

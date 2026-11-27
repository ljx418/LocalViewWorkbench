import { useEffect, useRef, useState } from "react";
import { ApiError, cancelEnginePreview, getEnginePreview, getEnginePreviewStatus, startEnginePreview, uploadMedia } from "./api";
import {
  COMFY_PROFILE_ID, buildPreviewJson, buildPreviewText, cleanupStateText, executionStateText,
  isStaleResponse, isTerminalPhase, mergePreviewShots, previewErrorText, previewStatusText,
  shotPrompt, shotTimeLabel, shotsToDraft,
} from "./enginePreview";
import type { Draft } from "./domain";
import type { EnginePreview, EnginePreviewShot, EnginePreviewStatus } from "./types";

interface EnginePreviewProps {
  file: File | null;
  disabled: boolean;
  draftHasContent: boolean;
  onAdopt: (draft: Partial<Draft>) => void;
  onBusyChange: (busy: boolean) => void;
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

export function EnginePreview({ file, disabled, draftHasContent, onAdopt, onBusyChange }: EnginePreviewProps) {
  const [status, setStatus] = useState<EnginePreviewStatus | null>(null);
  const [statusError, setStatusError] = useState("");
  const [preview, setPreview] = useState<EnginePreview | null>(null);
  const [cards, setCards] = useState<EnginePreviewShot[]>([]);
  const [pending, setPending] = useState<EnginePreviewShot[] | null>(null);
  const [edited, setEdited] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const epoch = useRef(0);
  const cardsRef = useRef<EnginePreviewShot[]>([]);
  const editedRef = useRef(false);

  function setCardsBoth(next: EnginePreviewShot[]) {
    cardsRef.current = next;
    setCards(next);
  }
  function setEditedBoth(next: boolean) {
    editedRef.current = next;
    setEdited(next);
  }

  // A new file starts a new session. A late answer of the previous run can
  // never touch the new one.
  useEffect(() => {
    epoch.current += 1;
    setPreview(null); setCardsBoth([]); setPending(null); setEditedBoth(false);
    setError(""); setRunning(false);
  }, [file]);

  useEffect(() => {
    let active = true;
    async function check() {
      try {
        const next = await getEnginePreviewStatus();
        if (active) { setStatus(next); setStatusError(""); }
      } catch (caught) {
        if (active) setStatusError((caught as ApiError).message ?? "无法读取本机引擎状态。");
      }
    }
    void check();
    const timer = window.setInterval(check, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  // Polling is bound to the epoch of this run.
  useEffect(() => {
    if (!preview || isTerminalPhase(preview.phase)) {
      if (isTerminalPhase(preview?.phase ?? "")) onBusyChange(false);
      return;
    }
    const current = epoch.current;
    const timer = window.setTimeout(async () => {
      try {
        const next = await getEnginePreview(preview.id);
        if (isStaleResponse(current, epoch.current)) return;
        setPreview(next);
        if (next.phase === "succeeded" && next.shots.length) {
          const merged = mergePreviewShots(cardsRef.current, next.shots, editedRef.current);
          if (merged.pending) setPending(merged.pending);
          setCardsBoth(merged.cards);
        }
      } catch (caught) {
        if (isStaleResponse(current, epoch.current)) return;
        setError(`无法读取预览状态：${(caught as ApiError).message}`);
      }
    }, 1200);
    return () => window.clearTimeout(timer);
  }, [preview, onBusyChange]);

  async function run() {
    if (!file || running) return;
    const current = ++epoch.current;
    setRunning(true); onBusyChange(true);
    setError(""); setPreview(null); setCardsBoth([]); setPending(null); setEditedBoth(false);
    try {
      const uploaded = await uploadMedia(file);
      if (isStaleResponse(current, epoch.current)) return;
      const started = await startEnginePreview(uploaded.id, COMFY_PROFILE_ID);
      if (isStaleResponse(current, epoch.current)) return;
      setPreview(started);
    } catch (caught) {
      if (isStaleResponse(current, epoch.current)) return;
      const value = caught as ApiError;
      setError(`${value.message}${value.code ? `（${value.code}）` : ""}`);
      setRunning(false); onBusyChange(false);
    }
  }

  async function cancel() {
    if (!preview) return;
    try {
      const next = await cancelEnginePreview(preview.id);
      setPreview(next);
    } catch (caught) {
      setError(`取消请求未确认：${(caught as ApiError).message}。`);
    }
  }

  function updateCard(index: number, field: "description" | "video_prompt" | "positive_prompt", value: string) {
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
    onAdopt(shotsToDraft(cards));
  }

  const busy = running || (preview !== null && !isTerminalPhase(preview.phase));
  const blocked = status?.admission_blocked === true;

  return <section className="engine-preview" aria-labelledby="engine-preview-title">
    <div className="section-head">
      <div><h3 id="engine-preview-title">工作流预览（可选）</h3>
        <p>使用本机 Comfy 的固定 Qwen3.5-9B 工作流；与 Ollama 路径互斥，不会同时调用。</p></div>
      <span className="step">预览</span>
    </div>

    {status && <dl className="engine-facts">
      <div><dt>profile</dt><dd>{status.profile_id}</dd></div>
      <div><dt>模型</dt><dd>{status.model}</dd></div>
      <div><dt>节点</dt><dd>{status.available ? "已登记" : `缺少（${status.reason ?? "未知"}）`}</dd></div>
      <div><dt>队列</dt><dd>{status.queue_busy === null ? "未知" : status.queue_busy ? "忙" : "空闲"}</dd></div>
    </dl>}
    {status && !status.available && <p className="engine-note" role="status">
      本机工作流预览当前不可用：{status.message ?? status.reason}。
      {status.comfy_root_configured ? "" : " 请在启动环境中配置本机 Comfy 根目录后重启工作台。"}
    </p>}
    {blocked && <p className="engine-note" role="alert">
      上一轮预览的推理终态或清理未确认，本轮不启动新的重负载：{status.admission_note}
    </p>}
    {statusError && <p className="engine-error" role="alert">{statusError}</p>}

    <div className="engine-actions">
      <button data-testid="engine-preview-run" className="primary" type="button" onClick={run}
        disabled={!file || busy || disabled || blocked || status?.available === false}>
        {busy ? "工作流执行中…" : "运行工作流预览"}</button>
      {preview && !isTerminalPhase(preview.phase) &&
        <button className="cancel-action" type="button" onClick={cancel}>取消本次预览</button>}
      {preview && <span className="engine-phase" role="status">{previewStatusText(preview)}</span>}
    </div>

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
      <p>本次有新的结果。你改过的文字没有被覆盖，需要显式采纳。</p>
      <button type="button" onClick={adoptPending}>采纳新结果</button>
    </div>}

    {cards.length ? <div className="shot-cards">
      {cards.map((card) => <article className="shot-card" key={card.index}>
        <div className="shot-head"><strong>镜头 {card.index + 1}</strong><span>{shotTimeLabel(card)}</span></div>
        <label>描述
          <textarea value={card.description} onChange={(event) => updateCard(card.index, "description", event.target.value)} />
        </label>
        <label>提示词
          <textarea value={shotPrompt(card)} onChange={(event) => updateCard(card.index, "video_prompt", event.target.value)} />
        </label>
        <div className="shot-actions">
          <CopyButton value={shotPrompt(card)} label="复制提示词" />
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

    <p className="engine-note">本次预览只保存在当前页面会话中，刷新页面不会恢复；请及时导出。</p>
  </section>;
}

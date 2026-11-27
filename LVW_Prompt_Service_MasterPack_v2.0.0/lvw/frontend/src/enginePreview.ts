import type { Draft } from "./domain";
import type { EnginePreview, EnginePreviewShot } from "./types";

/** The one fixed profile of the optional workflow preview. */
export const COMFY_PROFILE_ID = "comfy-qwen35-9b-v1";

export const TERMINAL_PHASES = ["succeeded", "failed", "cancelled"];

export function isTerminalPhase(phase: string): boolean {
  return TERMINAL_PHASES.includes(phase);
}

/**
 * A run is settled when its phase is terminal and the remote execution and
 * the cleanup of that run are no longer in flight. A cancelled run stays
 * unsettled while the remote execution is still unknown to this page.
 */
export function isSettledRun(preview: EnginePreview | null): boolean {
  if (!preview || !isTerminalPhase(preview.phase)) return false;
  if (preview.execution_state === "running" || preview.execution_state === "not_started") return false;
  if (preview.cleanup_state === "pending") return false;
  return true;
}

/** The admission of the machine is still held by this preview. */
export function holdsAdmission(preview: EnginePreview | null): boolean {
  if (!preview) return false;
  return preview.execution_state === "unknown" || preview.cleanup_state === "unknown"
    || preview.cleanup_state === "pending";
}

export function isStaleResponse(epoch: number, currentEpoch: number): boolean {
  return epoch !== currentEpoch;
}

export function previewStatusText(preview: EnginePreview | null): string {
  if (!preview) return "还没有运行工作流预览。";
  switch (preview.phase) {
    case "queued": return "已排队，等待本机 Comfy 接收。";
    case "running": return preview.execution_state === "running"
      ? "工作流正在本机执行。" : "正在准备本轮输入。";
    case "succeeded": return `本次预览完成，共 ${preview.shots.length} 个镜头卡。`;
    case "cancelled": return holdsAdmission(preview)
      ? "已撤销本次结果发布；远端推理终态仍未确认，未谎称已停止。"
      : "已按你的取消意图撤销本次结果发布。";
    case "failed": return "本次工作流预览没有完成。";
    default: return "状态未知。";
  }
}

export function previewErrorText(preview: EnginePreview | null): string {
  if (!preview?.error) return "";
  const { code, message } = preview.error;
  return code ? `${message}（${code}）` : message;
}

export function executionStateText(preview: EnginePreview | null): string {
  if (!preview) return "";
  switch (preview.execution_state) {
    case "not_started": return "推理尚未开始";
    case "running": return "推理执行中，远端终态未确认";
    case "terminal": return "推理终态已确认";
    case "unknown": return "推理终态未知";
    default: return "";
  }
}

export function cleanupStateText(preview: EnginePreview | null): string {
  if (!preview) return "";
  switch (preview.cleanup_state) {
    case "not_started": return "本轮临时文件尚未清理";
    case "pending": return "本轮临时文件清理待确认";
    case "released": return "本轮临时文件已清理";
    case "unknown": return "本轮临时文件清理未确认";
    default: return "";
  }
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

export interface MergedShots {
  cards: EnginePreviewShot[];
  pending: EnginePreviewShot[] | null;
}

/**
 * A late answer never overwrites text the user already changed. The pending
 * shots wait for an explicit adoption.
 */
export function mergePreviewShots(current: EnginePreviewShot[], incoming: EnginePreviewShot[],
                                  edited: boolean): MergedShots {
  if (!incoming.length) return { cards: current, pending: null };
  if (edited && current.length) return { cards: current, pending: incoming };
  return { cards: incoming, pending: null };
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

export function buildPreviewText(preview: EnginePreview, cards: EnginePreviewShot[]): string {
  const lines = [
    `工作流预览导出`,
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
  cards.forEach((shot) => {
    lines.push(`镜头 ${shot.index + 1}｜${shotTimeLabel(shot)}`);
    if (shot.description) lines.push(`描述：${shot.description}`);
    const prompt = shotPromptText(shot, preview.workflow);
    if (prompt) lines.push(`提示词：${prompt}`);
    if (shot.negative_prompt) lines.push(`负向：${shot.negative_prompt}`);
    if (shot.camera) lines.push(`镜头信息：${shot.camera}`);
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

export function buildPreviewJson(preview: EnginePreview, cards: EnginePreviewShot[]): string {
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

import type { Draft } from "./domain";
import type { EnginePreview, EnginePreviewShot } from "./types";

/** The one fixed profile of the optional workflow preview. */
export const COMFY_PROFILE_ID = "comfy-qwen35-9b-v1";

export const TERMINAL_PHASES = ["succeeded", "failed", "cancelled"];

export function isTerminalPhase(phase: string): boolean {
  return TERMINAL_PHASES.includes(phase);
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
    case "cancelled": return "已按你的取消意图撤销本次结果发布。";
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

export function shotPrompt(shot: EnginePreviewShot): string {
  return shot.video_prompt || shot.positive_prompt || "";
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

export function shotsToDraft(shots: EnginePreviewShot[]): Partial<Draft> {
  const description = shots.map((shot) => shot.description).filter(Boolean).join("\n");
  const positive = shots.map((shot) => shot.positive_prompt).filter(Boolean).join("\n");
  const video = shots.map((shot) => shot.video_prompt).filter(Boolean).join("\n");
  const negative = shots.map((shot) => shot.negative_prompt).filter(Boolean).join("\n");
  return {
    naturalZh: description,
    imagePrompt: positive || description,
    videoPrompt: video || description,
    negative,
  };
}

export function buildPreviewText(preview: EnginePreview, cards: EnginePreviewShot[]): string {
  const lines = [
    `工作流预览导出`,
    `profile：${preview.profile_id}`,
    `模型：${preview.model}`,
    `prompt_id：${preview.prompt_id ?? "未确认"}`,
    `媒体指纹：${preview.media_sha256}`,
    `分析副本指纹：${preview.input_copy_sha256 ?? "无"}`,
    `推理终态：${preview.execution_state}`,
    "",
  ];
  cards.forEach((shot) => {
    lines.push(`镜头 ${shot.index + 1}｜${shotTimeLabel(shot)}`);
    if (shot.description) lines.push(`描述：${shot.description}`);
    const prompt = shotPrompt(shot);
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
      prompt_id: preview.prompt_id,
      media_sha256: preview.media_sha256,
      input_copy_sha256: preview.input_copy_sha256,
      workflow: preview.workflow,
      execution_state: preview.execution_state,
      cleanup_state: preview.cleanup_state,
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

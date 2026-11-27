import assert from "node:assert/strict";
import test from "node:test";
import {
  COMFY_PROFILE_ID, buildPreviewJson, buildPreviewText, cleanupStateText, executionStateText,
  isStaleResponse, isTerminalPhase, mergePreviewShots, previewErrorText, previewStatusText,
  shotPrompt, shotTimeLabel, shotsToDraft,
} from "./enginePreview";
import type { EnginePreview, EnginePreviewShot } from "./types";

function shot(overrides: Partial<EnginePreviewShot> = {}): EnginePreviewShot {
  return {
    index: 0, description: "人物抬手", video_prompt: "人物缓慢抬手", positive_prompt: "",
    negative_prompt: "", camera: "", uncertainties: [], start_seconds: 0, end_seconds: 2,
    source: "comfy-workflow/comfy-qwen35-9b-v1/ReaVideoBreakdown", ...overrides,
  };
}

function preview(overrides: Partial<EnginePreview> = {}): EnginePreview {
  return {
    id: "prv_1", media_id: "med_1", media_sha256: "a".repeat(64), input_copy_sha256: null,
    profile_id: COMFY_PROFILE_ID, model: "Qwen3.5-9B-abliterated_int8_convrot.safetensors",
    workflow: "video", phase: "succeeded", execution_state: "terminal", prompt_id: "pid-1",
    shots: [shot()], raw: null, warnings: [], error: null, cleanup_state: "released",
    keyframes: [], created_at: 0, updated_at: 0, ...overrides,
  };
}

test("the profile is the one fixed value of the preview entry", () => {
  assert.equal(COMFY_PROFILE_ID, "comfy-qwen35-9b-v1");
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

test("the status text never claims a quality that was not measured", () => {
  assert.equal(previewStatusText(null), "还没有运行工作流预览。");
  assert.match(previewStatusText(preview({ phase: "queued" })), /排队/);
  assert.match(previewStatusText(preview({ phase: "running", execution_state: "running" })), /执行/);
  assert.match(previewStatusText(preview({ phase: "running", execution_state: "not_started" })), /准备/);
  assert.match(previewStatusText(preview({ phase: "succeeded" })), /1 个镜头卡/);
  assert.match(previewStatusText(preview({ phase: "cancelled" })), /取消/);
  assert.match(previewStatusText(preview({ phase: "failed" })), /没有完成/);
});

test("a failure keeps its code and the honest execution state", () => {
  const failed = preview({ phase: "failed", execution_state: "unknown", cleanup_state: "unknown",
    error: { code: "SUBMISSION_UNKNOWN", message: "提交结果未知", retryable: false, details: {} } });
  assert.equal(previewErrorText(failed), "提交结果未知（SUBMISSION_UNKNOWN）");
  assert.match(executionStateText(failed), /未知/);
  assert.match(cleanupStateText(failed), /未确认/);
  assert.equal(previewErrorText(preview()), "");
});

test("a late answer never overwrites text the user already changed", () => {
  const edited = [shot({ description: "我改过的描述" })];
  const incoming = [shot({ description: "模型的新描述" })];
  const kept = mergePreviewShots(edited, incoming, true);
  assert.equal(kept.cards[0].description, "我改过的描述");
  assert.equal(kept.pending?.[0].description, "模型的新描述");
  const accepted = mergePreviewShots(edited, incoming, false);
  assert.equal(accepted.cards[0].description, "模型的新描述");
  assert.equal(accepted.pending, null);
});

test("an empty answer never replaces the cards", () => {
  const cards = [shot()];
  const merged = mergePreviewShots(cards, [], false);
  assert.equal(merged.cards.length, 1);
  assert.equal(merged.pending, null);
});

test("the shot card shows the workflow time or says that it is unknown", () => {
  assert.equal(shotTimeLabel(shot()), "0.00s – 2.00s");
  assert.equal(shotTimeLabel(shot({ start_seconds: null, end_seconds: null })), "时间未确认");
  assert.equal(shotPrompt(shot()), "人物缓慢抬手");
  assert.equal(shotPrompt(shot({ video_prompt: "", positive_prompt: "一个方块" })), "一个方块");
});

test("the adopted draft keeps the visible description and the prompt of every shot", () => {
  const draft = shotsToDraft([
    shot({ description: "人物抬手", video_prompt: "缓慢抬手" }),
    shot({ index: 1, description: "人物放下手", video_prompt: "放下手臂", negative_prompt: "blur" }),
  ]);
  assert.equal(draft.naturalZh, "人物抬手\n人物放下手");
  assert.equal(draft.videoPrompt, "缓慢抬手\n放下手臂");
  assert.equal(draft.negative, "blur");
});

test("the export carries the source of the run and every shot", () => {
  const current = preview({ warnings: ["工作流采样是近似分镜"] });
  const text = buildPreviewText(current, current.shots);
  assert.match(text, /prompt_id：pid-1/);
  assert.match(text, /镜头 1｜0.00s – 2.00s/);
  assert.match(text, /工作流采样是近似分镜/);
  const parsed = JSON.parse(buildPreviewJson(current, current.shots));
  assert.equal(parsed.schema_version, "lvw.engine.preview/1");
  assert.equal(parsed.source.prompt_id, "pid-1");
  assert.equal(parsed.source.execution_state, "terminal");
  assert.equal(parsed.shots.length, 1);
  assert.equal(parsed.shots[0].video_prompt, "人物缓慢抬手");
});

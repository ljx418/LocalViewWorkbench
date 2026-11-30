import assert from "node:assert/strict";
import test from "node:test";
import { adopt, adoptWithLocks, asJson, asText, canAnalyze, emptyDraft, emptySpec, hasContent, manualSpecError, specFor } from "./domain";
import type { PromptSpec } from "./types";

const spec: PromptSpec = {
  schema_version: "lvw.prompt/1", mode: "realistic",
  domains: { observation: ["blue cup"], inference: [], user_evidence: [], creative_intent: [], unknowns: [] },
  text_zh: "蓝色杯子", text_en: "blue cup", tags: ["blue", "cup"], negative: "blur",
  template_id: "t", template_version: "1",
  locked_fields: [],
  technical: { duration_seconds: null, aspect_ratio: "", fps_intent: null, camera_motion: "",
    subject_action: "", lighting: "", composition: "", style_notes: "", beats: [] },
};

test("adopt is explicit and creates a new draft", () => {
  const before = emptyDraft();
  const after = adopt(spec);
  assert.equal(hasContent(before), false);
  assert.equal(after.naturalZh, "蓝色杯子");
  assert.equal(after.imagePrompt, "blue cup");
  assert.notEqual(after, before);
});

test("manual export remains valid without a model run", () => {
  const draft = { ...emptyDraft(), naturalZh: "手写内容" };
  const payload = JSON.parse(asJson(draft, null));
  assert.equal(payload.source.type, "manual");
  assert.equal(payload.outputs.natural_zh, "手写内容");
  assert.match(asText(draft), /手写内容/);
});

test("an edited human descendant exports its immutable imported lineage", () => {
  const imported = { schema_version: "lvw.workbench.import/1" as const, import_revision_id: "rev_import",
    v0_json: '{"original":"seven fields"}', sha256: "a".repeat(64),
    source_schema_version: "lvw.v0.result/1" as const, imported_at: "2026-11-30T00:00:00Z",
    trust: "legacy_declarations_not_reverified" as const };
  const draft = { ...emptyDraft(), naturalZh: "编辑后的文字" };
  const payload = JSON.parse(asJson(draft, null, { importedSource: imported,
    revisionId: "rev_human", revisionAuthor: "human" }));
  assert.equal(payload.source.type, "imported");
  assert.deepEqual(payload.source.imported_source, imported);
  assert.equal(payload.source.import_revision_id, "rev_import");
  assert.equal(payload.source.input_sha256, imported.sha256);
  assert.equal(payload.revision.author, "human");
  assert.equal(payload.outputs.natural_zh, "编辑后的文字");
});

test("tags are normalized only at export", () => {
  const payload = JSON.parse(asJson({ ...emptyDraft(), tags: "a, b,  ,c" }, null));
  assert.deepEqual(payload.outputs.tags, ["a", "b", "c"]);
});

test("analysis is gated by file, idle phase, and model readiness", () => {
  assert.equal(canAnalyze(true, "idle", true), true);
  assert.equal(canAnalyze(true, "idle", false), false);
  assert.equal(canAnalyze(false, "idle", true), false);
  assert.equal(canAnalyze(true, "analyzing", true), false);
});

test("video target compiles observed joint motion without another analysis", () => {
  const video = { ...spec, technical: { ...spec.technical, camera_motion: "fixed camera", subject_action: "red changes to blue" } };
  const draft = adopt(video);
  assert.match(draft.videoPrompt, /red changes to blue/);
  const json = JSON.parse(asJson(draft, null));
  assert.equal(json.outputs.video_prompt, draft.videoPrompt);
  assert.equal(json.schema_version, "lvw.unified.export/1");
});

test("cancel wait cannot start overlapping inference", () => {
  assert.equal(canAnalyze(true, "cancelling", true), false);
});

test("adoption preserves locked values and never rewrites human or machine inputs", () => {
  const human = emptySpec("cinematic");
  human.text_zh = "人工描述";
  human.domains.user_evidence = [{ id: "e1", source_type: "user", source_ref: "notes", excerpt: "已确认的内容",
    verification: "user_supplied", permission_scope: "local" }];
  human.technical.camera_motion = "人工镜头设计";
  human.tags = ["one, tag"];
  human.locked_fields = ["mode", "text_zh", "domains.user_evidence", "technical.camera_motion", "tags", "editor.videoPrompt"];
  const editor = { ...adopt(human), videoPrompt: "独立人工视频稿" };
  const before = JSON.stringify({ human, editor, spec });
  const result = adoptWithLocks(human, editor, spec, adopt(spec));
  assert.equal(result.spec.mode, "cinematic");
  assert.equal(result.editor.naturalZh, "人工描述");
  assert.deepEqual(result.spec.domains.user_evidence, human.domains.user_evidence);
  assert.equal(result.spec.technical.camera_motion, "人工镜头设计");
  assert.equal(result.editor.videoPrompt, "独立人工视频稿");
  assert.deepEqual(specFor(result.editor, result.spec, result.spec.mode).tags, ["one, tag"]);
  assert.equal(result.editor.naturalEn, "blue cup");
  assert.deepEqual(result.spec.locked_fields, human.locked_fields);
  assert.equal(JSON.stringify({ human, editor, spec }), before);
  result.spec.domains.user_evidence[0].excerpt = "only new draft changes";
  assert.equal(human.domains.user_evidence[0].excerpt, "已确认的内容");
});

test("unknown locks fail closed; explicit unlocking permits adoption", () => {
  const base = emptySpec("realistic"); base.locked_fields = ["__proto__.value"];
  const before = JSON.stringify(base);
  assert.throws(() => adoptWithLocks(base, emptyDraft(), spec, adopt(spec)), /未采纳/);
  assert.equal(JSON.stringify(base), before);
  base.locked_fields = [];
  assert.equal(adoptWithLocks(base, emptyDraft(), spec, adopt(spec)).editor.naturalZh, "蓝色杯子");
  assert.equal(({} as any).value, undefined);
});

test("current structured manual specification is included in JSON without changing provenance", () => {
  const base = emptySpec("cinematic");
  base.domains.creative_intent = ["雨后空镜"];
  base.domains.unknowns = ["拍摄地点未知"];
  base.technical.beats = ["开场", "转场"];
  base.locked_fields = ["technical.beats"];
  const value = JSON.parse(asJson({ ...emptyDraft(), naturalZh: "人工文字" }, null, {}, base));
  assert.equal(value.source.type, "manual");
  assert.deepEqual(value.prompt_spec, specFor({ ...emptyDraft(), naturalZh: "人工文字" }, base, base.mode));
  assert.equal(value.revision.id, null);
});

test("manual evidence ID validation uses canonical Unicode length boundaries", () => {
  const current = emptySpec("realistic");
  current.domains.user_evidence = [{ id: "", source_type: "user", source_ref: "notes", excerpt: "keep me",
    verification: "user_supplied", permission_scope: "local" }];
  assert.match(manualSpecError(current)!, /第1条/);
  for (const id of ["a", "a".repeat(128), "🌧".repeat(128)]) {
    current.domains.user_evidence[0].id = id;
    assert.equal(manualSpecError(current), null);
  }
  for (const id of ["a".repeat(129), "🌧".repeat(129)]) {
    current.domains.user_evidence[0].id = id;
    assert.match(manualSpecError(current)!, /1–128/);
    assert.equal(current.domains.user_evidence[0].excerpt, "keep me");
  }
});

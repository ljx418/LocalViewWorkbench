import type { EditorFields, ModelRun, Mode, PromptSpec, SaveSource, SourceCapture } from "./types";

export interface Draft {
  naturalZh: string;
  naturalEn: string;
  imagePrompt: string;
  videoPrompt: string;
  negative: string;
  tags: string;
}

export const emptyDraft = (): Draft => ({ naturalZh: "", naturalEn: "", imagePrompt: "", videoPrompt: "", negative: "", tags: "" });

export function adopt(spec: PromptSpec): Draft {
  return {
    naturalZh: spec.text_zh,
    naturalEn: spec.text_en,
    imagePrompt: spec.text_en,
    videoPrompt: [spec.text_en, spec.technical?.camera_motion, spec.technical?.subject_action].filter(Boolean).join("\n"),
    negative: spec.negative,
    tags: spec.tags.join(", "),
  };
}

// The complete but empty specification of a manual draft.  The required
// fields are present and they are empty: nothing is invented and no
// observation, no inference and no evidence is faked.
export function emptySpec(mode: Mode): PromptSpec {
  return {
    schema_version: "lvw.prompt/1",
    mode,
    domains: { observation: [], inference: [], user_evidence: [], creative_intent: [], unknowns: [] },
    technical: {
      duration_seconds: null, aspect_ratio: "", fps_intent: null, camera_motion: "",
      subject_action: "", lighting: "", composition: "", style_notes: "", beats: [],
    },
    locked_fields: [],
    text_zh: "", text_en: "", tags: [], negative: "",
    template_id: "lvw-r1a-image", template_version: "1.0.0",
  };
}

// The canonical specification of the current draft.  The common text
// follows the editor fields, the mode of the DOCUMENT is kept and the
// technical block, the locked fields and the evidence domain of the
// base are preserved as they are.
//
// The TAGS are the one exception: a machine tag may itself carry a
// comma, so the array of the base is kept when the displayed tag text
// is untouched.  A genuine edit of the tag text keeps the existing
// separation semantics and the original text stays verbatim in the
// editor.
export function specFor(draft: Draft, base: PromptSpec | null, mode: Mode): PromptSpec {
  const template = base ?? emptySpec(mode);
  const tags = draft.tags === template.tags.join(", ")
    ? [...template.tags]
    : draft.tags.split(",").map((value) => value.trim()).filter(Boolean);
  return {
    ...template,
    mode: template.mode ?? mode,
    domains: template.domains,
    technical: template.technical,
    locked_fields: template.locked_fields,
    text_zh: draft.naturalZh,
    text_en: draft.naturalEn,
    negative: draft.negative,
    tags,
    template_id: template.template_id,
    template_version: template.template_version,
  };
}

// Only these literal keys are interpreted. Old/foreign keys stay in the
// document, but fail closed when an adoption cannot honour them.
export const specLockFields = ["mode", "text_zh", "text_en", "negative", "tags",
  "domains.observation", "domains.inference", "domains.user_evidence", "domains.creative_intent", "domains.unknowns",
  "technical.duration_seconds", "technical.aspect_ratio", "technical.fps_intent", "technical.camera_motion",
  "technical.subject_action", "technical.lighting", "technical.composition", "technical.style_notes", "technical.beats",
  "editor.imagePrompt", "editor.videoPrompt", "editor.tags"] as const;

export const specLockLabels: Record<typeof specLockFields[number], string> = {
  mode: "表达模式", text_zh: "中文描述", text_en: "英文描述", negative: "负向提示", tags: "标签内容",
  "domains.observation": "观察", "domains.inference": "推断", "domains.user_evidence": "用户依据", "domains.creative_intent": "创作意图", "domains.unknowns": "未知",
  "technical.duration_seconds": "时长意图", "technical.aspect_ratio": "画幅", "technical.fps_intent": "帧率意图", "technical.camera_motion": "镜头变化", "technical.subject_action": "主体动作",
  "technical.lighting": "光线", "technical.composition": "构图", "technical.style_notes": "风格", "technical.beats": "节拍",
  "editor.imagePrompt": "独立图片提示词", "editor.videoPrompt": "独立视频提示词", "editor.tags": "标签原文",
};

// Canonical minLength/maxLength count Unicode characters, not UTF-16 units.
// Validate the new form at its submission boundaries; historical API DTOs
// and immutable revisions retain their existing compatibility rules.
export function manualSpecError(spec: PromptSpec): string | null {
  const index = spec.domains.user_evidence.findIndex(item => {
    const length = Array.from(item.id).length;
    return length < 1 || length > 128;
  });
  return index < 0 ? null : `第${index + 1}条用户依据的编号需要1–128个字符。请先修正编号；草稿仍保留，也可导出TXT。`;
}

export function adoptionMessage(retained: string[]): string {
  return retained.length
    ? "采纳完成，保留了锁定字段的人工值：" + retained.map(key => specLockLabels[key as keyof typeof specLockLabels] ?? key).join("、") + "。来源原稿未修改。"
    : "已显式采纳本次建议。来源原稿未修改。";
}

export function adoptWithLocks(current: PromptSpec, editor: EditorFields,
                               suggestion: PromptSpec, incoming: EditorFields) {
  const unknown = current.locked_fields.filter(key => !(specLockFields as readonly string[]).includes(key));
  if (unknown.length) throw new Error("存在不能解释的旧锁定字段，未采纳建议。请先在人工规格中确认并解除：" + unknown.join("、"));
  // A fresh editable copy, never the machine source or the saved snapshot.
  const spec: PromptSpec = structuredClone(suggestion);
  const next = { ...incoming };
  const locked = new Set(current.locked_fields);
  for (const key of ["mode", "text_zh", "text_en", "negative", "tags"] as const) {
    if (locked.has(key)) Object.assign(spec, { [key]: structuredClone(current[key]) });
  }
  for (const key of ["observation", "inference", "user_evidence", "creative_intent", "unknowns"] as const) {
    if (locked.has("domains." + key)) Object.assign(spec.domains, { [key]: structuredClone(current.domains[key]) });
  }
  for (const key of ["duration_seconds", "aspect_ratio", "fps_intent", "camera_motion", "subject_action",
    "lighting", "composition", "style_notes", "beats"] as const) {
    if (locked.has("technical." + key)) Object.assign(spec.technical, { [key]: structuredClone(current.technical[key]) });
  }
  if (locked.has("text_zh")) next.naturalZh = editor.naturalZh;
  if (locked.has("text_en")) next.naturalEn = editor.naturalEn;
  if (locked.has("negative")) next.negative = editor.negative;
  if (locked.has("tags") || locked.has("editor.tags")) { next.tags = editor.tags; spec.tags = [...current.tags]; }
  if (locked.has("editor.imagePrompt")) next.imagePrompt = editor.imagePrompt;
  if (locked.has("editor.videoPrompt")) next.videoPrompt = editor.videoPrompt;
  spec.locked_fields = [...current.locked_fields];
  return { spec, editor: next, retained: [...locked] };
}

export function asText(draft: Draft): string {
  return [
    `中文提示词\n${draft.naturalZh}`,
    `English prompt\n${draft.naturalEn}`,
    `图像生成提示词\n${draft.imagePrompt}`,
    `视频生成提示词\n${draft.videoPrompt}`,
    `负向提示词\n${draft.negative}`,
    `标签\n${draft.tags}`,
  ].join("\n\n");
}

// The metadata of an exported draft: the identity of the saved revision
// when the draft IS the saved one, and null when it is not.  The origin
// of the document is always the truth of its own content.
export interface ExportMeta {
  importedSource?: import("./types").SourceCapture["imported_source"];
  revisionId?: string | null;
  revisionAuthor?: "human" | "model_adopted" | "imported" | null;
  revisionCreatedAt?: string | null;
  originModelRunId?: string | null;
  savedAt?: string | null;
}

export function asJson(draft: Draft, run: ModelRun | null, meta?: ExportMeta,
                       base?: PromptSpec | null): string {
  const outputs: Record<string, unknown> = {
    natural_zh: draft.naturalZh,
    natural_en: draft.naturalEn,
    image_prompt: draft.imagePrompt,
    video_prompt: draft.videoPrompt,
    negative: draft.negative,
    tags: draft.tags.split(",").map((value) => value.trim()).filter(Boolean),
  };
  const payload: Record<string, unknown> = {
    schema_version: "lvw.unified.export/1",
    source: run ? { type: "model_adopted", model_run_id: run.id, job_id: run.job_id,
      input_sha256: run.input_sha256, frames: run.frames ?? [], model_tag: run.model_tag } : { type: "manual" },
    outputs,
  };
  if (meta?.importedSource) {
    // Lineage and current authorship are separate. An edited descendant is
    // human, but its imported ancestor remains identified and exportable.
    payload.source = { type: "imported", import_revision_id: meta.importedSource.import_revision_id,
      input_sha256: meta.importedSource.sha256, imported_source: meta.importedSource };
  }
  if (meta) {
    // A saved document keeps the original text of the tags and it tells
    // the current revision apart from the original model source.  An
    // unsaved or restored draft carries null and never the identity of
    // the saved head.
    // The STRUCTURED tags come from the ACTIVE canonical base when the
    // displayed tag text is untouched, exactly like specFor and the
    // server do: a machine tag may itself carry a comma and it is not
    // split again.  The legacy call without a base keeps the old
    // separation.
    if (base && draft.tags === base.tags.join(", ")) outputs.tags = [...base.tags];
    outputs.tags_text = draft.tags;
    payload.revision = {
      id: meta.revisionId ?? null,
      author: meta.revisionAuthor ?? null,
      created_at: meta.revisionCreatedAt ?? null,
    };
    payload.origin = {
      model_run_id: meta.originModelRunId ?? null,
      saved_at: meta.savedAt ?? null,
    };
    if (base) payload.prompt_spec = specFor(draft, base, base.mode);
  }
  return JSON.stringify(payload, null, 2);
}

export function hasContent(draft: Draft): boolean {
  return Object.values(draft).some((value) => value.trim().length > 0);
}

export function canAnalyze(hasFile: boolean, phase: string, modelReady: boolean): boolean {
  return hasFile && modelReady && !["uploading", "analyzing", "cancelling"].includes(phase);
}

// The editor fields of a specification.  This is the mirror of the
// `derive_editor` helper of the backend: the image prompt, the video
// prompt and the original text of the tags are derived once and they
// are never mistaken for a visual fact.
export function editorOf(spec: PromptSpec): EditorFields {
  return {
    naturalZh: spec.text_zh,
    naturalEn: spec.text_en,
    imagePrompt: spec.text_en,
    videoPrompt: [spec.text_en, spec.technical?.camera_motion, spec.technical?.subject_action].filter(Boolean).join("\n"),
    negative: spec.negative,
    tags: spec.tags.join(", "),
  };
}

// The body of a workbench save.
export interface WorkbenchRequest {
  title: string;
  media_ref_id: string | null;
  spec: PromptSpec;
  editor: EditorFields;
  source: SaveSource;
  // The EXPLICIT historical selection.  It is absent when there is no
  // selection and it participates in the identity of the operation only
  // when it is present.
  restore_from_revision_id?: string;
}

function stable(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(stable);
  if (value && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>)
      .sort(([left], [right]) => (left < right ? -1 : left > right ? 1 : 0));
    return Object.fromEntries(entries.map(([key, item]) => [key, stable(item)]));
  }
  return value;
}

// The identity of one save operation: its target document and its
// ORIGINAL request.  An unchanged retry of an ambiguous operation has
// the same identity and it may replay it; a changed draft or a changed
// target is another operation.
export function operationFingerprint(request: WorkbenchRequest, target: string | null): string {
  return JSON.stringify({ target, request: stable(request) });
}


// The intent of the source of the active draft.
//
// The intent has an identity of its own, so that a new explicit
// intent is never confused with the ordinary typing that follows an
// earlier one, and so that the answer of an earlier save never
// replaces a newer explicit choice.
export interface SourceIntent {
  id: number;
  kind: "manual" | "model_adopted";
  model_run_id: string | null;
  origin_revision_id: string | null;
}

// The trusted capture of a LIVE run, before it is saved.
//
// It carries the run that the user adopted and no origin: the origin of
// an adoption exists only when the server has stored it.
export function liveCapture(run: ModelRun | null): SourceCapture {
  return { origin_revision_id: null, model_run: run, job: null, snapshot_sha256: null };
}

export function manualIntent(id: number): SourceIntent {
  return { id, kind: "manual", model_run_id: null, origin_revision_id: null };
}

export function adoptionIntent(id: number, modelRunId: string | null): SourceIntent {
  return { id, kind: "model_adopted", model_run_id: modelRunId, origin_revision_id: null };
}

// The intent of a restored historical version: it carries the origin
// that the capture of that version really holds.
export function restoredIntent(id: number, capture: SourceCapture): SourceIntent {
  const runId = capture.model_run?.id ?? null;
  if (!runId) return manualIntent(id);
  return { id, kind: "model_adopted", model_run_id: runId,
    origin_revision_id: capture.origin_revision_id ?? null };
}

// The source that a save sends.
export function requestSource(intent: SourceIntent): SaveSource {
  return { kind: intent.kind, model_run_id: intent.model_run_id,
    origin_revision_id: intent.origin_revision_id };
}

export interface SaveOutcome {
  intent: SourceIntent;
  dirty: boolean;
}

// The state that a successful save leaves behind.
//
// The origin is the ACTUAL origin that the server returned and it is
// never invented.  A newer explicit intent is never replaced by the
// answer of an earlier save, not even when it adopts the same run
// again.  A manual source stays manual.  The text that the user typed
// while the save was in flight keeps the draft dirty.
export function applySaveOutcome(current: SourceIntent, used: SourceIntent,
                                 saved: SourceCapture, editedDuringSave: boolean): SaveOutcome {
  if (current.id !== used.id) return { intent: current, dirty: editedDuringSave };
  if (used.kind !== "model_adopted") return { intent: current, dirty: editedDuringSave };
  return {
    intent: {
      ...used,
      model_run_id: saved.model_run?.id ?? used.model_run_id,
      origin_revision_id: saved.origin_revision_id ?? null,
    },
    dirty: editedDuringSave,
  };
}

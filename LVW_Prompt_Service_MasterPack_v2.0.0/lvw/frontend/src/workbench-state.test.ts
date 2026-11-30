import assert from "node:assert/strict";
import test from "node:test";
import { adoptionIntent, emptyDraft, manualIntent, restoredIntent, type SourceIntent } from "./domain";
import { analysisBusy, canStartAnalysis, canSwitchDocument, currentCopyContext, documentPending, emptyActiveContext, historyBinding, historyBindingIsLive, isAdoptedNow, mergeSaveOutcome, provenanceOf, type ActiveContext } from "./workbench-state";
import type { ModelRun, PromptSpec, SourceCapture, WorkbenchDocument } from "./types";

const spec: PromptSpec = {
  schema_version: "lvw.prompt/1", mode: "realistic",
  domains: { observation: [], inference: [], user_evidence: [], creative_intent: [], unknowns: [] },
  technical: { duration_seconds: null, aspect_ratio: "", fps_intent: null, camera_motion: "",
    subject_action: "", lighting: "", composition: "", style_notes: "", beats: [] },
  locked_fields: [], text_zh: "中文", text_en: "english", tags: [], negative: "",
  template_id: "lvw-r1a-image", template_version: "1.0.0",
};

function run(id: string): ModelRun {
  return { id, job_id: `job_${id}`, status: "succeeded", raw_response: "{}",
    parsed_spec: spec, error_code: null, input_sha256: "a".repeat(64),
    model_tag: "gemma4:26b", attempt_id: "att_1" };
}

function captureOf(id: string, origin: string | null): SourceCapture {
  return { origin_revision_id: origin, model_run: run(id), job: null, snapshot_sha256: null };
}

function documentOf(id: string, revision: string, source: SourceCapture,
                     editor = { naturalZh: "中文", naturalEn: "english", imagePrompt: "image",
                       videoPrompt: "video", negative: "negative", tags: "tag" },
                     text = spec): WorkbenchDocument {
  return {
    schema_version: "lvw.workbench/1",
    shot: { id, title: "文稿", media_ref_id: null, spec: text, etag: `"workbench:${"b".repeat(64)}"`,
      head_revision_id: revision },
    revision: { id: revision, shot_id: id, parent_id: null, author: "human",
      spec_snapshot: text, content_sha256: "c".repeat(64), created_at: "2026-11-24T00:00:00+00:00",
      source_run_id: null },
    editor, source, etag: `"workbench:${"b".repeat(64)}"`,
    created_at: "2026-11-24T00:00:00+00:00", updated_at: "2026-11-24T00:00:00+00:00",
  };
}

function contextOf(overrides: Partial<ActiveContext> = {}): ActiveContext {
  return { ...emptyActiveContext("realistic", emptyDraft(), manualIntent(1)), ...overrides };
}

test("a delayed save advances the baseline and keeps the newer draft as a unit", () => {
  // The draft of the user moved on while the save was in flight: a
  // history selection with another mode and another specification.
  const used: SourceIntent = manualIntent(1);
  const selected: SourceIntent = restoredIntent(2, captureOf("run_b", "rev_base"));
  const newer: ActiveContext = contextOf({
    spec: { ...spec, mode: "documentary", locked_fields: ["text_zh"] },
    title: "另一个标题",
    mediaRefId: "med_other",
    capture: captureOf("run_b", "rev_base"),
    intent: selected,
    restoreSelection: "rev_selected",
  });
  const saved = documentOf("shot_1", "rev_saved", captureOf("run_a", "rev_old"));
  const merged = mergeSaveOutcome(newer, used, saved, true);
  // The safe baseline advanced.
  assert.equal(merged.shotId, "shot_1");
  assert.equal(merged.etag, saved.etag);
  assert.equal(merged.revisionId, "rev_saved");
  // The full draft state of the newer explicit choice is untouched.
  assert.equal(merged.spec, newer.spec);
  assert.equal(merged.title, "另一个标题");
  assert.equal(merged.mediaRefId, "med_other");
  assert.equal(merged.capture, newer.capture);
  assert.equal(merged.intent.id, 2);
  assert.equal(merged.restoreSelection, "rev_selected");
});

test("a save of the draft that is still the saved one advances its baseline", () => {
  const used: SourceIntent = adoptionIntent(4, "run_a");
  const current = contextOf({ intent: used, capture: captureOf("run_a", null) });
  const saved = documentOf("shot_1", "rev_saved", captureOf("run_a", "rev_base"));
  const merged = mergeSaveOutcome(current, used, saved, false);
  assert.equal(merged.revisionId, "rev_saved");
  assert.equal(merged.spec, saved.shot.spec);
  // The origin of the adoption is the ACTUAL origin of the server.
  assert.equal(merged.intent.kind, "model_adopted");
  assert.equal(merged.intent.model_run_id, "run_a");
  assert.equal(merged.intent.origin_revision_id, "rev_base");
  // The capture of the merged context is the one of the server and it is
  // not null: the origin of the adoption is its own.
  const capture = merged.capture;
  assert.ok(capture !== null);
  assert.equal(capture.origin_revision_id, "rev_base");
});

test("the export reads the capture of the ACTIVE draft and never a saved head", () => {
  const active = contextOf({ capture: captureOf("run_b", "rev_base") });
  const { run: exported, modelRunId } = provenanceOf(active);
  assert.equal(exported?.id, "run_b");
  assert.equal(modelRunId, "run_b");
  // A manual draft has no model origin at all.
  const manual = contextOf();
  assert.equal(provenanceOf(manual).run, null);
  assert.equal(provenanceOf(manual).modelRunId, null);
});

test("the header names an adoption only for the run that is ready now", () => {
  const adopted = contextOf({ intent: adoptionIntent(5, "run_a"), capture: captureOf("run_a", null) });
  assert.equal(isAdoptedNow(adopted, run("run_a")), true);
  // A NEW ready suggestion that was not adopted is never labelled as
  // adopted, even when an earlier run was adopted.
  assert.equal(isAdoptedNow(adopted, run("run_b")), false);
  // A manual draft is never labelled as adopted.
  assert.equal(isAdoptedNow(contextOf(), run("run_a")), false);
  assert.equal(isAdoptedNow(adopted, null), false);
});

test("the semantic operations of the document are serialized", () => {
  // The analysis owns the page while it uploads, runs or cancels.
  assert.equal(analysisBusy("uploading"), true);
  assert.equal(analysisBusy("analyzing"), true);
  assert.equal(analysisBusy("cancelling"), true);
  assert.equal(analysisBusy("ready"), false);
  // A pending load or save owns the document.
  assert.equal(documentPending("loading"), true);
  assert.equal(documentPending("saving"), true);
  assert.equal(documentPending("saved"), false);
  // The switching is refused while the analysis or a pending operation
  // owns the page.
  assert.equal(canSwitchDocument("idle", "idle"), true);
  assert.equal(canSwitchDocument("analyzing", "idle"), false);
  assert.equal(canSwitchDocument("cancelling", "idle"), false);
  assert.equal(canSwitchDocument("idle", "loading"), false);
  assert.equal(canSwitchDocument("idle", "saving"), false);
  // A new analysis may not start while a document is loading or saving, and the
  // ordinary text editing stays usable in every case.
  assert.equal(canStartAnalysis("loading"), false);
  assert.equal(canStartAnalysis("saving"), false);
  assert.equal(canStartAnalysis("idle"), true);
  assert.equal(canStartAnalysis("saved"), true);
  assert.equal(canStartAnalysis("error"), true);
});


test("a copied NEW document derives its intent from the trusted capture", () => {
  // The destination identity decides the source intent: a new document
  // may not inherit the continuation intent of a PUT.
  const opened = contextOf({ intent: manualIntent(1), capture: captureOf("run_a", "rev_base") });
  const copied = currentCopyContext(opened, 2);
  assert.equal(copied.shotId, null);
  assert.equal(copied.etag, null);
  assert.equal(copied.revisionId, null);
  assert.equal(copied.restoreSelection, null);
  // The intent is a fresh EXPLICIT model one and it names the run and
  // the origin of the trusted capture.
  assert.equal(copied.intent.id, 2);
  assert.equal(copied.intent.kind, "model_adopted");
  assert.equal(copied.intent.model_run_id, "run_a");
  assert.equal(copied.intent.origin_revision_id, "rev_base");
  // The content of the draft is preserved as it is.
  assert.equal(copied.capture, opened.capture);
  assert.equal(copied.editor, opened.editor);
  assert.equal(copied.spec, opened.spec);
  assert.equal(copied.title, opened.title);
  assert.equal(copied.mediaRefId, opened.mediaRefId);

  // A source-less manual history stays source-less.
  const manual = contextOf({ intent: manualIntent(1), capture: { origin_revision_id: null,
    model_run: null, job: null, snapshot_sha256: null } });
  const copiedManual = currentCopyContext(manual, 3);
  assert.equal(copiedManual.intent.kind, "manual");
  assert.equal(copiedManual.intent.model_run_id, null);
  assert.equal(copiedManual.intent.origin_revision_id, null);
});

test("a history request publishes only while its binding is live", () => {
  // The binding of the page of the document A.
  const pageA = historyBinding("shot_a", 4, 1);
  // The page of the document B starts later: it owns the history.
  const pageB = historyBinding("shot_b", 5, 2);
  assert.equal(historyBindingIsLive(pageB, pageB), true);
  // The late page of A is NOT the live one any more.
  assert.equal(historyBindingIsLive(pageB, pageA), false);
  // A page of the SAME target but of an older generation is not live.
  assert.equal(historyBindingIsLive(pageB, historyBinding("shot_b", 4, 2)), false);
  // A page of the SAME target and generation but an older token is not
  // live either.
  assert.equal(historyBindingIsLive(pageB, historyBinding("shot_b", 5, 1)), false);
  assert.equal(historyBindingIsLive(null, pageB), false);
  assert.equal(historyBindingIsLive(pageB, null), false);
});

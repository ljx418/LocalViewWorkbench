// The context of the ACTIVE document.
//
// It is the single owner of the six editor fields, of the whole base
// specification and of its mode, of the trusted capture of the selected
// source, of the source intent and of the optional historical
// selection.  The saved document is only the confirmed baseline and its
// metadata: it never takes the place of the active context and it
// never wins over a newer explicit choice of the user.
//
// The rules that this module keeps:
//
// * a DELAYED answer of a save advances only the safe baseline of the
//   document, its token and its revision.  The full draft state of a
//   newer explicit choice, the editor, the specification, the mode, the
//   title, the media, the trusted capture, the intent and the historical
//   selection, stays as a unit;
// * the export reads the trusted capture of the ACTIVE draft and never
//   the capture of a saved head that is not the active source;
// * the header names an adoption only for the run that is ready NOW and
//   for the explicit intent that adopted it;
// * the semantic operations of the document, the opening, the new
//   document and the selection of a history, and the analysis, are
//   serialized: the disabled controls and their handlers agree.
import { applySaveOutcome, type SourceIntent } from "./domain";
import type { EditorFields, Mode, ModelRun, PromptSpec, SourceCapture, WorkbenchDocument } from "./types";
export type Phase = "idle" | "uploading" | "analyzing" | "ready" | "failed" | "cancelling";
export type SaveState = "idle" | "loading" | "saving" | "saved" | "conflict" | "error";

export interface ActiveContext {
  /** the identity of the document of the workbench, or null for a new one */
  shotId: string | null;
  /** the edit token of the saved baseline */
  etag: string | null;
  title: string;
  /** the whole base specification of the document */
  spec: PromptSpec | null;
  /** the six independent editor fields */
  editor: EditorFields;
  /** the attached media */
  mediaRefId: string | null;
  /** the mode of the document */
  mode: Mode;
  /** the revision of the saved baseline */
  revisionId: string | null;
  /** the TRUSTED capture of the selected source of the active draft */
  capture: SourceCapture | null;
  /** the identity and the request of the explicit source intent */
  intent: SourceIntent;
  /** the explicit historical selection, or null */
  restoreSelection: string | null;
}

export function emptyActiveContext(mode: Mode, editor: EditorFields, intent: SourceIntent): ActiveContext {
  return {
    shotId: null, etag: null, title: "", spec: null, editor, mediaRefId: null, mode,
    revisionId: null, capture: null, intent, restoreSelection: null,
  };
}

// The merge of a successful save.
//
// The safe baseline advances always: the identity of the document, its
// token and its revision are the truth of the server.  Everything that
// belongs to the DRAFT advances only when the draft is still the one
// that was saved: a newer explicit choice of the user, a history
// selection or an adoption, keeps its own editor, specification, mode,
// title, media, trusted capture, intent and historical selection.
export function mergeSaveOutcome(context: ActiveContext, used: SourceIntent,
                                 saved: WorkbenchDocument, edited: boolean): ActiveContext {
  const outcome = applySaveOutcome(context.intent, used, saved.source, edited);
  const sameIntent = context.intent.id === used.id;
  return {
    ...context,
    shotId: saved.shot.id,
    etag: saved.etag,
    revisionId: saved.revision.id,
    spec: sameIntent && !edited ? saved.shot.spec : context.spec,
    capture: sameIntent ? saved.source : context.capture,
    intent: outcome.intent,
    restoreSelection: sameIntent ? null : context.restoreSelection,
  };
}

// The trusted provenance of the ACTIVE draft: the run of its capture
// and the identity of the same run.  The export uses both and they can
// never disagree.
export function provenanceOf(context: ActiveContext): { run: ModelRun | null; modelRunId: string | null } {
  const run = context.capture?.model_run ?? null;
  return { run, modelRunId: run?.id ?? null };
}

// The header names an adoption only for the run that is ready now and
// for the explicit intent that adopted it.  A prior adoption of another
// run never marks a new suggestion as adopted.
export function isAdoptedNow(context: ActiveContext, run: ModelRun | null): boolean {
  if (!run) return false;
  return context.intent.kind === "model_adopted" && context.intent.model_run_id === run.id;
}

// The analysis owns the phase of the page: a document may not be
// switched while it is uploading, running or cancelling.
export function analysisBusy(phase: Phase): boolean {
  return phase === "uploading" || phase === "analyzing" || phase === "cancelling";
}

// A load or a save of the document owns the document: it may not be
// switched while one of them is pending.
export function documentPending(saveState: SaveState): boolean {
  return saveState === "loading" || saveState === "saving";
}

// The switching of the document is allowed only when neither the
// analysis nor a pending load or save owns the page.
export function canSwitchDocument(phase: Phase, saveState: SaveState): boolean {
  return !analysisBusy(phase) && !documentPending(saveState);
}

// A new analysis may not start while a document is loading or saving: the
// ordinary text editing stays usable in every case.
export function canStartAnalysis(saveState: SaveState): boolean {
  return !documentPending(saveState);
}

// The conversion of the CURRENT draft into a NEW document.
//
// The destination identity decides the source intent: a new document may
// not inherit the continuation intent of a PUT.  The six editor strings,
// the whole specification and its mode, the title, the media and the
// TRUSTED CAPTURE are preserved, the destination, the token, the head and
// the pending operation are cleared, and the intent is derived from the
// capture: an explicit model intent when the capture names a run, and a
// manual intent otherwise.  A source-less manual history stays
// source-less.
export function currentCopyContext(context: ActiveContext, intentId: number): ActiveContext {
  const capture = context.capture;
  const intent: SourceIntent = capture && capture.model_run
    ? {
        id: intentId,
        kind: "model_adopted",
        model_run_id: capture.model_run.id,
        origin_revision_id: capture.origin_revision_id ?? null,
      }
    : { id: intentId, kind: "manual", model_run_id: null, origin_revision_id: null };
  return {
    ...context,
    shotId: null,
    etag: null,
    revisionId: null,
    intent,
    // A source-less imported document still has immutable provenance.
    // Name its server snapshot when copying; never send the capture itself.
    restoreSelection: capture?.imported_source ? context.restoreSelection ?? context.revisionId : null,
  };
}

// The binding of a history request.
//
// A history request binds its TARGET document and its context generation
// together, and it publishes only while that binding still belongs to the
// live document and history owner.  A late page of an old target can never
// append under a newer document, retarget its history or replace its
// draft.
export interface HistoryBinding {
  target: string;
  generation: number;
  token: number;
}

export function historyBinding(target: string, generation: number, token: number): HistoryBinding {
  return { target, generation, token };
}

// Is the binding of a finished request still the live one?
export function historyBindingIsLive(binding: HistoryBinding | null, live: HistoryBinding | null): boolean {
  if (!binding || !live) return false;
  return binding.target === live.target && binding.generation === live.generation
    && binding.token === live.token;
}

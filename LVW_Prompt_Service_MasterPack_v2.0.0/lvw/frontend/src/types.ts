export type Mode = "documentary" | "realistic" | "scifi" | "science" | "cinematic" | "stylized";
export type ContentProfile = "standard" | "faithful" | "adult-art" | "medical";

export interface MediaRef {
  id: string;
  sha256: string;
  display_name: string;
  bytes: number;
  width: number;
  height: number;
  kind: "image" | "video";
  duration_seconds: number | null;
}

export interface Job {
  id: string;
  status: "queued" | "preparing" | "running" | "partial" | "succeeded" | "failed" | "cancelling" | "cancelled" | "interrupted";
  resource_state: string;
  result_ref: string | null;
  error_code: string | null;
  progress_done?: number;
  progress_total?: number;
}

export interface FrameRef {
  index: number; source_pts: number | null; time_base_num: number | null; time_base_den: number | null;
  target_seconds: number; time_basis: "sample_target" | "decoded_pts"; sha256: string;
}

export interface Evidence {
  id: string;
  source_type: "user" | "navia" | "media" | "reference";
  source_ref: string;
  excerpt: string;
  verification: "unverified" | "user_supplied";
  permission_scope: string;
}

export interface Technical {
  duration_seconds: number | null;
  aspect_ratio: string;
  fps_intent: number | null;
  camera_motion: string;
  subject_action: string;
  lighting: string;
  composition: string;
  style_notes: string;
  beats: string[];
}

// The canonical specification, complete: the technical block, the locked
// fields and the evidence domain are part of it and they are never
// dropped to fit an older shape.
export interface PromptSpec {
  schema_version: "lvw.prompt/1";
  mode: Mode;
  domains: {
    observation: string[];
    inference: string[];
    user_evidence: Evidence[];
    creative_intent: string[];
    unknowns: string[];
  };
  technical: Technical;
  locked_fields: string[];
  text_zh: string;
  text_en: string;
  tags: string[];
  negative: string;
  template_id: string;
  template_version: string;
}

export interface ModelRun {
  id: string;
  job_id: string;
  status: string;
  raw_response: string;
  parsed_spec: PromptSpec | null;
  error_code: string | null;
  input_sha256?: string;
  frames?: FrameRef[];
  model_tag?: string;
  attempt_id?: string;
  model_digest?: string | null;
  template_sha256?: string;
  config_sha256?: string;
}

export interface ApiEnvelope<T> {
  data: T;
  request_id: string;
  schema_version: string;
}

export interface Readiness {
  ready: boolean;
  model: string;
  reason: string | null;
  loaded: boolean;
}

export interface RuntimeStatus {
  protocol: "lvw.runtime/1";
  lvw: { state: "ready" };
  ollama: {
    state: "stopped" | "starting" | "ready" | "external" | "error";
    reachable: boolean;
    model: string;
    /** The model is registered on the service. Not the admission.
     *  Absent in an older backend: the fact is then unknown. */
    model_registered?: boolean | null;
    model_ready: boolean;
    model_loaded: boolean;
    managed: boolean;
    pid: number | null;
    reason: string | null;
    /** The concrete cause of a closed admission, when there is one.
     *  Absent in an older backend: the fact is then unknown. */
    admission_reason?: string | null;
    last_error: string | null;
  };
  actions: { can_start: boolean; can_reset: boolean; can_stop: boolean };
}

export type ComfyRuntimeState =
  | "stopped" | "starting" | "ready" | "stopping" | "external" | "failed" | "unknown";

// The lifecycle of the local Comfy service. It is a service of this product
// only when it is managed; a reachable external service stays reachable and
// stays outside of this control.
export interface ComfyRuntimeStatus {
  protocol: "lvw.comfy-runtime/1";
  service: {
    state: ComfyRuntimeState;
    reachable: boolean;
    managed: boolean;
    pid: number | null;
    root_id: string | null;
    endpoint: string | null;
    reason: string | null;
    last_error: string | null;
  };
  actions: { can_start: boolean; can_stop: boolean; can_reset: boolean; reason: string | null };
}

export interface ResourceSample {
  values: { gpu_used_mib: number; gpu_free_mib: number; gpu_total_mib: number; available_ram_mib: number } | null;
  error: string | null;
}

export type EngineKind = "ollama" | "comfy";
export type EnginePreviewPhase = "queued" | "running" | "succeeded" | "failed" | "cancelled";
export type EngineExecutionState = "not_started" | "running" | "terminal" | "unknown";
export type EngineCleanupState = "not_started" | "pending" | "released" | "unknown";

export interface EngineWorkflowMeasurements {
  camera_label: string | null;
  pan_px_per_s: number | null;
  zoom_pct_per_s: number | null;
  source: "workflow_reported_global_motion_estimate";
  verified: false;
}

export interface EnginePreviewShot {
  index: number;
  description: string;
  video_prompt: string;
  positive_prompt: string;
  negative_prompt: string;
  camera: string;
  uncertainties: string[];
  start_seconds: number | null;
  end_seconds: number | null;
  source: string;
  // The visual language of the original workflow. They are unverified model
  // outputs; a missing or unusable value stays null.
  shot_size?: string | null;
  camera_move?: string | null;
  subject_motion?: string | null;
  lighting?: string | null;
  style?: string | null;
  // The readonly motion estimate that the workflow itself reported.
  workflow_measurements?: EngineWorkflowMeasurements;
  // False when the workflow marked this shot as a fallback and the answer
  // could not be structured. The text of the model is kept and no field was
  // written for it.
  structured?: boolean;
}

export interface EngineWorkflowReports {
  video_md: string | null;
  prompts: string | null;
  summary: string | null;
  source: {
    prompt_id: string | null;
    output_nodes: { video_md: string; prompts: string; summary: string };
  };
}

export interface EnginePreviewError {
  code: string;
  message: string;
  retryable: boolean;
  details: Record<string, unknown>;
}

export interface EnginePreview {
  id: string;
  media_id: string;
  media_sha256: string;
  input_copy_sha256: string | null;
  profile_id: string;
  model: string;
  workflow: "image" | "video";
  workflow_sha256: string;
  phase: EnginePreviewPhase;
  execution_state: EngineExecutionState;
  submission_state: "not_sent" | "identity_unconfirmed" | "identified" | "rejected" | "unknown";
  prompt_id: string | null;
  shots: EnginePreviewShot[];
  raw: string | null;
  warnings: string[];
  error: EnginePreviewError | null;
  cleanup_state: EngineCleanupState;
  output_state: "not_applicable" | "absent" | "verified" | "unconfirmed";
  keyframes: string[];
  /** The original reports of this exact prompt, published only with a
   *  successful and cleaned result. */
  workflow_reports?: EngineWorkflowReports | null;
  created_at: number;
  updated_at: number;
}

export interface EngineLocation {
  id: string;
  label: string;
  root: string;
  available: boolean;
}

export interface EngineConnection {
  root_id: string | null;
  endpoint: string;
  enabled: boolean;
  revision: number;
}

export interface EngineLocations {
  locations: EngineLocation[];
  current: EngineConnection;
  recommended_engine: EngineKind;
}

export interface EnginePreviewStatus {
  profile_id: string;
  model: string;
  model_logical_name: string;
  expected_model_sha256: string;
  actual_model_sha256: string | null;
  available: boolean;
  available_by_kind: Record<string, boolean>;
  effective_readiness: Record<string, boolean>;
  reason: string | null;
  message: string | null;
  required_nodes: string[];
  workflows: Record<string, string[]>;
  workflow_sha256: Record<string, string>;
  queue_busy: boolean | null;
  comfy_root_configured: boolean;
  comfy_root_resolved: string | null;
  endpoint: string;
  admission_blocked: boolean;
  admission_note: string | null;
  capability_note: string;
  // The separated states of the local service.
  connection: EngineConnection;
  connection_state: "enabled" | "disabled";
  recommended_engine: EngineKind;
  service_state: "online" | "offline" | "disabled" | "unknown";
  nodes_state: "complete" | "incomplete" | "unknown";
  model_state: "registered" | "not_registered" | "unknown";
  load_state: "on_demand" | "not_loaded" | "unknown";
  load_note: string;
  path_state: "configured" | "missing";
  state_source: string;
  model_relative_paths: string[];
  model_file_found: boolean | null;
}

export interface CleanupResult {
  operation_id: string;
  status: "released" | "noop" | "blocked" | "unknown";
  actions: string[];
  before: ResourceSample | null;
  after: ResourceSample | null;
  verified: boolean;
  reason: string | null;
  runtime: RuntimeStatus | null;
  runtime_error: string | null;
  inventory_observation: {
    state: "not_started" | "in_progress" | "complete" | "interrupted" | "failed";
    model_count: number | null;
  };
  listener_observation: {
    state: "not_observed" | "in_progress" | "absent" | "responding" | "indeterminate" | "interrupted";
    reason: string | null;
  };
  verification_scope: "original_service_exit_and_resource_bound";
}

export interface Shot {
  id: string;
  title: string;
  media_ref_id: string | null;
  spec: PromptSpec;
  etag: string;
  head_revision_id: string | null;
}

export interface Revision {
  id: string;
  shot_id: string;
  parent_id: string | null;
  author: "human" | "model_adopted" | "imported";
  spec_snapshot: PromptSpec;
  content_sha256: string;
  created_at: string;
  source_run_id: string | null;
}

// The six independent editor fields of the user.  The image prompt,
// the video prompt and the original text of the tags are not fields of
// the canonical PromptSpec and they are stored verbatim.
export interface EditorFields {
  naturalZh: string;
  naturalEn: string;
  imagePrompt: string;
  videoPrompt: string;
  negative: string;
  tags: string;
}

export interface SaveSource {
  kind: "manual" | "model_adopted";
  model_run_id: string | null;
  origin_revision_id: string | null;
}

export interface SourceCapture {
  imported_source?: {
    schema_version: "lvw.workbench.import/1";
    import_revision_id: string; v0_json: string; sha256: string;
    source_schema_version: "lvw.v0.result/1"; imported_at: string;
    trust: "legacy_declarations_not_reverified";
  } | null;
  engine_execution?: EngineExecution | null;
  origin_revision_id: string | null;
  model_run: ModelRun | null;
  job: Job | null;
  snapshot_sha256: string | null;
}

export interface WorkbenchDocument {
  schema_version: "lvw.workbench/1";
  shot: Shot;
  revision: Revision;
  editor: EditorFields;
  source: SourceCapture;
  etag: string;
  created_at: string;
  updated_at: string;
}

export interface WorkbenchDocumentPage {
  items: WorkbenchDocument[];
  next_cursor: string | null;
}

export interface WorkbenchSaveRequest {
  title: string;
  media_ref_id: string | null;
  spec: PromptSpec;
  editor: EditorFields;
  source: SaveSource;
  // The ADDITIVE optional historical selection of the compatible v2
  // overlay.  It names an immutable snapshot of the server and it is
  // OMITTED when there is no selection, so that a request without it
  // stays exactly a request of the first version.
  restore_from_revision_id?: string;
}


export interface EngineExecution {
  schema_version: "lvw.comfy-source/1";
  preview_id: string; prompt_id: string; profile_id: string;
  media_ref_id: string; media_sha256: string; input_copy_sha256: string;
  workflow_sha256: string; submitted_graph_sha256: string;
  generation_config: Record<string, unknown>;
  shots: Record<string, unknown>[]; workflow_reports: Record<string, unknown> | null;
  editor: EditorFields; time_basis: "analysis_copy_approximate";
  resource_scope: "request_execution_and_artifacts_not_model_residency";
  observation_status: "model_claims_unverified";
}
export interface ComfySourceReply {
  schema_version: "lvw.comfy-source/1";
  model_run: ModelRun; job: Job; engine_execution: EngineExecution;
}

export type CompileTarget = "natural" | "image" | "edit" | "motion";
export type CompileRendering = "natural" | "sd_tags" | "generic" | "qwen" | "h3";
export interface CompileResult { text: string; warnings: string[]; template_version: string; }

# R1 workbench correction 02 — consolidated independent findings

Root disposition: accept R1-WB-01 Fatal and R1-WB-02 through 08 Major from independent-review-01. Candidate 19c79628af3f9ff022c2b5ad5614aa94445dc1cc is CHANGES_REQUIRED, not human-ready. Original 24 PASS, initial failures and manual-only two-generation evidence remain valid only for their observed scope; no historical result is rewritten.

This is one same-R1 correction batch. Implement all eight related production defects together, then request one fresh candidate-bound CPU/frontend ACK. Do not send one fix at a time. No M1/V2, task/counter reset, dependency/framework change or public canonical contract change. Read root reports/r1-persistence/independent-review-01/{report.md,findings.json,receipt.json}, whose copies preserve original reviewer bytes.

## Source scope and roles

Same visible ClaudeCode is the sole implementation owner. Allowed existing workbench scope: main.py, storage.py, repositories.py, shots.py, revisions.py, workbench.py, workbench_models.py; frontend App/api/types/domain/styles and relevant frontend tests; test_workbench_save.py. New focused test source is allowed, but PP01–PP16 is READ ONLY. Extend the scope ONLY for START_LVW.cmd and launcher/README.md as required below, plus new implementation receipts. Generated dist only after separately bound type/test/build authorization. Preserve original canonical contracts/overlay/DDL, AGENTS/plans/gate files, provider/runtime/service/native/resource owners, dependencies and all protected WIP. If a necessary edit falls outside this list, report the concrete seam before editing it.

Source-only now: no candidate import, compile, collection, tests, DB open, build, browser/model/GPU or real file run until a fresh root ACK. First429 or approval refusal stops; no retry/wrapper/config/routing/takeover. Keep the same original Task/Run/window and cumulative budget.

## Frozen implementation resolutions

### 01. Actual supported entry must retain user data

Apply the minimal launcher-retention-addendum design; this paragraph approves that dependency's source scope. Existing exe/shortcut delegates to START_LVW.cmd, so do not rebuild the executable. Use a stable per-user LVW LocalAppData data root for SQLite AND controlled media; use a separate unique run-owned temporary root for disposable logs/scratch. Exiting must not recursively delete the stable root. No existing user-data scan/migration or guessed recovery from old temp dirs. Add explicit trusted launcher overrides for isolated stable/scratch acceptance, retaining default zero-command use. Fail closed on path conversion/creation errors. Keep ASCII batch contents/CRLF and correct quoting. Do not change model, Host/Origin, port ownership or build-reuse safety. Documentation must no longer claim SQLite is wholly deferred or tell users saved work disappears on refresh. Existing scratch cleanup must not erase references required by saved drafts.

### 02. Save metadata and provenance atomically

PUT must validate and persist submitted title/media/spec/editor/revision/head/snapshot/idempotency in ONE existing SQL unit of work. Validate referenced media before writes. The no-op decision must include metadata and editor, not only parsed spec. A changed title alone must survive reload. Current media must agree with captured model source. Manual edits on unchanged media retain their verified origin; a media replacement must not silently inherit a different media's facts/source. Reject inconsistent source/media before writes. A new explicit adoption can replace the active media/source while preserving all immutable previous revisions. Test failure rollback includes metadata and idempotency, not only head.

### 03. Bind request identity and make ambiguous retry recoverable

Validate mandatory PUT If-Match before any replay return. Bind the idempotency fingerprint to operation method/create-vs-update, target document and ORIGINAL request bytes/values (before effective-spec normalization). Same key on a different target or method is conflict, never another document's response. Identical original PUT replay may return its original snapshot after head advances, with the original required precondition supplied; do not require current-head equality before a valid replay. Normal non-replay still enforces CAS.

Keep a pending frontend operation key/fingerprint across an ambiguous network failure and unchanged retry; a changed draft or target creates a new operation. Do not replay stale content after editing. Separate canonical and internal workbench revision operation keys in the shared UNIQUE storage without changing the frozen public schema or breaking historical valid replay. Use disjoint, owner-controlled internal namespaces or collision-safe identities and explicit conflict handling; never let a caller's canonical key impersonate an internal adoption/human append. Explain backward handling of existing valid core rows. Do not conceal UNIQUE errors as successful replay.

### 04. Truthful live/stored capture

Treat missing resolver data (including (None,None)) as absent and consult a valid stored capture. A live source must bind succeeded/released Job, exact result_ref/run ID, non-null matching attempt, run/job/media identity and content hash; require the saved media reference rather than skipping checks for null. A supplied origin must exist, be model_adopted, match the run and belong to the target's valid lineage. Wrong/unknown/cross-document origin on an existing document is rejected without writes. Explicit offline reuse of a valid stored origin must work after real API restart. Preserve full original raw, parsed spec, run/job, hashes and provenance snapshot. A manual save cannot fabricate or reclassify machine-origin content.

When explicit 'save as new' copies a historical model-derived document, validate its old capture, create a NEW local adopted base for the new document, then its human edits as appropriate; returned origin must be in the new document, never a pointer masquerading as its local revision. Do not otherwise allow cross-document PUT adoption by origin ID. This is compatible workbench composition, not full durable Job/Run execution.

### 05. Document context separated from analysis context

Each active draft owns its full PromptSpec/mode/locks/technical/domains/template, selected/attached media and verified adoption context. Opening/New must clear or replace the previous document context and invalidate stale analysis applicability. A ready but unadopted suggestion cannot supply spec/media/source to a manual save. Explicit adoption atomically selects that suggestion's spec/media/source, taking precedence over the prior saved spec. Merely uploading/analyzing another file cannot change a saved document's attachment. Reopening/editing a non-default mode preserves that mode; global analysis controls do not silently rewrite it. Export reads the same active draft context. Keep existing API/runtime controls and RC hooks; fix UI state, not provider/service owners.

### 06. Protect newer edits, history and cancellation

Use document/request/edit generations so delayed save/open/history/analysis/cancel/result-fetch responses cannot overwrite newer local edits or a different document. A successful save of an earlier captured draft may update saved token/baseline, but must not erase text entered later or clear its dirty state. Restore needs an explicit discard decision when dirty; tab reload/close warns only when unsaved. Stale history from A cannot appear or apply under B. Re-check cancellation/context after every awaited result/cancel call before publishing state; keep explicit adoption as the only analysis-to-editor write. Avoid generic busy UI as a substitute for correct result scoping.

### 07. Complete usable history, restore and export

Store accessible immutable workbench snapshots for BOTH the actual model-adopted base and an immediately edited human descendant on the first save. Preserve their real author/parent/source and hashes. History labels expose a stable short version ID and useful source/current marker so the user can distinguish same-second versions; do not require API/index knowledge.

Explicit restore selects the complete historical editor/spec/title/media/origin as a draft and saves as a NEW revision of the current document, never rewrites old rows. Preserve the current target/CAS separately from selected historical content. Dirty/restored exports must not claim their changed contents are the saved head's exact ID/timestamp/author; export nullable unsaved revision metadata plus correct origin, and preserve tags_text even before first save. Preserve the legacy two-argument asJson behavior if required by original compatibility; the workbench UI can always pass truthful explicit draft metadata. Do not change canonical DTOs or silently introduce an incompatible export version.

For a fresh-browser stale-document GET, offer actual immutable history and explicit restore/save-as-new recovery without clearing the current unsaved draft. A message suggesting unavailable recovery is insufficient. Source-copy to new follows 04; do not invent local model runs.

### 08. Feature schema admission must fail closed before mutation

Validate complete frozen addon shape: tables/columns/types, PK/FK/UNIQUE/CHECK constraints, index definition, immutable trigger bodies and unique supported marker. Same names with missing/no-op semantics are incompatible. Use trusted frozen DDL/structural comparisons, not substrings that a same-named no-op trigger satisfies. No public DDL migration/version change is authorized here.

For an existing valid core DB with a malformed/partial feature, check admission before persistent PRAGMA/journal/schema/data changes. Wrong feature shape must leave existing data/schema/journal state intact; never 'repair' it silently. Fresh supported addon installation is transactional and rolls back an actual injected DDL failure. Fixtures must build the real frozen supported core with preexisting rows; a homemade empty core missing canonical constraints cannot prove compatibility. Unsupported versions and malformed full feature shapes remain 503/fail-closed.

## Focused verification design (SOURCE ONLY now)

Keep PP16 exactly. Expand the existing eight UW obligations rather than claiming the old24 cover the new paths. Add explicit assertions for all eight findings: title/media/raw/parsed/locks/mode persistence; two documents and wrong-route/cross-method replay; original replay after head advances and missing-token replay; SQL rollback including idempotency; valid stored explicit adoption after restart and invalid origin/job/attempt/media no-write; complete adopted-base history and restore; real malformed full schema and migration failure.

Prepare focused frontend tests plus actual built headless cases for two-document/context isolation, ready-unadopted vs explicit adoption, pending edits/history/save/open, cancelled late result, dirty discard/unload, ambiguous committed response loss retry and dirty export. Delay ORIGINAL real public responses where testing ordering; never replace required persistence with mock storage. Synthetic model/job/failure cases must be labelled fixtures, not inference. History assertions require the full original-ID set remains, not only equality of rows that happen to survive.

Actual supported Windows entry requires an isolated persistent/scratch root and two owned starts/shutdowns; no visible browser, private DB or permanent config. Preserve existing user data, and verify stable media and draft references after scratch cleanup. Root will bind exact paths/ports/Windows commands/PID-birth and tools before running. Do not build a new general Harness.

After corrected provenance and CPU/UI gates, plan at most ONE existing non-private dev-image actual inference/adoption/save/restart/offline-edit/export case under a fresh finite child and resource preflight. Zero extra inference for save/render/export; this is evidence for new composition, NOT reopening the closed RC GPU matrix. No model startup authorized yet.

Root will correct its own acceptance-case gaps (full historical-ID-set assertion, actual access-log stream, verified graceful API shutdown and bounded owned browser process accounting) before the affected UI run. Preserve Browser01 parameter failure and Browser02 real manual success as historical observations.

## Return and stop

Deliver one corrected source candidate based on 19c79628, explicit changed files, per-finding source/test mapping, unresolved risks, new receipts and test node inventory. No executable PASS claim from static work. Do not rebuild dist until root issues the candidate-bound execution packet. Protected report/workspace WIP, original 23bd8da, RC hooks, original9 contracts and current frozen overlay remain intact. Same original implementation task holds for correction; independent reviewer never implements these changes. Await a single fresh bounded CPU/frontend ACK, then read and report the complete batch before further source edits.

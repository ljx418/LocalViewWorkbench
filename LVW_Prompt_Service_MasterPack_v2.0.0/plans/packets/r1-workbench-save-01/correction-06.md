# Correction06 — bind successful adoption source into the active draft

Same R1 workbench objective and original review obligations UW05/UW07, not a new feature or Stage. GPU preflight currently reports744MiB free, so NO inference/model/browser/service/resource-reclaim action is authorized by this source task. Continue useful offline work without changing hardware thresholds.

Root independently traced exact candidate2d7595d3: adoptSuggestion sets context.source to model_adopted/run ID/origin null. A successful save patches shotId/etag/revisionId/spec but leaves that source unchanged. An ordinary subsequent text edit/save therefore resubmits origin null; WorkbenchService legitimately treats that as a NEW explicit adoption and creates a second adopted base before the human revision. This is not the intended direct human continuation of the already-saved adoption. Do not wait for a costly model call to rediscover this deterministic gap.

SOURCE ONLY scope: frontend App.tsx plus a small domain helper and its tests if useful; NEW receipts/report. No backend/test/launcher/contracts/provider/runtime/native/config/dependency/dist changes. Same implementation Task/Run/window/budget. No tests/import/build until fresh root ACK.

Required behavior:

- After a successful save of the active adoption, bind its actual server-returned origin revision to that same active source intent, or otherwise mark the next ordinary save as a manual continuation retaining the verified origin. Never invent an origin. Existing server raw Run/Job/spec remain unchanged.
- The next typed manual change must create ONE human revision whose parent is the saved head and whose origin is the original adopted base. It must not create a second model base unless the user explicitly adopts again.
- Preserve newer text/dirty state during delayed replies. Do not overwrite a newer explicit adoption or historical source choice with an earlier save's capture, including re-adopting the SAME run during that await. A dedicated source generation or immutable source-object identity can distinguish a new explicit intent from ordinary typing; comparing only run ID/field values cannot distinguish same-run re-adoption.
- Preserve the truthful adopted header/export provenance after save, and all ambiguous retry/request/document guards. A manual source stays manual. No additional inference for save/render/export.
- Add focused tests for successful same-source binding, typing while that save is pending, manual source/no-capture behavior, newer different-run adoption, SAME-run re-adoption, and historical origin replacement. Tests must exercise the helper actually called by the production save response path; do not test a disconnected replacement function.

Return one source candidate based on2d7595d3, exact changed paths/hashes and evidence mapping. Root will bind frontend types/units/build only; PP16/UW8 and actual native entry/manual context are reused only with explicit unaffected-owner proof, not called a fresh full run. Actual one-image composition still waits for a finite child/resource readiness, and the complete-path independent findings remain open.

Preflight deviation disposition: while recording the two bound resource queries you ran an extra GPU compute-app query. Do not run ANY further diagnostics to fill missing evidence. Record its exact already-run argv, exit/known cleanup, existing transcript/log reference and no-model/no-allocation scope in a NEW deviation receipt. An extra diagnostic tool process DID execute; do not describe that as zero process starts. Its output is excluded from readiness/idle-worker proof. Root will retain and classify this finite-scope deviation; the broader mother authorization is not permission to exceed a sealed child. Subsequent execution must be exact. This source task does not authorize another resource probe.

First429 or approval refusal STOP immediately; no retries/wrappers/config/routing/takeover or counter reset. Preserve protected WIP, all failures, native01 invocation failure, successful native02 facts and all prior receipts. No StagePASS, independent closure, human signoff, M1 or V2.

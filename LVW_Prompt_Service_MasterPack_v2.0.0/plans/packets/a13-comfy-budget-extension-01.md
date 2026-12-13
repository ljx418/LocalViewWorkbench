# A13 Comfy budget extension 01 — implementation packet

**Status:** frozen offline implementation scope, approved by the user. **No real run authorization is created.**

## Goal

Extend the existing program budget child contract so one bounded Comfy campaign can be bound to an exact candidate/sample/runtime scope and charged at the LVW production send point. Keep all cumulative allowances and per-child ceilings unchanged.

## Owners

- Sole implementation owner: ClaudeCode in the current main Orca workspace.
- Gate/review owner: Codex. Review is read-only after implementation.
- Do not start a model/service, access test media, modify execution-control, or change historical receipts.

## Allowed files

- `tools/local_program_authority.py`
- `tools/test_local_program_authority.py`
- `lvw/backend/app/config.py`
- `lvw/backend/app/main.py`
- `lvw/backend/app/engine_preview.py`
- one focused Comfy campaign test file under `lvw/tests/`
- this packet's implementation receipt under `reports/r0-route-reconciliation-01/a13-scheme-a-coordinator-01/budget-extension-01/`

No other production or acceptance files may be changed. Preserve all pre-existing modifications in these files; make a minimal patch on top of their current bytes.

## Frozen contract

The only new scope version is `lvw.comfy-campaign-scope/1`, nested in the existing child receipt and reserved/stored in the existing SQLite ledger. It must bind:

- `campaign_id`, `stage_id`, 40-hex `candidate_sha`, 64-hex frozen-source and sample-manifest digests;
- unique sample IDs, each bound to 64-hex original media digest and `image`/`video` kind;
- exact LVW Comfy profile ID, fixed model filename and digest, image/video workflow digests;
- configured loopback endpoint, exact runtime binding IDs/digests, cleanup owner;
- action cap equal to the number of sample IDs and equal to the existing reserved `model_calls` value.

No new allowance is introduced. A scoped child requires zero Comfy starts for the shared user-managed service. Reject extra/missing keys, invalid hashes, non-loopback endpoints, mismatched stage/cap, duplicate IDs, or missing runtime bindings. Bind the child receipt's scope to the ledger row by canonical JSON digest.

The LVW process may opt into a campaign receipt only through a process environment value/local startup setting; never through a client-supplied filesystem path. In campaign mode, the public preview request supplies only an opaque allowlisted sample ID. At `EnginePreviewService._execute`, after all preflight and queue checks and immediately before the existing `ComfyClient.submit(graph)` call, the budget callback validates the exact request context and atomically debits one action plus the unique sample ID in the existing ledger. A rejected debit must prevent `client.submit`. Timeouts, Comfy rejection, cancellation after attempted submit, and unknown outcomes remain charged. Reusing one sample ID fails closed.

Without campaign mode, existing user preview behavior and request DTO remain compatible. No arbitrary path, model, graph, endpoint or provider is exposed.

## Required focused checks

One invocation only, CPU-only. Reuse the existing authority test runner and the new focused route test in a single pytest invocation, plus `py_compile` for the touched Python files. The tests must cover legacy behavior; exact valid scope; lane/stage/candidate/sample/model/workflow/endpoint mismatches; missing/altered/expired receipt; duplicate sample; budget exhausted; debit before actual Comfy submit; debit rejection means no submit; transport failure after debit remains charged. Do not run Comfy, model, GPU, browser, full test suite, or unrelated tests. Preserve output and exit code. If this exact command fails, stop; do not rerun subsets or diagnose by repeated invocations.

## Stop condition

Deliver the patch, exact command/output/exit code, changed-file list and implementation receipt. Do not issue a child run receipt, activate S3, claim R0/S3/Q01/Q16/V0 pass, or modify any current coordinate. If implementation requires a new public product contract, a new authority/ledger, increased budget, or changes to historical evidence, stop and report the exact issue.

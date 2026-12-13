# ADR-32: Versioned Comfy campaign budget scope

Status: approved for implementation by the project owner on 2026-12-08. This approval is limited to the additive budget contract and its LVW send-boundary integration; it does not authorize a model run or change any acceptance obligation.

## Decision

Extend the existing `local_program_authority` child-receipt contract with `lvw.comfy-campaign-scope/1`. Keep the current program approval, SQLite ledger, cumulative counters, per-child ceilings, and historical rows. Do not create another authority, ledger, connector, or harness. This extension adds no model-action, runtime, checkpoint, or process-start allowance; each future child must reserve from the existing approved parent limits.

A Comfy child is bound to one campaign, one formal stage, one candidate and frozen-source manifest, one sample manifest and allowlisted sample IDs/hashes/kinds, the fixed profile/model, both workflow digests, endpoint, runtime tool/model bindings, cleanup owner, and an exact action cap equal to the number of unique sample IDs. A shared Comfy service remains user-managed: campaign receipts reserve zero `comfy_starts` unless a separately scoped future request explicitly requires a product-owned start.

`EnginePreviewService` remains the sole production send owner. In a process started with an optional campaign child-receipt path, every engine preview must present an allowlisted campaign sample ID. The service validates the sample against the uploaded media's original SHA, kind, profile, model, workflow digest and configured loopback endpoint. Immediately before the single `ComfyClient.submit(graph)` call, the existing authority performs one atomic debit in the existing ledger and records that sample ID as consumed. Missing, expired, altered, mismatched, duplicate or exhausted receipts fail closed before network submission. A debit remains consumed when the following send is rejected, times out, is cancelled or has unknown outcome.

Processes without the campaign setting retain current user-facing behavior. No public DTO gains a client-selectable path, graph, model or endpoint; the campaign sample header is only an opaque allowlisted ID and cannot choose files or services.

## Compatibility and limits

- Legacy child receipts without this optional scope keep their existing behavior; the new path is versioned and opt-in.
- The existing `model_action` accounting is reused. The only new ledger structure is a per-child sample-debit uniqueness record in the same SQLite ledger.
- Q01 remains 12 images + 6 videos with its existing thresholds. S3-Q16 remains 10 images + 6 videos with its separate thresholds. They use separate child receipts and retain separate denominators/scores even if a later approved run shares one service lifecycle.
- The extension does not alter candidate source files, execution-control, fixed contracts, thresholds, model selection, service ownership, or the `19,047 MiB` history. Current run policy remains governed by the latest approved route, including fail-stop on actual resource failure.
- A child receipt is permission and budget only. It cannot produce a Gate PASS, independent review, human signature, or release approval.

## Failure semantics

All scope validation and the atomic debit happen before the Comfy HTTP request. Preflight refusal does not debit. Once debited, any attempted submission consumes one action. A timeout or transport ambiguity is `SUBMISSION_UNKNOWN` and cannot be retried under the same sample ID. Cleanup and settlement remain separate evidence. No history or failure is rewritten.

## Required focused verification

One deterministic CPU-only suite must demonstrate: legacy compatibility; valid scoped reservation/bind; wrong lane, candidate/sample/model/workflow/endpoint mismatch rejection; missing/altered/expired scope rejection; unique sample debit; no send when debit fails; exactly one debit at the production submit boundary; and unknown/rejected submit remains charged. No Comfy service, model, GPU, or media is started for this change.

## Approval record

The owner approved “A，拟定并实施最小版本化预算扩展” in this conversation. This ADR records the accepted bounded choice; it is not a run receipt.

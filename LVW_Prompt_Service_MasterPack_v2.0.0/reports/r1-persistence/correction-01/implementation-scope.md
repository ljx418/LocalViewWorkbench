# R1 persistence correction 01

## Candidate and authority

- Baseline commit: `a5f62c99bd4b273ccf26cfa1fa614507d24e84bb`.
- Source snapshot: the 32 current-file entries and two deletion entries from `reports/r1-persistence/checkpoint-2026-12-01/candidate-files.sha256` were verified against the coordinator tree and copied into this isolated worktree. The original candidate SHA and original receipts remain unchanged.
- Trigger: `reports/r1-persistence/independent-review-2026-12-01/review.md`, verdict `CHANGES_REQUIRED` (Fatal 0 / Major 7 / Minor 3).
- This correction does not modify fixed `189/29` denominators, thresholds, historical failures, prior gate results, public contract versions, or V1 product scope.

## Frozen correction scope

Resolve all findings from the independent review in one concentrated package:

1. **R1-M01:** create a committed source candidate whose Git SHA binds the actual reviewed/tested tree; preserve the component rename, current CLI entry, and exact candidate source set.
2. **R1-M02:** keep every accepted Analyze job inside a terminalizing owner boundary when media reload, copy verification, or database access fails; clear active ownership and release any acquired resources.
3. **R1-M03:** enforce the frozen PromptSpec scalar/range constraints at every public save/revision/import boundary, reject coercion and non-finite JSON as stable 422 errors before writes.
4. **R1-M04:** keep Ollama unavailable for user selection in the V1 UI and leave its development paused; retain the legacy API contract without claiming that it is removed, and require exact media-reference identity plus byte binding before its result can become an adoptable source.
5. **R1-M05:** return the original immutable response for an exact committed idempotency replay without requiring the live preview, mutable media copy, or process cache; keep different payloads a stable conflict.
6. **R1-M06:** preserve module CLI UTF-8 behavior and byte-level error/result evidence in the candidate.
7. **R1-M07:** translate workbench admission/read failures from malformed or corrupt SQLite files to the documented stable service error without writes.
8. **R1-m01:** on startup, reconcile only unregistered, uniquely owned media staging/orphan files within the controlled media root; never delete registered or unrecognized files. If safe ownership cannot be proven, retain and report for attention.
9. **R1-m02:** make the documented maximum V0-import file size consistent between local file validation and the wrapped HTTP request body, with exact-limit and one-over cases.
10. **R1-m03:** enforce the required non-empty `shot_id` field before readiness, idempotency reservation, or provider calls.

### Scope resolution

The nullability conflict discovered during independent review is resolved by `scope-resolution-01.md`: keep the legacy `/api/v1/jobs/analyze` key required but nullable as frozen by OpenAPI and PP16; require non-empty IDs in the separate versioned M1 shot-batch contract. This addendum does not change public DTOs, acceptance denominators, thresholds, or historical evidence.

## Verification package

After implementation, run one affected CPU checkpoint against the final source SHA:

- Backend R1 slice and direct public-contract negatives for job terminalization, schema scalar/range boundaries, Ollama fail-closed routing/source identity, exact idempotency replay, SQLite corrupt-file envelopes, orphan-safe recovery, and AnalyzeRequest exact/one-over behavior.
- Frontend tests for the V0 import exact size boundary and existing workbench/compiler route.
- Type check and production build.
- Bind each command, raw stdout/stderr, exit code, source manifest, candidate SHA, and pre/post environment to one receipt. Preserve the old receipt and its mismatch as historical evidence.

Then request one isolated, read-only independent review of the corrected candidate and its receipt. Do not run GPU, ComfyUI, Ollama, browser, real-media inference, or network checks as part of this correction. No Stage PASS or human acceptance is implied.

## Stop conditions

- Any correction expands the frozen public contract, changes acceptance denominator/threshold, or needs external/private authorization: stop and report the exact scope delta.
- Any repair fails once with no materially new evidence: collect the complete issue list and stop the route for a single root-cause decision; do not start per-finding micro-patches.
- If remaining findings require a new product decision, keep R1 `NO-GO` and hand the bounded decision to the architecture/gate owner.

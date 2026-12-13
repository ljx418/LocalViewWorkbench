# A13 Comfy budget correction 02

**Status:** frozen CPU-only correction to the existing A13 budget implementation. This packet preserves correction-01's failed verification and does not authorize a Comfy/model/GPU/media/browser run or issue a child receipt.

## Outcome

Correct the two failed test oracles from correction-01 and close the separate ledger-open ordering defect found by the read-only A13 diagnosis. A Comfy campaign scope, existing parent budget, fixed sample denominators, Stage coordinates, and all historical receipts remain unchanged.

## Source binding at freeze

- Base HEAD: `1433d65d489b2613481e842dcb183cda33903cd1`
- Current control SHA-256: `792bf71c964abd200fff6c42a3ac10a72f45435f1dddc923e90babbd3aee5a22`
- Current evidence index: `reports/v0-s3/coordinate-reconciliation-2026-12-08/current-evidence-index-03.json`
- Current evidence index SHA-256: `3b35e3ef2f8cc34875c757383efb1b68ad5f414039f0a7c28e9bcb01af9aadbd`
- Correction-01 failed receipt (read-only): `reports/r0-route-reconciliation-01/a13-scheme-a-coordinator-01/budget-extension-01/correction-01/verification-receipt.json`
- Read-only ledger budget snapshot: `reports/r0-route-reconciliation-01/a13-scheme-a-coordinator-01/budget-extension-01/correction-02-budget-preflight.json`
- Budget snapshot SHA-256: `3abe43fb23f5af551589b50e9fcd85d22ee30a8f725c8d3af8fa4a2c7e5dfb02`
- `tools/local_program_authority.py`: `89473bbb5f0b25d32519a920a4f13e89a475bb0a01eca710235bc9d93492ca9c`
- `tools/test_local_program_authority.py`: `730c59457e9e759e0abae38e50d780dfc57de80ae82d860238a68d555e4637ef`
- `lvw/tests/test_comfy_campaign_budget.py`: `575999dba5ca07d843221f0e308251c54bc1d772ed5fa019bdfa21461dddc215`

The working tree is intentionally dirty. These three source files are the only writable product-code paths. Preserve all other staged, unstaged, and untracked content. Do not copy the candidate into another worktree or merge other branch state into it.

## Required changes

1. In `tools/test_local_program_authority.py`, assert the actual narrow failure for a non-string workflow digest (`exact image/video workflow digests required`). Keep independent assertions for malformed candidate identity and empty/invalid frozen source manifests; do not weaken them into one generic acceptance.
2. In `lvw/tests/test_comfy_campaign_budget.py`, assert the documented top-level response envelope (`response.json()["error"]["code"]`). Keep the no-request/no-debit assertion and ensure the negative path reaches it.
3. In `tools/local_program_authority.py`, validate the scoped receipt ledger and supplied ledger against the canonical existing program ledger before entering `transaction()` in `bind()`. In `bind_execution()`, reject a noncanonical ledger before opening SQLite. Preserve ordinary same-ledger test fixtures by binding their test `LEDGER` explicitly; do not add a new ledger or authority.
4. Add a focused regression in the existing budget tests that spies on `sqlite3.connect` and proves a wrong-ledger scoped `bind()` and `bind_execution()` are rejected before any database is opened. Also prove the rejection has no Comfy request and no debit where that public path applies.
5. Keep `lvw.comfy-campaign-scope/1`, debit-before-submit behavior, all model/time ceilings, fixed sample sets, and all other existing code semantics intact.

## Verification budget

- Read-only preflight snapshot observed the authoritative program ledger at `/mnt/c/workspace/videoworkline/.lvw-runtime/lvw-prompt-service/program02.sqlite`, hash `c63bfff6a6a4127e7a83431c46b0d9b9e57da6c50edb684925c0aa5eeaad8f5f`. Snapshot: 155 model actions charged/reserved of 1,024; 11 full checkpoints of 24; 26,869 production seconds of 172,800; no active children; 19 retained reservation children. This correction is CPU-only and reserves no model action, service start, download, or production runtime. Reconcile the ledger again immediately before any later runtime child issuance; this snapshot itself grants nothing.
- One `py_compile` command: `python3 -m py_compile tools/local_program_authority.py tools/test_local_program_authority.py lvw/tests/test_comfy_campaign_budget.py`.
- If compile succeeds, one combined CPU test command: `python3 -m pytest tools/test_local_program_authority.py lvw/tests/test_comfy_campaign_budget.py -q`.
- Then one isolated, read-only review bound to the changed file hashes and receipt. No subsets, reruns, Comfy, model, GPU, browser, download, network, or new harness.

## Stop and receipt

If either command fails, preserve full output and exit code, mark this packet failed, and do not retry or continue to an unrelated check. If the isolated review finds an unresolved High/Major issue, stop before any campaign. Save the implementation receipt at `reports/r0-route-reconciliation-01/a13-scheme-a-coordinator-01/budget-extension-01/correction-02/implementation-receipt.json`. Never edit correction-01 evidence or execution-control from this packet. Do not claim A13, R0, Gate0, S3, V0, or V1 PASS.

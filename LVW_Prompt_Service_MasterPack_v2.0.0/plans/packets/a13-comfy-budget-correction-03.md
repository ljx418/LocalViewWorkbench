# A13 Comfy budget correction 03

**Status:** versioned CPU-only response to `A13-CORRECTION-02-REVIEW-01`, authorized by the user on 2026-12-09. This packet does not change the Comfy campaign contract, sample denominators, thresholds, runtime/model allowances, or any historical result.

## Goal

Close the review Major without breaking existing isolated-ledger fixtures:

1. Keep ordinary non-campaign `bind()` and `bind_execution()` callers compatible with explicit isolated SQLite ledgers.
2. Make Comfy campaign binding opt-in and explicit. When `require_comfy_campaign=True`, reject a noncanonical ledger before any SQLite connection; `bind()` must also reject a missing/null campaign scope before opening SQLite.
3. Preserve automatic canonical-ledger enforcement whenever `bind()` receives a non-null campaign scope, regardless of the flag.
4. Exercise both branches: legacy non-campaign binding with an isolated ledger succeeds; campaign-required binding rejects wrong ledgers and missing scope without opening SQLite.
5. Update the campaign fixture helper to call the campaign-required binding path so tests reflect the production contract.

Do not fold in unrelated `AUTHORITY_HASH`/S3 fixture drift, add a second ledger, change budget debits, or alter the `lvw.comfy-campaign-scope/1` schema.

## Authorization and budget

The user's 2026-12-09 instruction explicitly removes the CPU verification count limit for this correction. It authorizes only the bounded source changes and CPU verification below. Model/GPU/service/browser/network/download permissions and cumulative model/runtime budgets are unchanged. Historical correction-01 and correction-02 receipts remain immutable.

## Writable paths

- `tools/local_program_authority.py`
- `tools/test_local_program_authority.py`
- `lvw/tests/test_comfy_campaign_budget.py`
- this packet and its correction-03 authorization/implementation/verification receipts under `reports/r0-route-reconciliation-01/a13-scheme-a-coordinator-01/budget-extension-01/correction-03/`

Preserve all other staged, unstaged, and untracked files. Do not change `plans/execution-control.json`, product contracts, frozen denominators, historical receipts, or unrelated S3/A06 files.

## Verification

CPU-only, targeted verification:

```text
python3 -B -m py_compile tools/local_program_authority.py tools/test_local_program_authority.py lvw/tests/test_comfy_campaign_budget.py
python3 -B -m pytest tools/test_local_program_authority.py lvw/tests/test_comfy_campaign_budget.py -q
```

The user has removed the per-run CPU verification count cap, so a failed targeted run may be corrected and rerun within this same bounded scope. Do not expand the suite to unrelated modules. After the candidate checks pass, obtain one isolated, read-only review bound to the final source hashes and receipt. No test result or local review declares R0, Gate0, S3, or V0 PASS.

## Stop conditions

Stop and report if the fix requires a public product contract/schema change, a new ledger/authority, changes to model/runtime budget, or edits outside the writable paths. Any model/service/GPU/media execution requires its own fresh candidate-bound authorization and finite child receipt and is not authorized here.

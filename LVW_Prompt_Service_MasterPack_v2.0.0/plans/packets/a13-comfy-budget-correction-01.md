# A13 Comfy budget correction 01

**Status:** user-approved bounded correction to `CHANGE-A13-COMFY-BUDGET-01`. This supersedes only the implementation details that the independent review found unsafe; it does not create campaign/run authorization.

## Objective

Correct the four findings in `reports/r0-route-reconciliation-01/a13-scheme-a-coordinator-01/budget-extension-01/review-01.md` while preserving the exact `lvw.comfy-campaign-scope/1` ceiling, existing parent allowance, and fixed sample denominators.

## Allowed files

- `tools/local_program_authority.py`
- `tools/test_local_program_authority.py`
- `lvw/backend/app/main.py`
- `lvw/backend/app/engine_preview.py`
- `lvw/tests/test_comfy_campaign_budget.py`
- this packet's correction receipt under `reports/r0-route-reconciliation-01/a13-scheme-a-coordinator-01/budget-extension-01/correction-01/`

Preserve all pre-existing modifications. No staging, commit, reset, clean, model, Comfy, GPU, media, browser, download, or external action.

## Required behavior

1. A scoped reservation, bind, execution bind, validation, and debit must use the canonical existing program ledger only. A scoped child receipt naming another ledger is rejected before a database is opened.
2. Scope, endpoint, sample/media hash, and runtime bindings are verified locally before any Comfy request. The actual client endpoint is pinned to the reserved endpoint; a changed UI connection cannot redirect campaign traffic.
3. Runtime bindings and frozen source/sample files are always rechecked for scoped campaigns, independent of optional legacy flags.
4. The exact workflow bytes parsed for campaign preflight are retained and used to build the submitted graph. The action digest is computed from those bytes.
5. Campaign digests must be JSON strings in lowercase hex form. Frozen source manifests must be nonempty, path-safe, and well formed.
6. Focused CPU checks cover the ledger, preflight ordering, actual selected endpoint, workflow identity, unique sample debit while budget remains, and charged transport failure.

## One replacement verification

After the correction, run one `py_compile` command and one combined pytest invocation over `tools/test_local_program_authority.py` and `lvw/tests/test_comfy_campaign_budget.py`. Do not rerun subsets. Then obtain one independent read-only review of the corrected source hashes. No execution child is issued here.

## Stop condition

If the combined checks fail or independent review has an unresolved High/Major finding, stop with the evidence and do not run a campaign. No Stage status, denominator, threshold, cumulative allowance, or historical receipt is changed.

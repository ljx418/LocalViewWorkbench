# A13 Comfy budget correction 04 — issuer integration, CPU only

**Status:** bounded continuation after correction-03. The user lifted the CPU verification count cap on 2026-12-09. This does not authorize any model, GPU, Comfy, service, media, network, download, or production-ledger action.

## Goal

Integrate the A13 campaign coordinator with the existing `lvw.comfy-campaign-scope/1` authority already present in the current candidate. Correct its stale contract detector, which searches for the former `program_budget.py SCOPES`/`model_action` wiring and therefore reports false missing-contract failures. Add a fail-closed offline issuer path that composes the existing reserve/bind/execution-bind authority APIs; never create a second authority or ledger.

This package does not issue or activate a real child receipt. Real issuance remains gated on complete, explicitly supplied campaign identity, candidate, lane, model/workflow, sample, endpoint, runtime, cleanup, parent authorization, budget, and current execution-control bindings.

## Bound input bytes

The implementation worker must preserve these exact input identities. They are uncommitted candidate bytes, not the commit `1433d65d489b2613481e842dcb183cda33903cd1`:

- Canonical `tools/local_program_authority.py`: `51f6f128da52b7ac4f5f21b77eb8fa0f9f8142d12d5a93c071d738a6dd408066`
- Canonical `lvw/backend/app/main.py`: `d9c0388838a544146350708f66556223f1f48201072352d1e6a83d78a400ea36`
- Canonical `lvw/backend/app/engine_preview.py`: `037f6dabc207f74510071e0f4af0b91973afef69ae0106fac6996abba428dd08`
- Canonical image/video workflows: `e16490b46ea86a87963a8a793c5f03a2ec060d51bffca70b19a52ba25b1dd66b` / `ccbe9892dd38d56c857a577d20aa235c9c982f025f181b49e37d324b8c086c29`
- Existing A13 coordinator input: `240efb6beaf740754dbec8d7b3cf70148ec59949e46e480816ea930d0da22fbd`
- Existing A13 coordinator-test input: `a12d75e1e610fea55774fb8d65152ff0cad4bc98112dde9b35e20f4223683b92`

If any bound input differs, stop and report the actual hash; do not silently rebase the packet.

## Owners and allowed paths

- Sole implementation owner: Claude Code in the existing `s3-p4-correction-03` worktree.
- Gate owner: Codex, reviewing the transferred candidate and the raw CPU receipts.
- Allowed code edits in that worktree: `tools/a13_campaign_coordinator.py` and `LVW_V0_RuntimePatch/tests/test_a13_campaign_coordinator.py` only.
- `tools/local_program_authority.py` in that worktree may be replaced only with the byte-identical canonical candidate file listed above as a read-only compatibility fixture; it must not be edited. Preserve its original worktree bytes outside the project before copying and record both hashes. Do not transfer that fixture copy back: canonical already owns the bound candidate bytes.
- Allowed new evidence: `reports/r0-route-reconciliation-01/a13-scheme-a-coordinator-01/budget-extension-01/correction-04/{candidate-manifest.json,implementation-receipt.json}`. The implementation packet in the canonical worktree is read-only to the implementer.
- Preserve all other WIP. Do not edit `plans/execution-control.json`, source owners, product contracts, release gates, denominators, thresholds, parent authorization, existing receipts, or correction-01/02/03 records.

## Required behavior

1. Contract detection must verify the live authority contract by exact current symbols and signatures: `COMFY_CAMPAIGN_SCHEMA`, `reserve(..., comfy_campaign_scope=...)`, `bind(..., require_comfy_campaign=...)`, `bind_execution(..., require_comfy_campaign=..., campaign_scope_sha256=...)`, and `comfy_campaign_action`/`validate_comfy_campaign`.
2. Verify the actual production path imports the campaign validator/debit and invokes validation before the send path and the debit immediately before `ComfyClient.submit`. Do not search for a `COMFY` entry in the Ollama-only `program_budget.py SCOPES`; that is not this candidate's authority owner.
3. Keep Q01 and S3-Q16 separate, with their existing fixed IDs, denominators and thresholds. Do not issue, reserve, bind, debit, or settle a real child in this correction. No SQLite file may be created under either checkout.
4. The offline issuer must require explicit values and validate them before authority calls. It must never invent/default candidate, lane, endpoint, model/workflow path or digest, campaign/run ID, sample manifest, runtime binding, cleanup owner, duration, or budget. A missing, malformed, cross-lane, mismatched or over-cap input fails closed before any reserve/bind call.
5. When issuing in a future authorized run, compose the existing authority only: exact Comfy campaign scope in `reserve`, then `bind(require_comfy_campaign=True)`, then `bind_execution(require_comfy_campaign=True, campaign_scope_sha256=<exact scope hash>)`. No new ledger, `program_budget` shim, or generic execution system.
6. Keep the product route unchanged: the existing LVW public media/preview/result path owns behavior; this coordinator must not call Comfy endpoints directly or start/stop/unload the shared Comfy service.

## Offline verification

Run in the implementation worktree and capture raw output and exit codes:

```text
python3 -B -m py_compile tools/a13_campaign_coordinator.py LVW_V0_RuntimePatch/tests/test_a13_campaign_coordinator.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest LVW_V0_RuntimePatch/tests/test_a13_campaign_coordinator.py -q -p no:cacheprovider
git diff --check -- tools/a13_campaign_coordinator.py LVW_V0_RuntimePatch/tests/test_a13_campaign_coordinator.py
```

Tests must use fakes/in-memory or temporary test-only state; prove no canonical ledger/SQLite file is opened or created, no request is sent, and no model/runtime action is counted. Cover current contract detection, a valid scope, and missing/malformed/cross-lane/mismatched fields refusing before reserve; verify future authority calls use the required campaign flags and exact scope digest via a recording fake. Do not rerun correction-03 suites or broad S3 suites.

The user removed the CPU verification-count cap, so a targeted failure may be investigated and rerun inside this same bounded correction. Do not create another correction package for the same assertion/root cause without a new stop report. Any change outside the allowed code paths or any need to change the public contract, budget, fixed set, threshold, authorization, or execution coordinate is a stop condition.

## Exit condition

This is only an A13 offline correction result. Even if checks pass, report `A13 correction-04 CPU checks passed` only. Do not claim a live child receipt exists, do not activate Q01/Q16, and do not declare R0, Gate0, V0-S3, or V0 PASS. Obtain a separate read-only review against the transferred final hashes before using this issuer for any live run.

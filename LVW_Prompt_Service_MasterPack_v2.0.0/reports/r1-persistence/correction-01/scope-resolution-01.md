# R1-C01 contract scope resolution

Date: 2026-12-01
Candidate context: independent review of `74621f8d27e1e27b05df42658674c1a431139644`.

## Resolution

Preserve the existing public `/api/v1/jobs/analyze` contract. Its JSON body must contain the `shot_id` key, but an explicit `null` remains valid for legacy analyses. This is required by both the frozen `AnalyzeRequest` schema in `contracts/openapi.json` and PP16, which expects `shot_id: null` to be accepted and complete successfully. The current required-but-nullable DTO already enforces key presence and preserves this behavior.

Non-null shot binding belongs to the versioned M1 shot-batch request, whose `shot_ids` are required non-empty identifiers. It must not be imposed on the legacy analyze request by changing its DTO or retroactively changing PP16.

This resolves the apparent correction item 10 conflict by narrowing its meaning to **required key presence with legacy null compatibility**. It does not change API schema, contract version, PP16, denominator, threshold, or historical result. The source scope document remains intact; this addendum is part of the versioned correction candidate and supersedes only the conflicting null interpretation.

## Evidence

- `contracts/openapi.json` `AnalyzeRequest` has `shot_id` in `required` and defines its value as `string | null`.
- `lvw/tests/test_r1_persistence_slice.py::test_pp16_existing_api_compatibility` sends `shot_id: null` and expects HTTP 202, a provider call, and terminal success.
- The M1 shot-batch contract is separately defined in `docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md` and `contracts/v1-multishot.schema.json`.

## Verification consequences

- Keep `AnalyzeRequest.shot_id` required and nullable.
- Add an explicit DTO assertion that null remains valid; retain the unchanged public PP16 endpoint assertion.
- No generated contract artifact is rewritten.

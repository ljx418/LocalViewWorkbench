# Workbench save: consolidated correction 01

Reply to msg_ed433843fd4e, same Task task_ac873d7aa063 / dispatch ctx_84598ddd63d2. Root accepts the observed batch as FAIL, not Stage PASS. Candidate 88b80b32b7e39186f2e4ae0bc7cb706ff7bd8f30 remains immutable history.

SOURCE ONLY authorization: implement the following together. Allowed source edits: lvw/backend/app/shots.py, lvw/backend/app/workbench.py, lvw/tests/test_workbench_save.py. Add a new correction outcome receipt/report; do not rewrite old receipts or failed run evidence. No frontend, original PP16, frozen overlay/contracts, settings, dependencies, runtime/provider or unrelated files. Preserve protected dirty report and all unknown WIP.

1. Construct revision DTOs/source resolution while the owning read/write connection is open in every affected ShotService route. Keep one transaction/connection owner; do not open nested writers to hide the closed-connection defect.
2. Assign the existing Shot in save_document after validated lookup, before _write_revisions; preserve CAS, stale-state rejection, atomic head/snapshot/idempotency rollback.
3. Derive an effective cloned PromptSpec from the six editor fields for shared text_zh/text_en/negative/tags; retain technical/locks/domains/template. Preserve all six editor strings verbatim, including independent image/video prompts. Hash the ORIGINAL request for idempotency before normalization, so distinct requests cannot silently replay. Preserve raw ModelRun and original adopted base; edits are human descendants.
4. Repair the test's full offline schema resolution, including overlay external ../../openapi.json references and recursively referenced canonical definitions. Validate against the actual frozen schemas; do not delete validation, substitute implementation-generated schemas or drop nested constraints. Namespacing or a local registry can avoid definition collisions. No network resolver.
5. Create only the owned synthetic fixture DB parent in UW08 before sqlite.connect.
6. Root additionally found masked oracle errors: UW05 'edited' and 'offline' use PUT, whose frozen status is 200, not 201. Correct these assertions and audit the same file's method/status pairs once. POST remains 201. Do not change production HTTP status to fit a wrong test.

Keep all 24 obligations and actual negative assertions. No need to add an unrelated new test suite. Root inspected stored-capture/source resolver: it scans immutable snapshots by origin_revision_id; no extra source-owner redesign is requested. UW03 already includes restore C; preserve that oracle.

Record global record list versus per-document history wording correction in the NEW receipt. Record exact source files, unresolved risks, and frontend input hashes unchanged. Produce a new integrated candidate based on 88b80b32 (receipt-only ancestry is acceptable with explicit parent evidence), preserving the root frozen packet and integrated RC hooks. Do not checkout/reset protected workspace or stage unrelated files.

Do not execute/import/collect/build tests with the spent ACK. Return corrected source candidate and diff/receipt for a fresh bounded backend24 ACK. No GPU/model/browser/network. Frontend typecheck,19 unit tests,build already passed; root will assess byte-identical input proof for reuse rather than rerun them for backend-only changes. Built dist stays private until explicit integration instruction.

First 429 or approval refusal stops immediately; no automatic retry, wrapper, config change or role takeover. No new Task/Run/counter reset. Report READY_FOR_REVIEW, never Stage PASS.

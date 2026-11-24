# Correction04: restore rollback owner and correct integer oracle

Root inspected workbench-check-03 raw failures and accepts the two observed root causes. Candidate ca96c3049813178fee3e7d5f434a305893d47cac remains FAIL_BACKEND15PASS9FAIL history. Frontend types,24 units,build passed; this does not close the original complete-path review findings.

SOURCE ONLY, same original Task/Run/window and budget. Implement exactly these two fixes together:

1. In lvw/backend/app/storage.py restore Database._rollback, the accepted static helper from ed264809/19c79628: execute ROLLBACK, catch sqlite3.Error as before. Restore the missing helper; do not redesign transaction ownership, weaken checks, swallow the original application error or change CAS/rollback tests. All existing write/bootstrap exception paths must retain their original rollback and error propagation behavior.
2. In lvw/tests/test_workbench_save.py UW08 compare the integer shot counts directly instead of len(integer). Keep the data/schema/journal preservation assertions and malformed-feature checks. PP01–PP16 remains read only.

Allowed changes are those two source files plus NEW correction/result receipts. No frontend, dist, dependency, contract, launcher, provider/runtime/native or unrelated owner edits. Preserve all prior failed evidence and the PP07 warning; a corrected run must prove its conflict response rather than hiding a thread exception.

Return one new integrated source candidate whose parent is ca96c304, exact changes/hashes and protected-WIP proof. No import/test/build/browser/DB/model/GPU execution with the spent ACK. Root will bind one fresh backend24 invocation after source delivery; byte-identical frontend inputs permit impact reuse of the current type/unit/build and private build artifacts. Do not copy dist yet. More failures may surface after restoring rollback; do not assume unexecuted paths passed.

First429 or approval refusal STOP; no retry/wrapper/config/routing/takeover, no new Task/counter reset, no StagePASS/M1/V2. Hold for candidate-bound backend ACK after source handoff.

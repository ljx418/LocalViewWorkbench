# R1 workbench save and reopen: the correction 04 outcome

READY_FOR_REVIEW only.  This is the outcome record of the consolidated
correction 04 of the internal workpack `WP-R1-U3-WORKBENCH-SAVE-01` of
the stage `R1`: the two fixes that the sealed batch
`reports/r1-persistence/workbench-check-03` proved to be necessary.

It is a NEW record: the bytes of the earlier receipts and reports of
this directory are not rewritten, the candidate `ca96c304` and every
earlier result stay immutable, and the failed evidence of the batch is
preserved.

It is **not** a Stage PASS, not a Gate0 pass, not a product acceptance,
not an independent review verdict, not a human signature and not a
browser acceptance.

* the candidate that is corrected: `ca96c3049813178fee3e7d5f434a305893d47cac`
  (the batch result: **15 PASS / 9 FAIL** on the backend, and a green
  type check, twenty four unit tests and build on the frontend)
* the two fixes, in the section 1
* the machine receipt of this record: `correction-04.receipt.json`

**Nothing was executed.**  No import, no compile, no collection, no
test, no database open, no build, no browser, no model, no GPU and no
network were used for this correction.

## 1. The two fixes

|fix|where|what changed|
|---|---|---|
|the rollback owner was lost|`lvw/backend/app/storage.py`|the accepted static helper `Database._rollback` is restored **verbatim** from `19c79628`: it executes `ROLLBACK` and it catches `sqlite3.Error` as before.  The ownership of the transaction is not redesigned, no check is weakened, the original application error is not swallowed, and the compare-and-set and the rollback behaviour of the tests is unchanged.  The restored helper is byte identical to the accepted one|
|the oracle compared an integer with `len()`|`lvw/tests/test_workbench_save.py`|UW08 compares the integer shot counts directly.  The assertions of the preservation of the data, of the schema and of the journal and the checks of the malformed feature stay|

The first fix addresses eight of the nine failures (PP02, PP05, PP06,
PP07, PP11, PP13, UW04, UW05): every path that rolls a transaction
back raised `AttributeError: 'Database' object has no attribute
'_rollback'` and masked the real error, so the four authorizer denials
ended in that error instead of the stable 503 and the conflict of the
second thread of PP07 escaped the request instead of the stable 412.
The second fix addresses UW08.

## 2. The changed paths

|path|state|
|---|---|
|`lvw/backend/app/storage.py`|the restored rollback helper, nothing else|
|`lvw/tests/test_workbench_save.py`|the integer comparison of the counts of UW08|

The frontend, the built assets, the frozen contracts, the overlay, the
DDL, the launcher, the provider, the runtime, the native owners, the
dependencies and the PP01 to PP16 nodes are untouched.

## 3. The test node inventory

The eight obligations of `lvw/tests/test_workbench_save.py` are
`NOT_RUN`; the frontend inputs are byte identical, so the type check,
the twenty four unit tests and the build of `ca96c304` stand and their
private artefacts are reused.  PP01 to PP16 are READ ONLY and unchanged.

## 4. The unresolved risks

1. **The corrected bytes are not executed.**  The ACK of
   `workbench-check-03` is spent and a fresh candidate bound backend
   ACK is needed.
2. **More failures may surface.**  The paths that were masked by the
   missing helper will report their real outcome for the first time.
3. **PP07 must prove its conflict response** and must not hide a thread
   exception.
4. **The launcher obligations are unchanged and unbound**: the stable
   data root, the locking on the DrvFs mount, the exclusive scratch and
   the two owned starts of the supported Windows entry.
5. **The built assets stay private** until root integrates them; the
   frontend reuse rests on byte identical inputs.

## 5. The hygiene

The protected dirty report
`reports/v0-s3/product-gate0/implementation-integration-01/report.md`
still hashes `afc8425781d9cde06a72b691829ec5f71166242ceb3c28a16a8c4f0ffd0fa6eb`,
it is unstaged and unchanged.  The worktree has no other tracked
modification, no `*.sqlite3` exists in it and every unknown untracked
artefact is untouched.  No checkout, no reset, no clean and no bulk add
were used.

十字段：当前坐标 R1/WP-R1-U3/WP-R1-U3-WORKBENCH-SAVE-01；本批完成首轮封存批次后端15通过9失败的根因修正：恢复被脚本编辑丢失的事务回滚属主与修正UW08的整数计数断言，未执行任何导入/编译/收集/测试/构建/浏览器/数据库；最后通过门禁为PP01–PP16实际16PASS（候选fc14cc3d）与前端类型检查24个单元测试与构建通过（候选ca96c304）；当前阻塞门禁为修正候选的后端24节点有界复跑ACK；全局路线S3→V1准备→R1持久化后端→R1工作台保存重开→薄UI人工体验门槛；剩余封存后的后端复跑、启动器Windows双启动、真实有界无头用例、集中独审与人工签署；下一责任人为root协调者封存修正候选的执行边界并给ACK；无需新增人工授权（既有V1 COMPLETE03与GPU回收授权有效，资源就绪另计，人签另计）；证据目录reports/r1-persistence/workbench-save-01/correction-04.report.md与correction-04.receipt.json；精确停止原因为修正源码交付完成，等待root封存新ACK，未宣称Stage PASS。

|阶段|已完成/总数|
|---|---|
|V0-S0|1/2|
|V0-S1|5/5|
|R0|1/2|
|R1a|5/5|
|V0-S2|7/8|
|V0-S3|0/6|
|R1|0/4|
|V1-M1|0/3|
|R2|0/4|
|R3|0/4|
|R4|0/4|
|R5a|0/4|
|R5b|0/4|
|R5c|0/4|

Current Stage R1; all formal counts are unchanged and they are copied
from the authoritative `plans/execution-control.json` of the root.

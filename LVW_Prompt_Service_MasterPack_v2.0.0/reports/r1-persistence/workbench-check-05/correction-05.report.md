# R1 workbench save and reopen: the correction 05 outcome

READY_FOR_REVIEW only.  This is the outcome record of the consolidated
correction 05 of the internal workpack `WP-R1-U3-WORKBENCH-SAVE-01` of
the stage `R1`: the three test fixture and oracle corrections that the
sealed batch `reports/r1-persistence/workbench-check-04` proved to be
necessary.

It is a NEW record: the bytes of the earlier receipts and reports of
this directory are not rewritten, the candidate `1afe44b5` and every
earlier result stay immutable, and the failed evidence of the batch is
preserved.

It is **not** a Stage PASS, not a Gate0 pass, not a product acceptance,
not an independent review verdict, not a human signature and not a
browser acceptance.

* the candidate that is corrected: `1afe44b530fec0cc3b9c21ca97b17dfa66ce1435`
  (the batch result: **21 PASS / 3 FAIL**, all sixteen PP nodes passing
  and the PP07 thread warning gone)
* the production source, the frontend, the built assets, the launcher
  and the contracts are **not** changed by this correction
* the machine receipt of this record: `correction-05.receipt.json`

**Nothing was executed.**  No import, no compile, no collection, no
test, no database open, no build, no browser, no model, no GPU and no
network were used for this correction.

## 1. The three corrections of the test source

|case|what changed|
|---|---|
|UW04|the state of the database **before** the denied write is captured and the rows **after** the failed transaction are compared with it, instead of hardcoded one row totals.  After the explicit head advance the history is the prior count plus one, and the replay and the conflict add **no** row at all.  The crossed **method** case is now a real PUT to the first document with the key of the creation, the original body and a valid token, and it conflicts; the valid identical POST replay of the original operation keeps answering 201 with its own snapshot, because that is the correct answer and the production source is not changed to fit a wrong expectation|
|UW05|the job of the run is restored **before** the second document, and that positive foreign adoption **binds the media of the run**, because the production source rightly refuses an adoption without a saved media.  The wrong media, the wrong result, the wrong attempt and the cross document origin oracles, the exact row preservation checks and the explicit offline reuse of the validated stored capture stay|
|UW08|`SQLITE_CREATE_TABLE` passes the name of the table in **arg1** and not in arg2.  The DDL rollback fixture denies the creation of `workbench_snapshot` **specifically**, after the marker table was created, so the rollback of the prior DDL is proven and it is not a failure before any feature write.  It uses a real supported core with a preexisting row, it asserts that no `workbench_schema_version`, `workbench_snapshot` or `workbench_head` survives, and that the core rows, the schema and the journal are preserved.  The malformed full, the first write and the partial admission oracles and their no mutation checks stay|

No production file is involved in any of them.

## 2. The changed paths

|path|state|
|---|---|
|`lvw/tests/test_workbench_save.py`|the three fixture and oracle corrections|

The production source, the frontend, the built assets, the launcher, the
contracts, the dependencies and the PP01 to PP16 nodes are untouched.

## 3. The test node inventory and the impact reuse

The eight obligations of `lvw/tests/test_workbench_save.py` are
`NOT_RUN`.  The sixteen PP nodes and the frontend results are reused
from the unchanged bytes: the production source is unchanged since the
batch that passed them, and the frontend type check, the twenty four
unit tests and the build of `ca96c304` stand on byte identical inputs.
**No new single run backend 24 PASS is claimed from that reuse**, and
the explicit mapping from the source to the evidence stays:
PP01–PP16 and UW01–UW03, UW06, UW07 passed on the bytes of
`ca96c304` and `1afe44b5`, whose production files are identical.

## 4. The unresolved risks

1. **The three corrections are not executed.**  The ACK of
   `workbench-check-04` is spent and a fresh candidate bound recheck
   is needed.
2. **The recheck is the UW eight only.**  The PP16 nodes and the
   frontend results are reused from the unchanged bytes.
3. **The launcher obligations are unchanged and unbound**: the stable
   data root, the locking of SQLite on the DrvFs mount, the exclusive
   scratch and the two owned starts of the supported Windows entry.
4. **The browser acceptance, the concentrated independent review and
   the human gate of the complete user path** are untouched and open.

## 5. The hygiene

The protected dirty report
`reports/v0-s3/product-gate0/implementation-integration-01/report.md`
still hashes `afc8425781d9cde06a72b691829ec5f71166242ceb3c28a16a8c4f0ffd0fa6eb`,
it is unstaged and unchanged.  The worktree has no other tracked
modification, no `*.sqlite3` exists in it and every unknown untracked
artefact is untouched.  No checkout, no reset, no clean and no bulk add
were used.

十字段：当前坐标 R1/WP-R1-U3/WP-R1-U3-WORKBENCH-SAVE-01；本批完成workbench-check-04批次21通过3失败的测试夹具与断言修正：UW04以失败前后的数据库状态相等替代硬编码计数并把跨方法用例改为真实的PUT冲突、UW05在第二份文稿前恢复作业并为正向采纳绑定媒体、UW08按arg1判定建表名并让DDL回滚发生在标记表已建之后，未改动任何生产源码且未执行任何导入/编译/收集/测试/构建/浏览器；最后通过门禁为PP01–PP16实际16PASS（候选fc14cc3d）与前端类型检查24个单元测试与构建通过（候选ca96c304）；当前阻塞门禁为修正后UW8的有界复跑ACK；全局路线S3→V1准备→R1持久化后端→R1工作台保存重开→薄UI人工体验门槛；剩余封存后的UW8复跑、启动器Windows双启动、真实有界无头用例、集中独审与人工签署；下一责任人为root协调者封存修正候选的执行边界并给ACK；无需新增人工授权（既有V1 COMPLETE03与GPU回收授权有效，资源就绪另计，人签另计）；证据目录reports/r1-persistence/workbench-save-01/correction-05.report.md与correction-05.receipt.json；精确停止原因为测试源码修正交付完成，等待root封存新ACK，未宣称Stage PASS。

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

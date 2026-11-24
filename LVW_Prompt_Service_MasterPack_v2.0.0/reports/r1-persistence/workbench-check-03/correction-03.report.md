# R1 workbench save and reopen: the correction 03 outcome

READY_FOR_REVIEW only.  This is the outcome record of the consolidated
source follow-up of the same eight findings of the independent review
of the internal workpack `WP-R1-U3-WORKBENCH-SAVE-01` of the stage
`R1`.  It is a NEW record: the bytes of the earlier receipts and
reports of this directory are not rewritten, the candidate `a3bbff1a` and
every earlier result stay immutable, and no historical result is
rewritten.

It is **not** a Stage PASS, not a Gate0 pass, not a product acceptance,
not an independent review verdict, not a human signature and not a
browser acceptance.

* the candidate that is corrected: `a3bbff1a5edf0cba9df42907dfa4b74d892fd884`
  (the disposition of the root source preflight: CHANGES_REQUIRED before
  a new runtime ACK)
* the seven deterministic paths of the preflight and their corrections,
  in the table of the section 1
* the machine receipt of this record: `correction-03.receipt.json`

**Nothing was executed.**  No import, no compile, no collection, no
test, no database open, no build, no browser, no model, no GPU and no
network were used for this correction.

## 1. The seven deterministic paths and their corrections

|preflight|where the correction lives|what changed|
|---|---|---|
|the legacy replay bypass remains|`lvw/backend/app/workbench.py`, `lvw/frontend/src/App.tsx`|the legacy body only fingerprint is gone: the record of an earlier candidate that carries no provable operation, target and method identity **fails closed** with `IDEMPOTENCY_CONFLICT`; its document and its snapshot stay readable and its row is never rewritten.  A new document or an open drops the pending operation of the previous context, so a new intent never reuses the key of an earlier ambiguous create|
|the existing stable directory prevents the restart|`START_LVW.cmd`|the stable root is created **only when it is absent** and an existing valid directory is reused; a file or an inaccessible path is refused; `LOCALAPPDATA` is checked itself when no trusted override is supplied; the run owned scratch is **never reused**, so a reused path never becomes the cleanup target of unrelated files.  The batch stays ASCII with CRLF|
|the DTO mismatch in the restore|`lvw/frontend/src/App.tsx`|the restore derives the source from the fields the frozen capture really carries: the capture has **no** `kind`, the model run decides the source and a capture without one is a manual source.  The frozen response is not changed and no cast hides the mismatch|
|the open overwrites the edits of its await|`lvw/frontend/src/App.tsx`|opening a document captures the **edit generation**: a delayed answer never overwrites the text that was typed while it was loading, the draft and its dirty state stay, and a fresh explicit decision opens the document.  The stale request and the stale history guards stay|
|the ambiguous fetch rejection loses the retry key|`lvw/frontend/src/api.ts`, `lvw/frontend/src/api.test.ts`|the thin transport boundary turns a dropped answer into an ambiguous `NETWORK_ERROR` with its own code, a cancelled request stays a cancellation and a structured rejection of the server keeps its real code; the pending operation keeps its key across the ambiguous answer|
|the first write admission still changes the journal|`lvw/backend/app/storage.py`, `lvw/backend/app/workbench.py`|the admission of the feature runs **before the transaction of a save** and before any persistent pragma: a malformed or a partial feature is refused while the journal, the schema and the data of the database are still untouched.  The original core compatibility is preserved|
|the fresh stale recovery lacks a usable target|`lvw/frontend/src/App.tsx`|the recovery has its **own history target and its own recovery action**: the history is rendered for a fresh browser context, the stale document never becomes the save target of another one, and the selected historical content is offered as an explicit *save as new*|

## 2. The changed paths

|path|state|
|---|---|
|`START_LVW.cmd`|the existing stable directory, the `LOCALAPPDATA` check and the exclusive scratch|
|`lvw/backend/app/storage.py`|the admission of the feature as a separate step before any mutation|
|`lvw/backend/app/workbench.py`|the closed legacy replay and the admission before the transaction|
|`lvw/frontend/src/App.tsx`|the edit generation of the open, the derived source, the recovery target and the pending key reset|
|`lvw/frontend/src/api.ts`|the transport boundary of the dropped answer|
|`lvw/frontend/src/api.test.ts`|the cases of the dropped answer and of the cancellation|
|`lvw/tests/test_workbench_save.py`|the cases of the legacy replay and of the first write against a malformed feature|

The frozen contracts, the overlay, the DDL, the read only backend
owners, the PP01 to PP16 nodes, the built assets of the frontend,
`AGENTS.md`, `plans/` and `docs/` are untouched, and the candidate
`a3bbff1a` and every earlier receipt stay immutable.

## 3. The test node inventory

The eight obligations of `lvw/tests/test_workbench_save.py` are
`NOT_RUN` and they carry three new cases: the replay of a row of an
earlier candidate fails closed and the row is not rewritten; a first
write against a malformed feature is refused and the data, the schema and
the journal are unchanged; a dropped answer is an ambiguous transport
failure and a cancelled request stays a cancellation.  The frontend
cases of `domain.test.ts` and `api.test.ts` are `NOT_RUN` as well, and
PP01 to PP16 are READ ONLY and unchanged.

## 4. The unresolved risks

1. **The corrected bytes are not executed.**  The ACK of the previous
   batch is spent and a fresh candidate bound ACK is needed.
2. **The stable data root is a Windows path that WSL reaches through a
   DrvFs mount.**  The locking of SQLite on such a mount is not proved
   by a source argument: the two owned starts of the supported entry
   must show it.
3. **The launcher refuses a scratch root that already exists**, so the
   acceptance run must bind a fresh scratch for every owned start.
4. **The recovery of a stale document copies a historical version as a
   new document** and the source of that copy is derived from the
   capture of the version; the server creates its own local adopted base
   for it.
5. **The stored capture is resolved by a scan** of the snapshots of the
   document by their origin revision; the history of one document is
   short and the scan is bounded by it.
6. **The delayed answers, the cancel, the ambiguous retry and the
   recovery of a stale document** are covered by the source of the new
   frontend assertions and they need the fresh headless run that the
   root binds.

## 5. The hygiene and the truth of the cleanup

The protected dirty report
`reports/v0-s3/product-gate0/implementation-integration-01/report.md`
still hashes `afc8425781d9cde06a72b691829ec5f71166242ceb3c28a16a8c4f0ffd0fa6eb`,
it is unstaged and unchanged.  The worktree has no other tracked
modification, no `*.sqlite3` exists in it and every unknown untracked
artefact is untouched.  No checkout, no reset, no clean and no bulk add
were used.

The background whole-tree diff handle `baivodatk` was mine and it was
stopped before it produced any evidence; nothing depends on it and no
result of it is used in this handoff.

十字段：当前坐标 R1/WP-R1-U3/WP-R1-U3-WORKBENCH-SAVE-01；本批完成root源码预检七条确定性路径的一次性修正：legacy重放失败关闭、启动器稳定目录可复用且scratch独占、恢复时按冻结capture实际字段派生来源、打开文档捕获编辑世代、传输失败归一为NETWORK_ERROR且保留重放键、特征准入先于任何持久化变更、过期文档恢复拥有独立历史目标与另存为新；最后通过门禁为PP01–PP16实际16PASS（候选fc14cc3d）与人工双世代UI用例PASS（候选19c79628）；当前阻塞门禁为修正后候选的有界后端与前端执行ACK；全局路线S3→V1准备→R1持久化后端→R1工作台保存重开→薄UI人工体验门槛；剩余封存后的后端批次、前端类型与测试与构建、启动器Windows双启动、真实有界无头用例、集中独审与人工签署；下一责任人为root协调者封存修正候选的执行边界并给ACK；无需新增人工授权（既有V1 COMPLETE03与GPU回收授权有效，资源就绪另计，人签另计）；证据目录reports/r1-persistence/workbench-save-01/correction-03.report.md与correction-03.receipt.json；精确停止原因为源码交付完成，等待root封存新ACK，未宣称Stage PASS。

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

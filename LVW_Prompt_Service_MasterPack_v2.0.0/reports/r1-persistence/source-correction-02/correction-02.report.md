# R1 workbench save and reopen: the correction 02 outcome

READY_FOR_REVIEW only.  This is the outcome record of the consolidated
correction 02 of the internal workpack `WP-R1-U3-WORKBENCH-SAVE-01` of
the stage `R1`, the parent workpack `WP-R1-U3`.  It is a NEW record:
the bytes of the earlier receipts and reports of this directory are not
rewritten, the raw controller artifacts and the failed evidence of the
root are not touched, and no historical result is rewritten.

It is **not** a Stage PASS, not a Gate0 pass, not a product acceptance,
not an independent review verdict, not a human signature and not a
browser acceptance.

* the candidate that is corrected: `19c79628af3f9ff022c2b5ad5614aa94445dc1cc`
  (the disposition of the root: CHANGES_REQUIRED, not human ready)
* the review that is answered:
  `reports/r1-persistence/independent-review-01`, with `R1-WB-01` fatal
  and `R1-WB-02` to `R1-WB-08` major accepted
* the corrected source candidate: the eleven changed paths below, on the
  tree of `19c79628`, and the new integrated candidate reported with
  the request for the execution ACK
* the machine receipt of this record: `correction-02.receipt.json`

**Nothing was executed.**  No import, no compile, no collection, no
test, no database open, no build, no browser, no model, no GPU and no
network were used for this correction.

## 1. The eight findings and their corrections

|finding|severity|where the correction lives|what changed|
|---|---|---|---|
|R1-WB-01|fatal|`START_LVW.cmd`, `launcher/README.md`|the supported entry keeps the user data: a stable per user root (`%LOCALAPPDATA%\LVW\data`) holds the database and the controlled media, a separate run owned scratch holds the disposable logs and the temporary files, the exit removes the scratch only, the trusted overrides serve an isolated acceptance, a failed conversion or creation fails closed, the batch stays ASCII with CRLF, and the documentation no longer claims that the saved work disappears|
|R1-WB-02|major|`workbench.py`, `shots.py`, `repositories.py`|the submitted title, the media, the specification, the editor, the revision, the head, the snapshot and the idempotency record move in ONE unit of work; the referenced media is validated before any write; the decision of a no-op includes the metadata and the editor; a changed title alone survives the reload; the media of a document with a verified model origin only changes with an explicit adoption|
|R1-WB-03|major|`workbench.py`, `App.tsx`, `domain.ts`|the identity of an operation binds its method, its target and its ORIGINAL request; the mandatory precondition of an update is checked before a replay; the same key on another method or another document is a conflict; an identical replay answers with its own snapshot after the head moved; the internal revision keys live in their own namespace; a UNIQUE collision is an explicit conflict and never a concealed replay; the page keeps the key of a pending operation across an ambiguous answer and an unchanged retry replays it|
|R1-WB-04|major|`workbench.py`, `main.py`|a missing run is absent and a validated stored capture is consulted; a live source binds the succeeded and released job, the exact result of the job, a non null matching attempt, the identity of the run, the job and the media and their hash; the saved media reference is required; a supplied origin must exist, be an adoption, match the run and belong to the lineage of the target; a new document always creates its own local adopted base|
|R1-WB-05|major|`App.tsx`, `domain.ts`|the active draft owns its specification, its mode, its locks, its technical fields, its media and its verified adoption context; opening and creating clear it and invalidate a pending analysis; a ready but unadopted suggestion contributes nothing to a manual save; an explicit adoption selects the specification, the media and the source of the suggestion; analysing another file never changes the attachment of a saved document; the export reads the active context|
|R1-WB-06|major|`App.tsx`|the document, the request and the edit generations keep a delayed answer from overwriting a newer edit or another document; a save of an earlier draft advances the token and the baseline without erasing the text entered later; a restore asks before it discards; the tab warns only when the draft is unsaved; the history of a document is never published under another one; the cancel intent is checked again after every awaited result|
|R1-WB-07|major|`workbench.py`, `App.tsx`, `domain.ts`, `domain.test.ts`|the adopted base and the human descendant of a first save both have their own accessible snapshot with their real author, parent and source; the history shows a stable short version identity and the source and the current marker; an explicit restore selects the complete historical content and saves it as a NEW revision; an unsaved or restored export claims no identity of the head and keeps the original text of the tags|
|R1-WB-08|major|`storage.py`, `test_workbench_save.py`|every object of the frozen feature is compared with its frozen statement, its columns, its types, its constraints, the index and the BODIES of the immutable triggers; a same named object with a missing or a no-op body is refused; the admission runs before the journal, the schema and the data of an existing database are touched; the installation is one transaction that rolls back an injected DDL failure; the fixtures build the real supported core with preexisting rows|

## 2. The changed paths

|path|state|
|---|---|
|`START_LVW.cmd`|the launcher retention addendum, ASCII with CRLF|
|`launcher/README.md`|the documentation of the stable data root and of the persistence|
|`lvw/backend/app/main.py`|the live resolver returns absent, not an empty pair|
|`lvw/backend/app/repositories.py`|the head and the submitted metadata move in one statement|
|`lvw/backend/app/shots.py`|the connection scoped helper persists the metadata of a save|
|`lvw/backend/app/storage.py`|the complete frozen shape of the feature and the admission before any mutation|
|`lvw/backend/app/workbench.py`|the identity of the operations, the atomic metadata, the truthful capture, the accessible base of an adoption|
|`lvw/frontend/src/App.tsx`|the context of the document, the generations, the pending operation, the history, the restore and the export|
|`lvw/frontend/src/domain.ts`|the specification of the document, the export metadata and the identity of an operation|
|`lvw/frontend/src/domain.test.ts`|the cases of the mode, of the export and of the identity|
|`lvw/tests/test_workbench_save.py`|the eight obligations with the assertions of every finding|

The frozen contracts, the overlay, the DDL, `models.py`, `media.py`,
`service.py`, `provider.py`, `runtime.py`, the native bridge, the
resources, the dependencies, the PP01 to PP16 nodes, the built assets of
the frontend, `AGENTS.md`, `plans/` and `docs/` are untouched.

## 3. The test node inventory

The eight obligations of `lvw/tests/test_workbench_save.py` are
expanded with the assertions of every finding and they are `NOT_RUN`:

`test_uw01_six_editor_fields_survive_a_real_save`,
`test_uw02_a_restart_lists_and_reloads_the_same_document`,
`test_uw03_the_history_is_immutable_and_a_restore_creates_a_new_revision`,
`test_uw04_a_failed_write_a_stale_token_and_a_replay`,
`test_uw05_the_model_source_is_verified_and_kept`,
`test_uw06_the_independent_fields_survive_the_round_trip`,
`test_uw07_the_canonical_surface_is_unchanged`,
`test_uw08_the_feature_installs_and_fails_closed`.

The frontend cases of `domain.test.ts` and `api.test.ts` are `NOT_RUN`
as well, and the PP01 to PP16 nodes are READ ONLY and unchanged.

## 4. The unresolved risks

1. **The corrected bytes are not executed.**  The ACK of the previous
   batch is spent and a fresh candidate bound ACK is needed for the
   backend batch, the frontend type check, the unit tests, the build and
   the affected headless cases.
2. **The stable data root is a Windows path that WSL reaches through a
   DrvFs mount.**  The locking of SQLite on such a mount is not proved
   by a source argument: the two owned starts of the supported entry
   must show it, and the root binds the paths, the ports and the
   commands.
3. **The stored capture is resolved by a scan** of the snapshots of the
   document by their origin revision.  The history of one document is
   short and the scan is bounded by it, and no source owner was
   redesigned.
4. **The legacy identity of the earlier rows** still answers for
   another document of the same installation.  The new operations bind
   their method, their target and their original request, and the rows
   of the earlier candidates keep their own identity so that their
   replay still works.
5. **The delayed answers, the cancel and the ambiguous retry** are
   covered by the source of the new frontend assertions and they need
   the fresh headless run that the root binds.

## 5. The hygiene

The protected dirty report
`reports/v0-s3/product-gate0/implementation-integration-01/report.md`
still hashes `afc8425781d9cde06a72b691829ec5f71166242ceb3c28a16a8c4f0ffd0fa6eb`,
it is unstaged and unchanged.  The worktree has no other tracked
modification, no `*.sqlite3` exists in it and every unknown untracked
artefact is untouched.  No checkout, no reset, no clean and no bulk add
were used, and no unrelated file was staged.

The first failed batch, the first failed browser case and the successful
manual browser case stay preserved as history; their results are valid
for their observed scope only and none of them is rewritten.

十字段：当前坐标 R1/WP-R1-U3/WP-R1-U3-WORKBENCH-SAVE-01；本批完成独审R1-WB-01致命与R1-WB-02至08重大八项的一次性源码修正，含启动器稳定数据根、保存元数据与来源原子性、请求身份与可恢复重放、真实来源捕获、文稿与分析上下文分离、世代保护、完整历史恢复导出、工作台特征准入先失败关闭；最后通过门禁为PP01–PP16实际16PASS（候选fc14cc3d）与人工双世代UI用例PASS（候选19c79628）；当前阻塞门禁为修正后候选的有界后端与前端执行ACK；全局路线S3→V1准备→R1持久化后端→R1工作台保存重开→薄UI人工体验门槛；剩余封存后的后端批次、前端类型与测试与构建、启动器Windows双启动、真实有界无头用例、集中独审与人工签署；下一责任人为root协调者封存修正候选的执行边界并给ACK；无需新增人工授权（既有V1 COMPLETE03与GPU回收授权有效，资源就绪另计，人签另计）；证据目录reports/r1-persistence/workbench-save-01/correction-02.report.md与correction-02.receipt.json；精确停止原因为修正源码交付完成，等待root封存新ACK，未宣称Stage PASS。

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

# R1 persistence reentry-01: source candidate receipt

READY_FOR_RUNTIME_SEAL only.  This is an implementation receipt of the
workpack `WP-R1-U3-PERSIST-01` of the stage `R1`, the parent workpack
`WP-R1-U3`.  It is **not** a Stage PASS, not a Gate0 pass, not a product
acceptance and not an independent review verdict.  Nothing was imported,
compiled, collected, executed or opened against a database: the sixteen
oracles are `NOT_RUN`.

* source candidate (workspace branch `ljx418/lvw-v1-d0-implement`): `879c5240bb5b4da2382b38b1907f7f65588f0755`
* integrated candidate (parent is the root baseline `f1cd993f`): `000dada319b28d6d96319daf3e76671e42ad6b9a`
* root baseline of the reentry: `root_sha` `a8523b5e3180f286e1b12098d8d27b6533d0658e`, pins of `plans/packets/r1-persistence-reentry-2026-11-24/baseline.json`

## 1. The change list

The candidate is exactly the eight files of the frozen allow list of the
packet and of the decisions D5, and nothing else.  The three allowed
existing files are the semantic merge of the root bytes and the slice;
the five new files are the slice itself.

|file|state|sha256|
|---|---|---|
|`lvw/backend/app/main.py`|modified, semantic merge of the root wiring and the five canonical routes|`93e81cef5e7a4e75a5df22f84811474476966ebc638b82871f5174d16679fa70`|
|`lvw/backend/app/media.py`|modified, durable copy identity and the owned copy lifecycle|`62c9e31b55ecfd85cea2b5c89ca731df9900475d8d74eced8c932c3302cc3b76`|
|`lvw/backend/app/models.py`|modified, the exact canonical Shot, ShotCreate, Revision and RevisionCreate|`094d6e20be0653736240d9365a4ca8238e85a6eef93c557123425c1c0c7d70dd`|
|`lvw/backend/app/storage.py`|new, the owned SQLite, the version 1 core and the private tables|`4c2636aad6da397b2a0903e9ed28e56726f0d1db9278d61a1bfc438cf4ac5301`|
|`lvw/backend/app/repositories.py`|new, the only SQL owner|`391c567638458da71c9d57dfd96704e2a079f974d26dd68b58fc33d538c85dea`|
|`lvw/backend/app/revisions.py`|new, one content hash and one edit token|`a68683be8d96ed23b194aee001e477b440a8bb59794e66970d143a0feffa58d2`|
|`lvw/backend/app/shots.py`|new, the manual draft CAS and the immutable revision lifecycle|`1bf3aa298eb749c8c06b905ace987b3f530630595d5cdce811d61e0dde8f43e3`|
|`lvw/tests/test_r1_persistence_slice.py`|new, the sixteen oracles PP01 to PP16|`0a83a20f2f3d258b647800de41592e75cbacc4ffef4b675861f2cf24f502274e`|

The wiring of the root is preserved and is visible in the merged
`main.py`: the generation getter of the provider, the provider admission
guard, the runtime active job getter,
`AnalysisService(media, provider, runtime=runtime)`, the resource
cleanup route and the shutdown of the service and of the runtime.  The
whole file was not replaced by the historical workspace version.

## 2. The baseline synchronisation proof

The workspace branch carries two baseline commits before the candidate,
so that the diff of the candidate against the baseline is exactly the
slice and the cherry pick of the candidate onto the root is clean:

|commit|content|
|---|---|
|`15631f94`|the ten backend files of the root, byte for byte, and the three new root files `native_job.py`, `native_private.py` and `resource_cleanup.py`|
|`c7e55e0e`|the tree of the pure root backend: the slice is removed on purpose, so that the candidate is a self contained diff|
|`879c5240`|the source candidate, the eight files of the slice|

The pins of `baseline.json` were verified against the worktree:

* the nine `readonly_contract_pins` are `OK`, none drifted;
* the four `canonical_governance_pins` of the root are `OK`;
* the eighteen `root_backend_pins` are `OK` for the fifteen files that
  this slice does not touch, and the three that the slice does touch
  (`main.py`, `media.py`, `models.py`) carry the slice on top of exactly
  the pinned root bytes, which are the bytes of the parent commit
  `c7e55e0e`;
* the protected dirty report
  `reports/v0-s3/product-gate0/implementation-integration-01/report.md`
  still hashes to `afc8425781d9cde06a72b691829ec5f71166242ceb3c28a16a8c4f0ffd0fa6eb`,
  it was not read for its content, not staged and not changed.

The integrated candidate `000dada3` has the parent `f1cd993f` and its
diff against that baseline is exactly the eight files above, so the root
can fast forward the main branch onto it or cherry pick the workspace
candidate `879c5240`.

## 3. The production call path

One public path, no second owner and no bypass:

```
HTTP request
  -> main.py route (the canonical OpenAPI path, body and headers)
     POST /api/v1/media                 -> media.ingest(file, idempotency_key)
     GET  /api/v1/media/{id}            -> media.get(id)
     POST /api/v1/shots                 -> shots.create_shot(body, idempotency_key)
     GET  /api/v1/shots/{id}            -> shots.get_shot(id)
     PUT  /api/v1/shots/{id}            -> shots.update_shot(id, body, if_match)
     POST /api/v1/prompts/revisions     -> shots.append_revision(body, idempotency_key, if_match)
     GET  /api/v1/prompts/revisions     -> shots.list_revisions(shot_id, limit, cursor)
     GET  /api/v1/prompts/revisions/{id}-> shots.get_revision(id)
  -> shots.ShotService   the manual CAS of the draft and of the head
     -> revisions.py     ONE content hash of a canonical PromptSpec, ONE edit token
     -> repositories.py  the only SQL owner, every statement parameterised
        -> storage.py    ONE connection per operation, BEGIN IMMEDIATE, busy timeout <= 2 s
```

The rules that the path keeps, as they are frozen in `02-architecture-and-ownership.md`:

* only a fresh empty database is bootstrapped, and the bootstrap is one
  transaction; an unknown, a foreign, a malformed or a non empty
  unversioned database is read and refused before any persistent schema
  or data write, so nothing is recreated, dropped or upgraded, and even
  the WAL pragma is applied on a supported database only;
* the compare and the update of a compare-and-set are one write
  transaction; an append of a revision inserts the immutable snapshot,
  moves the head, adopts the snapshot as the draft, changes the token
  and records the idempotency in that one transaction;
* an idempotent replay returns the original resource without a duplicate
  revision and without a movement of the token, even when the
  precondition of the first call is old by now; a changed payload is
  always `409 IDEMPOTENCY_CONFLICT`;
* `POST /api/v1/shots` creates no revision and no head; `PUT` updates
  the draft, the title, the validated media association and the token
  only, and never moves the head nor rewrites the history;
* the analysis path never writes a shot nor a revision, and the manual
  path never calls the provider nor the runtime;
* `model_adopted` is parsed and refused with `422
  MODEL_ADOPTION_REQUIRES_BOUND_RUN`; the source run of a manual
  revision is `null` and no provenance is ever forged;
* the hash of the original upload and the hash of the sanitised copy are
  two different facts and are stored as two different facts, and the
  committed copy of a media is never deleted through the store.

The stable errors of `stage-control.json` are the ones of the packet:
`SHOT_NOT_FOUND` 404, `REVISION_NOT_FOUND` 404, `MEDIA_INVALID` 404 and
422, `IDEMPOTENCY_CONFLICT` 409, `PRECONDITION_REQUIRED` 428,
`ETAG_MISMATCH` 412, `REVISION_PARENT_MISMATCH` 409,
`MODEL_ADOPTION_REQUIRES_BOUND_RUN` 422, `DATABASE_UNSUPPORTED_VERSION`
503, `DATABASE_SCHEMA_INVALID` 503, `DATABASE_BUSY` 503 and
`DATABASE_UNAVAILABLE` 503.  The list route answers `404
SHOT_NOT_FOUND` for an unknown shot, which the canonical OpenAPI allows
on that route.

## 4. The AST results

`ast.parse` only, on the eight files of the candidate.  No import, no
compile, no collection, no database, no model, no GPU, no network, no
media file and no process scan were executed.

|file|parse|functions|classes|
|---|---|---|---|
|`lvw/backend/app/main.py`|OK|27|0|
|`lvw/backend/app/media.py`|OK|18|2 (`_OwnedMedia`, `MediaStore`)|
|`lvw/backend/app/models.py`|OK|0|15 (the canonical set plus the four new types)|
|`lvw/backend/app/storage.py`|OK|12|1 (`Database`)|
|`lvw/backend/app/repositories.py`|OK|15|1 (`Repository`)|
|`lvw/backend/app/revisions.py`|OK|6|0|
|`lvw/backend/app/shots.py`|OK|14|1 (`ShotService`)|
|`lvw/tests/test_r1_persistence_slice.py`|OK|42|4 (`ForbiddenProvider`, `ForbiddenRuntime`, `CountingProvider`, `AuthorizerDatabase`)|

The sixteen test functions are present and their node identifiers are
the ones of `reports/r1-persistence/packet-01/04-acceptance-matrix.json`,
verbatim.  The oracle of every node is the one of that matrix.

## 5. The sixteen oracles: NOT_RUN

|node id|status|
|---|---|
|`lvw/tests/test_r1_persistence_slice.py::test_pp01_unknown_schema_fails_closed`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp02_core_bootstrap_reopen`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp03_public_manual_restart`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp04_upload_restart_copy_identity`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp05_durable_idempotency`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp06_cas_preconditions`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp07_concurrent_cas_one_winner`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp08_revision_atomic_head`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp09_revision_immutable`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp10_revision_pagination_boundaries`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp11_head_transaction_rollback`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp12_unicode_locks_and_injection`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp13_upload_commit_failure_cleanup`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp14_media_path_and_copy_failure`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp15_database_busy_unavailable`|NOT_RUN|
|`lvw/tests/test_r1_persistence_slice.py::test_pp16_existing_api_compatibility`|NOT_RUN|

The denominator stays 16.  No oracle is skipped, no denominator is
reduced and no source node is counted as a pass.

## 6. The known risks and the open questions

1. **The behaviour is a static argument only.**  No oracle was executed.
   The first bounded CPU batch under the sealed DB aware guard is the
   first real evidence of this slice; until it exists, nothing here is
   proved.
2. **PP07 depends on the busy timeout.**  The loser of the race waits
   for the write lock with a bounded busy timeout of two seconds.  A
   heavily loaded machine could turn the loser into a `503
   DATABASE_BUSY` instead of the expected `412 ETAG_MISMATCH`.  The
   write transaction of a draft update is a few milliseconds, so the
   margin is wide, but the failure would be visible and would have to be
   corrected at the same root cause.
3. **PP11 and PP13 use a closed private seam.**  The real database
   faults are produced by a SQLite authorizer on a subclass of the
   owned `Database` that overrides the private `connect`.  The failure is
   a real SQLite refusal and not a faked one, but the seam is a test
   subclass and not a production hook.
4. **The media store no longer deletes a file on `discard`.**  The
   packet forbids the deletion of a committed canonical copy; the only
   caller of `discard` was the in memory upload idempotency, which the
   durable idempotency of the `media.upload` scope replaces.  The
   existing route answers are unchanged: the same key with the same
   payload returns the original media, the same key with another payload
   is `409`.
5. **The list route answers `404` for an unknown shot.**  The canonical
   OpenAPI allows `404` on that route and the packet lists
   `SHOT_NOT_FOUND` as `404`, but the canonical body of the list route
   does not name the error code.  The choice is recorded here so that
   the independent review can judge it.
6. **The cursor is bound to its shot.**  A cursor of another shot is
   `422`, a malformed cursor is `422`.  A record list across the shots,
   which the thin UI package of `ui-obligations.md` will need, is not in
   the canonical contract of this slice and is not implemented here; it
   is a contract question for the root, not a silent extension.
7. **The storage of the model runs is still not there.**  The first
   package does not persist a job, an attempt or a model run, so the
   adoption of a bound model result stays refused.  The durable source
   of a model adoption needs the frozen owner and the compatible source
   scheme of the next package.
8. **The workspace is a branch of an older base.**  The other files of
   the tree of the branch are the ones of the older base; the backend
   is the root backend, byte for byte, and the candidate is the
   integrated commit `000dada3` whose parent is the root baseline.  The
   affected regressions are therefore to be frozen and run against the
   integrated candidate, where the whole root test set is present.

## 7. The request to the root

The candidate is sealed by its SHA and its file hashes, the sixteen
oracles are `NOT_RUN` and the state is `READY_FOR_RUNTIME_SEAL`.  The
next step belongs to the root: freeze the actual executor bytes, the
exact pytest argv, the environment, the private scratch and output roots
and the validity, and give the candidate ACK, exactly as the reentry
plans it, before any import, collection, test or database open.  The
existing N1 guard that denies SQLite is neither removed nor weakened.

No new human authorisation is requested by this receipt: the existing
V1 `COMPLETE03` authorisation and the GPU reclaim authorisation remain
active, the actual resource readiness is a separate matter, and the
human experience signature stays a separate gate.

十字段：当前坐标 R1/WP-R1-U3/WP-R1-U3-PERSIST-01/GATE1_R1_PERSISTENCE_SOURCE_INTEGRATION；本批完成PP01–PP16后端持久化切片的源码与测试源码在root后端基线上的整合，未执行任何导入/编译/收集/测试/数据库打开；最后通过门禁为统一切片UM10与范围人签（候选621b1bf）；当前阻塞门禁为R1_PP16_PENDING_INTEGRATED_CANDIDATE_AND_EXECUTION_ACK；全局路线S3→V1准备→R1持久化后端→薄UI保存重开→人工体验门槛；剩余候选封存后的有界CPU执行PP01–PP16、受影响既有回归、集中独审与后续人工签署；下一责任人为root协调者封存DB感知执行边界并给候选执行ACK；无需新增人工授权（既有V1 COMPLETE03与GPU回收授权有效，资源就绪另计，人签另计）；证据目录reports/r1-persistence/reentry-01；精确停止原因为实现源码交付完成，等待root封存执行边界并给候选ACK，未宣称Stage PASS。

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
from the authoritative `plans/execution-control.json` of the root
(`updated_at` `2026-11-24T03:57:37.110218+00:00`).  The four role
statuses are in `receipt.json` of this directory.

# R1 workbench save and reopen: the source composition 01, the preparation only

READY_FOR_REVIEW only.  This is the **source** preparation of the focused
composition of the changed frontend with the model origin, of the internal
workpack `WP-R1-U3-WORKBENCH-SAVE-01` of the stage `R1`.

It is **not** a Stage PASS, not a Gate0 pass, not a product acceptance, not
an independent review verdict, not a human signature and not a browser
acceptance.

**Nothing was executed.**  No import, no compile, no collection, no test, no
type check, no build, no service, no browser, no model, no GPU, no network and
no resource query were used for this preparation.  The two new Python files
were inspected as **text and AST only** (`ast.parse`, no import, no
execution); the three JSON files were parsed as JSON only.

* the product candidate that this composition would exercise:
  `2ccb7f943de5c67e58469eb34c7e7835feebda6c`
* the parent of that candidate: `b447a1222003095179cb27b9be0f10fa9830517e`

## 1. The two corrections that the root required

### 1.1 The navigation of the actual native entry

`reports/r1-persistence/workbench-save-01/run-result-03.receipt.json` and
`run-result-03.report.md` name `workbench-browser-02` as the evidence of the
actual Windows entry.  **That navigation is wrong.**  The authoritative
evidence of the actual native entry is `reports/r1-persistence/native-entry-02`
(its `prepared.json`, `request.json`, `root-ack.json`, `root-verification.json`,
its `controller/` and its `received/`).

The historical receipt bytes are **preserved**: `run-result-03.*` and
`build-provenance-03.receipt.json` are not rewritten, not edited and not
removed.  The correction is recorded **here**, in this new plan, and the
composition itself does not repeat the native entry: the launcher, the
retention and the native owner are unchanged by the candidate, so the
composition is a **focused composition of the changed frontend with the model
origin** and NOT a repetition of the closed native matrix.

### 1.2 The digest of the removed asset

The removed asset `lvw/frontend/dist/assets/index-DBJIyhqR.js` has **no
sha256 of its previous contents in the new delivery**.  The digest
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` that was
reported with the final candidate is the digest of an **empty file** and it is
**withdrawn**: it is **not** a proof of the previous contents of the removed
asset.

The facts are these, and they are kept apart:

|fact|where it lives|
|---|---|
|the removed path is absent from the tree of the candidate `2ccb7f94` and present in the tree of its parent `b447a122` — the tree diff is the only proof of the removal that this delivery offers|`git diff b447a122 2ccb7f94`|
|the sha256 of the previous contents of that asset is `d9db25bf738b677c07951dfeafa482240e627c7afcc4b8cb8fd7bb9bf31f7e2f`, recorded when that asset was integrated|the prior immutable receipts: `workbench-save-01/build-provenance-02.receipt.json`, `workbench-save-01/run-result-02.report.md`, `workbench-save-01/correction-04.receipt.json`|
|the new delivery lists the removed path as a removed path and carries **no** digest for it|`workbench-save-01/build-provenance-03.receipt.json` (`obsolete_assets_removed`)|

## 2. The inventory of this preparation

All the files are **new** and they are in the new directory
`reports/r1-persistence/source-composition-01/`.  **No old script and no old
evidence was touched.**

|path|sha256|what it is|
|---|---|---|
|`composition-case.py`|`1d2b909d8fdf3446393baf670db4e1088221a42975f60d3afb2fb9f7ccea8ba0`|the browser case: generation A and generation B, 884 lines|
|`composition-lifecycle.py`|`2c0a6697f8193d2323f4716c2e7fde5264a2e18d33da83ddca9f79d572c85d48`|the two owned API generations, 416 lines|
|`composition-plan.json`|`04a8eccd4f560a97edcc8bf18ff3e6255c5bbfee3d59184713467e81edb68c93`|the distinctive sentinels of the case|
|`ack-requirements.json`|`822ee0277b86b3a1898d5b828791e2948eee36dbe09163fbb83a8efcfd4ec816`|the exact contract of the frozen ACK that the root must issue|
|`controller-request.template.json`|`d9929237980dba8f1dce5e3c9e0e1e15d211acab49e25419aa3ae5b35d185d1d`|the exact shape of the request of the accepted bounded_exec controller|

This document, `plan.md`, is the sixth file of the delivery; it carries the
corrections, the mapping of the oracles and the exact contract of the ACK.
Its own digest is in the receipt of the commit that carries these six files.

### 2.1 What is reused and what is **not** re-implemented

|concern|where it comes from|
|---|---|
|the browser accounting (the observation of the own descendants and the proof that none of them is active after the close)|**borrowed** from the accepted `reports/r1-persistence/ui-correction-02/browser-case.py` through `runpy`, exactly like the accepted `ui-correction-02/context-case.py` borrows it.  It is **not** copied and it is **not** rewritten|
|the two owned API generations (one API child per generation, its own PID and birth, the graceful shutdown, the absence of its listener, the reap of the exact child)|the mechanics of the accepted `ui-correction-02/browser-lifecycle.py` and of the accepted `reports/r1-persistence/workbench-browser-lifecycle.py`|
|the deadline owner of the single child|the **accepted** `reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py`, **unmodified**|
|the **budget** of the ONE model action|the **existing** budget owner `tools/local_program_authority.py` and the real `program02.sqlite`.  The lifecycle does **not** reserve, does **not** settle and does **not** close anything: it only **reads** the ledger in the read only mode and it records the reserved child.  The product itself debits the model action through the environment it already reads (`LVW_REQUIRE_BUDGET=1`, `LVW_AUTHORIZATION_CHILD`, `LVW_PROVIDER_LEDGER`)|
|the **runtime owner** of the provider|the **existing** runtime of the product: the public controls `POST /api/v1/runtime/ollama/start` and `POST /api/v1/runtime/ollama/stop`.  The lifecycle never starts and never stops a provider by itself, it never builds a launcher and it never becomes a native owner.  A refusal of the runtime is recorded as a refusal|
|a new guard, a new harness or a new platform|**none**; there is no other mechanism in this directory|

### 2.2 The runtime preparation facts of the root that this design reuses

The root's own preparation is in
`reports/r1-persistence/source-composition-preparation-01.json` and its
staging is in `reports/r1-persistence/source-composition-01/source-staging.json`.
They are **preparation facts and not execution permission**
(`"execution_authorized": false`).  This design reuses them as they are:

|fact of the root|how this design uses it|
|---|---|
|the candidate `2ccb7f94` is staged as 146 Git blobs in the NTFS private source `wb-source-4ueo7li_`, the file hashes and the built assets are bound there|the ACK binds that private source as the `pack_root` and its `static_root`; the case refuses a page that does not serve the bound built script|
|the image `reports/unified-media/dev-image.png` has the sha256 `b0303b157ecb6e9f07ae83c460813a743ad4f18e9be83b92abd6ecf4c919e817`|the case verifies that digest itself and it refuses any other image|
|the provider endpoint is `http://127.0.0.1:11434/api/chat` and the model tag is `gemma4:26b`|the lifecycle passes them to the real `Settings`; the port is asserted to be the one of the provider contract|
|the expected digest of the previous verified local run is `5571076f3d70050487b26b341705799e0ab29b808164f90d20d4cf84f699d251`, and it **must be freshly verified before the inference**|the ACK binds a fresh verification of the digest with its instant and its method; the previous run is **not** the evidence of the current availability.  The product does not carry the digest in the run, so the case records that fact and the ACK is the digest evidence|
|the budget owner is the existing `tools/local_program_authority.py` and the real `program02.sqlite`, with `LVW_REQUIRE_BUDGET=1`, `LVW_AUTHORIZATION_CHILD` and `LVW_PROVIDER_LEDGER`|see 2.1; the reservation is read only and it is never re-implemented|
|the runtime owner is the existing `RuntimeController` and its native original handle protocol, with the public runtime controls and no new launcher, proxy or native owner|see 2.1; the start and the release of the provider happen only through the public controls and only when the ACK binds them|
|the proposed maxima are one model call, one provider call, two API starts, one ollama start, two headless browser starts and no full checkpoint|they are the budget of 3.1 and they are the budget that the ACK binds|
|the known idle Comfy cache was unloaded through its official API after the exact birth, listener and empty queue checks: 21696 MiB free and no process killed|it is a **preparation fact**.  The case never loads a model, never reclaims a GPU and never stops that process|
|seven active reservations remain charged and none was reset or reclaimed|the case does not touch the ledger and it does not reset any counter|


## 3. The exact proposed command, input, output and budget shape

The controller request is the accepted `LVW_BOUNDED_CHILD/1` shape and it is
in `controller-request.template.json`.  The `<...>` are the placeholders that
the frozen ACK supplies.

```
argv      = [<python>, -B, <abs>/reports/r1-persistence/source-composition-01/composition-lifecycle.py,
            <abs>/reports/r1-persistence/source-composition-01/root-ack.json]
cwd       = <abs>/LVW_Prompt_Service_MasterPack_v2.0.0
output    = <abs>/reports/r1-persistence/source-composition-01/controller
            {intent.json, child.json, receipt.json, stdout.log, stderr.log}
wall      = 290 s, term grace 1 s, kill grace 1 s
```

The evidence root is the fresh private directory of the ACK and it holds:

|artefact|what it proves|
|---|---|
|`execution.claim`|the case ran once and only once|
|`budget-reservation.json`|the state of the reserved child of the **existing** budget owner, read in the read only mode; the case never reserves, never settles and never closes it|
|`provider-start.json`, `provider-release.json`|the answers of the **public** runtime controls of the product; a refusal is recorded as a refusal|
|`A-api.stdout.log`, `A-api.stderr.log`, `B-api.stdout.log`, `B-api.stderr.log`|the real access log of the two generations and the real shutdown of the two API children|
|`A-media.exchange.json`|the original upload request and response|
|`A-analyze.exchange.json`|the original analysis request and response, with its `Idempotency-Key`|
|`A-job.json`, `A-job-final.json`|the real job and its real terminal state|
|`A-model-run.exchange.json`|the original model run, its attempt, its digests and its raw response|
|`A-model-identity.json`|the model tag of the run, the fact that the product carries **no** digest in the run and the fresh digest verification that the ACK binds|
|`A-model-digest.json`|the **fresh observation** of the installed model: the raw answer of the one read only GET of the tags, the instant of the observation and the observed digest, kept apart from the expectation of the ACK|
|`A-manual-baseline.json`|the six strings, the canonical specification and the source marker of the manual draft|
|`A-manual-export.json`, `A-after-analysis-export.json`|the exported source **before** and **after** the analysis: they must be identical|
|`A-save-manual.exchange.json`, `A-save-adopted.exchange.json`, `A-save-edited.exchange.json`|the three original saves of generation A, with their exact request sources|
|`A-adopted-document.json`, `A-history-after-edit.json`, `A-human-revision.json`|the stored capture of the adoption and the real history after the ordinary edit|
|`A-final-document.json`|the truth **before** the shutdown: the whole document, the six strings, the whole specification, the stored source and the complete list of the history identities.  Generation B compares the reopened document against **this** snapshot and not only against its own current record|
|`A-provider-start.json`|the original answer of the **public** runtime start, used by the case through the user interface|
|`A-provider-release.json`|the terminal proof of the provider generation: the raw answer of the public stop, the raw answer of the public status and the known terminal.  It is written by the case BEFORE the browser accounting of the phase closes, and the lifecycle reuses it|
|`A-generation-a-summary.json`|the facts that generation B reads: the document, the run, the origin, the revisions and the digest of the raw|
|`B-model-listener.json`, `B-model-state.json`|the real model state of the second generation|
|`B-reopened.json`, `B-history.json`, `B-save-edited.exchange.json`, `B-export-saved.json`, `B-export-dirty.json`|the reopened document, its history, the save and the two exports|
|`provider-release.json`|the release of the provider, **only** when the ACK binds its ownership|
|`lifecycle-result.json`|the two generations, their PID and birth, their reap and their listener|
|`{A,B}-composition-result.json`, `{A,B}-desktop.png`|the checks, the failures, the dialogs, the browser errors and the blocked external requests|

### 3.1 The budget

|budget|value|
|---|---|
|API starts|2|
|headless browser lifetimes|2 (one per generation, each with a **fresh private profile**)|
|model actions|**1** (the analysis of generation A)|
|GPU actions|0 (the case never loads, starts or stops a model)|
|full checkpoints|0|
|wall seconds|290, with the inference timeout, the startup and the shutdown reserved explicitly|

The **three counts are kept apart** and none of them is the model action
evidence of another one:

|count|where it comes from|what it proves|
|---|---|---|
|`analyze_post_count`|the HTTP access log of the two API generations|the number of the analysis **requests**.  It is never labelled as the model action|
|`provider_action_ledger.provider_call_started`|the **action ledger of the provider**, the file of JSON lines that the provider itself appends (`provider_call_started`, `provider_response_received`, `provider_call_failed`)|the number of the real inference **sends**|
|`mother_child_debit_delta`|the `calls` column of the reserved child of the **existing** budget owner in the real `program02.sqlite`, read in the read only mode before and after|the number of the model actions that the **mother child** was debited|

All three must be exactly one, and they are three separate facts.  The seven
active reservations that are already charged stay untouched: the lifecycle
never reserves, never settles and never closes a reservation.

## 4. The consolidated static preflight of the root and what this source does about it

The root read this source as text and returned **one** consolidated
correction.  All seven points are answered here and none of them is answered
by a change of the product.

|#|the point of the root|what this source does now|
|---|---|---|
|1|the phase never navigated the page: it fetched the index through `context.request` but never called `page.goto` before the title and the list|the phase now performs the **actual same origin navigation** (`page.goto(base + "/")`), it awaits the rendering of the title and of the list, and it keeps the built script check|
|2|`context.request` has no base URL, and the event recorder loop only slept and might not pump the sync callbacks|the readiness and the job reads use **absolute same origin URLs**, and the analysis response is captured with **`page.expect_response` around the one click**.  There is one analysis and there is no retry and no fallback|
|3|there is no Ollama service, the settings omitted the executable, the bare Linux PID `SIGTERM` path was wrong, and the cleanup must not be inferred|the **bare PID path is gone**: the provider is started, when the ACK binds it, by the **case through the public runtime control of the user interface**, it is released only through the **same** public control, and the lifecycle passes the **bound `ollama_executable`** to the real `Settings`.  The terminal of the generation must be **known**: the state after the stop must be `stopped` with an absent listener; a refusal and an unknown terminal are **failures**, and the unknown terminal additionally asks the production owner for its cleanup through the public cleanup control.  No preexisting external service is ever killed and no cleanup is inferred from the closing of the API or of the browser|
|4|generation B must not require the in memory run endpoint to answer 200 after the restart|generation B **never** calls `/api/v1/model-runs/{id}` again.  It verifies `stored.source.model_run.raw_response` and the source identity against the **immutable captured source** of the pre shutdown snapshot, both immediately after the reopen and after the new human save.  The product is not changed to satisfy an invalid expectation|
|5|the assertions must be strengthened without adding calls|the terminal job must be `succeeded` **and** `resource_state == "released"`; its `result_ref` must be the identity of the real run; the attempt of the run must be the attempt of the job; the digest of the media must be the digest of the input of the run; the model of the readiness and the model tag of the run must be the **bound** model, and the fresh digest verification is recorded as it is.  The real inference is counted from the **action ledger of the provider** and from the **debit of the mother child**, not from the HTTP counter.  The edits, the saves, the reopen and the exports call no model|
|6|the truth of generation A must be persisted before the shutdown and generation B must be compared against **that** snapshot|`A-final-document.json` holds the whole document, the six strings, the whole specification, the stored source and the complete list of the history identities.  Generation B compares the reopened editor, the whole specification, the source and **every** original history identity against that snapshot, and it adds only its one descendant afterwards|
|7|a thrown failure must still leave a phase result and the observed cleanup, and the docstring must not claim that the case never starts a browser|the case catches everything, writes `{phase}-composition-result.json` with `FAIL` or `NOT_RUN` **and** the error, and the borrowed accounting writes its own file in its `finally`.  The docstring now says that the case starts **one headless browser of its own**, bounded and accounted, and that it never starts a service, a provider or a model.  The lifecycle keeps the three counts apart|

## 5. The three remaining source defects of the second review of the root

The root read the immutable source `577094d9` against the product `2ccb7f94`
and returned three concrete defects.  All three are fixed here and nothing
else was changed.

|#|the defect|what the source does now|
|---|---|---|
|1|the history route answers a **page** (`data.items` and `data.next_cursor`) and the case iterated the page as if it were a list of the records, so the run would have reached its expensive analysis and failed there|`Composition.history` now reads the page, returns its `items` and **asserts that the cursor is empty**, because this case is bounded to at most five revisions.  The production API is **not** changed to match a broken expectation, and the owner of the route stays `workbench.list_document_revisions`|
|2|the digest of the model was only copied from the ACK into the report; nothing observed the model that is really installed, and a future observed digest cannot be frozen into a prior immutable ACK|the ACK keeps the **expected** tag and digest.  After the public runtime start succeeds and **before** the one analysis, the case performs **ONE explicitly bound read only GET** of `http://127.0.0.1:11434/api/tags` **from the test executor and not from the product**, selects the exact expected tag **uniquely**, compares its actual digest with the ACK, and writes `A-model-digest.json` with the raw response, the observed instant and the observed digest **separately** from the expectation.  There is no preload, no chat, no show and no inference, no replacement provider and no dynamic edit of the ACK.  The digest of the previous verified run is the expected identity only, never the observation|
|3|the release of the provider returned a record, but nothing **required** a known terminal, and a failure of the release could skip the exact termination of the API child|the known terminal is now **mandatory**: the release must report `known_terminal` before the second generation and before any PASS, otherwise the run FAILS.  The `finally` of the API child is restructured: the public release is wrapped in its own `try/except`, so its failure can never skip the exact termination, the reap and the writing of the outcome.  The **first** failure of the release is kept in the record and it is never erased by a later successful cleanup.  The public cleanup route of the product is used as it is, its owner is not redesigned, no Linux PID kill of a provider exists and the success is never inferred from the closing of the browser or of the API|
|4|the borrowed `browser_accounting` observes **every** new descendant of the case, the Windows wrapper of the provider among them, and it rejects a descendant that is still alive; the lifecycle stopped the provider only **after** the case returned, that is after that accounting had already closed|the release of the provider generation now happens **inside the case, at the end of the generation A and before the accounting of the phase closes**, through the same public runtime control, and it writes its raw proof: `A-provider-release.json` with the answer of the stop, the answer of the status and the known terminal.  The **lifecycle reuses and verifies that proof** and it does **not** issue a redundant stop of an already released generation; it requests the fallback cleanup of the production owner only when the proof is missing or its terminal is unknown.  The accepted accounting source is **unchanged**, no child is excluded and its alive check is not weakened, and the unconditional cleanup of the API child stays|

## 6. The run 01 and the launch environment split

The frozen ACK of the root was executed **exactly once**, with the exact
command of the root and the accepted controller.  It **FAILED** and it is
**terminal**: it is never replayed.

|fact|value|
|---|---|
|the controller receipt|`EXITED_NONZERO`, returncode 1, reaped true, timed_out false, no cancel signal, no controller error, 6.47 s of the 290 s deadline|
|the failing obligation|the headless browser of the generation A never started: the pinned chromium was launched and died with `SIGTRAP` before any page existed|
|the downstream obligations|**NOT_RUN**: the navigation, the ONE analysis, the fresh digest observation, the explicit adoption, the correction 06 oracle, the pre shutdown snapshot, the reopen and the two exports|
|what was NOT consumed|no model action, no inference, no provider generation, no GPU allocation; the reserved child `r1-workbench-source01` is still ACTIVE with `calls = 0` and it was **not** settled and **not** reset by the implementation|
|the cleanup|the API child answered `/health` 200, the public cleanup answered 200 with `blocked` and `RUNTIME_NOT_OWNED` because there was no provider generation of ours, the API child shut down gracefully, was reaped with `returncode -15` and its listener is absent; the borrowed accounting observed no surviving descendant|
|the known terminal|**not proven**, and the first failure was kept: the case never reached its own release, the proof was missing, the fallback cleanup was requested and the unknown terminal stayed a failure|
|the processes|gone: the lifecycle, the API child and the chromium are all absent, and neither the API port nor the model port has a listener|

The cause was then narrowed by the root with a bounded two probe
differential, each probe once, with the same pinned Python and Chromium, the
same persistent launch arguments and fresh Linux profiles, and **only the
temporary directory differing**: the Linux temporary directory **passed** the
startup and a local JavaScript check, and the NTFS temporary directory
**failed** with the same `SIGTRAP`.  The persistent launch in general is not
blamed and the harmless cpufreq log lines are not the cause.

The source correction is therefore a **split of the launch environment** and
nothing else:

* `composition-lifecycle.py` accepts an optional `api_environment` of the
  frozen ACK and merges it **only** into the `Popen` environment of the API
  child.  The environment of the **case** and of the **browser** is the
  environment of the ACK and it is not changed.  The budget and the ledger
  environment of the provider reach the API child unchanged.
* the root binds `TMPDIR`, `TMP` and `TEMP` of the case and of the browser to
  a fresh **Linux** scratch, and the API child carries the fresh **native
  NTFS** scratch of the Windows original handle generation.
* the persistent browser mode, the borrowed accounting and every cleanup
  guard stay exactly as they were reviewed.  There is no new owner, no new
  harness, no new browser and no change of the product, of the contracts, of
  the tests or of the native owner.

## 7. The run 02 failure and the four source repairs

The run 02 was executed **exactly once** and it **FAILED at an oracle of this
source**, not at a behaviour of the product.  It is terminal and it is never
replayed.

|fact|value|
|---|---|
|the controller receipt|`EXITED_NONZERO`, returncode 1, reaped true, 16.68 s of the 290 s deadline|
|the failing oracle|the case required a non null attempt in the **accepted** answer of the analysis.  The accepted answer is `202` with the job `queued`, `resource_state unknown`, `attempt_id null`: the attempt of a job is assigned when the job really starts, so the accepted answer was never the attempt oracle.  The production API is correct and it was not changed|
|the consequence|the case died while the model was still working.  The provider generation was therefore never released, the borrowed accounting rejected the live wrapper, the fallback cleanup of the production owner was refused with `409 RESOURCE_BUSY` and the API child had to be force killed, so the terminal of the provider generation was **not** proven|
|what was proven|the navigation, the served built script `index-CewXPZLf.js`, the public runtime start, the readiness, **the fresh digest** `5571076f...` observed against the bound expectation, the manual save with its canonical specification and the real upload of the pinned image|
|what was consumed|exactly ONE model action: the action ledger of the provider records one `provider_call_started` with the digest of the pinned image and **no** `provider_response_received`; the reserved child `r1-workbench-source02` now reads `calls = 1` and it stays active, unsettled and unreset by the implementation|

The four repairs of the root, and nothing else:

|#|the repair|what the source does now|
|---|---|---|
|1|the accepted job is tracked and the attempt belongs to the terminal state|the accepted job id is tracked immediately after the `202`.  The accepted answer is recorded with the note that its attempt may be null and that it is **never** the terminal attempt oracle.  The terminal job is awaited through the public GET and then the terminal facts are required: a non null `final.attempt_id`, `final.attempt_id == ModelRun.attempt_id`, `final.id == ModelRun.job_id`, `succeeded` with `resource_state == released`, and `final.result_ref == run.id`|
|2|the cleanup runs on both paths and the primary failure survives it|the provider handling now runs in the `finally` of the phase, **inside** the borrowed accounting block, on success and on failure alike.  The primary failure of the phase is caught and kept apart, the failure of the accounting or of the cleanup is recorded as a **secondary** diagnostic, and the primary one is the exception that leaves the case.  Neither diagnostic erases the other and the accounting is not weakened|
|3|a job that is still running is cancelled once through the public control|the submitted job that is not terminal when the phase ends is cancelled **once** with `POST /api/v1/jobs/{id}/cancel`, with `X-LVW-Control: local-ui` **and** a stable `Idempotency-Key`, exactly as the candidate requires.  The real public job is then awaited for a bounded 30 s and its terminal and its released resource are recorded.  Only then the production owner is asked for the release of **its own** generation, through the public runtime control, and it decides the permission.  If no owned generation was ever created, that is recorded as `NOT_CREATED` with the actual returned runtime state.  Nothing is sent twice, no provider PID is signalled and a missing or unknown terminal stays a failure with its raw evidence|
|4|the API child is still reaped unconditionally and the ordering is fixed|the unconditional shutdown, the reap and the writing of the outcome stay after the provider handling and after all the partial evidence.  The forced kill of the run 02 was the consequence of the analysis that was never cancelled; the repair is the ordering of the case, not a longer timeout and not a bypass of the admission of an active job.  The case stays at the 290 s bound and the inference and the cleanup time are reserved explicitly|

### 7.1 The audit of the remaining assertions against the real DTOs

The assertions were checked against the real contracts **before** any new run,
and not after it:

|what the case asserts|where the truth comes from|
|---|---|
|`readiness.model`, `readiness.ready`|the public readiness of the product: `{ready, model, reason, loaded}`|
|`job.id`, `job.status`, `job.resource_state`, `job.attempt_id`, `job.result_ref`|the `Job` DTO of the product.  The accepted answer is `queued` with a null attempt and the terminal answer carries the attempt, the released resource and the result|
|`run.id`, `run.job_id`, `run.attempt_id`, `run.model_tag`, `run.input_sha256`, `run.raw_response`, `run.parsed_spec`|the `ModelRun` DTO of the product|
|`media.id`, `media.sha256`|the `MediaRef` DTO of the product|
|`document.shot.id`, `document.shot.spec`, `document.revision.id`, `document.revision.parent_id`, `document.revision.author`, `document.editor`, `document.source.origin_revision_id`, `document.source.model_run.id`, `document.source.model_run.raw_response`|the `Document` DTO of the workbench, whose `source` is the `SourceCapture` with the full `ModelRun`|
|the history is a **page**|`DocumentPage` with `items` and `next_cursor`; the case reads the items and requires an empty cursor, because this case is bounded to at most five revisions|
|the export metadata|the own export of the frontend, which is not a backend DTO|

## 8. The oracles, mapped to the requirement of the root

|requirement of the root|what the case proves|
|---|---|
|1. fresh private source, data, scratch, evidence and browser profile; the same `create_app` and the production owners; the default legal loopback provider; no mock and no fabricated job; the installed headless chromium and the non private `reports/unified-media/dev-image.png` **only after a future ACK hashes it**|the lifecycle creates a data root that **does not exist yet**, a fresh scratch root, a fresh evidence root and a fresh browser profile per generation; the API child is the real `create_app`; the image is refused with `NOT_RUN:IMAGE_HASH_MISMATCH` when its digest is not the bound one; the case refuses a page that does not serve the bound built script|
|2. generation A: a UI upload and **exactly one** public image analysis, a real succeeded and released job, a real run, a matching non null attempt, the input and media digests and the parsed spec; the original raw responses and the source digest are preserved; a refusal, a denial and an unavailable model are failures and are never replaced by a fixture|the count of `POST /api/v1/jobs/analyze` is exactly one, in the browser and in the access log of the API; the attempt of the run is the attempt of the job; the `input_sha256` of the run is the `sha256` of the media; the parsed spec exists; the raw response is kept as it was and its digest is compared again in generation B; a job that is not `succeeded` stops the case|
|3. before the explicit adoption, the analysis does not alter the distinctive manual draft and does not silently mark its source as adopted; the exact six strings and the specification baseline are captured; then the machine suggestion is adopted explicitly and saved; the saved capture, the origin, the source run, the revision, the head and the whole editor and specification are recorded; the raw is unchanged; the lineage is read from the real public reads|the six strings and the canonical specification of the manual draft are captured before the analysis; after the analysis the six strings are equal, the exported bytes are **identical**, the head did not move, the stored source has no model run, and the header says `等待你采纳` and **not** `已采纳到人工稿`; the adoption is an explicit click, and its save carries the source `{model_adopted, <run id>, null}` and the whole editor|
|4. the ordinary subsequent text edit and save create **exactly one** human revision, whose parent is the prior saved head, whose origin is the **same** original adopted base and whose source run and captured raw are unchanged; the history set and count, the actual request source and the exact server response are inspected|**this is the regression oracle of the correction 06 and it is not an HTTP 200 and not a constant**: the request body of the ordinary save must carry the **real** origin that the server returned (`{model_adopted, <run id>, <origin>}`), the history must grow by exactly one item, that item must be `human`, its parent must be the revision of the prior save, and the stored capture must keep the same origin and the same run; the raw response is read again and compared byte for byte|
|5. the browser is closed and **only** the exact owned API generation is stopped and reaped, with the PID, the birth, the listener and the graceful shutdown as evidence; the model and the native processes are released only when the ACK binds their ownership; no other application or process is reclaimed; the cleanup is never inferred from the closing of the HTTP client|the browser accounting of the accepted source is borrowed and it asserts that no browser process is active after the close; the lifecycle terminates only its own child, verifies its birth before the signal, reaps it and asserts that its listener is absent and that the shutdown was graceful; the provider is released **only** through the bound `provider_release` and an external service is never stopped|
|6. generation B: the same retained private SQLite and media, a new API, a new browser and a new profile; the saved document is opened from the list of the server and the exact six strings, the whole specification, the revision identities, the history and the actual stored source capture are verified; the in memory job and run endpoints are not required to persist; there is no analysis; the edit, the save and the export happen through the UI while the model is unavailable; exactly one new human descendant, the original origin and raw unchanged and the correct saved and dirty export metadata; no extra model call|the second generation reuses the data root and starts a new API child with a new browser profile; the reopened editor is compared with the editor that the **server** stored; the origin and the run of the reopened document are read from the server; the edit creates exactly one human descendant whose parent is the head of generation A; the raw is compared by its digest; the saved export carries the identity of the new revision and the origin, and the dirty export carries a null revision and the dirty text; the count of the analyses in generation B is zero|
|7. the browser errors and the non loopback requests are empty; the browser process accounting is recorded; the failures and the partial artefacts are preserved; the whole native matrix, the resource matrix, the whole R1, the independent review and the human signature are never claimed|the route aborts and records every non loopback request; the page errors are asserted empty; the accounting file is written by the borrowed accounting in a `finally`; every artefact is written as it is produced; the result file states `stage_pass: false`, `independent_review: false` and `human_signoff: false`|

## 9. The fail closed design

The case **stops before any browser, before any upload and before any model**
when the frozen ACK does not bind what it needs.  The reasons are explicit and
they are in `ack-requirements.json`:

`NOT_RUN:IMAGE_BINDING_MISSING`, `NOT_RUN:IMAGE_MISSING`,
`NOT_RUN:IMAGE_HASH_MISMATCH`, `NOT_RUN:EXPECTED_SCRIPT_MISSING`,
`NOT_RUN:PROVIDER_BINDING_MISSING`,
`NOT_RUN:GENERATION_B_MODEL_POLICY_MISSING`,
`NOT_RUN:TIMEOUT_BINDING_MISSING`,
`THE_AUTHORIZATION_IS_NOT_THE_BOUND_ONE`, `THE_AUTHORIZATION_EXPIRED`,
`THE_API_PORT_IS_ALREADY_BUSY`, `THE_DATA_ROOT_IS_NOT_FRESH`,
`THE_BUDGET_LEDGER_IS_NOT_BOUND`, `THE_BUDGET_CHILD_IS_NOT_BOUND`,
`THE_BUDGET_LEDGER_IS_MISSING`, `THE_BUDGET_CHILD_DOCUMENT_IS_MISSING`,
`THE_BUDGET_RESERVATION_IS_NOT_THE_BOUND_ONE`,
`THE_MODEL_PORT_IS_NOT_THE_ONE_OF_THE_PROVIDER_CONTRACT`,
`THE_PROVIDER_START_WAS_REFUSED`,
`THE_TERMINAL_OF_THE_PROVIDER_GENERATION_IS_UNKNOWN`.

The model state of the second generation is **not** assumed: the ACK binds
exactly one of `require_listener_absent`, `require_not_ready` or
`no_calls_only`, the case proves exactly that one and it never claims the
others.  When the ACK does not bind the ownership of the provider, the
provider is never stopped and the generation B claims only what it really
proved.  `LVW_PROVIDER_LEDGER` is the **action ledger of the provider**, a
file of JSON lines, and it must never point at the sqlite ledger of the budget
owner.

**The root, and not the implementation, issues the ACK.**  This preparation
issues no ACK and it asks for no execution.

## 10. What is **not** claimed and what stays open

1. **Nothing was executed.**  The two Python files are source only: they were
   inspected as text and as AST and they were never imported and never run.
   Every behaviour of this case is therefore *designed*, not *observed*.
2. The composition is a **focused composition** of the changed frontend with
   the model origin.  It is **not** a repetition of the closed native matrix
   and it does not close it.
3. The composition, even when it passes, is a **component result**.  It is not
   an independent closure, not the human browser acceptance and not the human
   gate, and it closes nothing that the independent review has to find.
4. The real model must be **installed, present and ready** on the machine, and
   the ACK must bind its name.  The readiness of the provider needs exactly
   one installed model whose name matches it.  If the model is not there, the
   case fails with `MODEL_NOT_READY` and it does not fall back to anything.
   The digest of the model must be **freshly verified** before the inference
   and the verification is the one that the ACK binds: the previous verified
   run is not the evidence of the current availability, and the product does
   not carry the digest in the run.
4b. The provider is **not** owned by this source.  Its generation is owned by
   the runtime of the product, it is started and released only through the
   public runtime controls, and its terminal must be known before the second
   generation.  No PID of a provider is signalled by this source and no
   preexisting external service is ever stopped.
5. The model is loaded by the provider itself: the case never loads a model
   and it never reclaims a GPU.  The GPU preflight reported 744 MiB free, so
   no inference, no model, no browser, no service and no resource reclaim is
   authorised or attempted here.
6. A request to start the owned local provider will be bound separately after
   the resource readiness; this source packet does not authorise it.

## 11. The hygiene

* the protected dirty report
  `reports/v0-s3/product-gate0/implementation-integration-01/report.md` still
  hashes `afc8425781d9cde06a72b691829ec5f71166242ceb3c28a16a8c4f0ffd0fa6eb`,
  it is unstaged and unchanged;
* no old script and no old evidence of `ui-correction-02`,
  `native-entry-02`, `workbench-browser-02`, `workbench-check-04`,
  `workbench-check-06` and `workbench-check-07` was touched;
* every earlier failure, the failure of the first native entry invocation,
  the successful facts of the second one and every prior receipt stay
  immutable;
* the disclosed preflight deviation
  `reports/r1-persistence/workbench-save-01/preflight-deviation-01.receipt.json`
  is retained as it is: one extra tool process did execute, its exit stays
  unknown and it stays excluded from the resource and the readiness proof;
* no bulk add, no clean and no reset were used.

十字段：当前坐标 R1/WP-R1-U3/WP-R1-U3-WORKBENCH-SAVE-01；本批完成聚焦组合验收的**源码准备与一次合并静态预检修正**（仅源码，未执行）：新增reports/r1-persistence/source-composition-01下的composition-case.py、composition-lifecycle.py、composition-plan.json、ack-requirements.json、controller-request.template.json与本plan.md；浏览器记账借用已接受的ui-correction-02/browser-case.py，两代API机制沿用browser-lifecycle.py与workbench-browser-lifecycle.py，单子进程用已接受的bounded_exec.py，预算沿用既有tools/local_program_authority.py与真实program02.sqlite（只读，不预留不结算不关闭），提供者沿用产品既有RuntimeController与公开运行时控制（不再有裸PID SIGTERM路径），未新建任何Harness/护栏/平台；root合并静态预检七条已全部落实：补同源真实导航与就绪等待、用绝对同源URL并以expect_response捕获唯一分析、以公开UI运行时启动与公开cleanup/stop取代猜测PID并要求已知终态、B代不再依赖进程重启后的内存model-runs端点而改核对不可变捕获源、补强作业终态/资源释放/result_ref/尝试与摘要一致等断言并以提供方动作账本与母账子扣减计数真实推理、保存A代停机前完整快照供B代逐项比对、异常路径仍产出阶段FAIL/NOT_RUN结果与浏览器清理记录且去除矛盾注释；同时记录两项更正：run-result-03指向workbench-browser-02的实际入口导航有误，权威证据为reports/r1-persistence/native-entry-02（历史收据字节保持不变）；被移除资产在新交付中无sha256，先前报告的空文件摘要e3b0c442…撤回为无效证明，其历史内容摘要d9db25bf…保存在既有不可变收据build-provenance-02与run-result-02中，新收据只记移除路径；最后通过门禁为PP01–PP16实际16PASS（候选1afe44b5）与UW八项实际8PASS（候选ba160de5）；当前阻塞门禁为root对聚焦组合验收的冻结ACK（含提供者归属、可执行文件、模型名与新鲜摘要核验、既有预算子授权与真实ledger路径、就绪与超时预算、生成B模型策略）；全局路线S3→V1准备→R1持久化后端→R1工作台保存重开→薄UI人工体验门槛；剩余聚焦组合验收实际执行、集中独审与人工签署；下一责任人为root协调者封存聚焦组合验收边界并给ACK；无需新增人工授权（既有V1 COMPLETE03与GPU回收授权有效，资源就绪另计，人签另计）；证据目录reports/r1-persistence/source-composition-01/plan.md与同目录五个新文件；精确停止原因为源码准备与合并修正交付完成，等待root封存ACK，未宣称Stage PASS。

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

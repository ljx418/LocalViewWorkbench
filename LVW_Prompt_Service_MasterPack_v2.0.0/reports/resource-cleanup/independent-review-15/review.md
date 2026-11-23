# RC-FINAL independent review 15

**VERIFIED for the remaining offline 09-5 early HTTP obligation** on `ca4f1a517f8a1ec8220f3976cdeaa7a74ea09bd1`. Fatal 0, Major 0, Minor 0. Exact CPU29 execution passed all four existing early cases. The review14 test gap is closed for the original public POST response and the real job registry. The root owns final disposition. [Findings](findings.json) · [Receipt](receipt.json)

## Early HTTP contract and no-job proof

The production route invokes the service admission guard before readiness and submission. The guard raises its original `AppError`, and the real FastAPI exception handler serializes it. The fixture's guard and acquire observers delegate to the original owners and re-raise the same exception. POST uses in-process ASGI with existing stubbed external primitives. The candidate leaves the route, service, provider, runtime, error owner and OpenAPI bytes intact. [Route and mapper](/tmp/lvw-rc07-cpu29-5q2fc5fi/source/LVW_Prompt_Service_MasterPack_v2.0.0/lvw/backend/app/main.py) · [Service guard and registry](/tmp/lvw-rc07-cpu29-5q2fc5fi/source/LVW_Prompt_Service_MasterPack_v2.0.0/lvw/backend/app/service.py)

The driver retains the POST status and entire parsed JSON refusal. It takes sorted keys from `app.state.analysis.jobs` just before POST and immediately after the response, ahead of the cleanup `finally`. The oracle compares both key sets as sorted lists and checks their lengths. The real service inserts jobs into this registry during submit. The snapshots cover registered-job creation during the refused request. A locally assigned `job_id = None` no longer serves as evidence. The existing exact guard decision, earlier lease identity, zero model sends and zero new lease-record assertions still apply. [Candidate fixture and oracle](/tmp/lvw-rc07-cpu29-5q2fc5fi/source/LVW_Prompt_Service_MasterPack_v2.0.0/lvw/tests/test_cleanup_review07.py:5751)

The branch-local import reuses `test_contract.validate_response` for the POST 409 response. That schema references `components.schemas.Error`. The existing validator resolves the reference through local `$defs` using Draft 2020-12. The response schema and its reachable references require no network access. They require the complete `error` and `request_id`, forbid extra outer and inner fields, and require a string request ID of length 1–128. The nested error requires string `code` and `message`, boolean `retryable`, and object `details`. Missing or null details fail validation, as do top-level `job_id` or `id`. An unexpected `data` key can route the driver into its job branch, where invalid data fails or the job result lacks the required early HTTP observation and fails the early oracle. The exact oracle then requires HTTP 409, `RESOURCE_RELEASE_PENDING`, the message and the entire details object. These rejection properties follow from the source and schema. CPU29 ran the original fixture cases without mutations. [Existing validator](/tmp/lvw-rc07-cpu29-5q2fc5fi/source/LVW_Prompt_Service_MasterPack_v2.0.0/lvw/tests/test_contract.py) · [OpenAPI](/tmp/lvw-rc07-cpu29-5q2fc5fi/source/LVW_Prompt_Service_MasterPack_v2.0.0/contracts/openapi.json)

| Early case | Exact owner message | Exact details |
|---|---|---|
| `reader_eof` | 本机模型进程未通过准入核对 | `{"reason":"NATIVE_READER_EOF"}` |
| `reader_cancel` | 本机模型进程未通过准入核对 | `{"reason":"NATIVE_READER_CANCELLED"}` |
| `reader_error` | 本机模型进程未通过准入核对 | `{"reason":"NATIVE_PROTOCOL_PROTOCOL_READER_ConnectionResetError"}` |
| `occupied_lease` | 请先完成资源清理终态核对 | `{}` |

## Actual test count and evidence reuse

The eight `test_10_5` parameters split into four early cases and four inventory-wait cases. The float and boolean identity tests run post-await in `test_10_6` at inventory and snapshot. Both early typed-identity rows in the table are unused by the test call sites. The implementer navigation and review14's six-early description overcounted by two. CPU28's recorded 26 IDs split into four early and 22 post-await nodes. The test functions and their decorators are identical to review14 by AST comparison. The existing 183/418 offline and 189/29 formal denominators are unchanged. [Exact node IDs](receipt.json)

The named-tree diff and ACK-manifest comparison contain one executable change, `lvw/tests/test_cleanup_review07.py`, and two navigation changes, `baseline-reproduction.md` and `source-receipt.json`. All six driver call sites were inspected. The shared path adds two read-only registry snapshots. The admitted-job POST/GET mapping, post-await oracle, and caller result usage remain intact. The lazy validator import runs only for early refusals. Its project imports reuse the already loaded app module and its schema read has no app startup or test invocation. The production owners, existing internal decision checks, fallback claim handling and peer custody are unchanged. Runner, tool identities, peer bytes and the supplemental gate file are identical to CPU28.

This preserves earlier offline dispositions 09-1 through 09-4 and 11-1, and the completed internal decision, public job terminal, claim fallback, 31 omitted-case and peer custody obligations. CPU25's 418 and review12's 127 remain prior-candidate evidence at `9873e5f`, review13's 42 at `1eabee71`, and review14's 26 at `681b6211`. CPU29 provides four current-candidate results. The other runs and the full matrix were not repeated.

## Execution and custody

Before execution I verified the unexpired root ACK, request, controller, runner, tools, GPU policy, and named Git candidate against the sealed inputs. The isolated pack contained exactly the 989 ACK-bound candidate files and one supplemental file. Each candidate file matched both its ACK SHA-256 and its named Git blob. Post-run hashes matched the ACK. The bounded command ran once with a 120-second budget. Controller, runner and pytest exited zero. Pytest reported **4 PASS, 0 FAIL, 0 SKIPPED, 0 NOT_RUN** in 5.32 seconds. The controller reaped the runner in 6.071 seconds with no signal or timeout. Stderr was empty.

All four fixture children were reaped. Runner fallback forced cleanup was zero. One fixture child returned `-9` and three returned `0`. The fixture has an original-peer kill/wait path within the bounded run, and the raw receipt does not identify the signal sender per child. All five recorded PIDs were absent from `/proc` after exit. The controller's guarantee is for its single owned child. Fixture custody is evidenced separately by the fixture assertions and the runner receipt. [Bound command, logs and raw child accounting](receipt.json)

The reviewer worktree's five protected status entries and both diff SHA-256 values match the preservation record. Real Windows/NTFS, loaded models, real public-image analysis, browser/UI and human signoff are **NOT_RUN**. GPU hold remains active. This scoped verdict carries no Stage, merge, release or signoff authority. The current `R1 / WP-R1-U3` coordinate awaits root disposition. The last accepted gate remains the scope-limited UM10 slice at `621b1bf`.

## Development outline

| Stage | Complete | Implementation | Machine acceptance | Independent review | Human signoff |
|---|---:|---|---|---|---|
| V0-S0 | 1/2 | ARCHIVED | NO_GO_HISTORICAL | COMPLETED_WITH_BLOCKERS | NOT_SIGNED |
| V0-S1 | 5/5 | DELIVERED | ACCEPTED_SCOPE_ONLY | COMPLETED | APPROVED |
| R0 | 1/2 | PARTIAL_REUSED | SINGLE_IMAGE_SUBSET_ONLY | NO_SEPARATE_R0_VERDICT | NO_SEPARATE_R0_SIGNOFF |
| R1a | 5/5 | DELIVERED | ACCEPTED_SCOPE_ONLY | COMPLETED | APPROVED |
| V0-S2 | 7/8 | IMPLEMENTED | COMPLETE_FIXED9_PASSED | COMPLETE_FATAL0_MAJOR0_MINOR0 | PENDING |
| V0-S3 | 0/6 | NOT_DELIVERED | NOT_RUN | NOT_RUN | NOT_SIGNED |
| **R1 (current)** | 0/4 | EARLY_SLICE_IMPLEMENTED_FULL_R1_PENDING | EARLY_SLICE_UM10_ONLY | EARLY_SLICE_FATAL0_MAJOR0 | EARLY_SLICE_APPROVED_FULL_R1_PENDING |
| V1-M1 | 0/3 | DESIGN_ONLY | NOT_RUN | NOT_RUN | NOT_SIGNED |
| R2 | 0/4 | NOT_DELIVERED | NOT_RUN | NOT_RUN | NOT_SIGNED |
| R3 | 0/4 | NOT_DELIVERED | NOT_RUN | NOT_RUN | NOT_SIGNED |
| R4 | 0/4 | NOT_DELIVERED | NOT_RUN | NOT_RUN | NOT_SIGNED |
| R5a | 0/4 | NOT_DELIVERED | NOT_RUN | NOT_RUN | NOT_SIGNED |
| R5b | 0/4 | NOT_DELIVERED | NOT_RUN | NOT_RUN | NOT_SIGNED |
| R5c | 0/4 | NOT_DELIVERED | NOT_RUN | NOT_RUN | NOT_SIGNED |

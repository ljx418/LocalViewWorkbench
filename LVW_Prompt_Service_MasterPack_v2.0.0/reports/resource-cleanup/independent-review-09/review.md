# RC-FINAL correction04 independent review 09

**CHANGES_REQUIRED · Fatal 0 / Major 5 / Minor 0.** Candidate `aaf413f6c6e78a2bb8dc47327a0ffa3a83f4f514`. The frozen independent CPU batch passed 54/54 and the root full batch passed 327/327 on this candidate. Five findings keep the offline gate open. Scope is `OFFLINE_SOURCE_AND_KEY_RECOMPUTATION`.

## Evidence binding and recomputation

The candidate came from `/tmp/lvw-rc07-review09-ykydsod9/source/LVW_Prompt_Service_MasterPack_v2.0.0`. I verified Git HEAD and compared 989 root-ACK file hashes against both working bytes and regular blobs of the named tree. The supplemental protocol test matched its separate ACK. The controller, request and ACK matched the three seal hashes before execution. The CPU runner and two bound tools matched the ACK, and the runner checked the peer hash before each fixture peer spawn. Canonical governance, docs 37/38, the original packet and review-08 findings determined the review scope.

Exact independent invocation, executed once:

```sh
python3 -B /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/resource-cleanup/independent-review-09/cpu/request.json
```

| Evidence | Controller / pytest exit | Pass / fail / skipped / not run | Fixture/Git children reaped | Controller elapsed |
|---|---:|---:|---:|---:|
| Root 06, candidate `44472624` | 1 / 1 | 310 / 17 / 0 / 0 | 213 / 213 | 19.275 s |
| Root 07, same candidate and corrected input subset | 1 / 1 | 3 / 1 / 0 / 0 | 23 / 23 | 12.521 s |
| Root 08, candidate `aaf413f6` | 0 / 0 | 327 / 0 / 0 / 0 | 225 / 225 | 31.864 s |
| Independent 09, candidate `aaf413f6` | 0 / 0 | 54 / 0 / 0 / 0 | 70 / 70 | 34.896 s |

Root 06/07 remain failed historical batches. Root 06 and 08 used identical exact 327-node sets. Root 08 retained the prior composition's 299 IDs including all 64 earlier review nodes and added exactly 28. Independent 09 matched its exact frozen 54 IDs. The controller reaped its child without signals or timeout. The runner forced zero fixture cleanup across these batches. Independent fixture exits were 68 zero and two −9, and all were accounted for and reaped. All 71 recorded independent PIDs were absent on the post-run check. The exact historical and independent controller/runner arguments, frozen pytest arguments and evidence paths are in [receipt.json](receipt.json).

The duplicated mock wait emission in root 06 was a fixture transport regression. The corrected fake emits the terminal frame once across repeated waits and retains the nonce, identity and cleanup assertions. The actual production-run cancellation fixture exposed in root 07 now observes cancellation at the synthetic runtime-start boundary, and the receipt records the caught exception. It also tests monitor drain, threshold blocking, archive failure and retention.

## Original seven obligations

| ID | Disposition | Trace |
|---|---|---|
| 08-1 | CLOSED_FOR_ORIGINAL_OFFLINE_TRIGGER | Stop intent precedes pipe I/O. EOF/cancellation closes new admission. Cleanup pending blocks the generation getter and public analysis. |
| 08-2 | SOURCE_CLOSED_COVERAGE_OPEN | The final guard, occupied lease and generation checks run without a yield before publication. The frozen interleaved ASGI matrix remains incomplete (09-5). |
| 08-3 | OPEN_MAJOR | Required predecessors, repeated stages and missing identity are rejected. Exact types and cancelled reader cleanup remain open (09-1). |
| 08-4 | OPEN_MAJOR | Run now checks residue, listener, archive and generation state. Prepared can still settle with incomplete or inconsistent evidence (09-2). |
| 08-5 | OPEN_MAJOR | True ACK, source root, seven tool keys, Git path and existing ledger guards are wired. Selected tools and ledger schema remain incomplete (09-3). |
| 08-6 | OPEN_MAJOR | Named membership and actual scan catch readable extra files and internal member aliases. Enumeration can silently skip unreadable inputs (09-4). |
| 08-7 | OPEN_MAJOR | Actual run abort and provider debit before send are exercised. Full successful-then-fault production terminal, claim and remaining entry-point oracles are open (09-5). |


In the production app, create_app connects the service guard and runtime generation getter to the provider. Analyze submission checks the guard and the service calls acquire before creating the send task. The stop owner marks the generation synchronously before writing the original wrapper pipe. EOF or cancellation closes new admission. The provider rechecks the guard, generation and occupied lease at publication. The wrapper emits ROOT_READY after privacy preflight and JOB_STARTED after attaching the owned process. Stop uses the retained pipe. The remaining exact-type flaw is in native frame and disk proof validation.

The sealer reads the named commit and compares immutable blobs with the scanned working inputs before output and reserve. The profile checks the bound packet and revalidates membership before claim and at explicit native/model admission points. The provider uses the verified authority and debits before its POST. The production provider fixture observes the isolated SQLite debit at MockTransport send and verifies that a refused debit reaches no transport.

The run checks listener absence, runtime/provider residue, three final resource samples, per-generation early/terminal identity, and browser/driver/API/native shutdown. It archives the provider JSONL with its SHA-256. The prepared writer fsyncs the file and directory before settlement, and the final receipt follows settlement. Failed final receipt writing yields nonzero. The pre-drain series and omitted runtime/root facts in prepared evidence prevent full independent reconstruction despite that ordering.

## Findings

| ID | Kind | Consequence |
|---|---|---|
| 09-1 | Product | Same-valued float or boolean identities bypass exact-type validation on later native frames. Cancelled-reader cleanup can also escape as caller cancellation. |
| 09-2 | Execution evidence | A healthy late observation can change the drained peak while the prepared receipt retains an older peak and omits explicit residue and root verification facts. |
| 09-3 | Execution admission | A valid hash for an incorrectly bound Ollama binary, or a ledger with an incompatible schema, can cross the output/reservation boundary. |
| 09-4 | Execution admission | An unreadable extra subtree can disappear from the actual membership scan. The common verifier also accepts a symlink at its working-root argument. |
| 09-5 | Fixture coverage | Actual run cancel and debit oracles are present. The successful-then-fault production teardown, interleaved ASGI lease matrix and several real entry-point no-side-effect negatives remain open. |

[findings.json](findings.json) records each exact source, trigger, expected result and actual control flow. The reported counterexamples were traced statically. The authorized 54-node batch was the sole candidate execution initiated by this review.

## Gate and workspace

Windows zero-model native impact, the loaded restart/public image/UI flow, and actual human signoff are `NOT_RUN` for this candidate. Scoped CPU fixtures used zero model, native, browser, service, network, download and original cumulative-ledger actions. Formal 189/29 remains applicable. The route remains RC → R1 persistence → M1 → R2, with action understanding in later M1 scope.

Canonical execution control lists R1 / WP-R1-U3, blocked at GATE1_R1_PERSISTENCE_SOURCE_IMPLEMENTATION. Its formal outline lists V0-S0 1/2 (historical NO_GO), V0-S1 5/5, R0 1/2, R1a 5/5, V0-S2 7/8, V0-S3 0/6, R1 0/4, V1-M1 0/3, R2 0/4, V2 R3 0/4 and R4 0/4, V3 R5a 0/4, R5b 0/4 and R5c 0/4. For this RC correction, the candidate is delivered, scoped CPU runs passed, the independent gate requires changes, and real/human acceptance remains pending.

The working files and staged diff matched the V0 preservation fingerprint. This review wrote only the three new reports in the designated Orca workspace. The coordinator owns the subsequent copy and commit.

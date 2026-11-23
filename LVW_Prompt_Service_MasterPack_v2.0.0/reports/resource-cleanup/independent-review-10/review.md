# RC-FINAL correction05 independent review

**OFFLINE_SOURCE_AND_KEY_RECOMPUTATION — CHANGES_REQUIRED.** Candidate **ff6b791f06eca15176421fee4b7ac72250dadf17**. Fatal 0, Major 5, Minor 0. The five original findings made material progress. Each still has a frozen obligation open. RC → R1 → M1 → R2 remains the approved route.

## Binding and recomputation

- Canonical inputs are RC-FINAL contract, interface and fault plan, correction05, CPU09 feedback, the inherited correction04 obligations, and review09 findings and gate-owner disposition. The receipt records the SHA-256 of each input, governance and route documents, and raw evidence.
- Private named-tree HEAD and Git directory matched the ACK. I independently matched 989 bound candidate files to both the named Git blob IDs and sealed SHA-256 working bytes. The one supplemental gate file, test_root_protocol_admission.py, matched its separate SHA-256 and is outside the named candidate tree. The full and key CPU ACKs bind identical candidate and supplemental maps. Independent I3 enumeration matched 58 regular blobs and working bytes across backend (19), dist (3), templates (3), bridge (23), explicit members (9), and fixed sample (1).
- Before launch I checked the controller, request and ACK SHA-256 against seal.json. The ACK expired at 05:28:02.818689 UTC and was valid at the 05:17:33 UTC preflight on 2026-11-23. The canonical review10 dispatch binds this review worker to the single sealed batch. The ACK carries the original implementation task ID.
- The command below ran once with the 240-second wall limit and exited 0. All 78 explicitly ordered node IDs matched the collected IDs and passed. Counts were 78 PASS, 0 FAIL, 0 SKIPPED, 0 NOT_RUN. Pytest took 80.72 seconds and the controller took 81.286 seconds. The controller reaped its direct child without signals. The fixture-root child receipt accounts for 377 Python/Git children, all reaped with zero forced cleanups. The recorded child PIDs were absent when checked locally.

~~~sh
python3 -B /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/resource-cleanup/independent-review-10/cpu/request.json
~~~

The separate canonical CPU12 run recorded 351 PASS, 0 FAIL, 0 SKIPPED, 0 NOT_RUN, with 532 children all reaped and zero forced cleanups. Its 116 explicit nodes match the collection prefix. The remainder comes from the 13 sealed suite selectors. CPU09 timed out and its separate 340/9 diagnostic omitted the deadlocked node. CPU10 had four failures, including the healthy case. CPU11-healthy was diagnostic. The CPU12 claims below use only CPU12 raw evidence. The independent 78 is its own recomputation.

### CPU12 production-run fixture receipts

| Case | Trigger | Observed isolated SQLite and terminal evidence |
|---|---|---|
| 05 | Healthy two-action chain | calls=2, cap=2, active=0. Prepared then terminal. Listener absent, no runtime/native/pending/lease residue, two matched original wrapper exits with returncode 0, two private POSIX roots with matching early/final device, inode and UID. Monitor DRAINED 6/6, pending 0. Outer peak/count 1000 MiB/6 and provider 1000 MiB/4 match their own samples. The 3,221-byte provider JSONL SHA-256 matches the prepared receipt. |
| 01 | Retained lease | calls=2, cap=2, active=2. Explicit non-null lease, RUNTIME_OR_PROVIDER_RESIDUE and RESERVATION_RETAINED. The run also reports AssertionError, so this case does not isolate the final residue predicate from an earlier operation failure. |
| 02 | Root alias | calls=2, cap=2, active=2. EVIDENCE_INCOMPLETE and RESERVATION_RETAINED. |
| 03 | Listener still responding | calls=2, cap=2, active=2. LISTENER_NOT_ABSENT, CLEANUP_NOT_RECONCILED and RESERVATION_RETAINED. |
| 04 | Final resource probe raises | calls=2, cap=2, active=2. FINAL_OBSERVATIONS_INCOMPLETE with count 0 and RESERVATION_RETAINED. Drain itself is DRAINED, 5/5. |

The healthy driver uses production run, ASGI app, runtime, provider, monitor, archiver and authority against isolated SQLite. The preload debits before POST /api/generate; the provider debits before POST /api/chat and MockTransport sees calls=2. The driver substitutes a Python pipe peer, resource probes, HTTP transport, browser/page, and server/socket boundaries. The internal receipt string PASS_REAL_LOADED_RESTART_IMAGE labels a synthetic CPU fixture result.

## Original finding dispositions

### 09-1 — Open Major · native protocol identity

The original float/bool admission and terminal comparisons and the disk proof now use exact positive integers. A half identity on another frame is rejected. A cancelled retained reader records UNKNOWN and returns it, while cancellation of the current task records UNKNOWN and propagates. This keeps custody on an unknown reader. The legal fieldless STOP_REQUESTED and the normal EOF/stop path still work.

The same-identity check is still incomplete. After valid JOB_STARTED and LISTENING for PID 4321 and birth 99, feed a same-nonce STOP_REQUESTED containing the well-typed pair PID 4322 and birth 100, then valid JOB_EXITED for 4321/99, EOF, wrapper exit and matching disk proof. The shared type check succeeds, and _identity_agrees falls through to True for STOP_REQUESTED. The owner accepts the contradictory frame and can clear custody after the later valid terminal. The frozen rule requires disagreement on a supplied identity to invalidate the protocol. This is a static trace, separate from the passing corrections to float/bool and cancellation. [native_runtime.py:88–119, 122–186, 202–209, 276–307; runtime.py:430–475, 492–527]

### 09-2 — Open Major · terminal root evidence

The stale outer series is corrected. Production run sends raw facts to finalize, finalize drains before taking the outer series, and the prepared object cannot override status, known, errors or blocking with evidence. It records explicit residue, the independent provider series and archive, listener and generation rows before durable prepare and settlement. CPU12 case05 confirms the ordinary POSIX fixture path.

A missing root can still be assigned cleanup that did not occur. After the original wrapper and disk proof are reconciled, rename a previously observed root away during the final listener/resource awaits, leaving the expected pathname absent. Generation audit sets root_removed from pathname absence alone. Root proof accepts the earlier private identity and this flag, so otherwise healthy evidence can settle without any owner removal fact. This uses the existing missing-root trigger and requires no ACL race guarantee. The real-run teardown shown here has no generation-root removal step. [live_harness_next.py:617–644, 680–703, 1166–1195, 1226–1252]

The NTFS branch also passes a WSL mount path directly to Windows PowerShell's .NET directory APIs. For a root under /mnt/c, the native wrapper converts the path through wslpath before opening it. The audit does not, so it can fail to observe a valid root or inspect a different Windows pathname. The audit then filters to Allow entries before policy validation, although the existing privacy check rejects a non-Allow ACE. These are static mismatches between callers. Actual Windows behavior remains NOT_RUN. [live_harness_next.py:507–574, 635–644; native_runtime.py:32–33, 229–234; native_private.py:8–21, 25–40]

### 09-3 — Open Major · execution and ledger admission

The original alternate Ollama binding is compared with the executable used at runtime. Python uses sys.executable, Chromium uses the exact child launch binding, Git receives the verified path, and PowerShell's selected path/fallback matches the runtime. The sealer checks all seven names and digests and binds the existing cumulative ledger. The shared ledger verifier checks regular file, component symlinks, device/inode, table, declared types and primary key using read-only SQLite with before/after pathname identity checks.

Use a complete valid tool binding and a PATH with no selected nvidia-smi or wslpath. The binding still names the existing file outside PATH. Shared verify_tool_selection falls through to bound.is_file and both callers admit a missing runtime selection. resources.snapshot requires its own shutil.which result and native_runtime.windows executes the bare wslpath name. The sealer can create output/private directories and reserve before either caller encounters the missing tool. The fallback for explicitly passed Chromium is valid because the bound file is the launch argument. The runtime PATH-selected tools need their actual selections present. [seal_next01.py:241–288, 372–397, 426–450; live_harness_next.py:799–821, 904–914, 972–982; resources.py:10–16; native_runtime.py:33]

An existing ledger with the expected names/types/key but no defaults for calls/checkpoint/active/elapsed also passes the schema check. The authority's INSERT omits those columns and relies on its DDL defaults. With an otherwise valid empty ledger, the sealer creates output and inserts a row with NULL state, then the profile rejects active/calls. Verify the fields the unchanged authority relies on before side effects. This is incompatible with the existing ledger contract, independent of the original missing-column and symlink cases. [seal_next01.py:291–369, 150–195; tools/local_program_authority.py:91–102, 147–162; live_harness_next.py:785–790]

### 09-4 — Open Major · production source-root alias

The shared verifier now raises on an unreadable selected subtree and rejects a supplied working-root symlink or symlinked ancestor before comparing working members. The normal verifier path derives the set from the named Git tree and checks the actual selected set and bytes. The original silent os.walk omission is closed.

Both raw CLI entry paths discard an alias before the check. Invoke either script using a path whose package ancestor is a symlink to the canonical package, with a valid ACK/child for the real path. Both modules assign ROOT from Path(__file__).resolve() and later pass that already-resolved path as working_root. Thus the alias is absent from verify_working_selection and the canonical ACK/child comparisons succeed. The actual source selection can proceed to output/reserve or claim under this trigger, whereas the frozen correction requires an aliased working root or ancestor to be refused at those entry points. This concerns the raw working-root path. A symlink strictly inside an already selected working tree remains refused. [seal_next01.py:24–26, 129–154, 426–450; live_harness_next.py:35–36, 848–865, 904–914; candidate_membership.py:190–244, 247–317]

### 09-5 — Open Major · production fault coverage

The full healthy run, four final-fault variants, production authority debit-before-send, actual claim write failure, actual monitor cancellation and two ASGI acquire wait points are material additions. The following frozen behavior remains unproven through its production caller.

- **Terminal and claim.** The late healthy peak test invokes finalize with a recording reservation and preassembled evidence. The run-order test inspects co_names and a parameter. The successful production-run fixture supplies constant monitor values. The late_probe variant fails the separate final probe and produces a clean monitor drain. An actual running profile must demonstrate a newly dispatched higher valid sample survives drain into prepared and a failed or unknown drain prevents settlement after otherwise good final observations. The same run driver lacks provider-ledger archive write failure, an isolated pending-runtime case, and a claim descriptor close failure. The lease case also fails in the run body, so it cannot attribute retention to the final guard alone. Existing claim code records close errors and attempts a retain, but current evidence only exercises write failure and a coarse descriptor count. [test_cleanup_review07.py:3593–3670, 4337–4375, 4429–4534; live_harness_next.py:869–914, 1195–1252]
- **Production admission.** Wrong Ollama, bad ledger schema and ledger alias exercise verify_root_ack directly. The profile check inspects co_names. The unreadable scan and both source-root alias cases invoke the shared verifier directly. The inherited main case verifies a different ledger path, and the healthy run seals via seal_candidate. A malformed/missing ACK, wrong selected tool, bad/aliased ledger and a failed working-tree enumeration or alias through actual main/run are needed to observe the frozen no-output/private/claim/reserve/send boundary at the affected caller. [test_cleanup_review07.py:2721–2790, 3733–3860, 4394–4423; seal_next01.py:426–450; live_harness_next.py:768–914]
- **ASGI while acquire awaits.** Both new race nodes drive the real ASGI route and hold one of inventory/snapshot, then await a complete runtime.stop. They prove no lease publication/log or send for a completed stop, including the old managed-to-no-generation transition. Neither starts a replacement managed generation, holds stop before the wrapper answers, or injects reader EOF/cancellation/error or an occupied lease while acquire is in flight. Prior runtime-only and provider-only tests cover some individual states. They cannot prove the public owner chain retains the pre-existing lease without publishing or sending in these interleavings. Float admission is checked in the runtime and separately against other ASGI bad-protocol variants. The malformed typed identity fixture does not observe the public no-lease/no-send oracle. [test_cleanup_review07.py:3438–3468, 4537–4741; main.py:30–40, 153–165; service.py:33–49, 137–146; provider.py:341–375, 564–568]

## Consolidated correction

1. Finish comparison of optional frame identities against the bound generation when a generation exists. Retain the fieldless stop protocol and explicit reader/caller cancellation split.
2. Require owner-backed root removal evidence, map the audited NTFS pathname the same way as the native owner, and validate the same ACL facts. Keep drain → prepared/fsync → settle/retain → terminal.
3. Tighten actual tool selection and authority-compatible schema before side effects. Validate the raw source root before normalization hides aliases.
4. Extend the existing fixture driver at its external seams for the terminal, claim, admission and ASGI triggers listed under 09-5. Preserve the satisfied cases, exact public contract, thresholds and budget.

## Remaining real checks

Candidate-bound zero-model Windows privacy/pipe/Job impact, finite loaded cleanup/restart with public image and real UI/browser/GPU observations, and human experience gate all remain **NOT_RUN**. The current candidate is blocked on the offline findings above. Formal 189/29 and the original global ledger remain outside this review.

The local protected V0 WIP matched the canonical working-file hashes, tracked status and staged diff fingerprint. The reviewer wrote only these three report files.

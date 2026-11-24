# RC-NATIVE-ID01 independent review 19

**VERIFIED for the finite mount-rule correction on `7392ac1dbe99e72d284efc7310f52f51e451c4cd`.** Fatal 0, Major 0, Minor 0. The sole review 18 Major, RC-NATIVE-ID01-2, is closed in this scope. The single authorized run passed 26/26. Native02 remains usable for its six historical checks on the observed direct C: mount. [Findings](findings.json) · [Receipt](receipt.json)

## Mount recognition and collector calls

The mount reader passes the covering row’s filesystem and options fields to the recognizer. The recognizer requires `9p` and counts `aname` keys across every comma field and semicolon token. The sole key must occur as the exact first token `aname=drvfs` of its field. The recognizer then requires exactly one nonempty `path` in that configuration. After mount escape decoding, the value must be an ASCII drive letter, colon and backslash. The filesystem, `aname` and `path` checks use their own fields. The device field supplies no mapping data. Named-tree search found the production call in `_ntfs_mount_entries` and the two fixture call sites, all supplying the new two-argument signature. [Rule and production call](/tmp/lvw-rc07-cpu33-ao0c9b5f/source/LVW_Prompt_Service_MasterPack_v2.0.0/reports/resource-cleanup/next-profile/live_harness_next.py:738)

The mapper evaluates the most specific covering rows for parent and leaf from one table. Unknown winners, conflicting rules at the winning mountpoint, and different recognized mounts for parent and leaf yield `None` before conversion. A valid shared rule allows only the parent through the existing converter. The mapper compares that answer with the lexical parent derived from the rule, then appends the literal leaf. The exact mapped string reaches the PowerShell script and the internal `probe_path` field. [Mapper and collector](/tmp/lvw-rc07-cpu33-ao0c9b5f/source/LVW_Prompt_Service_MasterPack_v2.0.0/reports/resource-cleanup/next-profile/live_harness_next.py:818)

| Covering mount text or selection | Result | Converter / collector |
| --- | --- | --- |
| Observed `/mnt/c` with `9p` and `aname=drvfs;path=C:` followed by a backslash | Recognized C: drive root, literal leaf on the matching parent | 1 / 1 |
| `9p`, `aname=drvfs-other` and a drive-root path | Unknown | 0 / 0 |
| `ext4` with an otherwise valid DrvFs option | Unknown | 0 / 0 |
| `9p`, missing `aname`, including a drive-shaped device | Unknown | 0 / 0 |
| Two `aname` keys, or a single `aname=drvfs` after another token in its field | Unknown | 0 / 0 |
| Valid `aname`, with missing, empty or duplicate `path` in its configuration | Unknown | 0 / 0 |
| Valid `aname`, with UNC or relative `path` | Unknown | 0 / 0 |
| A `path` that fails the decoded local-drive-root grammar | Unknown | 0 / 0, source trace |
| Unsupported more-specific parent or leaf mount, or conflicting winning rows | Unknown | 0 / 0, source trace corroborated by existing mapping fixtures |

The 11 new nodes supply mount text to the real row parser and enter `ntfs_root_facts`. They substitute responses at `subprocess.check_output` and `subprocess.run`. All ten refusals require `None` and an empty call list, and the observed row control requires both calls and the expected literal `probe_path`. The run also includes the 14 existing mapping nodes and one capture/final identity control. The prior covering-mount closure stands. [Mount fixtures](/tmp/lvw-rc07-cpu33-ao0c9b5f/source/LVW_Prompt_Service_MasterPack_v2.0.0/lvw/tests/test_cleanup_review07.py:6425) · [Probe driver](/tmp/lvw-rc07-cpu33-ao0c9b5f/source/LVW_Prompt_Service_MasterPack_v2.0.0/lvw/tests/test_cleanup_review07.py:6654) · [New assertions](/tmp/lvw-rc07-cpu33-ao0c9b5f/source/LVW_Prompt_Service_MasterPack_v2.0.0/lvw/tests/test_cleanup_review07.py:7167)

## Historical evidence by impact

The exact diff from review 18 at `f1f3774480b311313f5816e646cbf33f828c52d4` moves mount-rule validation ahead of the converter and replaces broad prefix matching with the finite recognizer. The aggregate diff from native02 at `3bffd71cec287fc825e580a7a966d8515768fe15` affects the profile mapping section, its test file and three navigation files. The post-translation parent comparison, literal leaf construction, PowerShell probe, ACL and handle-identity proof, and refusal code are byte-identical. The native converter, runtime, provider, API, Job ownership, budgets and formal 189/29 definitions are outside those diffs.

Read-only comparison of `/proc/mounts` and `/proc/self/mountinfo` for the recorded native02 parent, `subject` and `link` found the covering root filesystem and the same single direct `/mnt/c` 9p row. The old and current recognizers both yield the C: drive root for its exact `aname=drvfs` and single `path`. The current order admits that row before calling the same converter. The unchanged lexical comparison and append therefore feed the same literal `subject` and `link` paths to the original collector. The observed C: control corroborates this with CPU fixtures.

Native02’s raw artifacts, historical tool hashes and named profile blob matched review 18’s bindings. Its six recorded passes cover stable same-directory identity, refusal of ACL alone, replacement refusal, literal junction mapping and refusal, an intact junction target, and root removal with handles released. For the real junction, the collector used the recorded literal `link` path, reported reparse and alias with no stable identity, and both the collector and wrapper proofs failed as required. The original controller and 22 fixture children were reaped, the owned root remains absent, and the zero-model settlement remains historical. Native01’s failure and retained reservation also remain historical. [Native02 raw result](../next-profile/native-identity-02/run/result.json) · [Review 18 disposition](../independent-review-18/root-disposition.json)

The aggregate diff from review 15 also touches only the profile mappings, test additions and three navigation files. Review 15’s early HTTP contract and job-registry closure and the earlier offline internal decision, public job terminal, claim fallback, omitted-case and custody closures retain their original candidate bindings. The current 26-node impact result stands on its own. [Review 15](../independent-review-15/review.md)

## Execution and workspace

The pre-import verification bound 989 candidate files to both the named Git tree and their ACK SHA-256 values, plus one separately sealed supplemental file. The private pack contained exactly those files, and all 990 passed the post-run byte check. The seal matched the request, ACK and controller. The runner, Python, Git and resource policy matched their recorded hashes. The ACK was unexpired at invocation.

CPU feedback 33 ran exactly once with a 120-second cap and single-thread settings. Pytest collected the exact 26 authorized IDs and returned 0 with **26 PASS, 0 FAIL, 0 SKIPPED and 0 NOT_RUN** in 5.10 seconds. The controller exited 0 after 6.008 seconds, reaped its one child, and recorded no signals, errors or timeout. Its PID was absent after completion. The runner recorded zero fixture children, and stderr contained zero bytes. [Controller](../next-profile/cpu-feedback-33/controller/receipt.json) · [Node accounting](../next-profile/cpu-feedback-33/fixture-children.json)

The run consumed zero GPU, model, native, browser, service, network, download or original-ledger actions. The CPU guard is cooperative and the controller accounts for its single owned child. The five protected reviewer status entries and both staged and unstaged diff hashes matched the preservation record before execution and after it. Current-candidate real native, full checkpoint, loaded model, public image, headless UI and human signoff remain **NOT_RUN**. Root owns the component disposition and any subsequent gate decision.

## Execution coordinate

Canonical execution control still records R1 / WP-R1-U3 at `GATE1_R1_PERSISTENCE_SOURCE_IMPLEMENTATION` as blocked pending root disposition. The last accepted gate is the scope-limited signed UM10 slice at `621b1bf`. This review adds no formal completion counts.

V0-S0 1/2 (historical NO_GO), V0-S1 5/5, R0 1/2, R1a 5/5, V0-S2 7/8, V0-S3 0/6, **R1 (current)** 0/4, V1-M1 0/3, R2 0/4, R3 0/4, R4 0/4, R5a 0/4, R5b 0/4, R5c 0/4.

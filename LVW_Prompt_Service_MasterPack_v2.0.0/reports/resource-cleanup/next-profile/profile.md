# Next cleanup profile · RC-FINAL review07 corrections

Same finite scope as the historical loaded run: installed Gemma4 preload and
one non-private public image analysis, original native service generations 2,
API 1 / headless 1, no full checkpoint and no Stage 189/29. Root keeps the
resource-only implementation; the persistence main line stays paused. All
historical failed and retained runs stay unchanged.

The historical `correction-05` harness, sealer and receipts are not edited.
This profile is a new run profile that calls two small helpers under
`tools/execution/`; it is not a second business owner and not a general
framework.

## I1 · Continuous monitoring stop and drain

Owner: `tools/execution/monitor_drain.py`. Caller: `live_harness_next.py`.

The probe stays the production `app.resources.snapshot`. The helper owns the
dispatch, stop and drain accounting only:

* a stop request prevents new observations. It never cancels an observation
  that was already dispatched and then calls the result a drain;
* the single in-flight observation is carried by a retained task. The drain
  wait uses a shield, so the deadline cannot discard it;
* a drain timeout keeps the task identity and the unfinished fact. The
  observation is never silently dropped and the reservation is never settled
  on its behalf;
* a late error, a GPU reading at or above 23552 MiB and an available RAM
  reading below 2048 MiB each append a blocking record;
* the final independent three samples keep the unchanged rule (GPU < 23552,
  available RAM >= 2048, GPU <= baseline + 1024). They never cancel a monitor
  error.

The teardown keeps the monitor running until the production shutdown and the
final probes are complete, then requests the stop and drains. Only a fully
drained series without error and without blocking record can take part in
`known_terminal`. An unknown drain keeps the whole reservation.

## I2 · Native control without writing an unverified path

Owner: `lvw/backend/app/native_runtime.py` and `lvw/backend/app/runtime.py`.

The stop request travels on the original wrapper's own anonymous stdin/stdout
pipe. The `.stop` control file is gone; no Python control write can land in a
root the wrapper has not proven.

* the runtime holds the original asyncio process, the stdin write end, the
  stdout read end and a separate protocol reader;
* the wrapper reads one bounded nonce line from stdin without blocking the
  Job loop. EOF is a stop request for its own job only;
* the wrapper emits fixed-prefix JSON frames with the nonce and a finite stage
  set. Ordinary output is never parsed as a protocol fact. `ROOT_READY` is
  emitted only after the root privacy check, `JOB_STARTED` only after the
  original process is attached to the Job and the handle is retained;
* the identity and the listener facts come from that pipe. The disk owner
  record supplies only the terminal Job-empty proof and must agree with the
  pipe identity;
* a root that never reached `ROOT_READY` is never read. A forged owner file
  can neither bypass ready nor clear a pending generation;
* the outer protocol distinguishes `PRELAUNCH_REFUSED` from `UNKNOWN`. Only a
  failure proven to happen before any Job or original process existed, with the
  original wrapper exited, may be reported as a reconciled refusal. A broken
  pipe, an illegal, incomplete or contradictory frame and a timeout all keep
  the pending state;
* the stop, the start failure, the timeout and the close all send only the
  bounded nonce on the original pipe and wait for the original process.

## I3 · Complete candidate membership

Owner: `tools/execution/candidate_membership.py`. Shared by `seal_next01.py`
and `live_harness_next.py`.

* the required set comes from the named commit's own tree
  (`git ls-tree -r -z`). It is never derived from the surviving working files;
* the rules are: every tracked `.py` under the backend app, every blob under
  the frontend dist, every tracked `.txt` under templates, every tracked `.py`
  under the bridge, plus the explicit new profile, sealer, profile document,
  controller, authority and the used `tools/execution` modules. The fixed
  sample `reports/unified-media/dev-image.png` is listed separately and is
  also verified;
* the expected set and the manifest set must be exactly equal before a byte
  is compared. Then every blob type, digest and working byte is checked.
  Duplicates, extras, missing members, symlinks, submodules, out-of-bounds
  paths and incomplete Git objects are refused;
* a required root that is empty, or a fixed member that does not exist, is a
  refusal. An empty set is never "equal" to an empty expectation;
* the sealer proves the membership before it creates an output, a claim, a
  reservation or a start. The profile proves it again before the claim and at
  every controlled model and native admission point.

## I4 · The stable identity of a real NTFS root

Owner: `reports/resource-cleanup/next-profile/live_harness_next.py`. The
native owner of the private root is unchanged: this section adds the
observation of the identity of the root, it does not add a platform, a
harness, a dependency and it does not change the product runtime.

The audit of a private root on NTFS used to collect the owner, the protected
descriptor, the access rules and the reparse attribute only. The proof of a
generation needs the identity of the original root as well, so a real NTFS
root could never settle. The identity is now observed for real.

* the identity comes from a native Windows file handle. The handle is opened
  on the directory itself with `FILE_FLAG_BACKUP_SEMANTICS` and
  `FILE_FLAG_OPEN_REPARSE_POINT`, so a junction or a symbolic link is the
  reparse point itself and never its target. The volume serial number and
  the 64 bit file index come from the one `BY_HANDLE_FILE_INFORMATION`
  record of that handle. Every handle is closed again in the `finally` block
  of the reader;
* the identity is never a path, never the `st_dev` and `st_ino` of a Linux
  view of the directory, never a nonce and never a security identifier. The
  volume identity and the file identity are two exact integers;
* the capture and the final observation come from the very same production
  probe, `ntfs_root_facts`. The capture reads the identity while the root is
  still alive and the final audit reads it again at the end of the run.

### The complete rule of one mount line

The mount of this machine is recognised by one bounded rule and the rule is
read at once, from the whole line and not field by field:

1. the type of the file system has to be the observed `9p` of the Windows
   drive file system of this machine. The name of the device is never a
   proof of anything, not of the type and not of the path, and another file
   system is never a proof either, even when its options carry a similar
   string;
2. the options are split by their comma fields and the configuration of the
   driver inside one field is split by its semicolons. There has to be
   exactly one explicit `aname` configuration over the whole line and its
   first token has to be exactly `aname=drvfs`: a lookalike such as
   `drvfs-other`, a second `aname` and an `aname` that is not the first
   token of its field are all refused;
3. that configuration has to carry exactly one non empty `path`, and that
   path has to be the local drive prefix of this machine: a letter, a colon
   and a slash. An unknown, an ambiguous, a conflicting, an undecodable and
   a non local path are all refused, and the name of the device never fills
   a missing path.

The rule of the mount that really covers the path is read before the host
is asked for anything, so an unknown rule never reaches the Windows
collector.

| the input line | the rule of the line | the collector is called |
|---|---|---|
| the observed drive of this machine | the prefix `C:\` | yes |
| a lookalike driver, `aname=drvfs-other` | none | no |
| another file system with the same options | none | no |
| no `aname` configuration | none | no |
| two `aname` configurations | none | no |
| an `aname` that is not the first token | none | no |
| no `path` in the configuration | none | no |
| two `path` entries in the configuration | none | no |
| an empty `path` | none | no |
| a network or UNC `path` | none | no |
| a relative `path` | none | no |
| a device that is named like a drive under another driver | none | no |
| two mounts of the same point with two rules | ambiguous | no |
| a mount of another driver over the parent of the root | none | no |
| a mount of another driver over the leaf of the root | none | no |

### The boundary between the path of the leaf and the conversion of the host

The path of the leaf of the root is never handed to the converter of the
host. The conversion of a path that exists resolves a junction or a
symbolic link of that path, and it would hand the target of the link to the
Windows probe: the native handle would open the target, the reparse
attribute would be missing and the target would be observed as if it were
the root of the capture. The leaf is therefore preserved by its parent:

* only the parent of the root is converted, with the very rule of the
  native owner, so the audit reads the same Windows directory that the
  native owner created;
* the name of the leaf is appended to the converted parent lexically. The
  leaf is never resolved by the conversion, so a junction at that leaf is
  the junction itself for the native handle;
* the converted parent is verified against the known mount rule of this
  machine. The mount table of the host is the only source of that rule: a
  mount whose driver is the Windows drive filesystem names the Windows
  prefix that it holds, and the conversion of the parent has to be the
  lexical translation of that parent under the mount that really covers it.
  A conversion that resolved something is not the parent any more and the
  mapping is unknown;
* the effective mount of a path is the **most specific** mount of the table
  that covers it, whatever the driver of that mount is. Only then is the
  rule of that mount judged: a mount of another driver over the path holds
  a path that the audit cannot translate and it is unknown. The less
  specific drive underneath it never stands in for it;
* the parent and the leaf are verified against the real coverage rules of
  the host: the effective mount of the parent and the effective mount of
  the leaf have to be the very same known Windows mount. A leaf that is
  covered by another mount is not the child of its parent in the Windows
  tree, and a path that two mounts of the same point cover with two
  different rules is ambiguous;
* a parent that is an alias is refused, an unknown mount is refused, a
  relative path is refused, a path without a leaf is refused and a
  conversion that cannot answer is refused. Every one of them is an unknown
  mapping and the root is never proven by it.

The leaf itself is never verified that way, because the leaf is exactly
what a link replaces. The path that the Windows probe really received is
kept in the facts of the root as `probe_path`: it is the diagnostic of the
collection and it is never a public absolute path of the product.

The consequence for a junction is exact. The collector observes the
junction and the native handle holds the reparse point, so the observation
is `reparse_refused` and the root is an alias. The facts of the target of
the junction are never the facts of the root, and the proof of a
generation refuses the target even when the target is used as the capture
of the root.

### The boundary between the file identity and the access control

The access control of a root is observed by the path and the identity of the
root is observed by a handle. The two observations are one probe and the
probe brackets the access control observation with two native reads of the
same path:

1. the handle is opened on the path and the identity of the directory it
   holds is read;
2. the access control of the very same path is read;
3. the path is opened again and the identity is read a second time.

The two reads must report the very same volume and the very same file
identity. A directory that was replaced between them is not the root of the
capture, the observation is refused and the state of the observation is
`replaced_during_observation`. A path that exists is never taken for the root
of the capture and no comparison of the two observations is made through a
path existence check. The residual boundary is the observation window
between the two reads: a replacement inside that window that is undone
before the second read is not observable by this probe and it is not claimed
to be.

### The states of the observation and the refusal

Every state is fail closed and the run keeps its whole reservation:

| state | what it means | what the audit does |
|---|---|---|
| `observed` | the two native reads agree and the handle holds no reparse point | the identity is the stable identity of the root |
| `unavailable` | the native probe could not answer: no compiler, a refused open, a failed call or an answer of another shape | the access control facts survive, the identity is unknown and the root never proves a generation |
| `replaced_during_observation` | the two reads disagree | the root is refused as an observation of another directory |
| `reparse_refused` | the handle holds a reparse point | the root is an alias of another location and it is refused |

The reason of a missing proof names the exact gap and never names a removal:
`NTFS_STABLE_IDENTITY_MISSING`, `NTFS_STABLE_IDENTITY_MALFORMED`,
`NTFS_VOLUME_IDENTITY_MISMATCH`, `NTFS_FILE_IDENTITY_MISMATCH`,
`NTFS_ROOT_REPLACED_DURING_OBSERVATION`, `NTFS_REPARSE_POINT_REFUSED` and
`NTFS_ACL_FACTS_INCOMPLETE`. The behaviour of a POSIX root is unchanged.

### The bounded Windows verification of this identity

The real verification is designed and it is not executed by the source
delivery. It only ever touches a new private directory of its own and it
never touches a root of the run:

1. read the identity of a new private directory twice: the two reads are
   the very same volume and the very same file identity;
2. replace the directory at that path with another new private directory:
   the file identity of the second read differs from the identity of the
   first read and the audit refuses the root;
3. keep the access control facts of the same directory and drop the
   identity: the root never proves a generation, because the access control
   alone is never the identity of the original root;
4. open the directory that the native owner created, read its identity, let
   the probe end and check that no handle of the probe is still open and
   that the private directory of the test is removed afterwards.

The junction of the round is verified the same way and it is the fifth case
of that list:

5. create a junction at a new path of the verification itself and a target
   directory of its own. The verification records the path that the
   collector really sent to the Windows probe and it calls the collector
   and `root_privacy_facts` separately, for the junction and for the
   target. The facts of the target are used as the capture of the root and
   `root_facts_proven` is really computed with them: the proof has to
   refuse the junction, whatever the reparse label of the observation is,
   and it must never accept the tuple of the target. The facts of the
   target are not taken from an older directory that was already unequal,
   because a plain mismatch of two unrelated directories would prove
   nothing. The junction and its target are removed afterwards and the
   listing of neither of them is rewritten.

The root seals the candidate, the tool, the script, the path, the budget and
the cleanup of that verification itself.

## Budget, stop and evidence

The historical budget, the parent counters and the historical raw evidence
stay as they are. The public API, the Job contract, 189 and 29 do not change.
The prepared evidence is written and synced before the capacity is released;
the terminal state is written last. Any unknown drain, any monitor error and
any membership refusal retains the whole reservation.

## Concentration correction C1 to C5

The first RC-FINAL source delivery left five groups open. This round closes
them without a new platform and without touching the historical files.

### C1 · the tests really reach the obligation

The four `07_1` nodes defined the reservation inside the inner scenario and
referenced it outside, so they raised `NameError` before they reached an
assertion. The `07_2` fixture pre-seeded a generation that was never started,
so the production start blocked on the unknown generation instead of running
the start, ready, stop and close lifecycle. The fixture also replaced the
Windows path mapping with a plain Linux string, so the production creation
path selected a directory that no Windows process had created.

The fixture now prepares the controlled test root explicitly, keeps the
production creation decision, and replaces the launched program only. The
production prepare, the private root, the generation record, the retained
pipes, the separate protocol reader and the whole lifecycle are under test.

### C2 · the pipe lifecycle is unified and fails closed

* the protocol state binds the identity of the original process across the
  frames. The job frame carries the required identity; a later frame with a
  foreign, a missing or a malformed identity is a protocol error;
* a protocol error makes no fact usable. The ready fact, the current
  generation, the listener fact and the terminal proof all reject it, and the
  generation is never cleared because of it;
* the protocol drain has an explicit terminal. `DRAINED` means the reader
  reached the end of the retained pipe. `UNKNOWN` keeps the custody;
* a refusal that is proven before any job or original process existed and
  whose original wrapper has exited is reconciled in the start, in the close
  and in the timeout cleanup. Every other failure keeps the pending state;
* the stop nonce and its flush are bounded.

### C3 · the monitor stops the run timely and the terminal observation is complete

* the monitor notifies the caller of a blocking observation. The caller is the
  profile: the new `AbortWiring` cancels the run flow while the run is
  active, and it stays silent during the teardown;
* the teardown never cancels the monitor. The monitoring continues until the
  production shutdown and the final observations are complete; only then the
  monitor is stopped and drained;
* the terminal observation is complete: exactly three resource observations
  and an explicit absent listener. A missing listener or an incomplete series
  is a blocking record.

### C4 · the reviewed terminal protocol is preserved

The new `tools/execution/cleanup_terminal.py` is the thin adaptation of the
reviewed correction-05 terminal protocol. It owns no product rule and no
budget rule of its own.

* every prepared generation is reconciled one to one against the identity
  that was captured while it was live. The expected identity is never
  synthesized from the terminal;
* the capacity is released only for a fully proven successful operation with
  exactly two real debits. Every failed run keeps the whole reservation,
  even when the resources are already free;
* the prepared evidence is synced before the settlement. A prepared write
  that fails closes the reservation as retained and still writes the terminal
  state. A terminal receipt that cannot be written is never a pass.

### C5 · the trusted input and the actual execution share one source

* the sealer compares the tool digest the root ACK bound with the digest of
  the tool file and refuses a drift before the output, the claim, the
  reservation and any start exist. A drifted tool is never sealed again;
* the root ACK of one run carries the acknowledged roots, and the sealer
  verifies every one of them before the output directory, the claim, the
  reservation and any Git child process exist:

  | field of the root ACK | what the sealer proves with it |
  |---|---|
  | `root_ack` | the acknowledgement itself must be `true`; a missing or false one is refused |
  | `source_root` | the absolute source root of the candidate, compared with the root of the package |
  | `git_dir` | the Git directory of the repository, compared with the repository of the source root and with the Git that will really run |
  | `ledger` | the absolute path and the file identity of the existing cumulative ledger of the parent programme. The ledger must exist already and its structure must be the structure of the ledger; it is never created by the sealer |
  | `tool_bindings` | the complete set of the seven tools of the run. A missing tool and an extra tool are both refused, the bytes of every tool are compared with the bound digest, and a tool that this host really selects must be the bound one |

  The sealer binds those roots into the child of the run, and the profile
  re-proves the same source root, the same Git directory and the same ledger
  identity before the claim exists. Neither the sealer nor the profile derives
  the cumulative ledger from its own location any more;
* the profile installs the verified authority instance under the name the
  production provider imports, so the provider debits the budget through the
  verified bytes and not through an ambient module;
* the helper modules are executed from their sealed bytes with a pinned
  digest. A plain import could take an unchecked bytecode cache or an already
  loaded module.

### C6 · the terminal assembly of the run is complete and recomputable

* the production terminal assembly reads the residue of the runtime and of the
  provider before it decides: the original generation, the original process
  and the pending cleanup must be empty and the lease must be released. A run
  that still holds a lease or a generation never settles;
* the prepared evidence binds the final listener, the archived and hashed
  provider ledger, the audit of the private root of every prepared generation
  with its early and its final identity, and the two observation series. The
  outer monitor series and the provider series keep their own source and their
  own peak, so they are never merged into one unsourced number;
* a missing part of that evidence is an error of the run. It blocks the
  settlement and keeps the whole reservation;
* the terminal receipt carries the type of the exception that really ended the
  run. The run captures it from the real exception and the terminal assembly
  persists it; it is never synthesized from a status and never replaced by the
  status alone. The error of an evidence part that could not be produced stays
  in the receipt: an interrupted run is never a known cleanup.


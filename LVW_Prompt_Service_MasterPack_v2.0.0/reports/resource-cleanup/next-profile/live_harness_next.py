"""Next cleanup profile: drain-aware monitoring, pipe-native stop, tree membership.

This profile owns the run. It does not own a second business state machine:

* the resource probe stays the production ``app.resources.snapshot`` and the
  dispatch/stop/drain accounting stays in ``tools/execution/monitor_drain.py``;
* the original native service is stopped only through the production runtime,
  which controls the original wrapper over its own stdin/stdout pipe;
* the candidate membership stays in ``tools/execution/candidate_membership.py``
  and is re-proved before the claim and at every admission point;
* the terminal protocol of the run stays in
  ``tools/execution/cleanup_terminal.py``, the thin adaptation of the
  reviewed correction-05 protocol.

Every helper module is executed from its sealed bytes. A plain import could
take an unchecked bytecode cache or an already loaded module, and the
production provider must debit the budget through the verified authority
instance and not through an ambient one.

Nothing here starts a process, a model or a budget action on its own. The
historical correction-05 harness, sealer and receipts stay exactly as they are.
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import re
import socket
import stat as stat_module
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
# The entry path of this profile as the caller named it. The canonical root
# is the resolved one and it hides an alias of the package directory or of
# one of its ancestors. The raw root keeps that information: the membership
# caller receives it and an aliased root is refused before the claim, the
# reservation and any start of the run exist.
RAW_ROOT = Path(os.path.abspath(__file__)).parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "lvw/backend")]
import hashlib
from types import ModuleType

AUTHORITY_SHA256 = "677998fa2ab5b51017b5437fecd07d6ca31c26473a7ac0acede4637f6470f787"
# Execute precisely the bytes we verified. Normal import may read an existing
# unchecked/timestamp .pyc even under -B; sys.modules is also not an authority.
authority_path = ROOT / "tools/local_program_authority.py"
authority_source = authority_path.read_bytes()
if hashlib.sha256(authority_source).hexdigest() != AUTHORITY_SHA256:
    raise ValueError("TRUSTED_AUTHORITY_DRIFT_BEFORE_IMPORT")
authority = ModuleType("lvw_cleanup_next_verified_authority")
authority.__file__ = str(authority_path)
exec(compile(authority_source, str(authority_path), "exec"), authority.__dict__)
# The production provider imports the budget action by that name. The verified
# bytes are the instance it must use. An unchecked module never reaches it.
sys.modules["tools.local_program_authority"] = authority

# The helper modules are executed exactly as they are sealed. The pinned
# digest is the digest of the member in the named candidate; the membership
# proof below ties the working bytes to that very candidate.
TRUSTED_HELPERS = {
    "tools/execution/candidate_membership.py":
        "736fb34ff76d8ed6ad693784cdfa882c16b07d8edcd3bf3bb111babc94868711",
    "tools/execution/monitor_drain.py":
        "ca5fa3458174b289c4859b1262176044ef5ea40db7408ed67d6f9cd7d5c37030",
    "tools/execution/cleanup_terminal.py":
        "45a2797c273d43d8e0b1c700ac6be3e7930334f8c9e9f00eaf151aeb9dfa2236",
    # The sealer owns the one rule of the tool selection and the one rule of
    # the cumulative ledger. The profile verifies its bytes and then uses it.
    # The sealer never pins the profile, so there is no cycle.
    "reports/resource-cleanup/next-profile/seal_next01.py":
        "3b9fc4cd0450a37b0c47ea3ff4903a6d6ad5459da338637eaeb4bbd3e3042c01",
}


def _load_trusted(name, relpath):
    """Execute precisely the sealed bytes of one helper module."""
    digest = TRUSTED_HELPERS.get(relpath)
    if digest is None:
        raise ValueError("TRUSTED_HELPER_UNPINNED:" + relpath)
    path = ROOT / relpath
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != digest:
        raise ValueError("TRUSTED_HELPER_DRIFT:" + relpath)
    module = ModuleType(name)
    module.__file__ = str(path)
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


candidate_membership = _load_trusted("lvw_next_verified_candidate_membership",
                                     "tools/execution/candidate_membership.py")
monitor_drain = _load_trusted("lvw_next_verified_monitor_drain",
                               "tools/execution/monitor_drain.py")
cleanup_terminal = _load_trusted("lvw_next_verified_cleanup_terminal",
                                 "tools/execution/cleanup_terminal.py")
sealer = _load_trusted("lvw_next_verified_sealer",
                        "reports/resource-cleanup/next-profile/seal_next01.py")

PROFILE_ID = "RESOURCE_CLEANUP_NEXT_LOADED_CHILD/1"
# The package prefix relative to the repository root. The manifest paths are
# relative to the package itself.
PACK_PREFIX = "LVW_Prompt_Service_MasterPack_v2.0.0/"
SAMPLE = "reports/unified-media/dev-image.png"
# The profile document, the sealer, the controller, the authority and the
# helper modules this profile actually uses are explicit members.
EXPLICIT_MEMBERS = (
    "tools/local_program_authority.py",
    "tools/execution/__init__.py",
    "tools/execution/monitor_drain.py",
    "tools/execution/candidate_membership.py",
    "tools/execution/cleanup_terminal.py",
    "reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py",
    "reports/resource-cleanup/next-profile/live_harness_next.py",
    "reports/resource-cleanup/next-profile/seal_next01.py",
    "reports/resource-cleanup/next-profile/profile.md",
)
CRITICAL_INPUTS = {
    "lvw/backend/app/native_private.py",
    "lvw/backend/app/native_job.py",
    "lvw/backend/app/native_runtime.py",
    "lvw/backend/app/runtime.py",
    "lvw/backend/app/resources.py",
    "tools/local_program_authority.py",
    "tools/execution/monitor_drain.py",
    "tools/execution/candidate_membership.py",
    "tools/execution/cleanup_terminal.py",
}


class AbortWiring:
    """The timely stop between the continuous monitor and the run flow.

    The monitor owns the observation series only. It notifies this wiring and
    never cancels the run flow itself, and it never cancels the observation
    that was already dispatched. During the teardown the wiring stays silent:
    the cleanup, the production shutdown and the final observations complete
    before the monitor is stopped and drained.
    """

    def __init__(self, main_task=None):
        self.main_task = main_task
        self.tearing_down = False
        self.aborted = False
        self.records: list = []

    def on_blocking(self, record):
        """The notification of one blocking observation."""
        self.records.append(record)
        if self.tearing_down or self.aborted:
            return
        self.aborted = True
        if self.main_task is not None:
            self.main_task.cancel()

    def begin_teardown(self):
        """The teardown owns the remaining observations."""
        self.tearing_down = True


class EvidenceWriter:
    """Confined evidence writes for one run directory."""

    def __init__(self, root):
        self.root = Path(root).absolute()

    def write(self, name, value):
        return self.write_bytes(name, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())

    def write_bytes(self, name, data):
        if not isinstance(name, str) or not name or "/" in name or "\\" in name or name.startswith("."):
            raise ValueError("OUTPUT_NAME_UNBOUND")
        path = self.root / name
        if path.parent.resolve() != path.parent:
            raise ValueError("OUTPUT_PATH_UNBOUND")
        parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            descriptor = os.open(path.name, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                                 0o600, dir_fd=parent)
            with os.fdopen(descriptor, "wb") as stream:
                current = os.fstat(stream.fileno())
                if not stat_module.S_ISREG(current.st_mode) or current.st_nlink != 1:
                    raise ValueError("OUTPUT_FILE_ALIAS")
                stream.truncate(0)
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.fsync(parent)
        finally:
            os.close(parent)
        return path


class BudgetReservation:
    """Thin adapter over the verified authority. No budget rule lives here."""

    def __init__(self, authority_module, run_id):
        self._authority = authority_module
        self.run_id = run_id
        self.settled = False
        self.retained = False

    def settle(self, actual_calls):
        result = self._authority.settle(self.run_id, actual_calls)
        self.settled = True
        return result

    def retain(self):
        self._authority.close_retaining_reservation(self.run_id)
        self.retained = True


# The real close of a descriptor. The recovery of a failed close never uses a
# replaced surface: the owner closes its own descriptor with the system call.
_REAL_CLOSE = os.close


class ProfileTerminal:
    """The terminal decision of the next cleanup profile.

    Every dispatched observation must have a provable result, no error may be
    cancelled away, and the reservation is settled only after the prepared
    evidence is written. An unknown drain keeps the whole reservation. The
    settlement itself is the reviewed terminal protocol.
    """

    PASS_STATUS = "PASS_REAL_LOADED_RESTART_IMAGE"
    EXPECTED_MODEL_ACTIONS = 2

    def __init__(self, monitor, reservation=None, writer=None):
        self.monitor = monitor
        self.reservation = reservation
        self.writer = writer
        self.observations: list = []
        self.errors: list = []
        self.blocking: list = []
        self.final_samples: list = []
        self.written: list = []
        self.drain: dict | None = None
        self.known_terminal = False
        self.prepared_written = False
        self.settled = False
        self.retained = False
        self.evidence: dict | None = None

    def record_final_samples(self, samples, baseline):
        """The final independent samples. They never cancel a monitor error."""
        for sample in samples:
            accepted = monitor_drain.terminal_sample_ok(sample, baseline)
            self.final_samples.append({"sample": sample, "accepted": accepted})
            if not accepted:
                self.blocking.append({"reason": "FINAL_SAMPLE_REJECTED", **(sample or {})})

    def record_error(self, step, error):
        """One failure of the run itself. It blocks the settlement."""
        self.errors.append({"step": step, "error": error})

    def record_blocking(self, reason, **fields):
        """One fact that blocks the archive PASS and the settlement."""
        self.blocking.append({"reason": reason, **fields})

    def _write_evidence(self, name, value):
        self.written.append(name)
        if self.writer is not None:
            self.writer.write(name, value)

    def _assemble(self, evidence, evidence_facts, facts):
        """The prepared evidence of the drained run.

        The observation series is always the drained one. A caller that
        passes the raw facts of the run gets the complete evidence; a caller
        that passes an already assembled evidence keeps its other parts, but
        the series and the peak of the monitor are always the drained ones.
        A missing fact is an error of the run and it blocks the settlement.
        """
        series = list(self.observations)
        if evidence_facts is not None:
            facts_input = dict(evidence_facts)
            facts_input["monitor_series"] = series
            facts_input.setdefault("terminal_facts", facts)
            try:
                assembled = assemble_prepared_evidence(**facts_input)
            except (TypeError, ValueError) as error:
                self.record_error("evidence.assembly", type(error).__name__)
                return None
            if not self._evidence_complete(assembled):
                self.record_error("evidence.assembly", "EVIDENCE_INCOMPLETE")
                return None
            return assembled
        if evidence:
            assembled = dict(evidence)
            assembled["monitor_series"] = {"source": "outer_monitor", "samples": series}
            peaks = dict(assembled.get("peaks") or {})
            peaks["monitor"] = _peak(series, "outer_monitor")
            assembled["peaks"] = peaks
            assembled.setdefault("terminal_facts", facts)
            return assembled
        self.record_error("evidence.assembly", "EVIDENCE_INCOMPLETE")
        return None

    def _evidence_complete(self, assembled) -> bool:
        """Every necessary fact of the prepared evidence is really there.

        The end state of the runtime and of the provider, the archive of the
        provider ledger and the proven private root of every prepared
        generation are necessary. A word like "closed" is never a fact.
        """
        if not isinstance(assembled, dict):
            return False
        if not terminal_facts_proven(assembled.get("terminal_facts")):
            return False
        ledger = assembled.get("provider_ledger")
        if not isinstance(ledger, dict) or not ledger.get("sha256") or not ledger.get("path"):
            return False
        audit = assembled.get("generation_audit")
        if not audit:
            return False
        return all(root_facts_proven(row) for row in audit)

    async def finalize(self, *, status, evidence=None, evidence_facts=None,
                       actual_calls=None, expected_calls=None, cleanup_known=True,
                       runtime=None, provider=None, error_type=None):
        """Stop, drain, decide, persist prepared evidence, settle, write terminal.

        The order is the order of the evidence: the run closes its own
        resources and takes its final probes first, then the monitor is
        stopped and drained, and only the drained series is assembled into
        the prepared evidence. The residue of the runtime and of the provider
        is the last condition of the settlement: the original generation,
        the original process and the pending cleanup must be empty and the
        lease must be released.
        """
        expected = self.EXPECTED_MODEL_ACTIONS if expected_calls is None else expected_calls
        facts = terminal_facts(runtime, provider)
        if not reconciled_runtime(runtime, provider):
            # A run that still holds a lease, a generation or a pending
            # cleanup never settles. The reservation is kept whole.
            self.record_blocking("RUNTIME_OR_PROVIDER_RESIDUE")
        self.drain = await self.monitor.stop()
        # The observation series is the drained series. It is read once and
        # it is never replaced by an older copy of the run.
        self.observations = list(self.monitor.observations)
        self.errors = list(self.errors) + list(self.monitor.errors)
        self.blocking = list(self.blocking) + list(self.monitor.blocking)
        drained = self.drain.get("state") == monitor_drain.DRAINED
        # The evidence is assembled from the drained series and from the
        # facts of the run. A missing fact blocks the settlement.
        self.evidence = self._assemble(evidence, evidence_facts, facts)
        # The final facts of a generation are not proven to belong to the
        # root of its capture. The proof is missing, either because the root
        # cannot be observed any more or because the directory at its path is
        # another one. The terminal names that gap and the run keeps its
        # whole reservation.
        for row in (self.evidence or {}).get("generation_audit") or []:
            if not root_facts_proven(row):
                self.record_blocking("GENERATION_ROOT_EVIDENCE_MISSING",
                                     nonce=row.get("nonce"),
                                     root_proof_reason=root_evidence_reason(row))
        self.known_terminal = bool(drained and not self.errors and not self.blocking)
        result = {"status": status if self.known_terminal else "FAIL_OR_BLOCKED",
                  "known_terminal": self.known_terminal,
                  "drain": self.drain,
                  "observations": self.observations,
                  "errors": self.errors,
                  "blocking": self.blocking,
                  "final_samples": self.final_samples,
                  "terminal_facts": facts}
        if error_type:
            # The type of the exception that really ended the run is a fact of
            # the terminal. The run captured it from the real exception and it
            # is never synthesized from a status and never guessed.
            result["error_type"] = error_type
        if self.evidence:
            # The evidence adds its facts to the receipt. It never decides
            # the status, the known terminal, the errors and the blocking
            # records of the run.
            for key, value in self.evidence.items():
                if key in DECISION_FIELDS:
                    continue
                result[key] = value
        # The capacity is released only for a fully proven successful
        # operation with exactly the expected number of real debits.
        protocol = cleanup_terminal.TerminalProtocol(
            read_calls=lambda: actual_calls,
            settle=self.reservation.settle if self.reservation is not None else (lambda calls: None),
            retain=self.reservation.retain if self.reservation is not None else (lambda: None),
            write=self._write_evidence,
            run_id=self.reservation.run_id if self.reservation is not None else None,
            expected_model_actions=expected)
        accepted, result = protocol.finish(result, operation_status=status,
                                           known=bool(self.known_terminal and cleanup_known),
                                           errors=self.errors,
                                           actual_calls=actual_calls)
        self.prepared_written = "receipt.prepared.json" in self.written
        self.settled = bool(self.reservation is not None and self.reservation.settled)
        self.retained = bool(self.reservation is not None and self.reservation.retained)
        return result


def verify_membership(root, candidate_sha, manifest_entries, *, extras=EXPLICIT_MEMBERS,
                      prefix=PACK_PREFIX, working_root=None, git=None):
    """Re-prove the complete candidate membership. Never a partial pass."""
    return candidate_membership.verify_candidate_membership(
        root, candidate_sha, prefix, manifest_entries, extras=extras,
        sample=SAMPLE, working_root=working_root, git=git)


async def install_run_monitor(wiring, snapshot, *, interval=1.0, drain_deadline=30.0):
    """The production monitor installation of one controlled run.

    The run flow installs exactly this monitor, and the blocking observation
    of this monitor stops the run flow through the wiring of the run. The
    teardown keeps the monitoring until the production shutdown and the final
    observations are complete.
    """
    monitor = monitor_drain.ResourceMonitor(snapshot, interval=interval,
                                            drain_deadline=drain_deadline,
                                            on_blocking=wiring.on_blocking)
    await monitor.start()
    return monitor


def _peak(samples, source):
    """The peak of one observation series, with its own source."""
    values = [item.get("gpu_used_mib") for item in samples
              if isinstance(item, dict) and type(item.get("gpu_used_mib")) is int]
    if not values:
        return {"source": source, "gpu_used_mib": None, "samples": 0}
    return {"source": source, "gpu_used_mib": max(values), "samples": len(values)}


# The decision fields of the terminal. The evidence may add facts to the
# receipt, but it never decides the status, the known terminal, the errors
# and the blocking records of the run.
DECISION_FIELDS = ("status", "known_terminal", "errors", "blocking", "drain",
                   "observations", "model_actions", "authorization_terminal")


def assemble_prepared_evidence(*, final_listener=None, provider_ledger=None,
                               generation_audit=None, monitor_series=None,
                               provider_series=None, baseline=None,
                               terminal_facts=None, extra=None):
    """The complete, recomputable evidence of one run.

    A missing part is an error and never a hand written summary. The two
    observation series keep their own source and their own peak, so they are
    never merged into one unsourced number.
    """
    missing = []
    if not final_listener:
        missing.append("final_listener")
    if not provider_ledger:
        missing.append("provider_ledger")
    if not generation_audit:
        missing.append("generation_audit")
    if not monitor_series:
        missing.append("monitor_series")
    if not provider_series:
        missing.append("provider_series")
    if not baseline:
        missing.append("baseline")
    if missing:
        raise ValueError("EVIDENCE_INCOMPLETE:" + ",".join(missing))
    evidence = {
        "final_listener": final_listener,
        "provider_ledger": provider_ledger,
        "generation_audit": generation_audit,
        "monitor_series": {"source": "outer_monitor", "samples": list(monitor_series)},
        "provider_series": {"source": "provider_ledger", "samples": list(provider_series)},
        "peaks": {"monitor": _peak(monitor_series, "outer_monitor"),
                  "provider": _peak(provider_series, "provider_ledger")},
        "baseline": baseline,
        "extra": extra or {},
    }
    if terminal_facts is not None:
        evidence["terminal_facts"] = terminal_facts
    return evidence


def terminal_facts(runtime, provider) -> dict:
    """The explicit end state of the runtime and of the provider.

    The facts are read from the real owners. A word like "closed" is never
    a fact: the identity of the original process and its return code, the
    native generation, the pending cleanup and the lease are the facts.
    """
    facts = {"runtime_process": None, "runtime_native_cleared": True,
             "runtime_cleanup_pending_cleared": True, "provider_lease": None}
    if runtime is not None:
        process = getattr(runtime, "process", None)
        if process is not None:
            facts["runtime_process"] = {"pid": getattr(process, "pid", None),
                                        "returncode": getattr(process, "returncode", None),
                                        "owned": bool(runtime._owned())}
        facts["runtime_native_cleared"] = getattr(runtime, "_native", None) is None
        facts["runtime_cleanup_pending_cleared"] = (
            getattr(runtime, "_cleanup_pending", None) is None)
    if provider is not None:
        lease = getattr(provider, "_lease", None)
        facts["provider_lease"] = None if lease is None else list(lease)
    return facts


def terminal_facts_proven(facts) -> bool:
    """The end state of the run is free of residue.

    A process that is still owned, a native generation that is still held, a
    pending cleanup and a lease that is still published are residue. The
    reservation of such a run is never released.
    """
    if not isinstance(facts, dict):
        return False
    process = facts.get("runtime_process")
    if process is not None:
        if process.get("owned") or process.get("returncode") is None:
            return False
    if facts.get("runtime_native_cleared") is not True:
        return False
    if facts.get("runtime_cleanup_pending_cleared") is not True:
        return False
    if facts.get("provider_lease") is not None:
        return False
    return True


def _root_mechanism(root) -> str:
    """The privacy mechanism of one private root.

    A WSL private POSIX directory is proven with its own device, inode,
    owner and mode. An NTFS root is proven with the real owner SID, the
    protected DACL and the reparse attribute. A POSIX mode is never a
    Windows DACL and a POSIX root never has to invent one.
    """
    text = str(root)
    if os.name == "nt":
        return "ntfs"
    for prefix in ("/mnt/", "/c/", "/cygdrive/"):
        if text.startswith(prefix):
            return "ntfs"
    return "posix"


# The native identity of an NTFS root is read through a real Windows file
# handle. The handle is opened on the directory itself with the flag that
# opens the reparse point instead of its target, so a junction or a symbolic
# link is refused and never followed. The volume serial number and the 64
# bit file index come from the one file information record of that handle:
# they are the identity of the very directory that the handle holds. The
# handle is closed again in the finally block of the reader.
#
# The source is C# 5 and it holds no single quote, because the probe embeds
# it in one PowerShell literal. It reads and it never writes.
NTFS_NATIVE_IDENTITY_SOURCE = (
    "using System;\n"
    "using System.Globalization;\n"
    "using System.Runtime.InteropServices;\n"
    "using Microsoft.Win32.SafeHandles;\n"
    "public static class LvwNtfsRootProbe\n"
    "{\n"
    "    [StructLayout(LayoutKind.Sequential)]\n"
    "    public struct LvwFileTime { public uint dwLowDateTime; public uint dwHighDateTime; }\n"
    "    [StructLayout(LayoutKind.Sequential)]\n"
    "    public struct LvwFileInformation\n"
    "    {\n"
    "        public uint dwFileAttributes;\n"
    "        public LvwFileTime ftCreationTime;\n"
    "        public LvwFileTime ftLastAccessTime;\n"
    "        public LvwFileTime ftLastWriteTime;\n"
    "        public uint dwVolumeSerialNumber;\n"
    "        public uint nFileSizeHigh;\n"
    "        public uint nFileSizeLow;\n"
    "        public uint nNumberOfLinks;\n"
    "        public uint nFileIndexHigh;\n"
    "        public uint nFileIndexLow;\n"
    "    }\n"
    "    [DllImport(\"kernel32.dll\", CharSet = CharSet.Unicode, SetLastError = true)]\n"
    "    private static extern SafeFileHandle CreateFileW(string lpFileName, uint dwDesiredAccess,"
    " uint dwShareMode, IntPtr lpSecurityAttributes, uint dwCreationDisposition,"
    " uint dwFlagsAndAttributes, IntPtr hTemplateFile);\n"
    "    [DllImport(\"kernel32.dll\", SetLastError = true)]\n"
    "    [return: MarshalAs(UnmanagedType.Bool)]\n"
    "    private static extern bool GetFileInformationByHandle(SafeFileHandle hFile,"
    " out LvwFileInformation lpFileInformation);\n"
    "    public static string ReadIdentity(string path)\n"
    "    {\n"
    "        SafeFileHandle handle = null;\n"
    "        try\n"
    "        {\n"
    "            handle = CreateFileW(path, 0x00000080, 0x00000007, IntPtr.Zero, 3, 0x02200000,"
    " IntPtr.Zero);\n"
    "            if (handle == null || handle.IsInvalid)\n"
    "            {\n"
    "                return \"ERR_OPEN:\" + Marshal.GetLastWin32Error().ToString(CultureInfo.InvariantCulture);\n"
    "            }\n"
    "            LvwFileInformation information;\n"
    "            if (!GetFileInformationByHandle(handle, out information))\n"
    "            {\n"
    "                return \"ERR_INFO:\" + Marshal.GetLastWin32Error().ToString(CultureInfo.InvariantCulture);\n"
    "            }\n"
    "            ulong index = ((ulong)information.nFileIndexHigh << 32) | (ulong)information.nFileIndexLow;\n"
    "            return \"OK:\" + information.dwVolumeSerialNumber.ToString(CultureInfo.InvariantCulture)"
    " + \":\" + index.ToString(\"x16\", CultureInfo.InvariantCulture)"
    " + \":\" + information.dwFileAttributes.ToString(CultureInfo.InvariantCulture);\n"
    "        }\n"
    "        finally\n"
    "        {\n"
    "            if (handle != null) { handle.Dispose(); }\n"
    "        }\n"
    "    }\n"
    "}\n"
)

# The attribute of a reparse point in the file information record of a
# handle that opened the reparse point itself.
NTFS_ATTRIBUTE_REPARSE_POINT = 0x400


def _ntfs_probe_script(mapped) -> str:
    """The one PowerShell probe of an NTFS root.

    The identity of the directory is read first and it is read again after
    the access control of the very same path was observed. The two reads
    bracket the access control observation and they must agree, so the facts
    of two different directories are never stitched into one root.
    """
    quoted = "'" + mapped.replace("'", "''") + "'"
    return ("$p=" + quoted + ";"
            "$src='" + NTFS_NATIVE_IDENTITY_SOURCE + "';"
            "$compiled=$false;"
            "try{Add-Type -TypeDefinition $src -ErrorAction Stop -WarningAction SilentlyContinue;"
            "$compiled=$true}"
            "catch{$compiled=$false};"
            "$before='ERR_PROBE_UNAVAILABLE';$after='ERR_PROBE_UNAVAILABLE';"
            "if($compiled){try{$before=[LvwNtfsRootProbe]::ReadIdentity($p)}"
            "catch{$before='ERR_EXCEPTION'}};"
            "$acl=[IO.Directory]::GetAccessControl($p);"
            "$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;"
            "$system=[Security.Principal.SecurityIdentifier]::new('S-1-5-18').Value;"
            "$rules=@($acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])|"
            "ForEach-Object{[ordered]@{identity=$_.IdentityReference.Value;"
            "type=[string]$_.AccessControlType}});"
            "$reparse=(([IO.File]::GetAttributes($p) -band [IO.FileAttributes]::ReparsePoint) -ne 0);"
            "if($compiled){try{$after=[LvwNtfsRootProbe]::ReadIdentity($p)}"
            "catch{$after='ERR_EXCEPTION'}};"
            "$row=[ordered]@{owner=$acl.GetOwner([Security.Principal.SecurityIdentifier]).Value;"
            "protected=[bool]$acl.AreAccessRulesProtected;rules=$rules;reparse=[bool]$reparse;"
            "current_sid=$sid;system_sid=$system;identity_before=$before;identity_after=$after};"
            "[Console]::Out.WriteLine(($row|ConvertTo-Json -Compress -Depth 4))")


def _ntfs_identity_record(text) -> dict | None:
    """The identity that one native handle really reported.

    The record is the answer of the native probe and it is never guessed.
    An answer of another shape, an empty answer, an answer of a failed call
    and an answer of a wrongly typed number are all unknown.
    """
    if not isinstance(text, str):
        return None
    parts = text.split(":")
    if len(parts) != 4 or parts[0] != "OK":
        return None
    volume, index_hex, attributes = parts[1], parts[2], parts[3]
    if not re.fullmatch(r"[0-9]{1,10}", volume):
        return None
    if not re.fullmatch(r"[0-9a-f]{1,16}", index_hex):
        return None
    if not re.fullmatch(r"[0-9]{1,10}", attributes):
        return None
    volume_serial = int(volume, 10)
    file_index = int(index_hex, 16)
    attribute_bits = int(attributes, 10)
    if volume_serial > 0xFFFFFFFF or attribute_bits > 0xFFFFFFFF:
        return None
    return {"volume_serial": volume_serial,
            "file_index": file_index,
            "attributes": attribute_bits}


def _ntfs_stable_identity(before, after):
    """The stable identity of one NTFS root, taken from two native handles.

    The two reads bracket the access control observation of the same path.
    They must report the very same volume and the very same file identity:
    a directory that was replaced between the two reads is not the root of
    the capture and the observation is refused. A handle that holds a
    reparse point is an alias of another location and never the private
    directory itself.

    The returned pair is the identity and the state of the observation. A
    missing identity is unknown and never a proof.
    """
    first = _ntfs_identity_record(before)
    second = _ntfs_identity_record(after)
    if first is None or second is None:
        return None, "unavailable"
    if (first["volume_serial"] != second["volume_serial"]
            or first["file_index"] != second["file_index"]
            or first["attributes"] != second["attributes"]):
        return None, "replaced_during_observation"
    if first["attributes"] & NTFS_ATTRIBUTE_REPARSE_POINT:
        return None, "reparse_refused"
    return [first["volume_serial"], first["file_index"]], "observed"


def _ntfs_unescape(text) -> str:
    """The mount table escapes a space, a tab, a newline and a backslash."""
    out = []
    index = 0
    while index < len(text):
        char = text[index]
        escaped = text[index + 1:index + 4]
        if char == "\\" and len(escaped) == 3 and all(digit in "01234567" for digit in escaped):
            out.append(chr(int(escaped, 8)))
            index += 4
            continue
        out.append(char)
        index += 1
    return "".join(out)


def _ntfs_local_drive_prefix(prefix) -> bool:
    """The local drive prefix of this machine: a letter, a colon, a slash.

    A network share, a UNC path, a relative path and the name of a device
    are not the local drive prefix of this machine and they are never
    accepted as one.
    """
    if not isinstance(prefix, str) or len(prefix) != 3:
        return False
    letter, colon, slash = prefix[0], prefix[1], prefix[2]
    return (letter.isascii() and letter.isalpha() and colon == ":" and slash == "\\")


def _ntfs_mount_rule(fstype, options) -> str | None:
    """The Windows prefix of a mount of the known Windows driver.

    The whole rule of a line is read at once and it is the rule of this
    machine only: the type of the file system has to be the observed 9p of
    the Windows drive file system of this machine, and the name of the
    device is never a proof of anything, not of the type and not of the
    path.

    The options are split by their comma fields and the configuration of the
    driver inside one field is split by its semicolons. There has to be
    exactly one explicit aname configuration over the whole line and its
    first token has to be exactly aname=drvfs: a lookalike such as
    drvfs-other, a second aname and an aname that is not the first token of
    its field are all refused.

    That configuration has to carry exactly one non empty path and that
    path has to be the local drive prefix of this machine. An unknown, an
    ambiguous, a conflicting, an undecodable and a non local path are all
    refused, and the name of the device never fills a missing path.
    """
    if fstype != "9p":
        return None
    fields = options.split(",")
    anames = []
    for field in fields:
        tokens = field.split(";")
        for token in tokens:
            if token.partition("=")[0] == "aname":
                anames.append((field, token))
    if len(anames) != 1:
        return None
    field, first = anames[0]
    if first != "aname=drvfs":
        return None
    if field.split(";")[0] != "aname=drvfs":
        # The aname configuration of the driver has to start with it.
        return None
    paths = []
    for token in field.split(";")[1:]:
        key, _, value = token.partition("=")
        if key == "path":
            paths.append(value)
    if len(paths) != 1 or not paths[0]:
        return None
    prefix = _ntfs_unescape(paths[0])
    if not _ntfs_local_drive_prefix(prefix):
        return None
    return prefix


def _ntfs_mount_table() -> str | None:
    """The mount table of the host, read once per observation."""
    try:
        return Path("/proc/mounts").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _ntfs_mount_entries(table, path) -> list:
    """Every mount of the table that covers the path, whatever its driver is.

    A mount covers a path when the path is the mount point itself or is
    under it. The driver of a mount is not part of that answer: the driver
    is judged afterwards, on the mount that really covers the path.
    """
    entries = []
    for line in table.splitlines():
        fields = line.split()
        if len(fields) < 4:
            continue
        point = _ntfs_unescape(fields[1])
        if not point:
            continue
        if str(path) != point and not str(path).startswith(point.rstrip("/") + "/"):
            continue
        entries.append((point, _ntfs_mount_rule(fields[2], fields[3])))
    return entries


def _ntfs_windows_mount(path, table) -> tuple | None:
    """The known Windows mount of this machine that holds the path.

    The effective mount of a path is the most specific mount of the table
    that covers it, whatever the driver of that mount is. Only then is the
    rule of that mount judged: a mount that is not the known Windows driver
    holds a path that the audit cannot translate and it is unknown. The
    less specific mount of a drive never stands in for it.

    A path that two mounts of the same point cover with two different rules
    is ambiguous and it is unknown as well.
    """
    try:
        entries = _ntfs_mount_entries(table, path)
    except Exception:  # noqa: BLE001 - an unreadable rule is an unknown rule
        return None
    if not entries:
        return None
    most = max(len(point) for point, _ in entries)
    same = [(point, prefix) for point, prefix in entries if len(point) == most]
    points = {point for point, _ in same}
    if len(points) != 1:
        return None
    point = points.pop()
    prefixes = {prefix for _, prefix in same}
    if len(prefixes) != 1:
        return None
    prefix = prefixes.pop()
    if prefix is None:
        # The effective mount of the path is not the known Windows driver.
        return None
    return (point, prefix)


def _ntfs_windows_leaf(root) -> str | None:
    """The Windows path of the very leaf of a private root.

    The leaf is never handed to the converter of the host: only its parent
    is. The conversion of a path that exists may resolve a junction or a
    symbolic link of that path, and it would hand the target of the link to
    the Windows probe, so the leaf of the root is preserved by appending
    its own name to the converted parent.

    The converted parent is verified against the known mount rule of this
    machine: the conversion of the parent has to be the lexical translation
    of that parent under the mount that really covers it. A conversion that
    resolved something is not the parent any more, the mapping is unknown
    and the root is never proven by it. The leaf itself is never verified
    that way, because the leaf is exactly what a link replaces.

    The parent and the leaf are verified against the real coverage rules of
    the host: the effective mount of the parent and the effective mount of
    the leaf have to be the very same known Windows mount. A parent that is
    covered by an unsupported mount, a leaf that is covered by another
    mount and a path that two mounts of the same point cover with two
    different rules are all unknown mappings and they never produce a path
    for the probe. The rule is read before the host is asked for anything,
    so an unknown rule never reaches the Windows collector.

    An unknown platform, an unknown mount, a parent that is an alias and
    a conversion that cannot answer are all unknown mappings and they
    never produce a path for the probe.
    """
    path = Path(root)
    if not path.is_absolute():
        return None
    leaf = path.name
    if not leaf or leaf in (".", ".."):
        return None
    if os.name == "nt":
        # The path is already the Windows path of its own leaf and the
        # native handle opens that leaf. No conversion can resolve it.
        return str(path)
    parent = path.parent
    if parent.is_symlink():
        # An alias is not the parent of the root and the conversion of it
        # would name the target of the alias.
        return None
    # The rule of the mount that really covers the path is read before the
    # host is asked for anything. A rule that the parser does not know is
    # refused here and the Windows collector is never reached.
    table = _ntfs_mount_table()
    if table is None:
        return None
    parent_mount = _ntfs_windows_mount(parent, table)
    leaf_mount = _ntfs_windows_mount(path, table)
    if parent_mount is None or leaf_mount is None:
        return None
    if parent_mount != leaf_mount:
        # The leaf is covered by another mount than its parent and the
        # lexical translation of the parent is not the Windows path of the
        # leaf. The leaf of the root is never taken from it.
        return None
    # The same conversion rule as the native owner, applied to the parent
    # of the root alone. A parent that cannot be mapped is unknown.
    try:
        from app.native_runtime import windows
        mapped_parent = windows(parent)
    except Exception:  # noqa: BLE001 - an unmapped root is unknown
        return None
    if not isinstance(mapped_parent, str) or not mapped_parent:
        return None
    mount_point, prefix = parent_mount
    try:
        relative = parent.relative_to(mount_point)
    except ValueError:
        return None
    expected = prefix.rstrip("\\")
    if relative.parts:
        expected = expected + "\\" + "\\".join(relative.parts)
    if mapped_parent.rstrip("\\").lower() != expected.rstrip("\\").lower():
        # The conversion resolved something and it is not the parent of
        # the root. The leaf of the root is never taken from it.
        return None
    return mapped_parent.rstrip("\\") + "\\" + leaf


def ntfs_root_facts(root, timeout=30) -> dict:
    """The real owner, DACL, reparse and stable identity facts of one NTFS root.

    The probe is bounded and read only. The path of the leaf is mapped with
    the very rule of the native owner and with the known mount rule of this
    machine, so the audit reads the same Windows root that the native owner
    created and never another Windows pathname. It records the owner SID,
    whether the DACL is protected, every access rule with its own type and
    the reparse attribute of the real directory, and it compares them with
    the current SID and with SYSTEM.

    The stable identity of the root is read from a real Windows file handle
    and never from a path, from a Linux view of the directory, from a nonce
    or from a security identifier. The handle is opened on the directory
    itself with the flag that refuses to follow a reparse point, the volume
    serial number and the 64 bit file index come from the one file
    information record of that handle, and every handle is closed again in
    the finally block of the probe.

    The boundary between the two observations is explicit: the identity of
    the directory is read before the access control of the very same path
    and it is read again after it. The two reads must report the very same
    volume and the very same file identity. A directory that was replaced
    between the two reads is not the root of the capture and the whole
    observation is refused. The access control is never read from another
    directory than the one the two handles hold, and a path that exists is
    never taken for the root of the capture.

    The path that the Windows probe really received is kept in the facts
    of the root as a diagnostic of the collection. It is an internal fact
    of the audit and it is never a public absolute path of the product.

    A rule that is not an allow is recorded and it refuses the root: the
    privacy of a root is never announced after the other kinds of rule were
    filtered away. A probe that cannot answer returns no facts at all.
    """
    import shutil
    import subprocess
    powershell = shutil.which("powershell.exe") or \
        "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    # The leaf of the root is preserved by its parent. A root that cannot
    # be mapped is an unknown root and never a proof.
    mapped = _ntfs_windows_leaf(root)
    if mapped is None:
        return None
    script = _ntfs_probe_script(mapped)
    try:
        completed = subprocess.run([powershell, "-NoProfile", "-NonInteractive", "-Command", script],
                                   capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    try:
        row = json.loads(completed.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None
    if not isinstance(row, dict):
        return None
    rules = []
    for item in (row.get("rules") or []):
        if isinstance(item, dict):
            rules.append({"identity": item.get("identity"), "type": item.get("type")})
    allowed = [item["identity"] for item in rules if item.get("type") == "Allow"]
    other = [item["identity"] for item in rules if item.get("type") != "Allow"]
    current = row.get("current_sid")
    system = row.get("system_sid")
    identity, status = _ntfs_stable_identity(row.get("identity_before"),
                                             row.get("identity_after"))
    return {"privacy": "ntfs_acl",
            "owner_sid": row.get("owner"),
            "dacl_protected": row.get("protected") is True,
            "rules": rules,
            "allowed_sids": allowed,
            "other_rule_sids": other,
            "no_other_ace": not other,
            "reparse": row.get("reparse") is True or status == "reparse_refused",
            "current_sid": current,
            "system_sid": system,
            "owner_is_current_user": bool(current) and row.get("owner") == current,
            "allowed_are_current_and_system": set(allowed) <= {current, system},
            # The stable identity of the root itself: the volume identity and
            # the file identity of the one native handle that held the very
            # directory of the capture.
            "stable_identity": identity,
            "stable_identity_status": status,
            # The path that the Windows probe really received. It is the
            # diagnostic of the collection of this root and it is never a
            # public absolute path of the product.
            "probe_path": mapped,
            # A handle that holds a reparse point is an alias of another
            # location and never the private root itself.
            "alias": status == "reparse_refused"}


def root_privacy_facts(root) -> dict | None:
    """The privacy and identity facts of one private generation root.

    The facts are the ones of the platform mechanism of that root. A root
    that can no longer be observed has no facts: nothing is inferred from a
    root that does not exist.
    """
    if root is None:
        return None
    path = Path(root)
    try:
        if path.is_symlink():
            # An alias of another location is never the private root.
            return {"privacy": "refused_alias", "alias": True}
        value = path.lstat()
    except OSError:
        return None
    if not stat_module.S_ISDIR(value.st_mode):
        return None
    if _root_mechanism(path) == "ntfs":
        facts = ntfs_root_facts(path)
        if facts is None:
            return None
        # The alias of an NTFS root is the reparse point that the native
        # handle refused. It is never a private directory of its own.
        facts.setdefault("alias", False)
        return facts
    try:
        resolved = path.resolve()
    except OSError:
        return None
    return {"privacy": "posix_private_dir",
            "device": value.st_dev,
            "inode": value.st_ino,
            "uid": value.st_uid,
            "mode": value.st_mode & 0o777,
            "alias": resolved != path,
            "current_uid": os.geteuid(),
            "owner_is_current_user": value.st_uid == os.geteuid(),
            "private_mode": not (value.st_mode & 0o077)}


def root_evidence_reason(row) -> str:
    """Why the final facts of a generation are not the facts of its root.

    The proof of a generation is missing in two ways and the two are told
    apart: the root cannot be observed any more, or the directory at its path
    is another one than the root of the capture. A path that exists and that
    was replaced is never reported as physically missing and never as a
    removal.

    An NTFS root is not compared with the fields of a POSIX root. Its proof
    is the stable identity of the native handle that held the very directory
    of the capture, and the reason names that identity: a missing identity,
    a malformed identity, another volume and another file are four different
    gaps and they are never collapsed into one.
    """
    current = row.get("root_identity") if isinstance(row, dict) else None
    original = row.get("prior_identity") if isinstance(row, dict) else None
    if not isinstance(current, dict) or not current.get("privacy"):
        return "ROOT_NOT_OBSERVED"
    if not isinstance(original, dict) or not original.get("privacy"):
        return "CAPTURE_NOT_OBSERVED"
    if current.get("privacy") != original.get("privacy"):
        return "PRIVACY_MECHANISM_CHANGED"
    if current.get("privacy") == "ntfs_acl":
        return _ntfs_identity_reason(current, original)
    for field in ("device", "inode", "uid"):
        if field not in current or field not in original:
            return "IDENTITY_FIELD_MISSING"
        if current[field] != original[field]:
            return "IDENTITY_MISMATCH"
    return "PRIVACY_FACTS_INCOMPLETE"


def _ntfs_identity_reason(current, original) -> str:
    """The exact NTFS gap between the capture and the final observation.

    A root that was replaced at its own path keeps its path and it loses
    its identity. That gap is named as a mismatch of the file identity and
    it is never named as a removal.
    """
    for facts in (current, original):
        status = facts.get("stable_identity_status")
        if status == "replaced_during_observation":
            return "NTFS_ROOT_REPLACED_DURING_OBSERVATION"
        if status == "reparse_refused":
            return "NTFS_REPARSE_POINT_REFUSED"
    identity_current = current.get("stable_identity")
    identity_original = original.get("stable_identity")
    if identity_current is None or identity_original is None:
        return "NTFS_STABLE_IDENTITY_MISSING"
    if not (_stable_identity_well_typed(identity_current)
            and _stable_identity_well_typed(identity_original)):
        return "NTFS_STABLE_IDENTITY_MALFORMED"
    if identity_current[0] != identity_original[0]:
        return "NTFS_VOLUME_IDENTITY_MISMATCH"
    if identity_current[1] != identity_original[1]:
        return "NTFS_FILE_IDENTITY_MISMATCH"
    return "NTFS_ACL_FACTS_INCOMPLETE"


def root_facts_proven(row) -> bool:
    """The final privacy facts must belong to the original root of the run.

    The current facts of a directory only prove that this directory is
    private. The proof of a generation is the capture of the run: the same
    privacy mechanism and the same physical identity, with every field
    present and correctly typed. A root that was replaced by another private
    directory, a root whose identity cannot be compared and a root that
    cannot be observed any more are missing evidence, and the run keeps its
    whole reservation and never writes a settleable prepared evidence.

    A root on NTFS is proven with the access control facts and with the
    stable identity of the native handle that held the very directory of
    the capture. A root that only carries an owner and an access control
    list never pretends to be the proof of the original root: the identity
    of the volume and of the file is a fact of the run and it is compared
    with the identity that the capture observed.
    """
    if not isinstance(row, dict):
        return False
    current = row.get("root_identity")
    original = row.get("prior_identity")
    if not isinstance(current, dict) or not current.get("privacy"):
        return False
    if current.get("alias"):
        return False
    if not isinstance(original, dict) or not original.get("privacy"):
        return False
    if current.get("privacy") != original.get("privacy"):
        return False
    privacy = current.get("privacy")
    if privacy == "posix_private_dir":
        if not (current.get("owner_is_current_user") and current.get("private_mode")
                and current.get("alias") is False):
            return False
        # The stable physical identity of the original root. Two missing
        # fields never compare equal.
        for field in ("device", "inode", "uid"):
            if field not in current or field not in original:
                return False
            if type(current[field]) is not int or type(original[field]) is not int:
                return False
            if current[field] != original[field]:
                return False
        return True
    if privacy == "ntfs_acl":
        # The pure access control facts keep their own duty and the proof of
        # a generation needs the identity of the original root as well: the
        # volume and the file identity of the native handle of the capture
        # and the very same one of the final observation.
        return bool(ntfs_acl_proven(current)
                    and _stable_identity_matches(current, original))
    return False


def _stable_identity_well_typed(identity) -> bool:
    """The stable identity of an NTFS root, with its exact type.

    The identity is a concrete volume and file identity. It is a pair of two
    exact integers: a float, a boolean, a string, a missing part and a pair
    of another length are all unknown and none of them ever compares equal
    to a real identity.
    """
    if not isinstance(identity, (tuple, list)) or len(identity) != 2:
        return False
    return all(type(part) is int for part in identity)


def _stable_identity_matches(current, original) -> bool:
    """The stable file identity of an NTFS root, compared with the capture.

    The identity is a concrete volume and file identity. It proves a
    generation only when the final facts and the capture carry the very same
    one. An owner that does not collect it proves nothing and a truthy value
    never stands in for it.
    """
    for facts in (current, original):
        if not _stable_identity_well_typed(facts.get("stable_identity")):
            return False
    return tuple(current["stable_identity"]) == tuple(original["stable_identity"])


def ntfs_acl_proven(facts) -> bool:
    """The pure access control facts of one NTFS root.

    The owner, the protected descriptor, the absence of a reparse point, the
    absence of any other kind of access rule and the identities that are
    allowed keep their own duty here. They are not the identity of the
    original root: the proof of a generation needs that identity as well and
    it is not a fact of this run yet.
    """
    if not isinstance(facts, dict):
        return False
    return bool(facts.get("dacl_protected")
                and facts.get("reparse") is False
                and facts.get("owner_is_current_user")
                and facts.get("allowed_are_current_and_system")
                and facts.get("no_other_ace"))


def archive_provider_ledger(provider, child, writer):
    """The raw provider ledger of this run is archived, hashed and read.

    The ledger is the raw evidence of the provider series. It is copied into
    the output of the run and bound by its digest. A missing ledger is an
    error of the run and never a hand written summary.
    """
    source = None
    if provider is not None and getattr(provider, "ledger_path", None) is not None:
        source = Path(provider.ledger_path)
    elif child is not None and child.get("data_root"):
        source = Path(child["data_root"]) / "provider.jsonl"
    if source is None or not source.is_file():
        raise ValueError("PROVIDER_LEDGER_ABSENT")
    data = source.read_bytes()
    writer.write_bytes("provider-ledger.jsonl", data)
    samples = []
    for line in data.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and type(row.get("gpu_used_mib")) is int:
            samples.append(row)
    record = {"path": "provider-ledger.jsonl",
              "sha256": hashlib.sha256(data).hexdigest(),
              "bytes": len(data), "source": "provider_ledger"}
    return record, samples


def generation_audit(runtime, captured):
    """The private root and the identity of every prepared generation.

    The identity of a root is the privacy fact of the platform mechanism of
    that root, read while the run is still alive. A root that cannot be
    observed any more is missing evidence: this run has no owner backed
    removal fact, so the absence of the pathname stays missing evidence and
    is never read as a removal.
    """
    audit = []
    for nonce in sorted(captured):
        record = captured[nonce] or {}
        native = record.get("native") or {}
        owner = native.get("owner")
        root = Path(owner).parent if owner is not None else None
        identity = root_privacy_facts(root) if root is not None else None
        missing = bool(root is not None and identity is None)
        audit.append({"nonce": nonce,
                      "root": str(root) if root is not None else None,
                      "root_identity": identity,
                      "prior_identity": record.get("root_identity"),
                      # This run owns no deletion action at all. The absence
                      # of the path is missing evidence and it is never an
                      # observed removal.
                      "root_removed": False,
                      "root_missing": missing,
                      "root_removal_observed": False,
                      "early": record.get("identity"),
                      "final": record.get("final")})
    return audit


def ledger_identity(ledger_path):
    """The identity of the cumulative ledger of the parent programme."""
    path = Path(ledger_path)
    if not path.is_file():
        raise ValueError("LEDGER_ABSENT")
    value = path.lstat()
    return {"path": str(path), "device": value.st_dev, "inode": value.st_ino}


def reconciled_runtime(runtime, provider) -> bool:
    return bool((runtime is None or not runtime._owned() and runtime._native is None
                 and runtime._cleanup_pending is None)
                and (provider is None or getattr(provider, "_lease", None) is None))


def actual_tools(child):
    """The tool that this host really selects, for this run.

    The rule is the one rule of the sealer. The managed runtime is started
    with the ollama of that rule and the browser with the chromium of that
    rule, so a tool that the root ACK bound differently can never reach the
    runtime or the browser.
    """
    value = sealer.selected_tool_paths(chromium_executable=child["chromium_executable"])
    if child["fixture"]:
        return {key: value.get(key) for key in ("python", "chromium", "nvidia-smi")}
    return value


def ledger_row(child):
    if child["budget_ledger"] != str(authority.LEDGER):
        raise ValueError("UNEXPECTED_LEDGER")
    import sqlite3
    with sqlite3.connect(authority.LEDGER.as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT * FROM children WHERE run=?", (child["run_id"],)).fetchone()
        if row is None:
            raise ValueError("NO_RESERVED_CHILD")
        return dict(row)


def reconcile_generations(runtime, captured, out, errors):
    """Every prepared generation against the identity captured while it was live.

    The expected identity is never synthesized from the terminal. A generation
    without its captured identity keeps the terminal unknown.
    """
    try:
        from app.native_runtime import proof
        history = list(getattr(runtime, "_native_history", []) if runtime is not None else [])
        protocol = cleanup_terminal.TerminalProtocol(
            read_calls=lambda: 0, settle=lambda calls: None, retain=lambda: None,
            write=lambda name, value: EvidenceWriter(out).write(name, value))
        known, observations = protocol.reconcile_generations(history, captured, proof)
        EvidenceWriter(out).write("native-final.json",
                                  {"generations": observations, "matched": known})
        return known, len(history)
    except BaseException as error:
        errors.append({"step": "native.proof_or_archive", "error": type(error).__name__})
        return False, None


def reject_source_root_alias(root=None):
    """The raw package root of this entry may not be an alias.

    The canonical root is the resolved one and it hides an alias of the
    package directory or of one of its ancestors. The raw root keeps that
    information and the refusal happens before the claim, the reservation
    and any start of the run exist.
    """
    target = Path(root) if root is not None else RAW_ROOT
    try:
        candidate_membership.reject_alias(target, "SOURCE_ROOT_ALIAS")
    except Exception as error:  # noqa: BLE001 - an alias is a refusal
        raise ValueError("SOURCE_ROOT_ALIAS:" + str(target)) from error
    return str(target)


def validate(child_path, expected_calls=0):
    """Reject a stale or altered packet before any product import or start."""
    child_path = Path(child_path)
    # The raw package root of this entry is checked first: an aliased entry
    # is refused before the claim, the reservation and any start exist.
    reject_source_root_alias()
    child = json.loads(child_path.read_text())
    authority.approved(ROOT)
    if (os.environ.get("LVW_DATA_ROOT") != child["data_root"]
            or os.environ.get("TMPDIR") != child["private_root"]):
        raise ValueError("AMBIENT_ROOT_MISMATCH")
    if (child.get("kind") != PROFILE_ID
            or child["program"] != authority.COMPLETE_APPROVAL
            or child["program_sha256"] != authority.digest(ROOT / authority.COMPLETE_APPROVAL)
            or child["expires_at"] <= time.time() or child["fixture"] is not False
            or child["budget"] != {"model_calls": 2, "provider_calls": 2, "api_starts": 1,
                                   "ollama_starts": 2, "headless_browser_starts": 1,
                                   "full_checkpoints": 0}
            or os.environ.get("LVW_AUTHORIZATION_CHILD") != str(child_path)):
        raise ValueError("INVALID_OR_EXPIRED_CHILD")
    # The path of the cumulative ledger is proven BEFORE the first child row
    # is read. The child, the child budget ledger and the ledger of the
    # authority must be the very same path, and that path is verified for
    # its identity, its structure and its defaults with the shared rule of
    # the sealer before anything follows the alias of a ledger.
    ledger = child.get("ledger")
    if not isinstance(ledger, dict):
        raise ValueError("LEDGER_IDENTITY_MISMATCH")
    if child.get("budget_ledger") != str(authority.LEDGER):
        raise ValueError("LEDGER_BINDING_MISMATCH")
    if ledger.get("path") != str(authority.LEDGER):
        raise ValueError("LEDGER_BINDING_MISMATCH")
    verified_ledger = sealer.verify_ledger(ledger)
    if verified_ledger != {"path": ledger.get("path"), "device": ledger.get("device"),
                           "inode": ledger.get("inode")}:
        raise ValueError("LEDGER_IDENTITY_MISMATCH")
    row = ledger_row(child)
    if (row["active"] != 1 or row["calls"] != expected_calls or row["cap"] != 2
            or row["expires"] <= time.time() or row["child_path"] != str(child_path)
            or row["child_hash"] != authority.digest(child_path)
            or row["bindings_hash"] != authority.digest(Path(row["bindings_path"]))):
        raise ValueError("CHILD_SEAL_MISMATCH")
    for item in child["frozen_files"]:
        path = ROOT / item["path"]
        if not path.resolve().is_relative_to(ROOT) or authority.digest(path) != item["sha256"]:
            raise ValueError("SOURCE_DRIFT")
    if not CRITICAL_INPUTS.issubset({item["path"] for item in child["frozen_files"]}):
        raise ValueError("TRUSTED_INPUTS_INCOMPLETE")
    if child["harness_sha256"] != authority.digest(Path(__file__)):
        raise ValueError("HARNESS_DRIFT")
    bindings = json.loads(Path(row["bindings_path"]).read_text())
    expected_tools = {"python", "chromium", "nvidia-smi"} | (
        set() if child["fixture"] else {"ollama", "powershell", "wslpath", "git"})
    if set(bindings) != expected_tools:
        raise ValueError("TOOL_BINDINGS_INCOMPLETE")
    for item in bindings.values():
        if authority.digest(Path(item["path"])) != item["sha256"]:
            raise ValueError("TOOL_DRIFT")
    # The browser is started with the chromium of the child and the managed
    # runtime with the ollama of the rule. The binding of the root ACK is
    # the tool of the run.
    if child["chromium_executable"] != bindings["chromium"]["path"]:
        raise ValueError("CHROMIUM_BINDING_MISMATCH")
    if child["fixture"]:
        selected = actual_tools(child)
        if any(not selected.get(key) or Path(selected[key]).resolve() != Path(item["path"]).resolve()
               for key, item in bindings.items()):
            raise ValueError("ACTUAL_TOOL_MISMATCH")
    else:
        # The one rule of the tool selection. The sealer verified it with
        # the very same rule and the profile verifies it again before the
        # claim exists.
        sealer.verify_tool_selection(bindings, chromium_executable=child["chromium_executable"])
    private = Path(child["private_root"])
    private_stat = private.lstat()
    if (private.absolute() != private.resolve() or not private.name.startswith("lvw-cleanup-next-")
            or [private_stat.st_dev, private_stat.st_ino, private_stat.st_uid] != child["private_identity"]
            or private_stat.st_mode & 0o077
            or (private / "owner-marker.json").read_text() != child["private_marker"]
            or Path(child["data_root"]) != private / "data"):
        raise ValueError("PRIVATE_ROOT_IDENTITY_MISMATCH")
    data = Path(child["data_root"])
    data_stat = data.lstat()
    if (data.resolve() != data or not stat_module.S_ISDIR(data_stat.st_mode)
            or data_stat.st_mode & 0o077
            or [data_stat.st_dev, data_stat.st_ino, data_stat.st_uid] != child["data_identity"]):
        raise ValueError("DATA_ROOT_IDENTITY_MISMATCH")
    for descendant in data.rglob("*"):
        info = descendant.lstat()
        if descendant.is_symlink() or info.st_nlink > 1 and not descendant.is_dir():
            raise ValueError("DATA_DESCENDANT_ALIAS")
    if child["samples"] != [{"path": SAMPLE, "sha256": authority.digest(ROOT / SAMPLE)}]:
        raise ValueError("SAMPLE_UNBOUND")
    deadline = child.get("drain_deadline_seconds")
    if (not isinstance(deadline, (int, float)) or isinstance(deadline, bool)
            or not 0 < float(deadline) <= 60):
        raise ValueError("DRAIN_DEADLINE_UNBOUND")
    if (child["model_tag"] != "gemma4:26b"
            or child["model_digest"] != "5571076f3d70050487b26b341705799e0ab29b808164f90d20d4cf84f699d251"):
        raise ValueError("MODEL_UNBOUND")
    # The roots of the root ACK are re-proved before the claim exists. The
    # source root, the Git directory and the cumulative ledger of the parent
    # programme are the ones the ACK bound, never a derived guess.
    if child.get("source_root") != str(ROOT):
        raise ValueError("SOURCE_ROOT_MISMATCH")
    if child.get("git_dir") != candidate_membership.repository_git_dir(
            ROOT, git=bindings["git"]["path"]):
        raise ValueError("GIT_DIR_MISMATCH")
    # The complete candidate membership is proved against the named Git tree.
    verify_membership(ROOT, child["candidate_sha"], child["frozen_files"] + child["samples"],
                      working_root=RAW_ROOT, git=bindings["git"]["path"])
    return child


def create_claim(child, out, reservation, writer=None, write_claim=None, close_claim=None):
    """O_EXCL replay refusal is separate; every post-creation failure gets a terminal attempt.

    The reservation of the run is a required argument: a failed claim can
    never settle or keep the reservation of another run.
    """
    descriptor = os.open(out / "run.claim", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    errors = []
    try:
        body = child["run_id"].encode()
        if (write_claim or os.write)(descriptor, body) != len(body):
            raise OSError("SHORT_CLAIM_WRITE")
    except BaseException as error:
        errors.append({"step": "claim.write", "error": type(error).__name__})
    finally:
        closed = False
        try:
            (close_claim or os.close)(descriptor)
            closed = True
        except BaseException as error:
            errors.append({"step": "claim.close", "error": type(error).__name__})
            # The claim owns its descriptor. A failed close never leaves it
            # open: the owner closes it with the real system call and keeps
            # the original error of the failed close.
            try:
                _REAL_CLOSE(descriptor)
                closed = True
            except OSError as fallback:
                errors.append({"step": "claim.close_recovery",
                               "error": type(fallback).__name__})
        if not closed:
            errors.append({"step": "claim.close", "error": "DESCRIPTOR_NOT_CLOSED"})
    if not errors:
        return True
    result = {"status": "FAIL_OR_BLOCKED", "cleanup_errors": errors, "model_actions": None,
              "product_imported": False, "native_started": False}
    # The reservation is closed as retained. It must never stay sendable.
    protocol = cleanup_terminal.TerminalProtocol(
        read_calls=lambda: 0,
        settle=lambda calls: reservation.settle(calls),
        retain=reservation.retain,
        write=(writer.write if writer is not None else EvidenceWriter(out).write),
        run_id=child["run_id"])
    protocol.finish(result, operation_status="FAIL_OR_BLOCKED", known=False,
                    errors=errors, actual_calls=0)
    return False


async def run(child_path):
    """The controlled run of the next profile. Requires a sealed root ACK."""
    child_path = Path(child_path).absolute()
    child = validate(child_path, 0)
    out = child_path.parent
    writer = EvidenceWriter(out)
    reservation = BudgetReservation(authority, child["run_id"])
    # The complete candidate membership is proved before the claim exists.
    # The reservation of this run is the one the claim keeps when it fails.
    if not create_claim(child, out, reservation, writer=writer):
        return 1
    checks, errors, captured = [], [], {}
    # The kind of this run is the kind that the sealed child binds. The run
    # entry is a production entry and it never claims for itself that it was
    # a synthetic fixture: a controlled run binds its own kind in the child
    # that the sealer sealed, and a real run binds the production kind.
    result = {"candidate_sha": child["candidate_sha"], "status": "NOT_COMPLETED", "checks": checks,
              "cleanup_errors": errors, "model_actions": None,
              "result_kind": child.get("result_kind") or "production_run",
              "scope": "loaded model close, explicit restart, one real public image analysis"}
    provider = runtime = app = server = task = sock = pw = browser = context = None
    baseline = None
    monitor = None
    terminal = None
    wiring = AbortWiring(asyncio.current_task())

    def check(name, value):
        checks.append({"name": name, "passed": bool(value)})
        if not value:
            raise AssertionError(name)

    async def step(name, action, seconds=10):
        try:
            await asyncio.wait_for(action(), seconds)
            return True
        except BaseException as error:
            errors.append({"step": name, "error": type(error).__name__})
            return False

    def capture(label):
        native = runtime._native
        value = proof(native)
        check(label + " independent live owner captured",
              bool(native and runtime._owned() and value.get("state") == "listening"
                   and value.get("listener_owned") is True
                   and type(value.get("pid")) is int and type(value.get("birth_ticks")) is int
                   and value["pid"] > 0 and value["birth_ticks"] > 0))
        check(label + " unique generation", native["nonce"] not in captured)
        owner = native.get("owner")
        root = Path(owner).parent if owner is not None else None
        captured[native["nonce"]] = {"native": native, "identity": dict(value),
                                     "wrapper": runtime.process,
                                     # The privacy identity of the private root
                                     # is captured while the root is still
                                     # there. A root that the run removes
                                     # later keeps this identity.
                                     "root_identity": root_privacy_facts(root)}
        writer.write(label + "-start.json", {"identity": value, "wrapper_pid": runtime.process.pid})
        return native

    try:
        async with asyncio.timeout(235):
            import httpx
            import uvicorn
            from playwright.async_api import async_playwright
            from app.config import Settings
            from app.main import create_app
            from app.provider import OllamaProvider
            from app.runtime import OllamaRuntime
            from app.native_runtime import proof
            from app import resources
            provider = OllamaProvider("http://127.0.0.1:11434/api/chat", child["model_tag"], 100,
                                      ledger_path=Path(child["data_root"]) / "provider.jsonl")
            runtime = OllamaRuntime(provider, Path(actual_tools(child)["ollama"]),
                                    Path(child["data_root"]))
            observation = await provider.listener_state()
            writer.write("initial-listener.json", observation)
            check("no external listener before start", observation.get("state") == "absent")
            baseline = await resources.snapshot()
            writer.write("preflight.json", baseline)
            check("unchanged GPU and RAM admission",
                  baseline["gpu_free_mib"] >= 19047 and baseline["gpu_used_mib"] < 23552
                  and baseline["available_ram_mib"] >= 2048)
            validate(child_path, 0)
            # The continuous monitor keeps running until the production
            # shutdown and the final probes are complete. A blocking
            # observation stops the run flow timely.
            monitor = await install_run_monitor(
                wiring, resources.snapshot, interval=1.0,
                drain_deadline=float(child.get("drain_deadline_seconds", 30.0)))
            terminal = ProfileTerminal(monitor, reservation, writer)
            await runtime.start()
            first = capture("generation-a")
            async with httpx.AsyncClient(timeout=90, trust_env=False) as client:
                response = await client.get("http://127.0.0.1:11434/api/tags")
                response.raise_for_status()
                tags = response.json()
                writer.write("model-tags.json", tags)
                target = [v for v in tags["models"] if v.get("name") == child["model_tag"]]
                check("installed model digest matches seal",
                      len(target) == 1 and target[0].get("digest") == child["model_digest"])
                check("own fresh service inventory empty", await provider._inventory() == [])
                validate(child_path, 0)
                authority.model_action(child_path)
                response = await client.post("http://127.0.0.1:11434/api/generate", json={
                    "model": child["model_tag"], "keep_alive": "5m", "stream": False,
                    "options": {"num_ctx": 2048}})
                response.raise_for_status()
                writer.write("preload-response.json", response.json())
            loaded = await provider._inventory()
            writer.write("loaded-inventory.json", loaded)
            check("target really resident before cleanup",
                  len(loaded) == 1 and loaded[0].get("name") == child["model_tag"]
                  and loaded[0].get("digest") == child["model_digest"]
                  and type(loaded[0].get("size_vram")) is int and loaded[0]["size_vram"] > 0)
            app = create_app(Settings(data_root=Path(child["data_root"]),
                                       static_root=ROOT / "lvw/frontend/dist"), provider, runtime)
            sock = socket.socket()
            sock.bind(("127.0.0.1", child["port"]))
            server = uvicorn.Server(uvicorn.Config(app, log_level="warning", lifespan="on",
                                                    timeout_graceful_shutdown=15))
            task = asyncio.create_task(server.serve(sockets=[sock]))
            for _ in range(100):
                if server.started:
                    break
                await asyncio.sleep(.05)
            check("isolated public API started", server.started)
            pw = await async_playwright().start()
            browser = await pw.chromium.launch(headless=True,
                                               executable_path=child["chromium_executable"])
            context = await browser.new_context(viewport={"width": 1440, "height": 1000},
                                                accept_downloads=True)
            base = f"http://127.0.0.1:{child['port']}"
            external, js_errors = [], []

            async def route(request):
                if not request.request.url.startswith(base + "/"):
                    external.append(request.request.url)
                    await request.abort()
                else:
                    await request.continue_()

            await context.route("**/*", route)
            page = await context.new_page()
            page.on("pageerror", lambda error: js_errors.append(str(error)))
            await page.goto(base, wait_until="networkidle")
            draft = page.locator("#draft-natural-zh")
            original = "人工稿保护验证：资源清理、重启和模型分析不自动改稿。"
            await draft.fill(original)
            validate(child_path, 1)
            async with page.expect_response(
                    lambda response: response.url.endswith("/runtime/resources/cleanup"),
                    timeout=50000) as pending:
                await page.get_by_test_id("resource-cleanup").click()
            response = await pending.value
            body = await response.json()
            writer.write("cleanup-response.json", body)
            verdict = body["data"]
            check("loaded public cleanup actually verified",
                  response.status == 200 and verdict["status"] == "released"
                  and verdict["verified"] is True
                  and verdict["inventory_observation"] == {"state": "complete", "model_count": 1}
                  and verdict["listener_observation"]["state"] == "absent")
            check("first service exited and no retained cleanup",
                  proof(first).get("state") == "exited" and runtime._native is None
                  and not runtime._owned() and provider._lease is None
                  and runtime._cleanup_pending is None)
            check("cleanup retained manual draft", await draft.input_value() == original)
            writer.write_bytes("cleanup-desktop.png", await page.screenshot(full_page=True))
            start = page.get_by_test_id("runtime-start")
            await start.wait_for()
            for _ in range(100):
                if await start.is_enabled():
                    break
                await asyncio.sleep(.05)
            validate(child_path, 1)
            async with page.expect_response(
                    lambda response: response.url.endswith("/runtime/ollama/start"),
                    timeout=45000) as pending:
                await start.click()
            response = await pending.value
            body = await response.json()
            writer.write("restart-response.json", body)
            check("explicit UI restart ready and owned",
                  response.status == 200 and body["data"]["ollama"]["managed"]
                  and body["data"]["ollama"]["model_ready"])
            capture("generation-b")
            await page.get_by_test_id("image-input").set_input_files(str(ROOT / SAMPLE))
            analyze = page.get_by_test_id("analyze")
            for _ in range(100):
                if await analyze.is_enabled():
                    break
                await asyncio.sleep(.05)
            validate(child_path, 1)
            async with page.expect_response(
                    lambda response: "/api/v1/model-runs/" in response.url,
                    timeout=140000) as pending:
                await analyze.click()
            response = await pending.value
            body = await response.json()
            writer.write("model-run.json", body)
            run_value = body["data"]
            check("real image suggestion returned through public UI",
                  response.status == 200 and run_value["status"] == "succeeded"
                  and run_value["input_sha256"] == child["samples"][0]["sha256"]
                  and run_value["parsed_spec"] is not None
                  and run_value["parsed_spec"]["text_zh"].strip()
                  and run_value["parsed_spec"]["text_en"].strip())
            check("analysis leaves manual draft unchanged", await draft.input_value() == original)
            public = await context.request.get(base + "/api/v1/jobs/" + run_value["job_id"])
            terminal_job = await public.json()
            writer.write("job-terminal.json", terminal_job)
            check("job terminal succeeded and physical resource released",
                  terminal_job["data"]["status"] == "succeeded"
                  and terminal_job["data"]["result_ref"] == run_value["id"]
                  and terminal_job["data"]["resource_state"] == "released")
            page.on("dialog", lambda dialog: dialog.accept())
            await page.get_by_role("button", name="采纳到人工稿", exact=True).click()
            check("only explicit adoption changes draft",
                  await draft.input_value() == run_value["parsed_spec"]["text_zh"])
            async with page.expect_download() as download:
                await page.get_by_role("button", name="导出 JSON", exact=True).click()
            downloaded = await (await download.value).path()
            exported = json.loads(Path(downloaded).read_bytes())
            writer.write("export.json", exported)
            check("export source matches actual run",
                  exported["source"]["model_run_id"] == run_value["id"]
                  and exported["outputs"]["natural_zh"] == run_value["parsed_spec"]["text_zh"])
            writer.write_bytes("analysis-desktop.png", await page.screenshot(full_page=True))
            await page.set_viewport_size({"width": 390, "height": 844})
            writer.write_bytes("analysis-mobile.png", await page.screenshot(full_page=True))
            check("mobile layout contained",
                  await page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            check("no page errors or nonlocal browser requests", not js_errors and not external)
            check("exact two model actions, two native generations",
                  ledger_row(child)["calls"] == 2 and len(runtime._native_history) == len(captured) == 2)
            result["status"] = "PASS_REAL_LOADED_RESTART_IMAGE"
    except BaseException as error:
        result.update(status="FAIL_OR_BLOCKED", error_type=type(error).__name__, error=str(error))
        # A failed run is an error of the run itself. It blocks the settlement.
        errors.append({"step": "run", "error": type(error).__name__})
    finally:
        # The teardown owns the remaining observations. The monitor is not
        # cancelled here; it is stopped and drained after the production
        # shutdown and the final observations are complete.
        wiring.begin_teardown()
        context_closed = context is None or await step("context.close", context.close)
        browser_closed = browser is None or await step("browser.close", browser.close)
        driver_closed = pw is None or await step("playwright.stop", pw.stop)
        if app:
            for job in list(app.state.analysis.jobs.values()):
                if job.status in {"queued", "preparing", "running", "cancelling"}:
                    app.state.analysis.cancel(job.id)
        if server:
            server.should_exit = True

        async def stop_server():
            await task

        api_closed = task is None or await step("api.shutdown", stop_server, 18)
        # The original native service stops only through the original wrapper
        # pipe. No control file is written into any generation root.
        native_closed = runtime is None or await step("original runtime.close", runtime.close, 15)
        if sock:
            try:
                sock.close()
            except OSError:
                errors.append({"step": "socket.close", "error": "OSError"})
        # The final identity of every prepared generation is captured before
        # the reconciliation, so the audit of the private roots carries the
        # early and the final identity of every generation.
        try:
            from app.native_runtime import proof as generation_proof
        except BaseException:  # noqa: BLE001 - the audit stays empty then
            generation_proof = None
        for record in captured.values():
            record["final"] = None
            if generation_proof is not None:
                try:
                    record["final"] = generation_proof(record.get("native"))
                except BaseException:  # noqa: BLE001 - the audit stays empty then
                    record["final"] = None
        # Every prepared generation is reconciled against its captured identity.
        native_known, generation_count = reconcile_generations(runtime, captured, out, errors)
        final_samples = []
        listener_absent = False
        if provider:
            async def final_probe():
                nonlocal listener_absent
                from app import resources
                listener = await provider.listener_state()
                result["final_listener"] = listener
                listener_absent = listener.get("state") == "absent"
                for _ in range(3):
                    final_samples.append(await resources.snapshot())
                    await asyncio.sleep(.25)

            await step("final resource observations", final_probe, 12)
        if terminal is None:
            terminal = ProfileTerminal(monitor or monitor_drain.ResourceMonitor(resources_snapshot_stub()),
                                       reservation, writer)
            terminal.record_blocking("MONITOR_NOT_STARTED")
        terminal.record_final_samples(final_samples, baseline)
        if len(final_samples) != 3:
            terminal.record_blocking("FINAL_OBSERVATIONS_INCOMPLETE", count=len(final_samples))
        if provider is not None and not listener_absent:
            terminal.record_blocking("LISTENER_NOT_ABSENT",
                                     state=result.get("final_listener", {}).get("state"))
        if not (context_closed and browser_closed and driver_closed and api_closed and native_closed
                and native_known and listener_absent):
            terminal.record_blocking("CLEANUP_NOT_RECONCILED")
        for item in errors:
            terminal.record_error(item["step"], item["error"])
        # The raw provider ledger of this run is archived and hashed. It is the
        # evidence of the provider series and it is never summarized by hand.
        provider_ledger = None
        provider_samples = []
        try:
            provider_ledger, provider_samples = archive_provider_ledger(provider, child, writer)
        except BaseException as error:  # noqa: BLE001 - a missing ledger blocks
            errors.append({"step": "provider.ledger_archive", "error": type(error).__name__})
            terminal.record_error("provider.ledger_archive", type(error).__name__)
        # The prepared evidence is complete and recomputable: the final
        # listener, the archived provider ledger, the audit of every private
        # root of a generation and the two observation series with their own
        # source and their own peak. The facts are handed to the terminal
        # assembly; the observation series is the drained one and it is
        # assembled after the drain, never before it.
        evidence_facts = None
        try:
            evidence_facts = {
                "final_listener": result.get("final_listener"),
                "provider_ledger": provider_ledger,
                "generation_audit": generation_audit(runtime, captured),
                "provider_series": provider_samples,
                "baseline": baseline,
                "extra": {"candidate_sha": child["candidate_sha"],
                          "checks": checks,
                          "cleanup_errors": errors,
                          "native_generations": generation_count,
                          "native_reconciled": native_known,
                          "aborted_by_monitor": wiring.aborted,
                          # The kind of the run is the kind that the sealed
                          # child binds. The evidence never claims for itself
                          # that it was a synthetic fixture.
                          "result_kind": child.get("result_kind") or "production_run"}}
        except BaseException as error:  # noqa: BLE001 - an incomplete evidence blocks
            errors.append({"step": "evidence.assembly", "error": type(error).__name__})
            terminal.record_error("evidence.assembly", type(error).__name__)
        # The final facts of a generation are not proven to belong to the
        # root of its capture. The proof is missing, either because the root
        # cannot be observed any more or because the directory at its path is
        # another one. The run names that gap and it keeps its whole
        # reservation.
        for row in (evidence_facts or {}).get("generation_audit") or []:
            if not root_facts_proven(row):
                terminal.record_blocking("GENERATION_ROOT_EVIDENCE_MISSING",
                                         nonce=row.get("nonce"),
                                         root_proof_reason=root_evidence_reason(row))
        outcome = await terminal.finalize(status=result.get("status", "FAIL_OR_BLOCKED"),
                                          evidence_facts=evidence_facts,
                                          actual_calls=observed_calls(child),
                                          runtime=runtime, provider=provider,
                                          error_type=result.get("error_type"),
                                          cleanup_known=bool(context_closed and browser_closed
                                                             and driver_closed and api_closed
                                                             and native_closed and native_known
                                                             and listener_absent
                                                             and len(final_samples) == 3))
        result.update(outcome)
        print(json.dumps({"status": result["status"], "checks": len(checks),
                          "known_terminal": result.get("known_terminal"),
                          "model_actions": result.get("model_actions")}))
    accepted = bool(result.get("known_terminal")
                    and result.get("status") == "PASS_REAL_LOADED_RESTART_IMAGE")
    return 0 if accepted else 1


def resources_snapshot_stub():
    """A monitor that never probes anything. It can never drain as known."""
    async def snapshot():
        raise RuntimeError("RESOURCE_SNAPSHOT_UNAVAILABLE")
    return snapshot


def observed_calls(child):
    """The observed debits. Never a planned number."""
    try:
        return ledger_row(child)["calls"]
    except BaseException:
        return None


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(run(Path(sys.argv[1]).absolute())))
    except (ValueError, FileExistsError) as error:
        print("PRESTART_REFUSED:", type(error).__name__, str(error))
        raise SystemExit(2)

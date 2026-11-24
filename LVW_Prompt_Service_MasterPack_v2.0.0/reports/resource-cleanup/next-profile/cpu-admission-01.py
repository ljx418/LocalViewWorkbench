"""Scoped cooperative CPU runner for one sealed candidate.

No network, native executable, model or browser. Retain and reconcile each
Python fixture/Git child this runner creates. Not an OS sandbox.
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import shutil
import sys
import time
import stat


ack = json.loads(Path(sys.argv[1]).read_text())
assert ack['root_ack'] is True
assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == ack['runner_sha256']
pack = Path(ack['pack_root']).resolve()
private = Path(ack['private_root']).resolve()
for name, value in {**ack['candidate_files'], **ack.get('supplemental_gate_files', {})}.items():
    path = pack / name
    assert path.is_file() and not path.is_symlink()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == value, name
for path, value in ack['tool_hashes'].items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == value
assert Path.cwd().resolve() == pack
assert Path(os.environ['LVW_DATA_ROOT']).resolve().is_relative_to(private)
assert Path(os.environ['TMPDIR']).resolve().is_relative_to(private)
profile = ack.get('profile', 'resource-cleanup-cpu')
assert profile in ('resource-cleanup-cpu', 'r1-persistence-cpu')
persistence = profile == 'r1-persistence-cpu'
guard_denials = []
guard_selfchecks = []
if persistence:
    assert ack.get('kind') == 'R1_PERSISTENCE_PP16_EXECUTION_ACK'
    assert time.time() <= ack['expires_at'], 'CPU_PERSISTENCE_ACK_EXPIRED'
    assert Path(ack['private_root']).absolute() == private
    private_stat = private.stat()
    assert private_stat.st_uid == os.getuid() and stat.S_IMODE(private_stat.st_mode) == 0o700
    private_identity = (private_stat.st_dev, private_stat.st_ino)
    write_roots = [private / 'scratch', private / 'evidence']
    for root in write_roots:
        assert root.is_dir() and root.resolve() == root
    assert Path(ack['evidence_root']).resolve() == private / 'evidence'
    assert Path(os.environ['TMPDIR']).resolve().is_relative_to(private / 'scratch')
    assert Path(os.environ['LVW_DATA_ROOT']).resolve().is_relative_to(private / 'scratch')
    with (private / 'evidence' / 'admission.claim').open('x') as claim:
        claim.write(ack['candidate_sha'] + '\n')
    # Trusted installed dependencies, not candidate modules; no DB is opened.
    import asyncio
    import sqlite3
    import pytest
sys.path[:0] = [str(pack), str(pack/'lvw/backend')]
owned = []
original_popen = subprocess.Popen


class OwnedFixtureProcess(original_popen):
    def __init__(self, args, *positional, **kwargs):
        if persistence:
            raise RuntimeError('CPU_PERSISTENCE_SUBPROCESS_REFUSED')
        if kwargs.get('shell') or not isinstance(args, (list, tuple)) or not args:
            raise RuntimeError('CPU_CHILD_REFUSED')
        selected = kwargs.get('executable') or args[0]
        executable = Path(shutil.which(str(selected)) or str(selected)).resolve()
        if executable == Path('/usr/bin/git').resolve():
            if any(v in args for v in ('fetch','push','pull','clone','submodule','remote')):
                raise RuntimeError('CPU_NETWORK_GIT_REFUSED')
        elif executable == Path(sys.executable).resolve():
            peer = Path(args[1]).resolve()
            if not peer.is_relative_to(private) or not peer.is_file():
                raise RuntimeError('CPU_PYTHON_PEER_PATH_REFUSED')
            if hashlib.sha256(peer.read_bytes()).hexdigest() != ack['peer_source_sha256']:
                raise RuntimeError('CPU_PYTHON_PEER_BYTES_REFUSED')
        else:
            raise RuntimeError('CPU_NATIVE_CHILD_REFUSED')
        super().__init__(args, *positional, **kwargs)
        owned.append(self)


subprocess.Popen = OwnedFixtureProcess


def refuse(event):
    guard_denials.append(event)
    raise RuntimeError('CPU_PERSISTENCE_BOUNDARY_REFUSED:' + event)


def writable(path, event, *, protect_root=False):
    """Reuse the existing cooperative guard's resolved-root/write policy.

    SQLite native I/O is additionally bounded at connect, not by Python open.
    This is not an OS sandbox or a defence against malicious native SQL.
    """
    current = private.stat()
    if (current.st_dev, current.st_ino) != private_identity:
        refuse(event + '.root_identity')
    if isinstance(path, int):
        if path in (0, 1, 2):
            return
        path = os.readlink('/proc/self/fd/' + str(path))
    name = os.fsdecode(path)
    if name == '/dev/null':
        return
    target = Path(os.path.realpath(os.path.abspath(name)))
    if not any(target.is_relative_to(root) for root in write_roots):
        refuse(event + '.outside_scratch')
    if protect_root and target in write_roots:
        refuse(event + '.root_mutation')
    if target.exists() and target.is_file() and target.stat().st_nlink > 1:
        refuse(event + '.hardlink')


def audit(event, args):
    if event in ('socket.connect','socket.getaddrinfo','os.system'):
        raise RuntimeError('CPU_EXTERNAL_ACTION_REFUSED')
    if not persistence:
        return
    if event == 'socket.__new__':
        # asyncio's private self-pair is AF_UNIX. No bind/connect/listen allowed.
        if len(args) < 2 or args[1] != 1:
            refuse(event)
    if (event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.posix_spawn'))
            or event in ('os.fork', 'os.forkpty', 'pty.spawn', 'socket.bind',
                         'socket.listen', 'sqlite3.enable_load_extension',
                         'sqlite3.load_extension')):
        refuse(event)
    if event == 'sqlite3.connect':
        raw = os.fsdecode(args[0])
        if not os.path.isabs(raw) or raw.startswith('file:'):
            refuse(event + '.not_absolute_scratch_file')
        writable(raw, event)
        if not Path(raw).resolve().is_relative_to(private / 'scratch'):
            refuse(event + '.not_scratch_database')
    if event == 'open':
        path, mode, flags = args
        if not isinstance(path, int):
            name = os.fsdecode(path)
            if '/.lvw-runtime/' in name or 'program02.sqlite' in name:
                refuse(event + '.original_ledger')
        if (isinstance(mode, str) and any(c in mode for c in 'wax+')) or flags & (
                os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            writable(path, event)
    elif event == 'os.mkdir':
        if args[2] not in (-1, None):
            refuse(event + '.dir_fd')
        writable(args[0], event)
    elif event in ('os.remove', 'os.rmdir'):
        if args[1] not in (-1, None):
            refuse(event + '.dir_fd')
        writable(args[0], event, protect_root=True)
    elif event in ('os.rename', 'os.link'):
        if any(value not in (-1, None) for value in args[2:]):
            refuse(event + '.dir_fd')
        writable(args[0], event, protect_root=True)
        writable(args[1], event, protect_root=True)
    elif event == 'os.symlink':
        if args[2] not in (-1, None):
            refuse(event + '.dir_fd')
        writable(args[1], event)
        source = Path(args[0])
        writable(source if source.is_absolute() else Path(args[1]).parent / source, event)
    elif event in ('os.chmod', 'os.utime', 'os.truncate'):
        dir_fd = args[2] if event == 'os.chmod' else args[3] if event == 'os.utime' else None
        if dir_fd not in (-1, None):
            refuse(event + '.dir_fd')
        writable(args[0], event)


if persistence:
    original_os_open = os.open

    def guarded_os_open(path, flags, mode=0o777, *, dir_fd=None):
        if dir_fd is not None and not os.path.isabs(path):
            refuse('open.relative_dir_fd')
        return original_os_open(path, flags, mode, dir_fd=dir_fd)

    os.open = guarded_os_open


sys.addaudithook(audit)
code = 1
cleanup = []
collected = []
outcomes = {}


class Results:
    def pytest_collection_finish(self, session):
        collected.extend(item.nodeid for item in session.items)
        outcomes.update({node: 'NOT_RUN' for node in collected})

    def pytest_runtest_logreport(self, report):
        if report.failed:
            outcomes[report.nodeid] = 'FAIL'
        elif report.skipped:
            outcomes[report.nodeid] = 'SKIPPED'
        elif report.when == 'call' and outcomes.get(report.nodeid) == 'NOT_RUN':
            outcomes[report.nodeid] = 'PASS'


try:
    if persistence:
        for event, args in (
                ('sqlite3.connect', ('/tmp/lvw-not-owned.sqlite3',)),
                ('sqlite3.connect', ('file:/tmp/not-owned.sqlite?mode=ro',)),
                ('open', ('/tmp/lvw-not-owned-write', 'w', os.O_WRONLY)),
                ('socket.__new__', (None, 2, 1, 0)),
                ('subprocess.Popen', ('not-owned', [], None, None))):
            try:
                sys.audit(event, *args)
            except RuntimeError:
                guard_selfchecks.append(event)
            else:
                raise RuntimeError('CPU_PERSISTENCE_GUARD_FALSE_ALLOW:' + event)
        guard_denials.clear()
    import pytest
    code = int(pytest.main(ack['pytest_argv'], plugins=[Results()]))
finally:
    deadline = time.monotonic() + 5
    for child in owned:
        forced = False
        if child.poll() is None:
            try:
                child.wait(timeout=max(.01, deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                forced = True
                child.terminate()
                try: child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill(); child.wait(timeout=2)
        cleanup.append({'pid':child.pid,'returncode':child.returncode,
                        'reaped':child.returncode is not None,'forced_cleanup':forced})
    facts = {'kind':'SEALED_CPU_FIXTURE_CHILD_ACCOUNTING',
             'candidate_sha':ack['candidate_sha'],'pytest_returncode':code,
             'collected_nodes':collected,'outcomes':outcomes,
             'counts':{s:sum(v==s for v in outcomes.values())
                       for s in ('PASS','FAIL','SKIPPED','NOT_RUN')},
             'children':cleanup,'model_actions':0,'native_model_starts':0,
             'network_allowed':False,'os_sandbox_claim':False,
             'profile':profile, 'boundary_selfchecks':guard_selfchecks,
             'boundary_runtime_denials':guard_denials}
    (Path(ack['evidence_root'])/'fixture-children.json').write_text(json.dumps(facts,indent=2)+'\n')
if any(v['forced_cleanup'] or not v['reaped'] for v in cleanup):
    code = 1
prefix = ('lvw/tests/test_r1_persistence_slice.py::' if persistence
          else 'lvw/tests/test_cleanup_review07.py::')
actual_new = sorted(n for n in collected if n.startswith(prefix))
if actual_new != sorted(ack['expected_new_nodes']):
    code = 1
if persistence and ack.get('expected_all_nodes') is not None:
    if sorted(collected) != sorted(ack['expected_all_nodes']):
        code = 1
if any(v != 'PASS' for v in outcomes.values()):
    code = 1
raise SystemExit(code)

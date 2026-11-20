"""Scoped cooperative CPU runner for the sealed review07 candidate only.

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
sys.path[:0] = [str(pack), str(pack/'lvw/backend')]
owned = []
original_popen = subprocess.Popen


class OwnedFixtureProcess(original_popen):
    def __init__(self, args, *positional, **kwargs):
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


def audit(event, args):
    if event in ('socket.connect','socket.getaddrinfo','os.system'):
        raise RuntimeError('CPU_EXTERNAL_ACTION_REFUSED')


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
             'network_allowed':False,'os_sandbox_claim':False}
    (Path(ack['evidence_root'])/'fixture-children.json').write_text(json.dumps(facts,indent=2)+'\n')
if any(v['forced_cleanup'] or not v['reaped'] for v in cleanup):
    code = 1
actual_new = sorted(n for n in collected if n.startswith('lvw/tests/test_cleanup_review07.py::'))
if actual_new != sorted(ack['expected_new_nodes']):
    code = 1
if any(v != 'PASS' for v in outcomes.values()):
    code = 1
raise SystemExit(code)

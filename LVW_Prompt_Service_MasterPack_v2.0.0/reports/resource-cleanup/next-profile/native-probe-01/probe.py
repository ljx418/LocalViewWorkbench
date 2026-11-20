"""Bounded Windows control probe, zero model; an acceptance runner only."""
from pathlib import Path
import hashlib
import importlib
import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
import types

ack = json.loads(Path(sys.argv[1]).read_text())
assert ack['root_ack'] is True
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert digest(__file__) == ack['runner_sha256']
pack = Path(ack['pack_root'])
private = Path(ack['private_root'])
evidence = Path(ack['evidence_root'])
for name, expected in ack['candidate_files'].items():
    assert digest(pack/name) == expected, name
for item in ack['tool_bindings'].values():
    assert digest(item['path']) == item['sha256'], item['path']
assert private.is_dir() and not private.is_symlink()
peer = private/'cpu-peer.exe'
assert digest(peer) == ack['peer_sha256']
ps = ack['tool_bindings']['powershell']['path']
wslpath = ack['tool_bindings']['wslpath']['path']
owned = []
checks = []
actions = []
job_identities = []


def audit(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo', 'os.system'):
        raise RuntimeError('PROBE_NETWORK_OR_SHELL_REFUSED')
    if event == 'subprocess.Popen':
        exe = shutil.which(str(args[0])) or str(args[0])
        if exe not in (ps, wslpath):
            raise RuntimeError('PROBE_EXECUTABLE_REFUSED:' + exe)
        actions.append(exe)
        if len(actions) > ack['native_limits']['maximum_process_actions']:
            raise RuntimeError('PROBE_PROCESS_BOUND')


sys.addaudithook(audit)
# Load the exact platform owners under an isolated package namespace, without
# importing the unrelated full application's __init__/video bridge. Relative
# native_private/native_job imports resolve to the same sealed source files.
package = types.ModuleType('lvw_native_probe_owners')
package.__path__ = [str(pack/'lvw/backend/app')]
sys.modules[package.__name__] = package
native = importlib.import_module(package.__name__+'.native_runtime')

tempfile.tempdir = str(private)


def win(path):
    # Diagnostics must preserve the link itself. wslpath canonicalizes an
    # existing junction; the bound parent plus lexical suffix does not.
    relative = Path(path).relative_to(private)
    return ack['windows_root'].rstrip('\\') + ('\\' + '\\'.join(relative.parts) if relative.parts else '')


def run_ps(script, timeout=15):
    process = subprocess.Popen([ps, '-NoProfile', '-NonInteractive', '-Command', script],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    owned.append(process)
    out, err = process.communicate(input=b'', timeout=timeout)
    if process.returncode:
        raise RuntimeError('PROBE_PS_FAILED:' + err.decode('utf-8', 'replace')[-1500:])
    return out.decode('utf-8-sig').strip()


def snapshot(path):
    # Deliberately non-recursive. Junction target is this probe's own sentinel
    # directory and is separately snapshotted. No arbitrary link is traversed.
    q = native.literal(win(path))
    text = run_ps("$ErrorActionPreference='Stop';$p=" + q + ";$i=Get-Item -LiteralPath $p -Force;"
        "$acl=Get-Acl -LiteralPath $p;$files=@([IO.Directory]::GetFiles($p)|Sort-Object|ForEach-Object{"
        "[ordered]@{name=[IO.Path]::GetFileName($_);sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath $_).Hash}});"
        "[ordered]@{attributes=[int]$i.Attributes;reparse=(($i.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0);"
        "protected=$acl.AreAccessRulesProtected;owner=$acl.Owner;sddl=$acl.Sddl;files=$files}|ConvertTo-Json -Depth 6 -Compress")
    return json.loads(text)


def observe(name, passed, facts):
    checks.append({'name': name, 'result': 'PASS' if passed else 'FAIL', 'facts': facts})
    (evidence/'observations.json').write_text(json.dumps(checks, indent=2)+'\n')
    if not passed:
        raise RuntimeError('NATIVE_ORACLE_FAILED:' + name)


def wrapper(value, control):
    assert value['control'] == 'stdin' and value['pipe'] is True
    assert Path(value['owner']).parent.is_relative_to(private)
    assert digest(peer) == ack['peer_sha256']
    process = subprocess.Popen(value['argv'], stdin=subprocess.PIPE, bufsize=0,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    owned.append(process)
    prefix = bytearray()
    state = native.ProtocolState(value['nonce'])
    deadline = time.monotonic()+25
    # Wait for the actual JOB_STARTED or PRELAUNCH_REFUSED before controlling
    # the original pipe. No forged stdout, source rewrite or stop file.
    while not state.refused() and 'JOB_STARTED' not in state.records:
        remaining = deadline-time.monotonic()
        if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
            raise RuntimeError('WRAPPER_START_UNKNOWN')
        line = process.stdout.readline()
        if not line:
            break
        prefix.extend(line)
        state.feed_line(line)
    payload = (value['nonce']+'\n').encode() if control == 'nonce' else b''
    out, err = process.communicate(input=payload, timeout=15)
    raw = bytes(prefix)+out
    for line in out.splitlines(keepends=True):
        state.feed_line(line)
    stem = value['nonce']
    (evidence/(stem+'.stdout.log')).write_bytes(raw)
    (evidence/(stem+'.stderr.log')).write_bytes(err)
    value['pipe_state'] = state
    if state.identity() is not None:
        job_identities.append(state.identity())
    return process, state


status = 'FAIL'
error = None
junction = None
try:
    # Existence refusal, wide ACL refusal, and native junction refusal.
    for case in ('existing', 'wide_acl', 'junction'):
        value = native.prepare(private, peer)
        root = Path(value['owner']).parent
        assert not root.exists() and root.parent == private
        target = None
        if case == 'junction':
            target = private/(ack['run_id']+'-junction-target')
            target.mkdir()
            (target/'sentinel.txt').write_text('owned-junction-target')
            run_ps("$ErrorActionPreference='Stop';$null=New-Item -ItemType Junction -Path "
                   + native.literal(win(root)) + ' -Target ' + native.literal(win(target)))
            junction = root
        else:
            root.mkdir()
            (root/'sentinel.txt').write_text('owned-refusal-sentinel')
            if case == 'wide_acl':
                run_ps("$ErrorActionPreference='Stop';$p="+native.literal(win(root))+
                    ";$a=Get-Acl -LiteralPath $p;$sid=[Security.Principal.SecurityIdentifier]::new('S-1-1-0');"
                    "$r=[Security.AccessControl.FileSystemAccessRule]::new($sid,'ReadAndExecute','ContainerInherit,ObjectInherit','None','Allow');"
                    "$a.AddAccessRule($r);Set-Acl -LiteralPath $p -AclObject $a")
        before = snapshot(root)
        target_before = snapshot(target) if target else None
        process, state = wrapper(value, 'eof')
        after = snapshot(root)
        target_after = snapshot(target) if target else None
        observe(case, process.returncode == 3 and state.refused() and not state.errors
                and set(state.records) == {'PRELAUNCH_REFUSED'} and before == after
                and target_before == target_after and (case != 'junction' or before['reparse']),
                {'returncode': process.returncode, 'frames': state.records,
                 'before': before, 'after': after, 'target_before': target_before,
                 'target_after': target_after, 'coverage': 'existing-leaf rejection, not post-create ACL race'})

    for control in ('nonce', 'eof'):
        value = native.prepare(private, peer)
        root = Path(value['owner']).parent
        assert not root.exists() and root.parent == private
        process, state = wrapper(value, control)
        identity = state.identity()
        proof = native.proof(value)
        snap = snapshot(root)
        stages = set(state.records)
        passed = (process.returncode == 0 and not state.errors and state.terminal() is not None
            and identity is not None and proof.get('state') == 'exited'
            and proof.get('job_empty') is True and proof.get('job_owned') is True
            and all(proof.get(k) == v for k, v in identity.items())
            and {'ROOT_READY', 'JOB_STARTED', 'JOB_EXITED'} <= stages
            and ('STOP_REQUESTED' in stages if control == 'nonce' else True)
            and snap['protected'] is True and not snap['reparse']
            and not any(x.name.endswith('.stop') for x in root.iterdir()))
        observe(control+'-job-stop', passed,
                {'returncode': process.returncode, 'frames': state.records,
                 'original_identity': identity, 'disk_terminal': proof, 'root_snapshot': snap})

    # Link removal is explicitly non-recursive before the bounded owned root
    # is removed. The target is an owned sentinel, never a user directory.
    assert junction is not None and junction.parent == private
    for link in [*(Path(v) for v in ack.get('prior_owned_junctions', [])), junction]:
        assert link.parent == private
        q = native.literal(win(link))
        run_ps("$ErrorActionPreference='Stop';$p="+q+
               ";if(([IO.File]::GetAttributes($p) -band [IO.FileAttributes]::ReparsePoint) -eq 0){throw 'OWNED_LINK_IDENTITY_CHANGED'};"
               "[IO.Directory]::Delete($p,$false)")
    run_ps("$ErrorActionPreference='Stop';[IO.Directory]::Delete("+native.literal(win(private))+
           ",$true)")
    observe('owned-private-root-cleaned', not private.exists(), {'path': str(private)})
    status = 'PASS'
except BaseException as exc:
    error = type(exc).__name__+': '+str(exc)
finally:
    children = []
    for process in owned:
        try:
            if process.poll() is None:
                # Closing only our retained stdin asks the exact native Job
                # to stop; no PID kill and no other process is selected.
                if process.stdin and not process.stdin.closed:
                    process.stdin.close()
                process.wait(timeout=40)
            else:
                process.wait(timeout=1)
        except BaseException:
            status = 'FAIL'
        children.append({'pid': process.pid, 'returncode': process.returncode,
                         'reaped': process.returncode is not None})
    if any(not x['reaped'] for x in children):
        status = 'FAIL'
    (evidence/'result.json').write_text(json.dumps({'status': status, 'error': error,
        'checks': checks, 'children': children, 'process_actions': actions,
        'model_actions': 0, 'ollama_starts': 0,
        'cpu_job_generations': len(job_identities), 'job_identities': job_identities,
        'limitations': 'CPU fixture exe validates native control, not Ollama/model/listener; rejected pre-existing leaves do not prove post-create ACL race coverage'}, indent=2)+'\n')
raise SystemExit(0 if status == 'PASS' else 1)

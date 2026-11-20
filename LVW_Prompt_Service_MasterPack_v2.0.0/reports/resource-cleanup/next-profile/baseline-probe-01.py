"""One-purpose reproduction of review07 defects in frozen V7 source.

Exit zero means defects reproduced, NEVER positive product acceptance.
No model, browser, GPU or real native process is started.
"""
import ast
import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace

BASE = '1f55a4687a392c002538e135863ad71ec87b3376'
PACK_NAME = 'LVW_Prompt_Service_MasterPack_v2.0.0'
REPO = Path(sys.argv[1]).resolve()
SCRATCH = Path(sys.argv[2]).resolve()
GIT = '/usr/bin/git'


def git(*args, cwd=REPO, input=None):
    return subprocess.check_output([GIT, *args], cwd=cwd, input=input, timeout=15)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def definition(source, name):
    return next(n for n in ast.walk(ast.parse(source))
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)


def install(nodes, namespace):
    # Bodies are exact AST nodes from the named Git blob, not reimplementations.
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 'frozen-baseline-component', 'exec'), namespace)


async def reproduce(pack, profile_source):
    from app import resources
    from app.runtime import OllamaRuntime
    from app.errors import AppError
    rows = []
    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    def late_query():
        started.set()
        try:
            if not release.wait(5):
                raise RuntimeError('PROBE_RELEASE_MISSING')
            raise ValueError('LATE_TELEMETRY_ERROR')
        finally:
            finished.set()

    async def snapshot():
        return await asyncio.to_thread(late_query)

    original_snapshot = resources.snapshot
    resources.snapshot = snapshot
    scope = dict(asyncio=asyncio, time=__import__('time'), resource_samples=[],
                 errors=[], tearing_down=True, main_task=asyncio.current_task())
    install([definition(profile_source, 'monitor')], scope)
    task = asyncio.create_task(scope['monitor']())
    try:
        assert await asyncio.to_thread(started.wait, 2), 'monitor did not dispatch real thread query'
        run = definition(profile_source, 'run')
        final = next(n.finalbody for n in ast.walk(run)
                     if isinstance(n, ast.Try) and any(
                         isinstance(t, ast.If) and isinstance(t.test, ast.Name)
                         and t.test.id == 'monitor_task' for t in n.finalbody))
        stop = next(n for n in final if isinstance(n, ast.If)
                    and isinstance(n.test, ast.Name) and n.test.id == 'monitor_task')
        wrapper = ast.AsyncFunctionDef(name='original_monitor_stop',
            args=ast.arguments(posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[]),
            body=[stop], decorator_list=[])
        scope['monitor_task'] = task
        install([wrapper], scope)
        await scope['original_monitor_stop']()
    finally:
        release.set()
        assert await asyncio.to_thread(finished.wait, 2), 'query thread not finished'
        await asyncio.sleep(.02)
        resources.snapshot = original_snapshot
    lost = not scope['resource_samples'] and not scope['errors'] and task.cancelled()
    rows.append(dict(id='07-1', obligation_result='FAIL' if lost else 'NOT_REPRODUCED',
        defect_reproduced=lost, thread_dispatched=started.is_set(), thread_finished=finished.is_set(),
        retained_samples=len(scope['resource_samples']), retained_errors=len(scope['errors']),
        drive='exact V7 monitor body and exact V7 finally monitor-stop block'))

    root = SCRATCH / 'rejected-existing-root'
    root.mkdir(mode=0o700)
    sentinel = root / 'sentinel'; sentinel.write_bytes(b'unchanged')
    class DeadWrapper:
        pid = 123
        returncode = 3
        async def wait(self): return self.returncode
    runtime = OllamaRuntime(SimpleNamespace(), None, SCRATCH / 'data')
    runtime.process = DeadWrapper()
    runtime._native = dict(nonce='refused-generation', owner=root/'absent-owner', stop=root/'stop')
    code = None
    try:
        await runtime._stop_owned()
    except AppError as error:
        code = error.code
    wrote = (root/'stop').read_text() == 'refused-generation'
    rows.append(dict(id='07-2', obligation_result='FAIL' if wrote else 'NOT_REPRODUCED',
        defect_reproduced=wrote, control_file_written=wrote, error_code=code,
        sentinel_unchanged=sentinel.read_bytes()==b'unchanged',
        drive='actual baseline OllamaRuntime._stop_owned on rejected generation; no native process'))
    return rows


def main():
    assert not SCRATCH.exists(), 'fresh scratch required'
    SCRATCH.mkdir(mode=0o700)
    pack = SCRATCH / PACK_NAME
    tree = git('ls-tree', '-r', '-z', BASE).split(b'\0')
    selected = []
    roots = ['lvw/backend/app/', 'lvw/frontend/dist/', 'templates/',
             'LVW_V0_RuntimePatch/custom_nodes/lvw_v0_bridge/']
    extras = ['reports/resource-cleanup/correction-05/'+n for n in
              ['live_harness_v7.py', 'seal_real01.py', 'profile.md']]
    extras += ['tools/local_program_authority.py', 'reports/unified-media/dev-image.png',
               'reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py']
    for item in tree:
        if not item: continue
        meta, raw_path = item.split(b'\t', 1)
        path = raw_path.decode()
        if not path.startswith(PACK_NAME+'/'): continue
        relative = path[len(PACK_NAME)+1:]
        if any(relative.startswith(r) for r in roots) or relative in extras:
            mode, kind, oid = meta.decode().split()
            assert mode in ('100644', '100755') and kind == 'blob'
            selected.append((path, relative))
    payload = git('cat-file', '--batch', input=''.join(BASE+':'+p+'\n' for p,_ in selected).encode())
    offset = 0
    source_hashes = {}
    for full, relative in selected:
        end = payload.index(b'\n', offset); header = payload[offset:end].split()
        assert header[1] == b'blob'; size = int(header[2]); offset=end+1
        blob=payload[offset:offset+size];offset+=size
        assert payload[offset:offset+1]==b'\n';offset+=1
        target=pack/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(blob)
        source_hashes[relative]=hashlib.sha256(blob).hexdigest()
    assert offset == len(payload)
    sys.path[:0] = [str(pack/'lvw/backend'), str(pack)]
    # Refuse all network and non-Git children before importing production modules.
    def audit(event, args):
        if event in ('socket.connect', 'socket.getaddrinfo', 'os.system'):
            raise RuntimeError('BASELINE_PROBE_FORBIDS_EXTERNAL_ACTION')
        if event == 'subprocess.Popen':
            argv=args[1]
            if Path(args[0]).name != 'git' or not any(v in argv for v in ('rev-parse','cat-file')):
                raise RuntimeError('BASELINE_PROBE_FORBIDS_CHILD')
    sys.addaudithook(audit)
    profile=(pack/'reports/resource-cleanup/correction-05/live_harness_v7.py').read_text()
    rows=asyncio.run(reproduce(pack,profile))
    css=next((pack/'lvw/frontend/dist').rglob('*.css'))
    missing=str(css.relative_to(pack));css.unlink()
    env=dict(ROOT=pack,BASE=pack/'reports/resource-cleanup/correction-05',
             __file__=str(pack/'reports/resource-cleanup/correction-05/seal_real01.py'),
             Path=Path,a=SimpleNamespace(digest=digest))
    sealer=ast.parse((pack/'reports/resource-cleanup/correction-05/seal_real01.py').read_text())
    assignments=[n for n in sealer.body if isinstance(n,ast.Assign)
                 and any(isinstance(t,ast.Name) and t.id in ('paths','frozen') for t in n.targets)]
    install(assignments,env)
    os.environ['GIT_DIR']=git('rev-parse','--absolute-git-dir').decode().strip()
    os.environ['GIT_WORK_TREE']=str(SCRATCH)
    verify=dict(Path=Path,os=os,subprocess=subprocess,hashlib=hashlib,
                re=__import__('re'),authority=SimpleNamespace(digest=digest))
    install([definition(profile,'verify_candidate_files')],verify)
    verify['verify_candidate_files'](pack,BASE,env['frozen'])
    omitted=missing not in {v['path'] for v in env['frozen']}
    rows.append(dict(id='07-3',obligation_result='FAIL' if omitted else 'NOT_REPRODUCED',
        defect_reproduced=omitted,deleted_tracked_member=missing,
        surviving_manifest_accepted=True,drive='exact sealer paths/frozen assignments and V7 Git verifier'))
    result=dict(kind='KNOWN_BAD_BASELINE_REPRODUCTION_NOT_ACCEPTANCE',candidate_sha=BASE,
                source_hashes=source_hashes,findings=rows,model_actions=0,native_starts=0,
                scratch_retained=True)
    print(json.dumps(result,indent=2))
    return 0 if all(r['defect_reproduced'] for r in rows) else 1


if __name__=='__main__':
    raise SystemExit(main())

"""Finite acceptance of the sealed NTFS collector on owned Windows roots only."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ack = json.loads(Path(sys.argv[1]).read_text())
digest = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
assert ack['root_ack'] is True and digest(__file__) == ack['runner_sha256']
pack = Path(ack['pack_root'])
evidence = Path(ack['evidence_root'])
private = Path(ack['private_root'])
assert not private.exists()
for name, expected in ack['candidate_files'].items():
    assert digest(pack / name) == expected, name
for tool in ack['tools'].values():
    assert digest(tool['path']) == tool['sha256'], tool['path']
ps = ack['tools']['powershell']['path']
wslpath = ack['tools']['wslpath']['path']
original_popen = subprocess.Popen
children = []

def guarded_popen(*args, **kwargs):
    command = args[0] if args else kwargs.get('args')
    assert isinstance(command, (list, tuple)) and not kwargs.get('shell')
    executable = shutil.which(str(command[0])) or str(command[0])
    assert executable in (ps, wslpath), executable
    assert len(children) < 32, 'NATIVE_CHILD_LIMIT'
    process = original_popen(*args, **kwargs)
    children.append(process)
    return process

subprocess.Popen = guarded_popen
def audit(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo', 'os.system'):
        raise RuntimeError('NO_NETWORK_OR_SHELL')
sys.addaudithook(audit)

profile_path = pack / 'reports/resource-cleanup/next-profile/live_harness_next.py'
spec = importlib.util.spec_from_file_location('sealed_native_identity_profile', profile_path)
profile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profile)
quote = lambda value: "'" + str(value).replace("'", "''") + "'"
winroot = ack['windows_root']
def win(relative=''):
    return winroot + ('\\' + relative if relative else '')
def ps_run(script):
    result = subprocess.run([ps, '-NoProfile', '-NonInteractive', '-Command',
                             "$ErrorActionPreference='Stop';" + script],
                            capture_output=True, text=True, timeout=35)
    if result.returncode:
        raise RuntimeError('NATIVE_PS_FAILED:' + result.stderr[-1200:])
    return result.stdout.strip()

make_private = (
    "function New-Private($p){if([IO.Directory]::Exists($p)){throw 'ROOT_EXISTS'};"
    "$u=[Security.Principal.WindowsIdentity]::GetCurrent().User;"
    "$s=[Security.Principal.SecurityIdentifier]::new('S-1-5-18');"
    "$a=[Security.AccessControl.DirectorySecurity]::new();$a.SetOwner($u);"
    "$a.SetAccessRuleProtection($true,$false);foreach($who in @($u,$s)){"
    "$r=[Security.AccessControl.FileSystemAccessRule]::new($who,'FullControl',"
    "'ContainerInherit,ObjectInherit','None','Allow');$a.AddAccessRule($r)};"
    "[void][IO.Directory]::CreateDirectory($p,$a)};"
)
checks = []
facts = {}
root_identity = None
created = False
cleanup = False
error = None
budget_terminal = 'NOT_STARTED'
def observe(name, condition, detail):
    checks.append(dict(name=name, result='PASS' if condition else 'FAIL', facts=detail))
    (evidence / 'observations.json').write_text(json.dumps(checks, indent=2) + '\n')
    if not condition:
        raise AssertionError(name)

authority = profile.authority
ledger = Path(ack['ledger'])
authority.reserve(ack['run_id'], 'R1', dict(model_calls=0, provider_calls=0, full_checkpoints=0),
                  240, False, ledger=ledger, root=Path(ack['authority_root']))
authority.bind_execution(ack['run_id'], ack['bindings_path'], ledger=ledger)
try:
    ps_run(make_private + 'New-Private ' + quote(win()) + ';New-Private ' + quote(win('subject')))
    created = True
    root_identity = profile.ntfs_root_facts(private)
    assert root_identity and root_identity.get('stable_identity_status') == 'observed'
    subject = private / 'subject'
    first = profile.root_privacy_facts(subject)
    second = profile.root_privacy_facts(subject)
    facts.update(capture=first, repeated=second)
    observe('same_actual_directory_repeats_identity',
            first is not None and second is not None
            and first.get('stable_identity_status') == 'observed'
            and profile.root_facts_proven(dict(prior_identity=first, root_identity=second)),
            dict(capture=first, repeated=second))
    without = dict(first)
    without.pop('stable_identity', None)
    observe('acl_alone_stays_insufficient',
            not profile.root_facts_proven(dict(prior_identity=first, root_identity=without)),
            dict(reason=profile.root_evidence_reason(dict(prior_identity=first, root_identity=without))))
    ps_run(make_private + '[IO.Directory]::Move(' + quote(win('subject')) + ','
           + quote(win('original')) + ');New-Private ' + quote(win('subject')))
    replaced = profile.root_privacy_facts(subject)
    row = dict(prior_identity=first, root_identity=replaced)
    observe('same_path_replacement_rejected',
            replaced is not None and replaced.get('stable_identity_status') == 'observed'
            and not profile.root_facts_proven(row)
            and profile.root_evidence_reason(row) == 'NTFS_FILE_IDENTITY_MISMATCH',
            dict(original=first, replacement=replaced, reason=profile.root_evidence_reason(row)))
    ps_run('$null=New-Item -ItemType Junction -Path ' + quote(win('link'))
           + ' -Target ' + quote(win('subject')))
    target_capture = profile.root_privacy_facts(subject)
    alias = profile.ntfs_root_facts(private / 'link')
    wrapper_alias = profile.root_privacy_facts(private / 'link')
    # Always evaluate both proof paths against the actual target identity,
    # even if the reparse label is wrong. An unrelated old identity is not
    # a useful competing capture for this negative.
    collector_proof = profile.root_facts_proven(dict(prior_identity=target_capture,
                                                   root_identity=alias))
    wrapper_proof = profile.root_facts_proven(dict(prior_identity=target_capture,
                                                 root_identity=wrapper_alias))
    mapped = alias.get('probe_path') if alias is not None else None
    expected_leaf = win('link')
    listing_before = ps_run('$p=' + quote(win('subject')) +
                            ';@([IO.Directory]::GetFileSystemEntries($p)|Sort-Object)|ConvertTo-Json -Compress')
    observe('real_junction_refused_by_collector_and_wrapper',
            target_capture is not None and target_capture.get('stable_identity_status') == 'observed'
            and not collector_proof and not wrapper_proof
            and (alias is None or alias.get('reparse') is True)
            and (mapped is None or mapped.lower() == expected_leaf.lower()),
            dict(target=target_capture, collector=alias, wrapper=wrapper_alias,
                 collector_proof=collector_proof, wrapper_proof=wrapper_proof,
                 actual_probe_path=mapped, expected_probe_path=expected_leaf))
    target_after = profile.root_privacy_facts(subject)
    listing_after = ps_run('$p=' + quote(win('subject')) +
                           ';@([IO.Directory]::GetFileSystemEntries($p)|Sort-Object)|ConvertTo-Json -Compress')
    observe('junction_target_unchanged',
            target_after == target_capture and listing_before == listing_after,
            dict(target_before=target_capture, target_after=target_after,
                 listing_before=listing_before, listing_after=listing_after))

except BaseException as exc:
    error = type(exc).__name__ + ': ' + str(exc)
finally:
    if created and root_identity is not None:
        try:
            current = profile.ntfs_root_facts(private)
            if not profile.root_facts_proven(dict(prior_identity=root_identity, root_identity=current)):
                raise RuntimeError('OWNED_ROOT_IDENTITY_UNPROVEN_KEEP_EVIDENCE')
            ps_run('$p=' + quote(win('link')) + ';if([IO.Directory]::Exists($p)){'
                   'if(([IO.File]::GetAttributes($p) -band [IO.FileAttributes]::ReparsePoint) -eq 0)'
                   "{throw 'LINK_CHANGED'};[IO.Directory]::Delete($p,$false)};"
                   '[IO.Directory]::Delete(' + quote(win()) + ',$true)')
            cleanup = not private.exists()
            checks.append(dict(name='owned_root_removed_handles_released',
                               result='PASS' if cleanup else 'FAIL'))
        except BaseException as exc:
            error = (error + '; ' if error else '') + 'cleanup:' + type(exc).__name__ + ':' + str(exc)
    child_facts = [dict(pid=proc.pid, returncode=proc.poll(), reaped=proc.returncode is not None)
                   for proc in children]
    passed = error is None and cleanup and all(c['reaped'] for c in child_facts)
    try:
        if passed:
            budget_terminal = authority.settle(ack['run_id'], 0, ledger=ledger)
        else:
            authority.close_retaining_reservation(ack['run_id'], ledger=ledger)
            budget_terminal = 'RESERVATION_RETAINED'
    except BaseException as exc:
        passed = False
        error = (error + '; ' if error else '') + 'budget:' + str(exc)
        budget_terminal = 'UNKNOWN_RETAINS_RESERVATION'
    (evidence / 'result.json').write_text(json.dumps(dict(
        status='PASS' if passed else 'FAIL', candidate_sha=ack['candidate_sha'],
        error=error, checks=checks, children=child_facts, cleanup=cleanup,
        model_actions=0, gpu_actions=0, browser_starts=0,
        budget_terminal=budget_terminal,
        limitations='Sequential identity/ACL bracket observation; no adversarial ABA-race or power-loss guarantee; no model/public UI acceptance.'), indent=2) + '\n')
raise SystemExit(0 if passed else 1)

import hashlib, importlib.util, json, pathlib, subprocess, time
P=pathlib.Path('/mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0')
E=P/'reports/resource-cleanup/next-profile/real-preflight-02/stop-idle-worker-02'
E.mkdir()
def dump(n,x): (E/n).write_text(json.dumps(x,indent=2)+'\n')
script=r'''$ErrorActionPreference='Stop'
$OutputEncoding=[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$p=[Diagnostics.Process]::GetProcessById(37020)
try {
 $heldHandle=$p.Handle
 $birth=[long][Math]::Floor(($p.StartTime.ToUniversalTime()-[datetime]'1970-01-01T00:00:00Z').TotalMilliseconds)
 if($birth -ne 1795417163916){throw 'BIRTH_CHANGED'}
 $m=Get-CimInstance Win32_Process -Filter 'ProcessId=37020'
 $cimBirth=[long][Math]::Floor(($m.CreationDate.ToUniversalTime()-[datetime]'1970-01-01T00:00:00Z').TotalMilliseconds)
 if($cimBirth -ne $birth){throw 'CIM_BIRTH_NOT_SAME_PROCESS'}
 if($m.ExecutablePath -ne 'C:\ComfyUI-aki-v2\python\python.exe'){throw 'EXECUTABLE_CHANGED'}
 if($m.CommandLine -notmatch [regex]::Escape('C:\ComfyUI-aki-v2\ComfyUI\main.py')){throw 'OWNER_CHANGED'}
 $ports=@(Get-NetTCPConnection -OwningProcess 37020 -State Listen -ErrorAction Stop)
 if(-not @($ports|Where-Object {$_.LocalAddress -eq '127.0.0.1' -and $_.LocalPort -eq 8197}).Count){throw 'LISTENER_CHANGED'}
 $q=Invoke-RestMethod -Uri 'http://127.0.0.1:8197/prompt' -Method Get -TimeoutSec 3
 if($null -eq $q.exec_info.queue_remaining -or $q.exec_info.queue_remaining -ne 0){throw 'WORKER_NOT_IDLE'}
 if($p.HasExited){throw 'WORKER_EXITED_BEFORE_ACTION'}
 $p.Kill()
 if(-not $p.WaitForExit(10000)){throw 'WORKER_EXIT_UNKNOWN'}
 [ordered]@{pid=37020;birth_ms=$birth;held_handle_verified=$true;queue_remaining=0;action='stop_exact_idle_inference_worker';exited=$p.HasExited;exit_code=$p.ExitCode}|ConvertTo-Json -Compress
} finally {$p.Dispose()}
'''
(E/'stop.ps1.txt').write_text(script)
run='rc07-live02-stop-idle-worker-02'
dump('authorization.json',dict(root_ack=True,parent='AUTH-V1-GPU-RECLAIM-01',run_id=run,candidate_sha='7392ac1dbe99e72d284efc7310f52f51e451c4cd',seconds=55,model_actions=0,max_stops=1,target=dict(pid=37020,birth_ms=1795417163916,port=8197),script_sha256=hashlib.sha256(script.encode()).hexdigest(),conditions='same held Windows process handle/birth/path/main/listener and fresh empty queue; no other process or file changes',cleanup='reap owned metadata controller; exact known idle worker exit confirmed'))
path=P/'tools/local_program_authority.py'
assert hashlib.sha256(path.read_bytes()).hexdigest()=='677998fa2ab5b51017b5437fecd07d6ca31c26473a7ac0acede4637f6470f787'
s=importlib.util.spec_from_file_location('stop_authority',path);a=importlib.util.module_from_spec(s);s.loader.exec_module(a)
a.reserve(run,'R1',dict(model_calls=0,provider_calls=0,full_checkpoints=0),55,False)
result={}
def command(argv,timeout):
 p=subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 try: out,err=p.communicate(timeout=timeout)
 except subprocess.TimeoutExpired:
  p.kill();out,err=p.communicate();raise RuntimeError('CONTROLLER_TIMEOUT')
 result.setdefault('children',[]).append(dict(pid=p.pid,returncode=p.returncode,reaped=True))
 if p.returncode: raise RuntimeError(err[-700:])
 return out
try:
 result['stop']=json.loads(command(['/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-NonInteractive','-Command',script],25))
 time.sleep(2)
 result['gpu_after']=command(['/usr/lib/wsl/lib/nvidia-smi','--query-gpu=memory.total,memory.used,memory.free','--format=csv,noheader,nounits'],8)
 result['budget_terminal']=a.settle(run,0)
except BaseException as exc:
 result['error']=type(exc).__name__+':'+str(exc);a.close_retaining_reservation(run);result['budget_terminal']='RESERVATION_RETAINED'
dump('result.json',result)
print(json.dumps(result))

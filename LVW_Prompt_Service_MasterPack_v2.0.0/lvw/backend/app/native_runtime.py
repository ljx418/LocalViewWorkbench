"""Windows owns the original Ollama process handle; WSL controls only its stop nonce.

The stop request travels on the original wrapper's own stdin/stdout pipe. The
generation root is never used as a control channel, so a root the wrapper
refused can never receive a Python write, and no forgeable owner file can
decide whether a disk write is allowed.

Protocol frames are fixed-prefix JSON lines on the retained stdout pipe. The
prefix, the nonce and the finite stage set make ordinary output impossible to
parse as a protocol fact.
"""
from pathlib import Path
import json,subprocess,uuid,shutil,os

PROTOCOL = 'LVW-PROTO/1'
FRAME_PREFIX = 'LVWPROTO1 '
STAGES = ('PRELAUNCH_REFUSED','ROOT_READY','JOB_STARTED','LISTENING','STOP_REQUESTED','JOB_EXITED')
ORDER = {'ROOT_READY':1,'JOB_STARTED':2,'LISTENING':3,'STOP_REQUESTED':4,'JOB_EXITED':5}
MAX_CONTROL_LINE = 256
# Every stage has its required predecessor. A stage without it is an illegal
# jump, never a fact. The refusal is the only stage without a predecessor:
# it is proven before the root, before the job and before the original
# process exists.
REQUIRED_BEFORE = {
    'JOB_STARTED':('ROOT_READY',),
    'LISTENING':('JOB_STARTED',),
    'STOP_REQUESTED':('JOB_STARTED',),
    'JOB_EXITED':('JOB_STARTED',),
}


def literal(value):return "'"+str(value).replace("'","''")+"'"
def windows(path):return str(path) if os.name == 'nt' else subprocess.check_output(['wslpath','-w',str(path)],text=True,timeout=3).strip()


def exact_positive_int(value):
    """One exact positive integer.

    A boolean and a float are never an identity of the original process, not
    even when they compare equal to the very same number. The rule is one
    rule for every frame and for the disk proof.
    """
    return type(value) is int and value > 0


class ProtocolState:
    """Terminal facts taken from the original retained wrapper pipe.

    Ordinary wrapper output is counted and ignored. A malformed, foreign,
    incomplete or contradictory frame is an error and never a success.
    """

    def __init__(self, nonce):
        self.nonce = nonce
        self.stage = None
        self.records = {}
        self.errors = []
        self.notes = []
        self.ordinary_output = 0

    def feed_line(self, raw):
        text = raw.decode('utf-8', 'replace')
        if not text.endswith('\n'):
            self.errors.append('PROTOCOL_INCOMPLETE_FRAME')
            return
        line = text.strip()
        if not line:
            return
        if not line.startswith(FRAME_PREFIX):
            # Ordinary wrapper output is never parsed as a protocol fact.
            self.ordinary_output += 1
            return
        try:
            row = json.loads(line[len(FRAME_PREFIX):])
        except ValueError:
            self.errors.append('PROTOCOL_FRAME_MALFORMED')
            return
        if not isinstance(row, dict):
            self.errors.append('PROTOCOL_FRAME_MALFORMED')
            return
        stage = row.get('stage')
        if row.get('nonce') != self.nonce:
            self.errors.append('PROTOCOL_NONCE_MISMATCH')
            return
        if stage not in STAGES:
            self.errors.append('PROTOCOL_STAGE_UNKNOWN')
            return
        if not self._identity_fields_valid(row):
            # Every frame that carries an identity carries both halves of it,
            # and both halves are exact positive integers. A boolean, a float,
            # a zero, a negative number and a missing half are malformed.
            return
        if stage == 'PRELAUNCH_REFUSED':
            if self.stage is not None or 'ROOT_READY' in self.records:
                # A refusal after the job stage is a contradiction, never a refusal.
                self.errors.append('PROTOCOL_CONTRADICTORY')
                return
            self.records[stage] = row
            self.stage = stage
            return
        if 'PRELAUNCH_REFUSED' in self.records:
            self.errors.append('PROTOCOL_CONTRADICTORY')
            return
        if ORDER[stage] < ORDER.get(self.stage, 0):
            self.errors.append('PROTOCOL_STAGE_REGRESSION')
            return
        for prerequisite in REQUIRED_BEFORE.get(stage, ()):
            if prerequisite not in self.records:
                # A stage without its required predecessor is an illegal jump.
                self.errors.append('PROTOCOL_PREREQUISITE_MISSING:' + prerequisite)
                return
        if stage in self.records:
            # One frame per stage. The same stage twice is a contradiction,
            # even when both frames carry the very same bytes.
            self.errors.append('PROTOCOL_DUPLICATE_STAGE')
            return
        if not self._identity_agrees(stage, row):
            return
        self.records[stage] = row
        self.stage = stage

    def _identity_fields_valid(self, row):
        """Every identity field of a frame is an exact positive integer.

        A frame that carries one half of the identity carries the other half
        as well. The same value of a different type is a different value.
        """
        if 'pid' not in row and 'birth_ticks' not in row:
            # A frame without an identity is legal. The original stop frame
            # carries none.
            return True
        if 'pid' not in row or 'birth_ticks' not in row:
            self.errors.append('PROTOCOL_IDENTITY_MALFORMED')
            return False
        if (not exact_positive_int(row.get('pid'))
                or not exact_positive_int(row.get('birth_ticks'))):
            self.errors.append('PROTOCOL_IDENTITY_MALFORMED')
            return False
        return True

    def _identity_agrees(self, stage, row):
        """The identity of the original process is bound to the frames.

        The job frame carries the required identity of this generation. Every
        later frame that carries an identity must be that very same one. A
        foreign, a missing or a malformed identity is a protocol error and
        never a fact.

        The comparison is not limited to the listener and the terminal frame:
        every frame that carries a process identity is compared with the
        identity the job frame bound. A contradiction is recorded as an error
        and a later valid terminal, an EOF or an agreeing disk proof never
        washes it away.
        """
        pid = row.get('pid')
        birth = row.get('birth_ticks')
        if stage == 'JOB_STARTED':
            if not exact_positive_int(pid) or not exact_positive_int(birth):
                self.errors.append('PROTOCOL_IDENTITY_MALFORMED')
                return False
            return True
        if stage in ('LISTENING', 'JOB_EXITED') and (pid is None or birth is None):
            # The listener frame and the terminal frame carry the identity of
            # the original process. A frame without it is never a proof, not
            # even when the disk record agrees with it.
            self.errors.append('PROTOCOL_IDENTITY_MISSING')
            return False
        if pid is None and birth is None:
            # A frame without an identity is legal. The original stop frame
            # carries none.
            return True
        identity = self.identity()
        if identity is None:
            # An identity without the frame that bound it is never a fact.
            self.errors.append('PROTOCOL_IDENTITY_MISSING')
            return False
        if not exact_positive_int(pid) or not exact_positive_int(birth):
            self.errors.append('PROTOCOL_IDENTITY_MALFORMED')
            return False
        if pid != identity['pid'] or birth != identity['birth_ticks']:
            self.errors.append('PROTOCOL_IDENTITY_MISMATCH')
            return False
        return True

    def ok(self):
        """No protocol error was recorded. An error makes every fact unusable."""
        return not self.errors

    def identity(self):
        row = self.records.get('JOB_STARTED')
        if not row:
            return None
        pid = row.get('pid')
        birth = row.get('birth_ticks')
        if not exact_positive_int(pid) or not exact_positive_int(birth):
            return None
        return {'nonce': self.nonce, 'pid': pid, 'birth_ticks': birth}

    def terminal(self):
        """The Job-empty terminal proof carried by the original pipe."""
        if not self.ok():
            return None
        row = self.records.get('JOB_EXITED')
        if not row or row.get('job_empty') is not True:
            return None
        return row

    def refused(self):
        if not self.ok():
            return False
        return 'PRELAUNCH_REFUSED' in self.records and 'ROOT_READY' not in self.records

    def ready(self):
        if not self.ok():
            return False
        return 'ROOT_READY' in self.records


def encode_frame(stage, nonce, **fields):
    """One bounded protocol frame. The peer of the production wrapper."""
    row = {'nonce': nonce, 'stage': stage}
    row.update(fields)
    return (FRAME_PREFIX + json.dumps(row, separators=(',', ':')) + '\n').encode()


def prepare(root:Path, executable:Path):
    """The Ollama generation. Its command, its environment and its port stay."""
    return _prepare(root, executable, None, None, 11434, True)


def prepare_command(root:Path, executable:Path, command:str, cwd:Path, port:int):
    """A restricted explicit command entry for another service of this product.

    The command is a fixed argv that the caller composed from the server side
    configuration of the applied connection. Nothing of it comes from a
    request. The identity of the process, the birth time and the terminal
    Job-empty proof are the very same primitives as the Ollama generation.
    """
    return _prepare(root, executable, command, cwd, port, False)


def _prepare(root:Path, executable:Path, command, cwd, port:int, ollama:bool):
    token=uuid.uuid4().hex
    from .native_private import create_root
    root, privacy_preamble = create_root(token, windows)
    owner=root/(token+'.owner.json');stdout=root/(token+'.stdout.log');stderr=root/(token+'.stderr.log')
    q=lambda p:literal(windows(p))
    from .native_job import JOB_SOURCE
    emit=("function Emit($stage,$extra){$row=[ordered]@{nonce=$nonce;stage=$stage};"
        "if($extra){foreach($k in $extra.Keys){$row[$k]=$extra[$k]}};"
        "[Console]::Out.WriteLine('"+FRAME_PREFIX+"'+($row|ConvertTo-Json -Compress));[Console]::Out.Flush();};")
    save=("function SaveOwner($state,$listening){$row=[ordered]@{nonce=$nonce;state=$state;pid=$ownedId;birth_ticks=$birth;"
        "listener_owned=$listening;job_owned=$true;job_empty=$job.Empty};"
        "[IO.File]::WriteAllText($owner,($row|ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))};")
    # The command of the original owner is the "serve" of Ollama. An explicit
    # command is a fixed argv and never carries a path that a request chose.
    if command is None:
        job_args="null";job_cwd="null"
    else:
        job_args=literal(command.replace('{private_root}',windows(root)))
        job_cwd="null" if cwd is None else q(cwd)
    environment=("$env:OLLAMA_HOST='http://127.0.0.1:11434';$env:OLLAMA_NO_CLOUD='true';$env:NO_PROXY='127.0.0.1,localhost';") if ollama else ""
    if ollama:
        # The original owner keeps its own behaviour: no port guard and no
        # private children of its own.
        guard="";children=""
    else:
        # The fixed port of the applied connection must be free before any
        # child of this generation exists. A listener that is not ours is
        # never taken over and never killed.
        # The port is proved free by an affirmative enumeration of the
        # listeners of this machine. A probe that fails or cannot be read is
        # never a free port: it refuses before any child exists.
        guard=("try{$listeners=@([System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners());}"
            "catch{Emit 'PRELAUNCH_REFUSED' ([ordered]@{reason='PORT_PROBE_FAILED'});exit 5};"
            "$occupied=@($listeners | Where-Object { $_.Port -eq "+str(int(port))+" });"
            "if($occupied.Count -gt 0){Emit 'PRELAUNCH_REFUSED' ([ordered]@{reason='PORT_OCCUPIED'});exit 4};")
        # The private user and temp directory of this generation are created
        # after the private root was proved and before the child exists. They
        # inherit the private ACL of that root.
        children=("$privateUser="+q(Path(root)/"user")+";$privateTemp="+q(Path(root)/"temp")+";"
            "foreach($privateChild in @($privateUser,$privateTemp)){"
            "if(!(Test-Path -LiteralPath $privateChild)){New-Item -ItemType Directory -Path $privateChild -ErrorAction Stop | Out-Null}};")
    script=("$ErrorActionPreference='Stop';$nonce="+literal(token)+";$owner="+q(owner)+";$job=$null;$ownedId=$null;$birth=$null;"
        "$reader=$null;$pending=$null;$announced=$false;"+emit+
        # The privacy check runs before any job or original process exists. Only
        # this path may report a reconciled prelaunch refusal.
        "try{$null=1;"+privacy_preamble+"}catch{Emit 'PRELAUNCH_REFUSED' ([ordered]@{reason=[string]$_.Exception.Message});exit 3};"
        +guard+children+
        # The root privacy check is proven before the job or the original
        # process exists. Only now may the generation be called ready.
        "Emit 'ROOT_READY' $null;"
        +environment+
        "$env:TEMP="+q(root)+";$env:TMP="+q(root)+";"+save+
        "try{Add-Type -TypeDefinition "+literal(JOB_SOURCE)+";$job=[LvwOwnedJob]::new();$job.Start("+q(executable)+","+q(stdout)+","+q(stderr)+","+job_args+","+job_cwd+");"
        "$ownedId=[int]$job.Pid;$birth=$job.BirthTicks;SaveOwner 'starting' $false;"
        "Emit 'JOB_STARTED' ([ordered]@{pid=$ownedId;birth_ticks=$birth});"
        # The stop instruction is one bounded line on the original stdin pipe.
        # EOF is a stop request for this job only.
        "$reader=[IO.StreamReader]::new([Console]::OpenStandardInput());"
        "while(!$job.HasExited){"
        "if($null -eq $pending){$pending=$reader.ReadLineAsync()};"
        "if($pending.IsCompleted){$line=$pending.Result;$pending=$null;"
        "if($null -eq $line){break};"
        "if($line.Trim().Length -le "+str(MAX_CONTROL_LINE)+" -and $line.Trim() -eq $nonce){Emit 'STOP_REQUESTED' $null;break}};"
        "$listener=@(Get-NetTCPConnection -State Listen -LocalPort "+str(int(port))+" -ErrorAction SilentlyContinue|Where-Object{$_.OwningProcess -eq $ownedId});"
        "if($listener.Count -gt 0 -and -not $announced){$announced=$true;SaveOwner 'listening' $true;"
        "Emit 'LISTENING' ([ordered]@{pid=$ownedId;birth_ticks=$birth})}"
        "Start-Sleep -Milliseconds 200}"
        "}finally{if($job){try{if(!$job.Stop(5000)){SaveOwner 'needs_attention' $false;throw 'OWNED_JOB_EXIT_UNPROVEN'};"
        "SaveOwner 'exited' $false;Emit 'JOB_EXITED' ([ordered]@{job_empty=$job.Empty;pid=$ownedId;birth_ticks=$birth})}"
        "finally{$job.Dispose()}}}")
    powershell=shutil.which('powershell.exe') or '/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'
    return {'job_required':True,'nonce':token,'owner':owner,'stdout':stdout,'stderr':stderr,
        'argv':[powershell,'-NoProfile','-NonInteractive','-Command',script],
        'pipe':True,'protocol':PROTOCOL,'control':'stdin','root':root}


def proof(value):
    """Terminal proof for one generation.

    A pipe-bound generation is read only after the original wrapper proved the
    root on the retained pipe; the disk record then supplies the terminal
    Job-empty fact and must agree with the pipe identity. A root that never
    reached ROOT_READY is never read at all.
    """
    if not value:return {}
    pipe=value.get('pipe_state')
    if isinstance(pipe,ProtocolState):
        # A protocol error makes every fact of this generation unusable.
        if not pipe.ok() or not pipe.ready():return {}
        identity=pipe.identity()
        if identity is None:return {}
        try:
            p=json.loads(value['owner'].read_text())
        except (OSError,ValueError,KeyError,TypeError,AttributeError):return {}
        if not isinstance(p,dict) or p.get('nonce')!=value['nonce']:return {}
        # The disk proof carries the same identity as the frames. The same
        # value of another type is a different value.
        if not exact_positive_int(p.get('pid')) or not exact_positive_int(p.get('birth_ticks')):return {}
        if p['pid']!=identity['pid'] or p['birth_ticks']!=identity['birth_ticks']:return {}
        if value.get('job_required') and (p.get('job_owned') is not True or (p.get('state')=='exited' and p.get('job_empty') is not True)):return {}
        return p
    try:
        p=json.loads(value['owner'].read_text())
        if isinstance(p,dict) and p.get('nonce')==value['nonce'] and exact_positive_int(p.get('pid')) and exact_positive_int(p.get('birth_ticks')):
            if value.get('job_required') and (p.get('job_owned') is not True or p.get('state')=='exited' and p.get('job_empty') is not True):return {}
            return p
    except (OSError,ValueError):pass
    return {}


def native_view(value):
    """One generation's facts.

    Identity and listener ownership come from the original pipe. The disk
    record only adds the terminal Job-empty proof.
    """
    if not value:return {}
    pipe=value.get('pipe_state')
    if not isinstance(pipe,ProtocolState):return proof(value)
    # A protocol error makes every fact of this generation unusable.
    if not pipe.ok():return {}
    view={}
    if pipe.ready():
        view['state']='starting'
        identity=pipe.identity()
        if identity:view.update(identity)
        view['listener_owned']='LISTENING' in pipe.records
    disk=proof(value)
    for key in ('state','job_owned','job_empty'):
        if key in disk:view[key]=disk[key]
    return view

#!/usr/bin/env python3
"""Profile-bound Q01 metadata probe with a no-media preflight.

--preflight reads only the frozen plan and private file manifest. --run requires
a fresh, ledger-bound child. Metadata output contains URL hashes and sanitized
field classes only; no pixel decode, content hash, network, model, or GPU.
"""
from __future__ import annotations
import hashlib,json,os,re,resource,sqlite3,subprocess,sys,tempfile,time
from pathlib import Path

PROFILE='q01-source-field-probe/2'
ROOT=Path(__file__).resolve().parents[1]
MEDIA_ROOT=Path('/mnt/c/workSpace/VideoWorkLine/testSource')
PRIVATE_PART='私人图片-单人多视角图'
INDEX=ROOT/'reports/r0-route-reconciliation-01/q01-blind-preparation-correction-02/holdout-source-url-exclusion-index-01.json'
AUTH_TOOL=ROOT/'tools/local_program_authority.py'
FFPROBE=Path('/usr/bin/ffprobe').resolve()
URL_RE=re.compile(r'https?://[^\s\"\'<>\\]+',re.I)
IMAGE_EXTS={'.jpg','.jpeg','.png','.webp'}
VIDEO_EXTS={'.mp4','.mov','.mkv','.avi','.webm','.m4v'}
SOURCE_KEYS={'source_url','sourceurl','original_url','originalurl','origin_url','originurl','source_uri','sourceuri','original_source_url','source','origin'}

def sha(data): return hashlib.sha256(data).hexdigest()
def digest(path): return sha(Path(path).read_bytes())
def readj(path): return json.loads(Path(path).read_text(encoding='utf-8'))
def writej(path,value):
    payload=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    if len(payload)>300000: raise ValueError('output limit')
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f: f.write(payload);f.flush();os.fsync(f.fileno())
def validate_manifest(manifest_path,plan,script_path):
    m=readj(manifest_path)
    if m.get('root')!=str(MEDIA_ROOT.resolve()) or m.get('private_subtree_excluded') is not True:
        raise ValueError('manifest root/privacy declaration')
    files=m.get('files')
    if not isinstance(files,list) or len(files)>25: raise ValueError('manifest count limit')
    if len({x.get('relative_path') for x in files})!=len(files): raise ValueError('duplicate input path')
    total=0; video_count=0
    for x in files:
        rel=Path(x.get('relative_path',''))
        if rel.is_absolute() or '..' in rel.parts or PRIVATE_PART in rel.parts: raise ValueError('unsafe/private path')
        if rel.suffix.lower() not in IMAGE_EXTS|VIDEO_EXTS: raise ValueError('unsupported file type')
        if rel.suffix.lower() in VIDEO_EXTS: video_count+=1
        if type(x.get('bytes')) is not int or x['bytes']<0 or type(x.get('mtime_ns')) is not int: raise ValueError('manifest stat schema')
        total+=x['bytes']
    if total>300000000 or video_count>15: raise ValueError('aggregate input/process bound')
    if plan.get('input_manifest_sha256')!=digest(manifest_path): raise ValueError('manifest hash drift')
    if plan.get('input_file_count')!=len(files) or plan.get('input_file_size_upper_bound')!=total: raise ValueError('manifest count/size drift')
    if plan.get('script_profile')!=PROFILE or plan.get('script_sha256')!=digest(script_path): raise ValueError('script profile/hash drift')
    if plan.get('holdout_exclusion_index_sha256')!=digest(INDEX): raise ValueError('exclusion index drift')
    tools=plan.get('tool_bindings',{})
    if tools.get('python3_sha256')!=digest(sys.executable) or tools.get('ffprobe_sha256')!=digest(FFPROBE):
        raise ValueError('runtime binary drift')
    from PIL import Image
    import PIL
    if tools.get('pillow_version')!=PIL.__version__ or tools.get('pillow_image_module_sha256')!=digest(Image.__file__):
        raise ValueError('Pillow runtime drift')
    limits=plan.get('limits',{})
    if limits!={'wall_seconds':240,'video_processes':15,'per_video_seconds':3,'aggregate_input_bytes':300000000,
                'aggregate_output_bytes':300000,'model_actions':0,'gpu_actions':0,'network_actions':0,'content_hashes':0}:
        raise ValueError('unrecognized finite limits')
    return m
def preflight(plan_path,manifest_path):
    plan=readj(plan_path)
    if plan.get('status')!='PREPARED_NOT_RESERVED' or not plan.get('run_id') or not plan.get('candidate_id'):
        raise ValueError('plan must identify a fresh unreserved run/candidate')
    validate_manifest(manifest_path,plan,Path(__file__))
    if plan.get('output_path') and Path(plan['output_path']).exists(): raise ValueError('output path already exists')
    return {'status':'NO_MEDIA_PREFLIGHT_PASS','script_profile':PROFILE,'run_id':plan['run_id'],
      'candidate_id':plan['candidate_id'],'manifest_sha256':plan['input_manifest_sha256'],
      'files':plan['input_file_count'],'input_bytes_upper_bound':plan['input_file_size_upper_bound'],
      'media_files_opened':0,'models':0,'gpu':0,'network':0}
def verify_child(child_path,manifest_path):
    child=readj(child_path)
    if child.get('script_profile')!=PROFILE or child.get('stage_id')!='V0-S3': raise ValueError('child profile/stage')
    if child.get('authorization_id')!='AUTH-PROGRAM-V1-COMPLETE-03': raise ValueError('parent authorization')
    if child.get('script_sha256')!=digest(__file__) or child.get('manifest_sha256')!=digest(manifest_path): raise ValueError('child source binding')
    if child.get('plan_sha256')!=digest(ROOT/child['plan_path']): raise ValueError('plan binding')
    plan=readj(ROOT/child['plan_path'])
    if plan.get('run_id')!=child.get('run_id') or plan.get('candidate_id')!=child.get('candidate_id'):
        raise ValueError('fresh child/plan identity mismatch')
    validate_manifest(manifest_path,plan,Path(__file__))
    import importlib.util
    spec=importlib.util.spec_from_file_location('local_program_authority',AUTH_TOOL)
    auth=importlib.util.module_from_spec(spec);spec.loader.exec_module(auth)
    active=auth.approved()
    if active.get('authorization_id')!='AUTH-PROGRAM-V1-COMPLETE-03': raise ValueError('parent grant inactive')
    if child.get('program_sha256')!=digest(ROOT/'reports/authorization-program-v1-complete-03.approval.json'):
        raise ValueError('approval drift')
    if any(child.get(k)!=0 for k in ('model_actions','provider_calls','api_starts','ollama_starts','comfy_starts','gpu_actions','network_actions')):
        raise ValueError('non-CPU child scope refused')
    with sqlite3.connect(child['budget_ledger']) as db:
        row=db.execute('SELECT active,expires,child_path,child_hash FROM children WHERE run=?',(child['run_id'],)).fetchone()
    if not row or row[0]!=1 or row[1]<=time.time() or row[2]!=str(Path(child_path).resolve()) or row[3]!=digest(child_path):
        raise ValueError('child is not actively reserved and bound')
    return child,plan
def field_urls(value,key_path=()):
    if isinstance(value,dict):
        for k,v in value.items():
            token=re.sub(r'[^a-z0-9_]+','',str(k).lower())[:64]
            yield from field_urls(v,key_path+(token,))
    elif isinstance(value,(list,tuple)):
        for v in value: yield from field_urls(v,key_path)
    elif isinstance(value,bytes):
        try: yield from field_urls(value.decode('utf-8','strict'),key_path)
        except UnicodeDecodeError: return
    elif isinstance(value,str):
        for raw in URL_RE.findall(value):
            url=raw.rstrip('.,;:!?)]}')
            if len(url)<=2048:
                leaf=key_path[-1] if key_path else ''
                yield url,('DECLARED_SOURCE_FIELD' if leaf in SOURCE_KEYS else 'OTHER_METADATA_FIELD')
def media_fields(path):
    if path.suffix.lower() in IMAGE_EXTS:
        from PIL import Image
        with Image.open(path) as im:
            values=list(field_urls(im.info))
            try: values.extend(field_urls(dict(im.getexif())))
            except Exception: pass
            return values
    def cap_output(): resource.setrlimit(resource.RLIMIT_FSIZE,(100000,100000))
    with tempfile.TemporaryFile(mode='w+b') as out:
        proc=subprocess.Popen([str(FFPROBE),'-v','error','-show_format','-show_streams','-of','json',str(path)],
          stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.DEVNULL,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'},preexec_fn=cap_output)
        try: proc.wait(timeout=3)
        except subprocess.TimeoutExpired: proc.kill();proc.wait(timeout=1);raise
        out.seek(0,os.SEEK_END)
        if out.tell()>100000 or proc.returncode: raise ValueError('ffprobe bounded failure')
        out.seek(0);return list(field_urls(json.loads(out.read(100001))))
def run(child_path,manifest_path,out_path):
    child,plan=verify_child(child_path,manifest_path); m=readj(manifest_path)
    excluded={x['source_url_exact'] for x in readj(INDEX)['identities']}
    rows=[];errors=0;timeouts=0;processes=0;start=time.monotonic();deadline=start+240
    for item in m['files']:
        if time.monotonic()>=deadline: break
        p=MEDIA_ROOT/Path(item['relative_path'])
        if p.is_symlink() or not p.is_file(): errors+=1;continue
        p=p.resolve(strict=True)
        if not p.is_relative_to(MEDIA_ROOT.resolve()) or PRIVATE_PART in p.parts: errors+=1;continue
        st=p.stat()
        if st.st_size!=item['bytes'] or st.st_mtime_ns!=item['mtime_ns']: errors+=1;continue
        try:
            if p.suffix.lower() in VIDEO_EXTS:
                if processes>=15: raise ValueError('video process bound')
                processes+=1
            hits=media_fields(p)
            rel=Path(item['relative_path']).as_posix()
            for url,classification in hits:
                uh=sha(url.encode('utf-8'))
                rows.append({'relative_path_sha256':sha(rel.encode()),'exact_url_sha256':uh,
                  'holdout_exact_url_match':url in excluded,'field_class':classification})
        except subprocess.TimeoutExpired: timeouts+=1
        except Exception: errors+=1
    data={'schema_version':'lvw.q01.source-field-result/2','run_id':child['run_id'],'candidate_id':child['candidate_id'],
      'status':'COMPLETED_FIELD_CLASSIFICATION','files_processed':len(m['files'])-errors-timeouts,
      'video_processes_started':processes,'metadata_errors':errors,'video_timeouts':timeouts,'url_records':rows,
      'declared_source_field_records':sum(r['field_class']=='DECLARED_SOURCE_FIELD' for r in rows),
      'other_metadata_field_records':sum(r['field_class']=='OTHER_METADATA_FIELD' for r in rows),
      'holdout_exact_url_matches':sum(r['holdout_exact_url_match'] for r in rows),
      'elapsed_seconds':round(time.monotonic()-start,3),'raw_metadata_persisted':False,'prompt_text_persisted':False,
      'pixels_decoded':False,'content_hashes_computed':False,'model_actions':0,'gpu_actions':0,'network_actions':0,
      'q01_eligibility_claim':False}
    writej(out_path,data)
def main(args):
    if len(args)==3 and args[0]=='--preflight':
        print(json.dumps(preflight(args[1],args[2]),sort_keys=True));return
    if len(args)==4 and args[0]=='--run':
        run(args[1],args[2],args[3]);return
    raise SystemExit('usage: --preflight PLAN MANIFEST | --run CHILD MANIFEST OUTPUT')
if __name__=='__main__': main(sys.argv[1:])

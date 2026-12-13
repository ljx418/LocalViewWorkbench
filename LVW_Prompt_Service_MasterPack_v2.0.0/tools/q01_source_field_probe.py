#!/usr/bin/env python3
"""One-shot field-aware follow-up for URL-bearing Q01 media metadata.

Outputs only URL hashes, hashed relative paths, and sanitized field classes.
It never decodes pixels, persists raw metadata, hashes media content, or uses a
network/model/GPU. A fresh finite child binds this script and exact inputs.
"""
from __future__ import annotations
import hashlib,json,os,re,resource,subprocess,sys,tempfile,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MEDIA_ROOT=Path('/mnt/c/workSpace/VideoWorkLine/testSource').resolve(strict=True)
PRIVATE_PART='私人图片-单人多视角图'
INDEX=ROOT/'reports/r0-route-reconciliation-01/q01-blind-preparation-correction-02/holdout-source-url-exclusion-index-01.json'
FFPROBE=Path('/usr/bin/ffprobe').resolve(strict=True)
URL_RE=re.compile(r'https?://[^\s\"\'<>\\]+',re.I)
IMAGE_EXTS={'.jpg','.jpeg','.png','.webp'}
VIDEO_EXTS={'.mp4','.mov','.mkv','.avi','.webm','.m4v'}
SOURCE_KEYS={'source_url','sourceurl','original_url','originalurl','origin_url','originurl','source_uri','sourceuri','original_source_url','source','origin'}
WALL_LIMIT=180
VIDEO_LIMIT=3
OUTPUT_LIMIT=300000

def sha(b): return hashlib.sha256(b).hexdigest()
def jread(p): return json.loads(Path(p).read_text(encoding='utf-8'))
def safe_file(p):
    if p.is_symlink() or not p.is_file(): raise ValueError('symlink or non-file refused')
    p=p.resolve(strict=True)
    if not p.is_relative_to(MEDIA_ROOT) or PRIVATE_PART in p.parts: raise ValueError('path outside authorized scope')
    return p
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
def image_fields(p):
    from PIL import Image
    with Image.open(p) as im:
        vals=list(field_urls(im.info))
        try: vals.extend(field_urls(dict(im.getexif())))
        except Exception: pass
        return vals
def video_fields(p,deadline):
    remain=max(.1,min(VIDEO_LIMIT,deadline-time.monotonic()))
    def cap_output(): resource.setrlimit(resource.RLIMIT_FSIZE,(100000,100000))
    with tempfile.TemporaryFile(mode='w+b') as out:
        proc=subprocess.Popen([str(FFPROBE),'-v','error','-show_format','-show_streams','-of','json',str(p)],
            stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.DEVNULL,
            env={'PATH':'/usr/bin:/bin','LC_ALL':'C'},preexec_fn=cap_output)
        try: proc.wait(timeout=remain)
        except subprocess.TimeoutExpired:
            proc.kill();proc.wait(timeout=1);raise
        out.seek(0,os.SEEK_END)
        if out.tell()>100000 or proc.returncode!=0: raise ValueError('bounded ffprobe failed')
        out.seek(0); data=out.read(100001)
    return list(field_urls(json.loads(data)))
def main(child_path,manifest_path,out_path):
    child=jread(child_path); manifest=jread(manifest_path)
    if child.get('run_id')!='S3-Q01-SOURCE-FIELD-02' or child.get('stage_id')!='V0-S3': raise ValueError('child identity')
    if child.get('manifest_sha256')!=sha(Path(manifest_path).read_bytes()): raise ValueError('manifest drift')
    if child.get('script_sha256')!=sha(Path(__file__).read_bytes()): raise ValueError('script drift')
    if manifest.get('root')!=str(MEDIA_ROOT) or manifest.get('private_subtree_excluded') is not True: raise ValueError('manifest scope')
    files=manifest.get('files',[])
    if len(files)>25 or sum(x['bytes'] for x in files)>300000000: raise ValueError('input bound')
    excluded={x['source_url_exact'] for x in jread(INDEX)['identities']}
    records=[]; errors=0;timeouts=0; process=0; started=time.monotonic(); deadline=started+WALL_LIMIT
    for row in files:
        if time.monotonic()>=deadline: break
        rel=Path(row['relative_path']); p=safe_file(MEDIA_ROOT/rel); st=p.stat()
        if st.st_size!=row['bytes'] or st.st_mtime_ns!=row['mtime_ns']:
            errors+=1; continue
        try:
            if p.suffix.lower() in IMAGE_EXTS: hits=image_fields(p)
            elif p.suffix.lower() in VIDEO_EXTS:
                process+=1; hits=video_fields(p,deadline)
            else: continue
            path_hash=sha(rel.as_posix().encode())
            for url,field_class in hits:
                uh=sha(url.encode())
                records.append({'relative_path_sha256':path_hash,'exact_url_sha256':uh,
                    'holdout_exact_url_match':url in excluded,'field_class':field_class})
        except subprocess.TimeoutExpired: timeouts+=1
        except Exception: errors+=1
        if len(json.dumps(records,separators=(',',':')).encode())>OUTPUT_LIMIT: raise ValueError('output bound')
    payload={'schema_version':'lvw.q01.source-field-probe/1','run_id':child['run_id'],
        'status':'COMPLETED_FIELD_CLASSIFICATION','planned_files':len(files),'files_processed':len(files)-errors-timeouts,
        'video_processes_started':process,'metadata_errors':errors,'video_timeouts':timeouts,
        'url_records':records,'declared_source_field_records':sum(x['field_class']=='DECLARED_SOURCE_FIELD' for x in records),
        'other_metadata_field_records':sum(x['field_class']=='OTHER_METADATA_FIELD' for x in records),
        'holdout_exact_url_matches':sum(x['holdout_exact_url_match'] for x in records),
        'raw_metadata_persisted':False,'prompt_text_persisted':False,'pixels_decoded':False,
        'content_hashes_computed':False,'model_calls':0,'gpu_calls':0,'network_calls':0,
        'q01_eligibility_claim':False,'elapsed_seconds':round(time.monotonic()-started,3)}
    data=(json.dumps(payload,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    if len(data)>OUTPUT_LIMIT: raise ValueError('output bound')
    Path(out_path).parent.mkdir(parents=True,exist_ok=True)
    with Path(out_path).open('xb') as f: f.write(data);f.flush();os.fsync(f.fileno())
if __name__=='__main__':
    if len(sys.argv)!=4: raise SystemExit('usage: q01_source_field_probe.py CHILD MANIFEST OUTPUT')
    main(*sys.argv[1:])

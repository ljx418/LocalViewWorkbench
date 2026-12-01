from __future__ import annotations
import asyncio
import pytest
from pathlib import Path
import subprocess
import sys
import os
import httpx
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.models import AnalyzeRequest
from test_api import FakeProvider, FakeRuntime, upload
from test_contract import validate_response
ROOT=Path(__file__).resolve().parents[2]
FIXTURES=ROOT/'reports/v0-s2/fixture-preparation-02/fixtures'
class VideoProvider(FakeProvider):
    async def analyze_video(self, decoded, **options):
        self.decoded=decoded
        await super().analyze(None, **options)
        import json
        from app.video_appearance import parse_appearance
        content={'frame_appearances':[{'frame_id':i+1,'description_zh':'CPU合成夹具外观','description_en':'CPU synthetic fixture appearance'} for i in range(len(decoded.frames))],
            'prompt_zh':'CPU合成夹具汇总','prompt':'CPU synthetic fixture summary','negative':'blur',
            'tags':['fixture'],'unknowns':['CPU fixture, not a real model quality result']}
        envelope={'done':True,'done_reason':'stop','message':{'content':json.dumps(content)}}
        return json.dumps(envelope),parse_appearance(envelope,mode=options['mode'],frame_times=[v['time_seconds'] for v in decoded.manifest])
def client(tmp_path, provider=None):
    return TestClient(create_app(Settings.local(data_root=tmp_path),provider=provider or VideoProvider(),runtime=FakeRuntime()))
def test_video_public_upload_analyze_contract_and_real_pts(tmp_path):
    provider=VideoProvider();c=client(tmp_path,provider)
    u=upload(c,(FIXTURES/'vfr.mp4').read_bytes(),name='scene.mp4')
    assert u.status_code==201,u.text
    validate_response('/api/v1/media','post','201',u.json())
    media=u.json()['data'];assert media['kind']=='video' and media['duration_seconds']==8
    submit=c.post('/api/v1/jobs/analyze',headers={'Idempotency-Key':'video'},json={'media_ref_id':media['id'],'shot_id':None,'mode':'realistic','config_profile':'local-default'})
    job=c.get('/api/v1/jobs/'+submit.json()['data']['id']).json()['data'];assert job['status']=='succeeded'
    run=c.get('/api/v1/model-runs/'+job['result_ref']).json();validate_response('/api/v1/model-runs/{id}','get','200',run)
    value=run['data'];assert value['input_sha256']==media['sha256'] and len(value['frames'])==4
    assert [x['source_pts'] for x in value['frames']]==[14336,38912,63488,87040]
    assert provider.calls==1 and list((tmp_path/'video-temp').iterdir())==[]
def test_video_public_rejections_happen_before_model_and_leave_no_files(tmp_path):
    provider=VideoProvider();c=client(tmp_path,provider)
    for i,name in enumerate(['over-duration.mp4','fake-extension.mp4','corrupt.mp4','truncated.mov']):
        response=upload(c,(FIXTURES/name).read_bytes(),key=str(i),name=name)
        assert response.status_code==422,(name,response.text)
    assert provider.calls==0 and list((tmp_path/'media').iterdir())==[] and list((tmp_path/'video-temp').iterdir())==[]
def test_capabilities_and_same_origin_control(tmp_path):
    c=client(tmp_path);assert c.get('/api/v1/capabilities').json()['data']['media']==['image','video']
    assert c.post('/api/v1/runtime/ollama/start',headers={'Origin':'http://evil.example','X-LVW-Control':'local-ui'}).status_code==403
    assert c.post('/api/v1/jobs/missing/cancel',headers={'Idempotency-Key':'c'}).status_code==403
    assert c.post('/api/v1/jobs/missing/cancel',headers={'Idempotency-Key':'c','X-LVW-Control':'local-ui'}).status_code==404

def test_decoder_has_no_comfy_torch_numpy_import():
    r=subprocess.run([sys.executable,'-B','-c',"import app.video_kernel,sys; assert not {'server','folder_paths','torch','numpy'} & set(sys.modules)"],env={**os.environ,'PYTHONPATH':str(ROOT/'lvw/backend')},capture_output=True)
    assert r.returncode==0,r.stderr.decode()

def test_queued_cancel_is_idempotent_and_never_calls_provider(tmp_path,png_bytes):
    async def scenario():
        p=VideoProvider();app=create_app(Settings.local(data_root=tmp_path),provider=p,runtime=FakeRuntime())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://127.0.0.1') as c:
            u=await c.post('/api/v1/media',headers={'Idempotency-Key':'u'},files={'file':('a.png',png_bytes,'image/png')})
            service=app.state.analysis;body=AnalyzeRequest(media_ref_id=u.json()['data']['id'],shot_id=None,mode='realistic',config_profile='local-default');j=service.submit(body,'queued')
            for i in range(2):
                r=await c.post(f'/api/v1/jobs/{j.id}/cancel',headers={'Idempotency-Key':'c','X-LVW-Control':'local-ui'});validate_response('/api/v1/jobs/{id}/cancel','post','200',r.json());assert r.json()['data']['cancel_epoch']==1
            await service.run(j.id,body);assert service.get_job(j.id).status=='cancelled' and p.calls==0
    asyncio.run(scenario())

def test_cancel_during_provider_rejects_success_after_cancel(tmp_path,png_bytes,monkeypatch):
    async def fixed_snapshot():return {"gpu_used_mib":1000,"available_ram_mib":10000}
    monkeypatch.setattr("app.resources.snapshot",fixed_snapshot)
    class Delayed(VideoProvider):
        def __init__(self):super().__init__();self.started=asyncio.Event();self.released=False
        async def acquire(self,_):pass
        async def release(self,_):self.released=True;return True
        def _record(self,*_,**__):pass
        async def analyze(self,*args,**kwargs):
            self.started.set()
            try:await asyncio.sleep(20)
            except asyncio.CancelledError:pass
            return await super().analyze(*args,**kwargs)
    async def scenario():
        p=Delayed();app=create_app(Settings.local(data_root=tmp_path),provider=p,runtime=FakeRuntime())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://127.0.0.1') as c:
            u=await c.post('/api/v1/media',headers={'Idempotency-Key':'u'},files={'file':('a.png',png_bytes,'image/png')})
            submit=asyncio.create_task(c.post('/api/v1/jobs/analyze',headers={'Idempotency-Key':'a'},json={'media_ref_id':u.json()['data']['id'],'shot_id':None,'mode':'realistic','config_profile':'local-default'}))
            await p.started.wait();id=next(iter(app.state.analysis.jobs));r=await c.post(f'/api/v1/jobs/{id}/cancel',headers={'Idempotency-Key':'c','X-LVW-Control':'local-ui'});assert r.json()['data']['status']=='cancelling'
            await submit;j=(await c.get('/api/v1/jobs/'+id)).json()['data'];assert j['status']=='cancelled' and j['result_ref'] is None and p.released;assert app.state.analysis.runs=={}
    asyncio.run(scenario())

def test_unproven_release_is_unknown_not_success(tmp_path,png_bytes,monkeypatch):
    async def fixed_snapshot():return {"gpu_used_mib":1000,"available_ram_mib":10000}
    monkeypatch.setattr("app.resources.snapshot",fixed_snapshot)
    class Unreleased(VideoProvider):
        async def acquire(self,_):pass
        async def release(self,_):return False
        def _record(self,*_,**__):pass
    c=client(tmp_path,Unreleased());m=upload(c,png_bytes).json()['data'];s=c.post('/api/v1/jobs/analyze',headers={'Idempotency-Key':'a'},json={'media_ref_id':m['id'],'shot_id':None,'mode':'realistic','config_profile':'local-default'})
    j=c.get('/api/v1/jobs/'+s.json()['data']['id']).json()['data'];assert j['status']=='failed' and j['resource_state']=='unknown' and j['error_code']=='RESOURCE_RELEASE_PENDING'
    if j['result_ref']:assert c.get('/api/v1/model-runs/'+j['result_ref']).json()['data']['parsed_spec'] is None

def test_streamed_http_body_cap_catches_missing_or_false_content_length(tmp_path,monkeypatch):
    monkeypatch.setattr('app.main.MAX_UPLOAD_REQUEST_BYTES',1024)
    async def scenario():
        app=create_app(Settings.local(data_root=tmp_path),provider=VideoProvider(),runtime=FakeRuntime())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://127.0.0.1') as c:
            async def body():
                prefix=b'--abc\r\nContent-Disposition: form-data; name="file"; filename="x.mp4"\r\nContent-Type: video/mp4\r\n\r\n'
                yield prefix+b'x'*(1024-len(prefix))
                yield b'x\r\n--abc--\r\n'
            r=await c.post('/api/v1/media',headers={'Idempotency-Key':'x','Content-Type':'multipart/form-data; boundary=abc','Content-Length':'999'},content=body())
            assert r.status_code==422 and r.json()['error']['code']=='MEDIA_LIMIT_EXCEEDED'
            assert list((tmp_path/'media').iterdir())==[]
    asyncio.run(scenario())

def test_total_analysis_deadline_covers_acquisition_before_any_inference(tmp_path,png_bytes,monkeypatch):
    monkeypatch.setattr('app.service.ANALYSIS_SECONDS',.02)
    class SlowAcquire(VideoProvider):
        async def acquire(self,_):await asyncio.sleep(20)
    c=client(tmp_path,SlowAcquire());m=upload(c,png_bytes).json()['data'];s=c.post('/api/v1/jobs/analyze',headers={'Idempotency-Key':'deadline'},json={'media_ref_id':m['id'],'shot_id':None,'mode':'realistic','config_profile':'local-default'})
    j=c.get('/api/v1/jobs/'+s.json()['data']['id']).json()['data']
    assert j['status']=='failed' and j['error_code']=='MODEL_TIMEOUT' and j['result_ref'] is None


def test_preparing_cancel_waits_decoder_cleanup_before_terminal(tmp_path, monkeypatch):
    """Real service/public cancel, controlled decoder barrier; never runs GPU/model."""
    import threading
    from app.errors import AppError
    entered=threading.Event();cleaned=threading.Event()
    async def fixed_snapshot():return {'gpu_used_mib':1000,'available_ram_mib':10000}
    monkeypatch.setattr('app.resources.snapshot',fixed_snapshot)
    class LeaseProvider(VideoProvider):
        async def acquire(self,_):pass
        async def release(self,_):return cleaned.is_set()
        def _record(self,*_,**__):pass
    async def scenario():
        p=LeaseProvider();app=create_app(Settings.local(data_root=tmp_path),provider=p,runtime=FakeRuntime())
        marker=tmp_path/'decoder-owned.tmp'
        def blocked_decode(path,cancel):
            marker.write_text('owned-test-only');entered.set()
            try:
                assert cancel.wait(5),'cancel did not reach decoder'
                raise AppError('JOB_CANCELLED','decoder cancelled')
            finally:marker.unlink();cleaned.set()
        monkeypatch.setattr(app.state.analysis.media.video,'decode',blocked_decode)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://127.0.0.1') as c:
            u=await c.post('/api/v1/media',headers={'Idempotency-Key':'u'},files={'file':('scene.mov',(FIXTURES/'tracking.mov').read_bytes(),'video/quicktime')})
            assert u.status_code==201
            submit=asyncio.create_task(c.post('/api/v1/jobs/analyze',headers={'Idempotency-Key':'a'},json={'media_ref_id':u.json()['data']['id'],'shot_id':None,'mode':'realistic','config_profile':'local-default'}))
            assert await asyncio.to_thread(entered.wait,5)
            job=next(iter(app.state.analysis.jobs.values()));assert job.status=='preparing'
            cancel=await c.post('/api/v1/jobs/'+job.id+'/cancel',headers={'Idempotency-Key':'c','X-LVW-Control':'local-ui'})
            assert cancel.status_code==200
            await submit
            terminal=(await c.get('/api/v1/jobs/'+job.id)).json()['data']
            assert terminal['status']=='cancelled' and terminal['resource_state']=='released'
            assert terminal['result_ref'] is None and p.calls==0 and not app.state.analysis.runs
            assert cleaned.is_set() and not marker.exists()
    asyncio.run(scenario())


@pytest.mark.parametrize('failure_kind',['none','model_extra_motion','composition_policy'])
def test_production_public_owner_composes_true_measurements_without_rewriting_raw(tmp_path,monkeypatch,failure_kind):
    import json,hashlib
    from app.provider import OllamaProvider,VIDEO_APPEARANCE_TEMPLATE_SHA256
    from test_video_appearance import appearance_envelope
    from app.models import AnalyzeRequest
    envelope=appearance_envelope()
    if failure_kind=='composition_policy':
        from app.video_temporal import measure_video_evidence
        def invalid_policy(images,cancel):
            value=measure_video_evidence(images,cancel);value['policy_version']='invalid-test-only';return value
        monkeypatch.setattr('app.service.measure_video_evidence',invalid_policy)
    if failure_kind=='model_extra_motion':
        body=json.loads(envelope['message']['content']);body['camera_motion']='none'
        envelope['message']['content']=json.dumps(body)
    wire=json.dumps(envelope,ensure_ascii=False,indent=2);real=httpx.AsyncClient;sent=[]
    async def handler(request):
        if request.url.path=='/api/tags':return httpx.Response(200,json={'models':[{'name':'gemma4:26b'}]})
        if request.url.path=='/api/ps':return httpx.Response(200,json={'models':[]})
        if request.url.path=='/api/generate':return httpx.Response(200,json={'done':True})
        assert request.url.path=='/api/chat';sent.append(json.loads(request.content));return httpx.Response(200,text=wire)
    monkeypatch.setattr('app.provider.httpx.AsyncClient',lambda **kw:real(**kw,transport=httpx.MockTransport(handler)))
    async def telemetry():return {'gpu_used_mib':1000,'gpu_free_mib':23000,'gpu_total_mib':24564,'available_ram_mib':10000}
    monkeypatch.setattr('app.resources.snapshot',telemetry)
    ledger=tmp_path/'provider.jsonl';provider=OllamaProvider('http://127.0.0.1:11434/api/chat','gemma4:26b',30,ledger_path=ledger)
    app=create_app(Settings.local(data_root=tmp_path),provider=provider,runtime=FakeRuntime())
    with TestClient(app) as c:
        response=upload(c,(FIXTURES/'tracking.mov').read_bytes(),name='tracking.mov');media=response.json()['data']
        body={'media_ref_id':media['id'],'shot_id':None,'mode':'realistic','config_profile':'local-default'}
        submitted=c.post('/api/v1/jobs/analyze',headers={'Idempotency-Key':'actual-owner'},json=body)
        job=c.get('/api/v1/jobs/'+submitted.json()['data']['id']).json()['data']
        run=c.get('/api/v1/model-runs/'+job['result_ref']).json()['data']
        assert run['raw_response']==wire and run['template_sha256']==VIDEO_APPEARANCE_TEMPLATE_SHA256
        assert len(sent)==1 and len(sent[0]['messages'][-1]['images'])==4 and len(run['frames'])==4
        expected={**AnalyzeRequest(**body).model_dump(),'video_num_ctx':4096}
        assert run['config_sha256']==hashlib.sha256(json.dumps(expected,sort_keys=True).encode()).hexdigest()
        if failure_kind!='none':
            assert job['status']=='failed' and job['error_code']=='PARSE_PARTIAL' and run['parsed_spec'] is None
        else:
            assert job['status']=='succeeded' and job['resource_state']=='released'
            assert '横向相对' in run['parsed_spec']['text_zh']
            assert 'lateral relative changes' in run['parsed_spec']['text_en']
            assert run['parsed_spec']['template_version']=='1.8.0'
        rows=[json.loads(line) for line in ledger.read_text().splitlines()]
        evidence=next(row for row in rows if row['event']=='temporal_evidence_prepared')['evidence']
        assert evidence['source_frame_sha256']==[frame['sha256'] for frame in run['frames']]
        assert len(evidence['pixel_pairs'])==len(evidence['alignment_pairs'])==3
        assert list((tmp_path/'video-temp').iterdir())==[]

#!/usr/bin/env python3
"""Validate the approved workflow/roadmap overlay, never product readiness."""
from pathlib import Path
import argparse
import copy
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
SPEC='.agent-governance/workflows/delivery-efficiency.spec.json'
PLAN='plans/v1-execution-roadmap.json'


def validate(spec,plan):
    errors=[]
    def need(ok,code):
        if not ok:errors.append(code)
    need(spec.get('status')=='ACTIVE_APPROVED','SPEC_NOT_APPROVED')
    need(spec.get('coordinate_authority')=='plans/execution-control.json','SECOND_AUTHORITY')
    roles=spec.get('roles',{})
    takeover=spec.get('v1_codex_implementation_override',{})
    codex_route=(takeover.get('status')=='ACTIVE'
                 and takeover.get('target_version')=='V1'
                 and takeover.get('authority')=='reports/authorization-codex-v1-implementation-01.approval.json'
                 and takeover.get('root_direct_implementation_allowed') is True
                 and takeover.get('independent_session_required') is True
                 and takeover.get('runtime_budget_reset') is False)
    expected_implementer='Codex terminal' if codex_route else 'visible ClaudeCode'
    need(roles.get('architect_and_gate')=='Codex' and roles.get('implementation')==expected_implementer,'ROLE_DRIFT')
    if roles.get('implementation')=='Codex terminal':
        need(plan.get('implementation_owner')=='Codex terminal','PLAN_IMPLEMENTATION_OWNER_DRIFT')
    need(roles.get('independent_review')!=roles.get('implementation') and 'isolated' in roles.get('independent_review',''),'SELF_REVIEW')
    limits=spec.get('limits',{})
    need(limits.get('agents_per_workspace')==1 and limits.get('agents_per_project')==3 and limits.get('one_product_stage') is True,'WIP_DRIFT')
    need(spec.get('formal_pins')=={'component_nodes':189,'v1_cases':29,'stage_dag_unchanged':True,'human_signatures_retained':True,'budget_reset':False},'FORMAL_GATE_DRIFT')
    need(spec.get('quota429','').startswith('STOP immediately'),'429_RULE_MISSING')
    failfast=spec.get('claude_cli_fail_fast',{})
    need(failfast.get('environment')=={'CLAUDE_CODE_MAX_RETRIES':'0'}
         and failfast.get('requires_fresh_quota_evidence') is True
         and failfast.get('global_configuration_changes') is False
         and failfast.get('automatic_quota_probe') is False,'429_FAIL_FAST_DRIFT')
    need(spec.get('runner_convergence',{}).get('no_general_agent_platform') is True,'PLATFORM_SCOPE_CREEP')
    need(plan.get('formal_stage_dag_unchanged') is True and plan.get('one_active_implementation_stage') is True,'STAGE_DAG_DRIFT')
    seen=set()
    for row in plan.get('order',[]):
        need(row['id'] not in seen,'DUPLICATE_STEP')
        need(set(row.get('depends_on',[]))<=seen,'DEPENDENCY_ORDER')
        seen.add(row['id'])
    need([r['id'] for r in plan.get('order',[])]==['RC-FINAL','R1-PERSIST','M1-A','M1-BC','R2-V1-EXIT','V2','V3'],'ROUTE_DRIFT')
    need(plan['order'][0].get('obligations')==['07-1','07-2','07-3'],'CURRENT_DEFECT_SET_DRIFT')
    mvp=spec.get('personal_mvp_delivery',{})
    need(mvp.get('status')=='ACTIVE_APPROVED_POLICY_NOT_PRODUCT_PASS'
         and mvp.get('formal_obligations_retained') is True,'MVP_FORMAL_EXIT_CONFUSION')
    need(mvp.get('tiers')==['accepted_basic_slice','personal_multishot_mvp','complete_v1'],
         'MVP_TIER_DRIFT')
    experience=mvp.get('first_experience',{})
    need(experience.get('max_shots')==3 and experience.get('formal_denominator_replacement') is False,
         'MVP_SAMPLE_REPLACES_FORMAL_SET')
    dependencies=mvp.get('dependency_split',{})
    need(dependencies.get('critical_dependencies_may_be_deferred') is False
         and dependencies.get('implicit_stage_activation') is False
         and dependencies.get('existing_packet_changes_require_exact_refreeze_and_gate_decision') is True,
         'MVP_DEPENDENCY_BYPASS')
    selfcheck=mvp.get('implementer_selfcheck',{})
    need(selfcheck.get('existing_source_only_auto_upgrade') is False
         and selfcheck.get('ack_allows_arbitrary_commands_or_candidates') is False
         and set(selfcheck.get('requires',[]))=={
             'existing_runner_and_guard','candidate_identity_and_bytes','exact_nodes_commands',
             'isolated_outputs_and_scratch_db','finite_time_process_budget','expiry_and_cleanup','root_ack'},
         'MVP_SELFCHECK_UNBOUNDED')
    verification=mvp.get('verification',{})
    need(verification.get('actual_public_success_path_first') is True
         and verification.get('critical_negative_paths') is True
         and verification.get('helper_only_sufficient') is False
         and verification.get('per_commit_full_gpu_or_independent_checkpoint') is False
         and mvp.get('new_harness_as_prerequisite') is False,'MVP_FEEDBACK_LOOP_DRIFT')
    pause=mvp.get('pause',{})
    need(pause.get('resume_from_docs_approval') is False and pause.get('quota_probe') is False
         and pause.get('wait_for_user_restored_notice') is True,'MVP_PAUSE_BYPASS')
    overlay=plan.get('personal_mvp_overlay',{})
    need(overlay.get('change_id')==mvp.get('change_id')
         and overlay.get('policy')==SPEC+'#personal_mvp_delivery','MVP_PLAN_POLICY_MISMATCH')
    milestones=overlay.get('milestones',[])
    need([r.get('id') for r in milestones]==['MVP-0','MVP-1','MVP-2','MVP-3','MVP-4']
         and all(r.get('state')=='NOT_RUN' for r in milestones)
         and overlay.get('status')=='PLANNED_NOT_RUN','MVP_PLAN_FAKE_PROGRESS')
    forecast=mvp.get('forecast',{})
    need(forecast.get('kind')=='ROUGH_ESTIMATE_NOT_CALENDAR_COMMITMENT'
         and set(forecast.get('T0_requires',[]))=={
             'user_quota_restored_notice','orca_dispatch_usable','recovery_admission'},
         'MVP_FORECAST_UNCONDITIONAL')
    return errors


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--self-test',action='store_true');args=parser.parse_args()
    spec=json.loads((ROOT/SPEC).read_text());plan=json.loads((ROOT/PLAN).read_text());errors=validate(spec,plan)
    approval=json.loads((ROOT/spec['approval']).read_text());base=json.loads((ROOT/'reports/development-refresh-2026-11-20/baseline.json').read_text());control=json.loads((ROOT/'plans/execution-control.json').read_text())
    if approval.get('change_id')!=spec['change_id'] or approval.get('decision')!='APPROVED_BY_USER':errors.append('APPROVAL_MISSING')
    override=spec.get('v1_codex_implementation_override',{})
    if override.get('status')=='ACTIVE':
        role_approval_path=ROOT/override.get('authority','MISSING')
        if not role_approval_path.is_file():errors.append('ROLE_APPROVAL_MISSING')
        else:
            role_approval=json.loads(role_approval_path.read_text())
            if not (role_approval.get('decision')=='APPROVED_BY_USER'
                    and role_approval.get('status')=='ACTIVE'
                    and role_approval.get('target_version')=='V1'
                    and role_approval.get('root_direct_implementation_allowed') is True
                    and role_approval.get('candidate_independent_reviewer_must_be_different_session') is True
                    and role_approval.get('runtime_attempts_and_parent_budget_reset') is False):
                errors.append('ROLE_APPROVAL_INVALID')
    mvp=spec.get('personal_mvp_delivery',{})
    mvp_approval_path=ROOT/mvp.get('approval','MISSING')
    if not mvp_approval_path.is_file():errors.append('MVP_APPROVAL_MISSING')
    else:
        mvp_approval=json.loads(mvp_approval_path.read_text())
        if (mvp_approval.get('change_id')!=mvp.get('change_id')
                or mvp_approval.get('decision')!='APPROVED_BY_USER'
                or mvp_approval.get('existing_pause_retained') is not True):errors.append('MVP_APPROVAL_INVALID')
    if not (ROOT/mvp.get('adr','MISSING')).is_file():errors.append('MVP_ADR_MISSING')
    for path,digest in base['immutable_pins'].items():
        if hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=digest:errors.append('IMMUTABLE_PIN:'+path)
    if control['development_outline']!=base['development_outline']:errors.append('PROGRESS_INFLATED')
    if control['coordinate']['stage_id']!=base['coordinate']['stage_id']:errors.append('STAGE_SWITCH')
    packet=json.loads((ROOT/plan['order'][0]['packet']).read_text())
    if [r['id'] for r in packet['fault_matrix']]!=['07-1','07-2','07-3'] or packet['status']!='DOC_READY_NOT_EXECUTED':errors.append('PACKET_DRIFT')
    for path in [spec['approval'],plan['extends'],plan['workflow_spec'],'docs/37_DELIVERY_EFFICIENCY_SPEC.md','docs/38_EXECUTION_PLAN_REFRESH.md','plans/packets/rc-review07/next-goal.md']:
        if not (ROOT/path).is_file():errors.append('REFERENCE_MISSING:'+path)
    negative=0
    if args.self_test:
        probes=[]
        def bad_spec(key,value):
            item=copy.deepcopy(spec);item[key]=value;probes.append((item,plan))
        bad_spec('coordinate_authority','second-control.json')
        bad_spec('formal_pins',{**spec['formal_pins'],'v1_cases':28})
        bad_spec('roles',{**spec['roles'],'independent_review':spec['roles']['implementation']})
        if spec.get('v1_codex_implementation_override',{}).get('status')=='ACTIVE':
            for key,value in [('authority','missing-approval.json'),('target_version','V3'),
                              ('independent_session_required',False),('runtime_budget_reset',True)]:
                bad_spec('v1_codex_implementation_override',
                         {**spec['v1_codex_implementation_override'],key:value})
        bad_spec('limits',{**spec['limits'],'agents_per_project':4})
        bad_spec('quota429','retry silently')
        bad_spec('claude_cli_fail_fast',{**spec['claude_cli_fail_fast'],'environment':{'CLAUDE_CODE_MAX_RETRIES':'1'}})
        bad_spec('claude_cli_fail_fast',{**spec['claude_cli_fail_fast'],'automatic_quota_probe':True})
        def bad_mvp(section,key,value):
            item=copy.deepcopy(spec)
            item['personal_mvp_delivery'][section][key]=value
            probes.append((item,plan))
        bad_mvp('first_experience','formal_denominator_replacement',True)
        bad_mvp('dependency_split','critical_dependencies_may_be_deferred',True)
        bad_mvp('dependency_split','implicit_stage_activation',True)
        bad_mvp('implementer_selfcheck','existing_source_only_auto_upgrade',True)
        bad_mvp('implementer_selfcheck','requires',['exact_nodes_commands'])
        bad_mvp('implementer_selfcheck','ack_allows_arbitrary_commands_or_candidates',True)
        bad_mvp('verification','helper_only_sufficient',True)
        bad_mvp('verification','actual_public_success_path_first',False)
        bad_mvp('verification','per_commit_full_gpu_or_independent_checkpoint',True)
        bad_mvp('pause','resume_from_docs_approval',True)
        bad_mvp('pause','quota_probe',True)
        bad_mvp('forecast','T0_requires',[])
        invalid=copy.deepcopy(plan);invalid['personal_mvp_overlay']['milestones'][0]['state']='PASS';probes.append((spec,invalid))
        invalid=copy.deepcopy(plan);invalid['personal_mvp_overlay']['change_id']='other';probes.append((spec,invalid))
        invalid=copy.deepcopy(plan);invalid['order'][0]['depends_on']=['V3'];probes.append((spec,invalid))
        invalid=copy.deepcopy(plan);invalid['order'][0]['obligations']=[];probes.append((spec,invalid))
        for index,(a,b) in enumerate(probes):
            negative+=1
            if not validate(a,b):errors.append('NEGATIVE_FALSE_GREEN:'+str(index))
    print(json.dumps({'kind':'WORKFLOW_AND_PLAN_ONLY_NOT_PRODUCT_ACCEPTANCE','errors':errors,'negative_cases':negative,'model_or_runtime_executed':False},ensure_ascii=False,indent=2))
    return int(bool(errors))

if __name__=='__main__':raise SystemExit(main())

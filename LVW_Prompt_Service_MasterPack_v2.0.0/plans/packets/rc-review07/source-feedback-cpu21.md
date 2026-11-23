# CPU21唯一剩余项：一致命名未证明的根证据

原Task task_8a1f96ceb8f3 / dispatch ctx_fe422181d8b5 / Run run_f2cd2a2d7fcd、候选dd149002不变。CPU21实际13节点12PASS/1FAIL，155child全reaped/forced0，stderr0。其他12项的目标有真实受控执行，不能拼接为全候选通过。GPU hold保持，不执行任何重负载或探测/回收。

root核对唯一失败及现有两个record_blocking分支：根替换已导致EVIDENCE_INCOMPLETE、retain、未结算，健康体有两次隔离debit且无上游错误；仅稳定拒绝原因未命名。不是放宽root身份比较或增加新产品需求。

本通知只解冻最小源码修改：现有live_harness_next.py的run/finalize两处根证据拒绝记录采用一致谓词——审计行未被真实root_facts_proven证明时必须命名，覆盖root_identity缺失与current/prior不一致。保留既有GENERATION_ROOT_EVIDENCE_MISSING（缺的是证明）；可加原因detail区分missing/mismatch，不把存在但被替换的路径标成物理缺失/已删除。不能改root_facts_proven使其通过、不能伪造root_removed、不能降低retain规则/跳过检查。

允许仅该owner及source-receipt.json/baseline-reproduction.md的准确导航更新；既有root-replacement测试与节点/断言保持，不新增矩阵、不改生产runtime/guard/authority/旧报告。先静态AST/JSON核对、显式提交最小源码与NOT_RUN导航tip，给出两处实际分支位置。仍SOURCE_ONLY，未授pytest/import/repro/collect/build/真实服务/模型/GPU/native/browser/网络/原账动作；首次429/审批拒绝即停。

root随后先封存健康链+root-replacement两项，再一次完整影响回归及集中独审。执行后source冻结等root解冻，不自行修码或重跑。原Task保持开放，status/merge_ready汇报，不提前worker_done；不自签Major关闭/StagePASS/人签，不解除GPU hold。

Placement: this machine (local), original visible ClaudeCode window; user GPU hold remains active.

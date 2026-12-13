# M1-B2 内部持久协议补充（同一实现包）
编码准入继承m1-b-implementation-01；不是新Stage/新预算。只补已计划的最小私有表，旧v2/canonical Job/旧DDL及验收固定分母不改。
- shot_job_detail只携资源/错误/诊断；Job字段通过canonical表及父children实时派生，不另建public Job类型。
- shot_batch_context保存完整request/冻结config/有序计划/服务连接身份和sha，不可变；旧shot_batch_parent/item/seal仍为唯一固定计划，启动join seal并复算。
- shot_execution_intent在磁盘输入写入及网络send前登记图/frames/本轮相对artifact身份；这些身份不可变，仅prompt_id/提交状态/执行状态可协调。attempt_execution在实际send前计费记录，传输失联unknown，不自动重发。
- shot_run_detail补canonical model_run缺少的状态/template/实际history与generation/config元数据，raw仍canonical model_run.raw_text；原始失败也留存。typed evidence/binding/FrameRefs只从服务器实际输入生成。
- 公开SceneBindingPUT body按原overlay仅scene_revision_id/hash，强If-Match为Shot当前etag；null只用于GET表示未绑定。本期没有隐式自动解绑/跨媒体换绑。绑定本身不改人工Prompt head。
- 已绑定Shot的状态ETag加入当前关联，手工更新/append沿同一owner保持该维度，未绑定Shot字节保持旧算法。Workbench仅在内容/head未变、差异可证为合法binding token时允许手工继续保存；其他外部改动仍WORKBENCH_STATE_STALE。新M1run不注入Workbench通用live resolver，避免绕过专用adopt；已有来源快照可继续手工保存/历史恢复。
- 专用adopt复查当前Scene/Shot关联、Job成功且released、attempt token/epoch/lease和取消、run/evidence/config一致。人工锁按现有domain.ts字段白名单同语义保留，user_evidence/creative_intent始终来自人工；不认识旧锁就拒绝。原ModelRun.parsed_spec不改；新canonical Revision及revision_source_binding与兼容Workbench snapshot/head同事务，旧历史不变。
- 固定单GPU/420+30秒、父450*n+90、free19047/used<23552/RAM2048/OOM0不变；持久未知阻断新工作。按既有guard测试真实事务/旧WB/R1路径、seal、幂等、取消晚到/重启，不将模拟证明模型质量。

# M1-B 双阶段质量候选：先观察，后生成合同响应

编码准入，非真实运行授权、非正式产品Gate0或质量PASS。基准9f071ae2，原集中独审M1/M2继续开放；与M3/M4/m1独审的冻结副本分离。只调整当前Comfy逐镜头私有执行profile和系统模板，不变更公开DTO、模型、实际FrameRef上限、189/29或MS门槛。原run04/run05与预算不改写。

## 单一实现路径

同一图LoadImage1..4→固定9B CLIPLoader10；TextGenerateV2节点20先用同序真实图片及时间记录逐帧观察草稿（最多1024token），经ShowText22记录并转发原字符串，再作为节点30的prompt连线。节点30重看同组真实图片，把该字符串当作未验证用户文本，输出现有MachineShotResponse（最多2048token），由ShowText21记录。强制22成为30的依赖，而非独立旁支，防止最终生成失败时草稿显示节点尚未执行。实际注册元数据须确认ShowText输出STRING且为output_node。ModelRun.raw_response仍为21的原始字符串，完整history保留两份原文。最终节点失败、任一必须原文缺失、格式/引用校验失败一律失败，不把草稿回退成答案，不修复原始JSON。

新profile使用现有config_profile字符串合同中的明确身份`comfy-shot-observe-verify-v1`，旧`comfy-shot-frames-v1`及其模板完整保留，不把旧运行升级或重放。新两阶段模板共用一个有明确分段标记的版本文件，template_sha256取该文件完整字节SHA，覆盖两段指令；generation_config另外记录两段模板hash、参数、阶段/结果节点和profile SHA。保持已有config_hash固定字段及序列化；新profile_id/config_profile和模板产生新身份，旧批次/显式重试不得混用新配置。前端仅新发起任务使用新profile，旧pending请求保留原内容以便只读幂等核对。

最终系统消息包含固定规则、服务器生成的数字帧时间表和已验证mode/content_profile；不将自定义自由文本提升为系统指令。原补充只作为首阶段用户数据；最终草稿仍不可信。镜头视觉语言、空镜、场景和可见状态变化必须保留；不能用全部unknown或删除actions通过原动作质量门槛。不得添加当前开发样本特有的答案或用例关键词。

## 预算、资源与失败协议

每个图最多两个生成动作、一次提交，不自动重试。受控运行的observer须在发送前按实际固定图验证并借记2动作，注明这是保守计费上界，不能仅凭借记声称两节点实际执行成功；同prompt history和原生日志另证真实执行。若第一阶段失败仍保留原history，预算不退回或重置。单子420秒包含两个阶段，释放30秒，父450*n+90、GPU/RAM原数值不变。共享Comfy取消只观察本次已知prompt，不全局中断/清缓存。

两阶段均需真实object_info确认TextGenerateV2的图像槽、system_prompt、参数范围，最终prompt字符串支持现有节点输出连线；不加新节点插件、不改安装目录、不下载。双阶段能力不足则明确拒绝，不静默退回单阶段。真实运行另封存候选/模板/profile/工具/模型/样本/端口/预算/清理子授权，仅一个有界普通开发短片pilot；失败后集中复盘，不逐句滚动试跑。

## 源码范围与检查

允许改shot_workflow.py、shot_jobs.py中阶段原文完整性检查、shot_evidence.py及shot_repository.py的正确模板ID透传、新templates/analysis_shot_observe_verify_zh.txt、新contracts/candidates/m1-shot-execution/observe-verify-profile.json、薄前端ShotAnalysis/types及对应既有测试。旧profile与模板不改。冻结的控制修复候选9f与其独审不修改。CPU先验证真实构图连线、双阶段同图片同序、模板与profile身份、原文缺失/阶段失败拒绝及旧raw不改写；模型/服务/GPU/浏览器/网络0，沿用已有guard与每批240秒预算。

真实出门仍必须合法JSON、可见事实及动作依据、无关键幻觉、显式采纳/编辑/重开/导出、完整清理和隔离独审。本设计只提供实现路径，不预报模型质量达标，也不修改完整V1目标。

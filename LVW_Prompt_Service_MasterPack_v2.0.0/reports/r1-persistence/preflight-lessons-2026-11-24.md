# R1 本批验收准备复盘：先验证执行输入，再消耗运行

本批额外轮次主要来自测试夹具和执行绑定准备错误：check08 的全库修订计数及测试空值类型、合成01缺少parsed_spec、root手工验证01错误绑定11439、root独审03声明36项却只向pytest传入24项。旧失败完整保留；这些事实不自动否定未受影响的产品检查，也不支持把未运行义务记为PASS。

已采取的收敛：夹具先按现有public schema校验，再核对run/job/attempt/media/hash关联；已通过且字节未变的35项后端/32项前端复用；真实保存重开复用既有case/lifecycle、零模型完成；独审只补遗漏12项，不重跑已实际通过24项。没有新增Harness、降低分母/安全门限或要求人类替代机器回归。

后续root ACK发出前必须做纯数据预检：从同一有序节点数组生成声明与argv，核对完全一致、无重复、与义务映射对应；命令端口/入口按当前生产合同而非旧临时值；夹具遵守schema和身份关联；校验candidate/tool/source/build、私有根、预算、清理和一次性身份。预检不导入产品、不启动服务/模型，不形成新Stage PASS。

已发现的包准备错误，由root负责一次汇总并修正输入。缺失项在新有限ACK中补齐；原失败不改写，已通过项不重复，实施者不改生产合同迎合错误夹具。独立审查继续独立裁定真实产品缺陷与证据充分性。

本条是已批准个人MVP流程中“精确命令/分母/绑定”的执行细化，非新增产品门禁或质量豁免。落盘位置：.agent-governance/workflows/delivery-efficiency.spec.json 的personal_mvp_delivery.verification.closeout_management.execution_packet_preflight。

# ADR-20｜R1工作台完整编辑稿与来源的保存重开

日期：2026-11-24。状态：门禁负责人在用户active goal“冻结架构、合同，完成前端保存/关闭/重开及修订保持”范围内接受的兼容增量；代码准入，运行仍逐候选封存。不是新用户质量/成本/发布批准。

问题：现有Draft六字段不能全部映射到canonical PromptSpec；原RevisionCreate禁止额外source_run_id，PP包有意拒绝未绑定model_adopted。仅接后端PP接口会丢失独立图像/视频输出，或把模型稿伪标human。仅用localStorage也无法支持新浏览器上下文和服务重启后的恢复。

决定：同R1增设版本化workbench路由/DTO及三张私有feature表，复用现有SQLite/Repository/Shot/Revision事务owner。保留全部六字段、完整规范、不可变历史和服务端验证的历史ModelRun/terminal Job capture。仅保存用户实际选中的来源，不提前建设R2任务恢复。canonical Job/Shot/Revision/PromptSpec字段/枚举/旧接口不变；兼容overlay及DDL在contracts/candidates/r1-workbench-save，实施前root冻结为本goal增量。

完整编辑payload有独立hash及ETag，不把编译输出当观察，不挤入unknowns。来源由服务端成功Run/已验证存档确定；人工后续编辑保留模型采纳父链。既有canonical无绑定采纳仍拒绝。版本1核心不破坏；私有feature独立标记，原scene/version2迁移不执行。新增schema全有/全无、完整形状校验、事务回滚；不在开发中打开用户DB。

代价：薄UI之外需要明确编辑状态和来源的事务适配、分页列表和兼容schema，这是完成用户原目标的必要依赖。接受小量历史来源快照存储；不引入第二数据库、通用队列、微服务或新Harness。原PP16作为快速回归保留，新增用户路径义务覆盖真实保存/双重重启、历史、失败/CAS、模型来源和导出。最后只跑受影响的一个正常非私有图片分析及统一页面闭环，不重跑未变RC装载/重启矩阵。

替代方案：只保存text_zh/text_en会丢字段；浏览器主存储不满足服务端重启；把采纳稿统一记human会丢来源；提前实现完整R2任务恢复会扩大范围。均不用于本goal交付。

实现与验收详见plans/packets/r1-workbench-save-01。公开overlay更改、原公开合同变更、未知数据破坏/来源缺失、首次429或审批拒绝均停止并交root裁决，不自行降低验收或换模型。整个产品Stage和189/29保持，独审集中在用户路径完成后，最终人工体验由人类签署。

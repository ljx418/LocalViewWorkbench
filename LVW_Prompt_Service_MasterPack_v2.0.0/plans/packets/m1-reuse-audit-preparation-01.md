# M1进入前的复用与合同差异准备

状态：READ_ONLY_PREPARATION，未激活M1。当前R1候选bfa38333冻结独审；正式R1前置/出门和视频语义问题仍未关闭。只准备下一阶段，不能以本页开始迁移/模型调用或覆盖当前候选。

## 当前源码盘点

- 实际已存在：media.py受控持久副本与摘要，shots/revisions/repositories不可变人工修订及CAS，workbench六字段和来源；engine_preview.py拥有真实Comfy提交/历史绑定及取消/清理，Comfy来源投影明确time_basis=analysis_copy_approximate。compiler/import本批已实现自检，独审待结论。
- 当前应用目录没有 scenes.py、scene_repository.py、shot_analysis.py、jobs.py、job_repository.py 或正式timeline模块；不能把docs31的文件名/迁移DDL当已交付。旧任务仍有内存owner，不因文稿SQLite落盘就声称任务可跨重启恢复。
- video_kernel.py的现有probe读取time_base/start_pts；读取容器元数据不等于已经逐源帧核验边界。已有V0解码桥接可作为后续按函数审计的复用输入，不能把“有pts字符串”当M1帧证据闭合。
- contracts/v1-multishot.schema.json、v1-multishot.openapi-overlay.json、v1-multishot-migration.sql是设计输入。docs31/32的旧模型profile与资源估算不能直接套用当前Comfy固定9B路线；ADR25和唯一控制文件具有当前路线权威。旧合同/失败/门限不能静默覆盖。

## 低重复实现顺序

1. R1正式准入/交付关系确认后，冻结一个M1包：复用现有媒体、shot/revision与compiler；新增Scene边界/真实PTS索引和版本绑定，复用一个hash函数与一次源索引，不按每镜头全片重扫。
2. 将实际Comfy工作流的逐镜头观察映射到明确版本的证据适配器；镜头内真实FrameRefs、实际选帧/时间由服务端添加，模型不得自填。只复用已匹配模型/图/采样/原片身份的结果，旧raw和人工稿不改。
3. 任务持久化与单GPU调度仍唯一owner；正式shot_batch专管最多12镜头，不改strict Job或既有V2通用batch请求。优先一次完成同包生产链，局部自检后集中验收，不为每个owner另造执行器。
4. UI在现有页面增加镜头选择、边界修订/来源与stale、逐镜头编辑/导出；复用现有文稿context的代际/人工保护规则，不新增第二套人工稿或复杂平台。

## 必须先解决的差异，不能靠模板掩盖

Comfy预览目前给近似镜头时间与模型陈述，M1合同要求真实源PTS、镜头内引用和不可变绑定。若现有工作流未提供可验证的实际选帧索引，需要服务端采样owner补齐并绑定，不能把模型报的时间当解码证据，也不能从像素位移断言物理运镜。

人物/场景/动作、空镜和事件先后都属于目标；复杂细节未知必须披露，但全unknown不能作为动作质量通过。RUN04-QUALITY-M1当前OPEN，WF质量试验次数耗尽；不得用新M1任务/批次偷偷重新获得同一路线调参次数。后续真正不同功能验证与既有质量重试必须逐项区分，按原预算/授权裁决。

原189组件/29产品与MS01–08累计门禁、Q01独立集和旧人签范围保留，准备文档不改变分母。M1真实运行前仍需实际独立样本/标注、兼容overlay/迁移、有限子收据及清理；无权拿开发样本或旧run拼合正式验收。

此准备不承诺完成时间，也不推断旧GPU准入数字已适配当前模型。进入时按已有批准流程一次审计差异，保留硬门限；确需改变合同/阈值时先正式记录裁决，不能在代码中顺手放宽。

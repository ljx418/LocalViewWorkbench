# 本机事实快照 2026-12-13

- HEAD：1433d65d489b2613481e842dcb183cda33903cd1。
- 主工作树含大量已修改/删除/重命名、暂存和未跟踪文件；本包作为单独新增文件保存，不改写未知WIP。
- execution-control target_version=V1，coordinate=V0-S3/S3-P4-OFFLINE/Gate0 preparation-only；总览20/59、V0交付线14/21。
- 子阶段：S0 1/2历史NO-GO；S1/V0-Min 5/5限定签署；R0 1/2；R1a 5/5单图切片；S2 8/8限定签署；S3 0/6；R1 0/4；M1 0/3；R2 0/4；R3/R4各0/4；R5a/b/c各0/4。
- Q21：7/12图、0/6视频、8关键幻觉，NO-GO。Q25 run-02：5/12图、0/6视频、12关键幻觉，NO-GO。原分母、失败和未执行行保留。
- 2026-12-13 H3：当前Comfy route文本生成能力不匹配，旧运行终态；不可复用/重放。已对六个本机权重做CPU header-only能力检查：H3三权重拒绝，Qwen3.5-9B和Qwen3VL-8B带lm_head，4B带tied embedding投影。可输出token不等于视觉端到端兼容或质量。
- 当前代码有React页面、FastAPI、engine-preview API、Comfy工作流、人工编辑和TXT/JSON导出代码路径；全V0尚未通过。
- 本轮用户授权只读检查指定Comfy工作流和模型目录；未启动GPU、模型、Comfy、真实媒体运行，也未改execution-control。
- 用户指定的GUI视频图SHA为`374bd6d152fbc03e2a6e32ddd67270c92499b0d09bcca643619bc76ac8b07003`；H3提示词增强图SHA为`6f6e20bf263392f406709ff08761c6b13848bc77e245d3d7f08498dda85e0851`。GUI图仅作节点/参数参考，历史ShowText不是运行证据。
- V0-LU模型主候选依据实际反推API图收敛为`Qwen3.5-9B-abliterated_int8_convrot.safetensors` + `type=minimax`。图片为TextGenerateV2，视频为ReaVideoBreakdown；尚未在LVW当前候选真实运行。
- H3图片提示词增强器使用Qwen3.8-VL-27B GGUF+mmproj及QwenTE SkillLoader，属于不同推理栈，不加入V0主链。
- 当前dirty worktree的`engine_preview.py`已经包含`comfy-qwen35-9b-v1` legacy profile及对应图；视频图采用`timestamped_images`、真实FPS和逐帧提示。代码默认仍为H3 32B profile。文件内容仅作当前工作树事实，不代表提交候选或机器验收。

## 2026-12-13 顶层设计复核增补

- 用户已批准 AUTH-PROGRAM-V1-COMPLETE-03-A01（+45,000秒）；审批文件状态为ACTIVE/APPROVED。其代码实施候选仍为READY_FOR_READ_ONLY_REVIEW。账本可用量必须按有效代码、批准和实时账本重新核算，不能沿用候选快照余额。
- 顶层设计包的V0-A01–V0-A12逐案映射已补齐；第一次隔离审查复核后，Claude第二轮交接复述发现预算、正式next_action、Workpack映射和文档状态一致性问题；C1–C8已集中修订，Claude最终理解复核确认无阻断矛盾；确定性映射核验与当前实质包独立审查均已PASS（Fatal/Major/Minor=0）。overlay仍未激活，等待正式坐标事件。此状态不更改正式case、S3或阶段计数。
- 当前正式坐标的`next_action`仍保留“ALT路线待决”旧措辞；对V0-LU的批准仅解决该新增轨迹的路线选择，需经追加式版本化坐标事件消除投影歧义。完整R0路线仍未由本设计裁定。
- 本包最新审查状态：首轮独立复核提出的逐案映射问题已纠正；Claude第二轮列出的C1–C8一致性纠偏已复核；最终实质包manifest 3a5d8903…7246f获独立审查PASS（Fatal/Major/Minor=0）。当前overlay仍未激活，需正式坐标事件。

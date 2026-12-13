# 38｜当前实施路线与下一执行包

> **当前交付计划（2026-12-04）**：按[ADR-29](adr/ADR-29-PERSONAL-VIDEO-MVP-PLAN.md)优先完成个人视频反推MVP；当前坐标中的S3仍是正式V0-S3待办，不是个人MVP前置。执行细节见[机器MVP路线](../plans/personal-video-mvp-roadmap.json)。暂停扩建S3 Harness和Q01准备链；正式质量义务、历史失败和20/59正式完成计数保持。

> 当前路由与并发：见 `.agent-governance/workflows/delivery-efficiency.spec.json#adaptive_dispatch_and_parallelism_2026_12_08_v2`。Codex负责架构/门禁；新Workpack优先派 Claude Code；已有 Codex V1 assignment 保留原 owner。依赖就绪且文件/owner隔离的同Stage Workpack可两路并行；独审仍须隔离。

> **2026-11-30 路线变更已批准**：按[ADR-25](adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。
> 2026-11-29后续额度恢复通知已收到；原task_c83eddf7cb71在原工作区受控恢复，见[恢复收据](../reports/wf-mvp-a-01/recovery-dispatch-01.json)。当前仅准备方案A的具体验证包，真实模型运行仍须有限子授权/root ACK；原429、累计预算和旧主干暂停保留。下方WAIT_BUDGET为此次通知前历史状态。

> 2026-11-29方案A已获用户批准，见[批准记录](../reports/wf-mvp-a-01/approval.json)与[执行包](../plans/packets/wf-mvp-a-01.md)。有限只读预检完成、固定9B哈希匹配，未启动模型。原Claude准备窗口首次返回新的TokenPlan429，已立即停止并关闭该自有窗口，未重试/换供应商/root接手；[原始错误与停止收据](../reports/wf-mvp-a-01/quota-stop-01.json)。当前WAIT_BUDGET，须新额度恢复通知或明确接手授权才能继续，方案A批准与旧累计预算保留。

> 2026-11-29进展复盘：见[完整V0–V3大纲、GAP、阻塞及选项](../reports/development-status-2026-11-29.md)。当前技术切片已交付，但原实例恢复与最新提示词质量未验证；本轮停止继续微包，细化docs37的故障收敛流程。建议A为Comfy主验收、保留Ollama基础与人工路径，B为双引擎视频前置，C为按正式前置恢复旧主干；均为待选择建议，不是新增执行/预算批准。机器路线当前摘要已更新，旧主干仍暂停。

> 2026-11-29 Ollama故障修复：候选`82f262e6`已合入，资源准入/可达性/模型登记分离，受控终态协调入口及外部服务拒绝经独审关闭F0/M0/m0；实际隔离API加载4项通过、零模型/GPU。旧18766实例未重启，真实遗留状态恢复及视频推理仍未验证。见[交付说明](../reports/wf-ollama-admission-01/delivery.md)与[验收页](../reports/wf-ollama-admission-01/acceptance.html)。旧主干暂停、正式完成数不变。

> 2026-11-29最新交付：WF-COMFY-CONTROL-01候选`3e327cb4`已合入，同一控制面板的Comfy启动/重启/停止通过真实页面→API→Windows Job验证（5项、74秒）及隔离独审F0/M0/m0；原人工稿保留，终态私有目录已归档清理。新提示词节点输入已实际加载登记，但本轮零推理，不代表语义质量提升。见[验收页](../reports/wf-comfy-control-01/acceptance.html)与[操作说明](../reports/wf-comfy-control-01/delivery.md)。待用户体验；旧R1主干暂停、正式V0–V3完成数不变。下文较早加载未知/待独审描述为历史快照。

> 2026-11-29：WF-PROMPT-01候选`bdccdcf3`已合入，新系统/用户提示词及可选节点输入的源码补丁已安装，原始插件备份已校验；独审三项问题关闭，部署后32项定向CPU检查通过。见[交付说明](../reports/wf-prompt-01/delivery.md)及[提示词原文页](../reports/wf-prompt-01/acceptance.html)。本机8188与既有LVW端口探测超时，运行中加载状态仍未确认；未强制重启共享服务、未新调用模型，不把源码交付当作识别质量通过。旧主干继续暂停，正式完成数不增加。

> 2026-11-28交付增量：WF-QUALITY-01候选`14a9c064`已合入当前目录，五项视觉字段保真、人工编辑/复制/导出、原报告及异常值保护通过有界离线页面检查和隔离独审（Fatal0/Major0/Minor0），待用户质量体验。见[验收页](../reports/wf-quality-01/acceptance.html)及[交付步骤](../reports/wf-quality-01/user-experience.md)。本轮使用已归档真实输出复放与明确模拟传输，零新模型调用；不声称模型语义准确度提升。原R1主干仍暂停，正式V0–V3完成数不变；下文历史计划不能覆盖唯一执行坐标。

> 2026-11-27最新范围：本阶段采用[ADR-23](adr/ADR-23-ONE-DAY-WORKFLOW-MVP.md)的一Agent·天迁入目标，详见[docs40第10节](40_LOCAL_ENGINE_ARCHITECTURE.md#10-一agent天迁入mvpadr-23优先于前文长期实施顺序)。先把现有固定Comfy图/native Qwen3.5-9B路径接到现有页面，不先做全部后端/共享切镜重构。已有Ollama保留。原R1保存重开goal不被改名完成，但不作为会话预览前置；其持久化与正式M1义务继续保留。用户已经确认额度恢复，随后要求文档整改期间不要继续主干；原goal已暂停，本轮不恢复worker。当前Stage不切换，机器路线的current_delivery_priority为本阶段目标；下文8–13日、R1先行是原完整路线快照。

状态：已批准的执行优先级overlay；原产品PRD、公共合同、Stage DAG、固定分母和签署仍保留。机器路线：[v1-execution-roadmap.json](../plans/v1-execution-roadmap.json)。当前坐标只读[execution-control](../plans/execution-control.json)，分工按[新流程spec](37_DELIVERY_EFFICIENCY_SPEC.md)。

2026-11-24接续核验：RC资源清理组件已经完成实际22/22及隔离独审（Fatal0/Major0/Minor1），并以精确候选字节集成到当前目录，见[交付说明](../reports/resource-cleanup/delivery-ready-01.md)。本章旧纠偏、七Major和额度描述均为历史快照，不能当作当前阻塞。主干仍保持用户原暂停；下一实现目标是R1保存重开。后端候选已有16项PP测试源码，尚未运行，原包明确不含前端；接续须在同R1内补薄UI闭环，不将API通过等同用户交付。详细[进展/Gap/复盘](../reports/development-status-2026-11-24.md)，[下一goal](../plans/packets/r1-persistence-reentry-2026-11-24/next-goal.md)。本轮文档不自动恢复业务、不激活M1或修改原冻结包。

2026-11-22新增[个人MVP交付ADR-19](adr/ADR-19-PERSONAL-MVP-DELIVERY.md)：优先交付统一页面的安全资源控制、保存重开、短片多镜头时间轴与逐镜头分析/编辑/导出，再完成完整V1。CLI扩展、便携包完善及无直接依赖扩展不进入首个MVP体验；原完整义务保留。下表为原完整路线，不能将每一出门项自动变成MVP前置；Codex须在对应packet先完成精确依赖映射/必要重冻和准入，当前Stage不因此切换。当前额度耗尽、用户暂停仍有效。

个人MVP预测只读取机器路线的`personal_mvp_overlay`：T0恢复入口0–1日；资源可用2–3日；保存重开4–6日；三镜头代表性闭环7–11日；统一人工体验8–13有效开发日。全部为计划，非已完成/固定日期；等待单列，资源与持久化闭环后重估。三镜头体验不缩小正式M1范围。完整V1尚无承诺日期。

## 按交付顺序落地

| 批次 | 产品映射与交付 | 准入/出门 |
|---|---|---|
| RC-FINAL | R1优先插入的资源清理；一包关闭07-1/2/3 | 先冻结交接协议和故障Oracle；ClaudeCode实现；相关验证与隔离独审闭合后资源增量裁决 |
| R1-PERSIST | 审计/验证已有23bd8da的最小持久化、修订与草稿保护 | 保存原WIP；公共DTO/迁移Gate0；重启、失败写入、不可变修订负例；完成必要R1-C/D及适用正式/人签前置后才激活M1 |
| M1-A | 视频边界、真实PTS及可见时间轴 | 必要持久化已验证，M1 packet Gate0及正式前置满足 |
| M1-B/C | 各镜头人物/场景/动作，串行子任务、人工修订与导出 | 证据身份、CAS/取消合同；MS01–MS08及完整M1退出要求 |
| R2与V1出门 | 恢复、真实质量、CLI/项目导入导出、累计验收 | 保留S3/R1/M1/R2欠项；本机范围28项，A11移至V3、独审F0/M0、真实人签及Git同步 |
| V2 R3/R4 | 既定素材理解、命名整理/撤销及原资产/FTS/MCP/恢复 | 设计保留，业务未激活，另需正式准入 |
| V3 R5a/b/c | 原项目群薄适配与累计E2E | 后续阶段，未激活 |

R1-PERSIST表示先做持久化再完成R1必要收口；R2对R1-C/D的映射是累计回归，不把M1前置实现拖到R2。最小持久化完成只允许下一Stage文档准备。此表是开发优先级，不允许跳过正式Stage退出/人签，不同时启动两个业务Stage。单个大阶段未正式完成不表示已有代码全部未实现。V0-S0/S1、R0/R1a、旧S2/S3历史范围和已签统一切片保持；完整V0–V3完成数以当前控制文件为准。

## 已完成资源纠偏包（历史合同导航）

[RC-FINAL合同](../plans/packets/rc-review07/contract.json)：

1. 监测停止必须排空已发出的观察，迟到错误/门限违规不能被取消吞掉；无法排空则未知并保留预算。
2. 隐私目录拒绝发生后，启动失败/close/超时路径均不得通过Python写stop。实现须有可信就绪/控制通道，不向未验证目录写入。
3. 从命名Git候选树推导完整输入成员，先比集合再比字节；已删除CSS/模块不能从工作树枚举中消失而漏验。

下一包以1f55a468为资源产品字节对照基线，23bd8da为保留的主干WIP。派发时从最新main冻结治理/执行包SHA，不回退新流程、不把持久化工作区误当资源候选；切换工作区前保存WIP并检查Orca容量。无公共合同/质量阈值变更、无预算重置。旧真实22项成功记录仅证明旧候选的受限观察，不能自动签新候选。文档就绪不授权直接运行候选；先封存执行计划/root ACK，再由现有母授权派生有限子收据。必要的真实运行按影响证明决定，不为纯文档启动模型。

## 停止及接续

额度恢复已由用户确认，普通实现恢复ClaudeCode；首次429规则继续。代码、机器验证、独审、人工体验/发布四种状态分开。完成一个符合必要人签条件的Stage后立即普通提交/推送；本次流程与整理上传已单独获用户授权，不代表产品Stage通过。

中断时保存候选、工作树差异、精确命令/退出码/原始失败、剩余义务、当前预算和下一责任人。复用原有效成果，不通过新Run/新身份逃避熔断或审批拒绝。下一goal见[接续提示词](../plans/packets/rc-review07/next-goal.md)。

## 2026-11-22能力收束设计输入

[docs39](39_VISUAL_UNDERSTANDING_CONVERGENCE.md)与[ADR-18](adr/ADR-18-VISUAL-UNDERSTANDING-CONVERGENCE.md)补充单图人体艺术和三镜头能力pilot、失败诊断、技术选型与工作量估计。当前仍按本文件的正式前置执行；最小持久化替代完整R1前置仅是待裁决建议。既有Claude429停止和资源纠偏七Major不因新设计消失。

2026-11-22范围澄清：[docs39修订3](39_VISUAL_UNDERSTANDING_CONVERGENCE.md)将动作理解纳入M1相关Workpack，不改变本文件顺序、不插入动作先行门槛。单图/人体艺术范围保留；真实试验按对应包冻结。验证细化沿用docs37按影响规则；当前429与七Major保持。

## 2026-11-27 可插拔引擎设计输入

用户明确采用[docs40](40_LOCAL_ENGINE_ARCHITECTURE.md)/[ADR-22](adr/ADR-22-LOCAL-ENGINE-ADAPTERS.md)：替代“Comfy作为原型唯一后端”的建议，先共享CPU路径和Ollama薄包装，再可选Comfy，其他本地API按需。只选一个兼容引擎即可，不在首个原型前建设插件平台。E0设计在本轮落盘，E1–E3待实施包冻结；当前R1坐标、首次429停止、原预算及正式路线不变，历史接续描述不构成恢复命令。

## 2026-11-28 用户质量反馈后的收敛建议
工作流迁入及60秒运行增量已合入eaa19bd8，但用户反馈质量未满足目标。核验发现原工作流景别/运镜/动作/光线/风格在raw中存在，却未进入LVW卡片和常规导出。下一步建议先做原输出保真恢复，再按同输入冻结参数决定是否需要时序pilot；不先换模型、扩建Harness或恢复旧主干。详见[当前进展、完整大纲、Gap与成本](../reports/quality-gap-2026-11-28.md)。本节是计划建议，非新增业务包冻结/数值门限批准或人工签署。

## 2026-11-30｜本轮方案A接续

当前执行以execution-control及[方案A批准](../reports/wf-mvp-a-01/temporal-input-01/option-a-continue.approval.json)为准：输入时基四项集中纠偏→部署接线与一次短片真实验证→集中独审→达到工作流体验门槛后继续既有R1/M1/R2。Comfy默认、Ollama兼容V3；历史双路建议不再执行。Agent小时只记录估算和复盘，不作为停止条件；生产运行与模型动作仍有界，完整V1义务不缩减。

## 2026-11-30｜实现载体调整，开发顺序不变

剩余V1实现/自检/受控验证改由Codex终端承担；不再等待Claude额度恢复。批准见[授权记录](../reports/authorization-codex-v1-implementation-01.approval.json)。接续当前ce9fa3ee及原工作树WIP，先完成方案A，再按R1/M1/R2顺序及既有依赖推进。该变更不宣告任何Stage通过，不放宽调用/尝试预算，不恢复Ollama或提前实施V2/V3；隔离独审和人工签署保留。

## 2026-12-01｜完整V1出门映射与验证器适用范围

[现行本机Comfy路线映射](../plans/candidates/comfy-primary/v1-provider-obligation-portability-overlay.json)覆盖当前28项的具体源码owner、公开入口和验证缺口。映射绑定实现工作树候选，不能据此声称用户主入口已升级、功能已验收或Gate0已冻结。原历史候选映射与旧签署保留；现行本机分母按ADR-28版本化调整为28项；[只读检查原始输出](../reports/m1-b-observe-verify-review-01/provider-mapping-controller/stdout.log)只证明映射一致性。

R2准备须正面处理V3 A11的跨目录迁移与X03的V1项目ZIP导入导出owner缺口；A11已按ADR-28延期，X03仍属V1；现有V0增量包工具、V0 JSON导入、SQLite迁移备份不构成这些功能。CLI编译及已存修订导出已经存在，无图创建/保存的CLI覆盖须在对应准入明确，不能把stdout当SQLite保存。整体4帧旧入口兼容、Comfy Rea每镜头3帧和正式Scene最多4帧分开记录，不相互冒充。

选择校验命令前先核对其声明的阶段、修订和断言范围。`tools/verify_v1_plan.py`保留旧D0设计1.1.x的R1/WAIT_HUMAN固定坐标检查，不是当前M1或Comfy候选映射的通用验证器。不得为了获得绿灯回退当前execution-control，或放宽该工具的历史冻结值。按实际修改采用适用的文档/合同检查；结构一致性通过不算生产行为通过。此处只细化既有按影响验证流程，不新增门禁或放松旧门槛。

`tools/verify_delivery_efficiency.py`的CLI主程序还会把当前进度和坐标与11月20日规划事务基线逐字比较，同样不能充当后续阶段的通用进展校验。本轮误用于当前坐标后得到`PROGRESS_INFLATED/STAGE_SWITCH`，原始退出1和日志保留；未修改基线、当前坐标或校验器获得绿灯。[范围核对收据](../reports/m1-b-observe-verify-review-01/provider-mapping-receipt.json)区分了这个不适用结果与29项映射自身的退出0，不宣称流程整体或产品通过。


## 2026-12-03｜计划范围重基线：可移植性延至V3

当前V0–V2均以用户准备好的本机为目标。V0-S3仍0/6、V0-A01–A12十二项、Q16/50预览和19,047MiB保持；R0仍1/2，剩余Comfy provider-smoke及Q01。正式V1顺序R1→M1→R2不变，当前本机门禁28项；R2保留项目导入导出和本机SQLite备份恢复，但不交付便携包。V2当前本机候选累计37项。可移植发行、依赖来源/许可、A11跨目录/用户恢复和新增PORT01移至V3/R5c，总分母48。此范围由[ADR-28](adr/ADR-28-PORTABILITY-TO-V3.md)及`plans/portability-deferral-v3.json`约束；当前阻塞、安全、独审、人签和历史失败均保留。

## 2026-12-04｜当前实施包改为产品闭环

本节覆盖前文“下一个包优先R1持久化”及等待S3 Harness/Q01准备完成后才继续产品体验的当前调度描述；它不删除正式V0–V3路线，也不更改历史运行预算和候选收据。

下一执行包只处理PERSONAL-VIDEO-MVP：先核对当前产品候选的图片/视频入口和用户反馈缺口，然后修正直接阻断图/视频反推、镜头结果、人工编辑、导出或必要安全的代码。用既有定向检查，不创建新验证框架。实现后一次集中验证受影响检查及一图一短视频真实入口，并做一次聚焦独立审查；过门后交用户体验。机器计划见`plans/personal-video-mvp-roadmap.json`，正式子阶段仍由`plans/execution-control.json#development_outline`计数。

正式V0-S3/Q01仍在后台正式路线，状态分别0/6、R0 1/2；它们不是当前MVP阻塞。若用户随后要求V0.2或完整V1/发行出门，再恢复相应正式验收计划，不能将个人MVP验收扩大为正式PASS。

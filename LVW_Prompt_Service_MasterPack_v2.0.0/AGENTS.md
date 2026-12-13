# Codex/Claude Code 实施约束

0. 开工前先读`.agent-governance/README.md`、`plans/execution-control.json`与执行索引`docs/24_EXECUTION_MASTER_PLAN.md`。产品权威仍是README、docs/00、contracts、plans；治理层只约束角色、Stage/Workpack、候选、证据、预算和门禁，不得反向改写产品合同。
1. 当前权威：本包README、docs/00、contracts、plans。legacy是历史，不执行其冲突开工指令。计划覆盖V0–V3；目标版本、下一交付与当前 Stage 只读取 `plans/execution-control.json`，不在本文件重复保存坐标。按 docs/23 批准顺序实施，逐版满足正式出门门禁。
2. 先只读盘点、git状态和备份；用户给出的Windows/4090/Gemma4情况是待核实线索。不默认升级ComfyUI、PyTorch、CUDA或复制权重。
3. V0用已装ComfyUI/Prompt Assistant/Ollama。必要新增仅一个薄扩展；节点/API从实际注册表读取，不编造class_type或把设计JSON冒充可运行图。
4. V1独立React+TS+Vite/FastAPI/SQLite；按ADR-25以本地ComfyUI作为图片/视频主引擎，页面不得选择或自动回退到Ollama；保留旧Ollama实现与历史，兼容适配移至V3。ComfyUI为V1外部运行前置但不由LVW捆绑分发，不引入Gradio/NiceGUI。V2增强资产/协议，V3承接Ollama兼容。禁止提前建设微服务/向量库/多Agent平台。
5. 无额外NSFW自动审查/审批门禁；不移除路径、授权、网络、供应链防护。无模型或模型未答时人工操作依旧可用，不制造“无审查模型”保证。
6. raw/机器建议/人工版本分离；结果只显式采纳，禁止取消晚到、重分析、迁移覆盖人工版本。
7. 一次视觉分析复用多个编译目标；格式切换/手工编译不再调用模型。不以确定性模板谎称自动完成翻译/事实核验。
8. 真实资源记录、独立标注、断网证据、对端真调用才能满足对应门禁。模拟只证明错误分支。测试代码、日志、哈希、版本和失败均必须交付。
9. 不重写Navia/Narralens状态权威；不直接写它们的数据库；MCP无任意Shell/路径/网络fetch。外部合同不可用如实BLOCKED。
10. 偏离范围/数据合同/硬门限需ADR与批准；不能偷偷放宽验收。修复后复跑，所有产物留实际变更记录。
11. 固定四权分离：Codex+Sol负责架构和Stage门禁；Claude Code+MiniMax/DeepSeek只实现冻结Workpack；隔离审查实例只读复算；人类负责高风险授权和最终体验签署。实现者只能报告READY_FOR_REVIEW，不能宣布Stage PASS。
12. 每个并行写任务使用独立worktree/等效副本、端口、数据库、临时根和证据根。公共API/Schema/状态机/迁移默认串行。当前仓库首个commit前禁止并行写任务。
13. 候选、规格、验收分母、门禁和证据必须以SHA/hash绑定。预算不足写WAIT_BUDGET，缺高风险授权写WAIT_AUTH；不得降低门槛。连续两次同路线无新证据即停止交接。
14. 任何真实盘点、模型/媒体探测或可见浏览器动作都以`plans/execution-control.json`和当前Stage的有限授权记录为准；不得从旧聊天或历史授权推断新预算。无匹配记录时进入WAIT_AUTH。
15. 当前路线决策见`docs/23_V1_EARLY_FRONTEND_SEQUENCE.md`：`R0/R1a`先于V0-S2/S3实施；R1a不是新版本、不得使用临时HTML或浏览器直连Ollama，也不得缩小V0.1/V0.2/V1固定分母。
16. 项目负责人于2026-11-03明确要求：每个Stage完成开发并通过人工验收后，立即提交阶段代码、脱敏证据及签署记录，并推送到已配置的Git远端/跟踪分支。此授权取代旧授权中的远程推送禁令；不包含强制推送、覆盖远端历史、生产发布或放宽验收。推送失败需如实报告并保留本地提交，不得声称已上传。
17. 项目负责人要求：每次goal停止、暂停、交接、完成或阻塞汇报都按 `.agent-governance/workflows/delivery-efficiency.spec.json#goal_stop_report` 结构化返回，保留 `plans/execution-control.json#stop_report_policy` 十字段，并列本轮进展、当前阻塞、当前坐标、完整V0–V3子阶段完成数、计划GAP和决策/验证/返工点。无阻塞时提供下一阶段可直接运行的长程goal；有阻塞时解释影响并给有界备选方案与成本；需人工验收时给事项、Windows文档路径及步骤；重复打转时总结证据、经验和根因并调整流程/计划。完成度来自唯一 `execution-control.json#development_outline` 与候选收据，区分实现、机器验收、独审、人工签署、Git同步和发布。执行索引见 `docs/24_EXECUTION_MASTER_PLAN.md`；`docs/25_PLAN_OPTIMIZATION_PROPOSAL.md` 的门限调整仍须用户明确批准。

18. 项目负责人已明确授权剩余全部V0阶段的本机显卡使用与代码验证，记录见 `reports/authorization-program-v0-local-verification-01.json`。范围内诊断、定向验证、必要复验及完整checkpoint由执行器自动派生有限子授权，无需再次向人类确认；本规则覆盖旧的相关逐次授权/授权次数限制。旧过期记录不复活，每轮仍唯一候选/预算/隔离/清理/终态收据，禁止无限同路线重试；不豁免冻结合同、质量门限、独审、人工体验/发布签署，不扩大云/付费/下载/私有数据或非本轮进程权限。

19. 2026-11-09 批准 AUTH-PROGRAM-V1-LOCAL-02，完整范围与预算见 reports/authorization-program-v1-local-02.request.json 及对应 approval.json。同范围纠错候选自动封存/派生有限子授权，不再逐次确认 GPU、代码验证、候选 SHA；重叠范围采用新母授权累计预算，不叠加旧额度，不复活旧终态。Codex 临时实现角色延长至 V1；隔离独审和人工签署保留。当前 RUNTIME-01 已被覆盖，无需重复人批。

20. 2026-11-09 明确批准 AUTH-PROGRAM-V1-COMPLETE-03（request/approval见reports/）：剩余V0/V1按已批准路线自动推进，重叠范围的阶段/候选/启动/CPU检查授权次数硬配额取消，改全局累计1024模型动作/24轮有效完整验收/48小时生产运行，历史消耗计入、不清零。每轮仍有限绑定、完整清理与独审；同路线无进展须复盘，不因阶段次数再求人批。批准范围内构建期必要官方依赖下载≤2GiB/0付费/隔离安装及已装本地视觉模型比对可自动继续；无权下载模型、用云/付费/私有数据/可见浏览器/永久系统配置或V2/V3。人工体验/发布签署仍由人类实际完成，跨Stage有该前置时等待签署；机器/独审通过且无人签前置时不再另要执行许可。当前live08单次请求已覆盖，不能要求重复批准。

21. 项目负责人明确表示本机可持续使用并授权自行释放显存，记录reports/authorization-v1-gpu-reclaim-01.json。先有界定位GPU占用，优先闲置模型卸载/缓存释放，必要时仅对已确认身份的本机推理worker作PID/birth重核后关闭；不删除模型或用户文件、不重置驱动/永久配置、不误停普通GUI或未知训练任务。资源已足够时不作额外变更，直接继续已批准V1验证；这不是人工体验签署。

22. 2026-11-11用户批准多镜头能力纳入V1，记录reports/v1-redesign/product-change-approval.json。Codex负责总体/详细架构、合同、验收设计、协调和最终审查；默认通过Orca可见的ClaudeCode独立工作区承担具体实现与自检，不再默认由root批量实现。可自行启动管理这些窗口；独立审查必须与实现实例分离，自检不能签StagePASS。当前621b1bf体验签署仍待，不以产品变更冒充人签。允许先进行V1-D0文档与确定性工具准备，不跨过产品前置门槛；新功能真实运行仍受原全局预算、有限子授权、loopback/no-cloud、清理限制。

23. 2026-11-11用户明确确认“当前前端页面、基本的视频反推 我人工确认OK”，并在goal中要求绑定现有统一切片与普通推送。签署见reports/unified-media/human-signoff-live15.json，候选621b1bf，仅当前统一切片；规则22中的“体验签署仍待”是此前历史状态。不得再请求该切片重复人签，也不将此次签署扩大到旧S2/V0.2/完整R1/V1/发布。按docs30及实际依赖继续，旧范围若仍缺必要人签须明确区分。

24. 2026-11-11用户批准CHANGE-V1-S2-HANDOFF-01并要求继续goal。记录reports/v1-next-stage-readiness/change-v1-s2-handoff-01.approval.json，ADR-14生效：仅S3向V1开发衔接可使用原S2机器/独审与当前统一前端实际人签，严格校验候选和证据。旧S2保持7/8未签；不再把此衔接范围列为待人批，不扩大到其他依赖、历史版本接受或发布。当前准入与准备仍以execution-control和新S3packet为准，产品Gate0、固定质量/资源、有限运行、独审及后续人签均保留。

25. 2026-11-12用户明确提出并授权CHANGE-V2-LIBRARY-01未来V2目标与详细设计落盘：本地视觉素材理解/描述标签、可审核命名归档及恢复撤销，见docs/33–35与ADR-15。候选合同/需求/用例在contracts/candidates/v2-library及plans/candidates/v2-library；原R3/R4义务保留，候选V2/V3分母56/65尚未激活。当前V1坐标、已签范围和429停止规则不变；本次不授权V2业务实施、私有素材扫描或原件写入、模型/GPU运行及新增数值门限批准。不得据旧门禁签新增范围PASS。

26. 2026-11-13用户要求清理废弃Agent并限制派生数量：本项目每工作区最多一个存活Agent、项目最多三个（主控/实现/独审各一）；身份未知和等待/空闲实例均占槽。派生前运行容量检查并核对Orca生命周期，先回收再替换。子阶段结束先归档再及时关闭废弃窗口，默认不keep-open；未知退出不释放槽、不批量清理代码/工件。规则见.agent-governance/parallel-execution.md与tools/verify_agent_capacity.py。

27. 2026-11-15用户批准CHANGE-V1-DELIVERY-FLOW-01，见docs/36、ADR-16、plans/v1-delivery-workflow.json与reports/workflow-rebaseline-2026-11-15/approval.json。受控定向检查在集中独审前提供反馈；导入候选前仍先封存guard/命令/节点/预算并root ACK。产品硬安全、假绿、未知清理、关键证据、最终189/29和人签不降。仅已明确FAIL且必要结果/身份/清理可证、缺失纯辅助附加诊断时可独审列Minor，缺信息按阻断；不回改旧Major。按Workpack区分设计/编码/本机运行/正式出门准入，实际边尚须Gate0；单Stage写入、429首次停止、原累计预算保留。新policy覆盖旧组件对所有辅助细节的无条件阻断表述，仅对新冻结候选生效。

28. 用户本轮明确批准CHANGE-V1-DELIVERY-EFFICIENCY-02：按docs37、docs38及.agent-governance/workflows/delivery-efficiency.spec.json落实设计/实现/验证分工、集中纠偏、故障矩阵和影响复验。ClaudeCode恢复实现owner，Codex负责架构/合同/门禁；独审、189/29、原预算和首次429停止不变。先RC-FINAL后R1持久化及多镜头，Stage准入/退出不豁免。用户同时授权本轮可逆整理和普通Git上传；历史证据仅无损归档，WIP/未知材料保留，不强推或重写历史。

29. 2026-11-20用户明确长期授权Codex使用Orca恢复ClaudeCode窗口，批准原文见reports/authorization-orca-claude-recovery-01.approval.json。可在原任务范围内检查生命周期、保护WIP、释放已确认退出的自有旧实例、恢复/重派可见ClaudeCode窗口，无需逐次再问恢复窗口许可。保留原Task/Run、候选和累计预算，遵循Orca熔断与容量限制，不通过新任务/重置绕过失败计数；相同错误无新证据不循环。首次429仍立即停止，额度恢复须有新证据；不把长期窗口授权扩大为切换供应商/模型/Harness、永久配置修改、Codex自动接手实现、额外模型/GPU/文件授权或人工签署。未知存活/用户接管实例不擅自关闭。当前用户明确要求恢复已停止的RC-FINAL原ClaudeCode任务，允许一次受控恢复观察。

当前坐标可先运行`python3 -B tools/show_execution_coordinate.py`读取精简视图；该命令直接读取唯一execution-control，不产生第二坐标。CODEX_START与docs37/38为当前接续入口，历史章节快照不是新开工指令。

30. 2026-11-22用户批准个人MVP交付流程落盘，见docs37/38、ADR-19及机器spec `personal_mvp_delivery`。优先统一页面的状态/安全资源释放、保存重开、短片时间轴及逐镜头人物场景动作/人工修订/导出，首个三镜头体验不替代完整M1或189/29。无直接依赖的CLI/便携包完善、工具扩展后移，原完整V1义务保留。后续包默认源码+有界CPU自检：既有执行器/guard、候选字节、精确节点、隔离根/临时DB、预算/有效期/清理与root ACK齐备后由实现者读日志修普通缺陷，root集中复验；旧SOURCE_ONLY绝不自动升级。先实际入口健康闭环再关键负例，禁止helper绿、工具平台先行、每commit全矩阵或逐条传话。派发只给当前包+未关闭义务表，历史按需，Major数量从当前坐标读取。MVP必要依赖必须逐项映射并在本批准范围内必要重冻/准入，不能隐式跳Stage。当前暂停/额度耗尽不因文档批准解除；等待用户恢复通知，首次429停及窗口容量保留。

31. 2026-11-27用户提出的本地反推引擎可插拔方案见docs/40与ADR-22；随后2026-11-30批准的ADR-25对V1/V2后端选择作了更具体的覆盖：ComfyUI为主路线，Ollama页面禁选并暂停至V3。ADR-22中“两个后端均可选”的内容只保留为长期候选，不是V1实现要求。

32. 2026-11-27用户进一步要求本阶段MVP最多1 Agent·天，直接迁入已核验Comfy工作流关键路径，指定Qwen3.5-9B-abliterated_int8_convrot；见ADR-23、docs40第10节及同一delivery-efficiency.spec的one_day_workflow_mvp。按最多8累计活跃Agent小时含设计/编码/自检/独审/纠偏执行，等待单列；一个实现包、一次集中独审、最多一次影响纠偏，预算先到即停，不造新Harness或把第二后端重构设为前置。长期后端可选方向及旧Ollama/人工稿保留；不代替R1持久化/M1完整义务，不自动激活Stage或恢复429任务，原运行/下载授权边界不变。

33. 同日用户明确确认额度恢复，随后要求先完成本轮文档整改、不要继续主干。原R1 goal已暂停，本轮仅文档，不启动新Claude或GPU。主干暂停以execution-control的mainline_hold记录为准，不继续把旧429当作当前未获恢复通知。R1完整保存重开义务保留但不作为会话级工作流预览前置；新current_delivery_priority在既有roadmap中维护。不得在接续时自动回到旧8–13日、先完成全部R1再体验工作流的路线。

34. 用户随后明确批准不使用本机GPU的后续纠偏，记录见 `reports/workflow-mvp-01/cpu-correction-approval.json`。当前WF-MVP-01既定范围和原8累计活跃Agent小时内的纯CPU源码纠偏、定向自检，不再仅因旧“一次纠偏”计数请求人工确认；旧计数和NO-GO历史保留，本次集中包限60活跃Agent分钟。不得据此调用模型、启动服务/浏览器、下载或放宽安全和质量门槛；真实E2E仍单独受原母授权与有限子收据约束。首次429/审批拒绝、连续两次无新进展、总预算及独立审查均保留。

35. 2026-11-29按用户重复原地打转须停下复盘并调整的要求，细化故障收敛规则，见docs37、reports/development-status-2026-11-29.md及同一流程spec的incident_convergence_2026_11_29。先封存实际错误和允许范围内原始状态，一次覆盖成功、全按钮禁用恢复及关键失败；两轮审查仍未退出先停代码派发，合并根因/义务/预算，不滚动微包。实际命令/节点/退出码决定测试口径，计划估计不加为实际耗时，root/独审另计；预算耗尽即停，不以新Task重新获得额度。静态API通过不能冒充旧实例恢复或模型质量通过。仅细化现有流程，不改正式分母、预算、暂停、签署或自动激活新阶段。

36. 2026-11-30用户批准CHANGE-COMFY-PRIMARY-01/ADR-25：V1/V2默认Comfy图片与视频，前端Ollama禁选且旧技术路线固化暂停，兼容适配移至V3。覆盖规则4/31及旧docs40当前双路要求；保留provider代码、历史、人工路径与适用安全合同。不自动解除WF-MVP-A-01预算阻塞或减少固定分母，provider用例迁移须单独映射冻结。后续实现按一个集中包、受影响验证推进，不恢复Ollama开发。

37. 2026-11-30用户批准方案A接续，并明确后续Agent小时仅作为工作量估算、进展反思与成本记录，不再硬性限时。该新指令覆盖本文件/旧packet/docs37/ADR-23中的Agent工时停止要求，适用于派生Agent；历史耗时与超时事实保留，不追改旧收据。模型动作、真实运行时长、尝试次数、429/审批拒绝、无进展熔断、授权/清理/独审/人签约束仍有效。批准记录：reports/wf-mvp-a-01/temporal-input-01/option-a-continue.approval.json。不因取消Agent工时上限推断无限模型运行。

38. 2026-11-30用户明确批准直接使用Codex终端进行开发直至V1开发完成，授权见reports/authorization-codex-v1-implementation-01.approval.json。覆盖规则11/22/28及旧文档中Claude唯一实现、root不得常规实现、当前必须等待Claude额度恢复的路由限制。当前429后的接手已获明确批准，无需逐包重复询问；Claude额度恢复不自动改回owner。Codex可实现和验证，必须保留原工作树/WIP/Task/Run及失败账本，先确认旧实现者已停，禁止同树并发写；独审必须由未参与实现的隔离会话负责，不能自己实现后自签独审。人工签署、既有产品门槛/范围/运行预算不变，不含V2/V3或新增外部权限；到V1开发完成或用户撤销后失效。Agent工时继续仅作为指标。

39. 2026-12-04用户批准CHANGE-PERSONAL-VIDEO-MVP-01/ADR-29，**当时优先级**为先交付本机Comfy图片/短视频反推、镜头结果、编辑和导出。该历史方案曾允许个人MVP不等待R0 Q01、V0-S3 Q16/50预览；2026-12-05正式路线恢复事件已取代其当前优先级，正式路线须完成R0/Q01及V0-S3。ADR-29的历史批准、体验证据和“不得冒充正式V0.2/V1/发布完成”限制继续保留。不得为MVP新增通用Harness、外部watchdog、进程级离线执行器、ACK平台或证据数据库；只复用当前公开入口、现有检查和有效证据，做受影响检查、一图一短视频代表性路径和聚焦独审。loopback、人工稿/原片保护、失败/取消清理、现行有限授权和19,047 MiB门槛不变。历史计划`plans/personal-video-mvp-roadmap.json`；正式完成计数只读取execution-control，不因MVP计划调整而改写。

40. 2026-12-05用户批准将本项目子工作树收敛至3个，并按“Codex主控 + 单实现负责人 + 单隔离独审者 + 第三顺序待命槽位”协同。每树最多1个Agent；最多一个实现者、一个独审者并行；不得并行推进未满足依赖的Stage。Codex直至V1结束的既有实现授权保留：没有子树实现者时可担任唯一实现owner，有子树实现者时不得并行写同候选。工作树回收前先归档脏内容并核对哈希/分支/HEAD，保留分支、证据和未跟踪WIP；不得reset/clean/批量stage。详见`.agent-governance/parallel-execution.md`和`roles.md`。该流程批准不改变execution-control坐标、正式V0–V3依赖、验收分母、阈值或运行授权。

41. 2026-12-05用户的当前正式 goal 明确恢复冻结的 V0→V1 依赖路线，见 `reports/formal-route-resumption-2026-12-05/coordinate-event.json`。该指令取代 ADR-29 所记录的“个人 MVP 先于正式 Stage”当前优先级，但不撤销 ADR-29 的历史批准、不改正式范围/分母/门槛，也不自动激活任何 Stage。当前状态只读取 `plans/execution-control.json`；R0/Q01 与 V0-S3 仍须按正式门禁完成。
42. 2026-12-08用户批准降低 Agent 派发门槛并采用 Orca 事件驱动接续。对冻结的多文件/跨 owner/生产调用/预算证据 Workpack，默认尽早派一个 Claude Code 实现者并可同时派一个隔离只读审查者；仍受一个实现者、一个独审者、最多三个子工作树约束。主控仅处理架构、合同、排程、审查和门禁；小型单文件低风险修复可由主控做。长程协调用 Orca Run/Task/完成事件唤醒，不持续轮询或声称后台常驻推理。429、审批拒绝、合同/范围/门槛变更、人工签署仍按既有门禁停止；不重置预算或失败历史。细则见 `.agent-governance/parallel-execution.md` 与流程 spec `event_driven_coordination_2026_12_08`。

43. 2026-12-08用户进一步要求降低派发门槛、并行推进并减少日常人工接续。治理修订1.0.1覆盖规则42对“最多一个实现者”的限制：新冻结且满足多文件/生产路径/生命周期/证据/预算/安全/实质行为验证任一条件的Workpack应尽早派发，Claude Code优先；既有获授权Codex V1任务保持owner。依赖满足且同Stage、文件及owner隔离的最多两个Workpack可以并行实现。项目最多3个活跃Agent（含主控）、3个子工作树、每树1个Agent；两实现者并行期间独审等待名额释放，单实现时可并行早期只读审查。Stage、公共合同、数据库迁移、状态机及共享owner仍串行。协调者只在当前Orca Run事件通道已确认时承诺自动接续；否则保存可恢复交接，不声称后台持续推理。首次429/审批拒绝、合同/范围/固定分母/阈值/外部授权改变、人工签署、预算耗尽、归属或清理不明，以及一次集中纠偏后同根因仍失败时停止。不得改写A12/A13失败、既有计数或预算。细则见 `.agent-governance/parallel-execution.md`、`.agent-governance/roles.md`、`.agent-governance/routing-policy.md` 与流程spec `adaptive_dispatch_and_parallelism_2026_12_08_v2`。

44. 2026-12-09 V0 收口防返工执行记忆：当前目标是尽快按正式依赖完成 V0，停在 V0 整体机器验收/独立审查门槛；不得从局部 PASS 推断 Stage PASS，也不启动 V1/V2/V3。先按 `plans/execution-control.json` 读取唯一坐标，再核对流程 spec、`current-evidence-index-03`、A13 correction-01 失败收据和 correction-04 终态证据。A13 correction-01 失败及历史账本不可改写；correction-04 已完成一次集中 CPU 纠偏且隔离只读独审 PASS，不重跑旧失败命令、不再打开 A13 CPU 包、不因独审 Minor 追加微包。仅允许版本化对齐当前投影/证据索引，保留历史快照、失败、累计分母与阈值；不把此对齐或 A13 结论计作 R0/S3/V0 完成。下一实施包冻结为单一 A06 Workpack：范围只含已批准的 Comfy loopback 允许列表、prompt_id/history/结果来源绑定、共享 Comfy 队列非干扰、LVW 本轮自有资源清理；不声称 OS 级隔离或整机无外网。完成 A06 后按现行 Gate0 条件和父授权生成有限子收据，分别处理 Q01 与 S3-Q16 固定集合；Q01 为 12 图+6视频，Q16 为 10图+6视频，两者分母、样本身份和门槛独立，保留 A12 NO-GO，不替换样本、不缩分母。采用一次阶段集中检查和一次隔离只读独审；缺陷只纠偏受影响义务，非阻断 Minor 登记后续，不重开已完成 CPU 包。真实运行前重新绑定候选、模型、工作流、样本、端口/进程、预算和清理责任；OOM、闪退或模型资源失败即停止并封存证据，不重试、不换模型。不得改 Stage 固定合同、阈值、授权或执行坐标；状态需变化时写版本化事件后由唯一 execution-control 投影规则对齐。详见流程 spec `v0_closeout_anti_loop_2026_12_09`。此条是接续记忆，不等于启动 A06、签发运行授权或声明任何门禁通过。

45. 2026-12-13当前执行路由：用户要求Codex额度紧张时优先由ClaudeCode CLI执行具体实现、限定仓库调查和定向验证。Codex主控负责架构/合同/验收门禁、风险裁决和收据复核，不与Claude重复消耗额度执行相同实现/检查。2026-11-30的Codex至V1实现授权仍保留为权限范围，但不构成默认路由或Claude 429后的自动接手指令；Claude首次429/审批拒绝仍立即停止并保存原始交接，只有Claude路由恢复或用户明确针对该任务要求Codex接手后才继续。该路由不改变Stage顺序、产品分母、质量阈值、预算和模型运行授权。细则见`.agent-governance/parallel-execution.md`、`routing-policy.md`及流程spec `claude_cli_primary_implementation_2026_12_13`。

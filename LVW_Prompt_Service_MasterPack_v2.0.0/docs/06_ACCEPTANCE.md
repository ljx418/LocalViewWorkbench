# 06｜全阶段验收计划

## 个人视频反推MVP（ADR-29，不是正式版本分母）

当前个人交付只要求针对真实产品路径做轻量验收：既有定向检查、类型检查和构建；在现行授权范围内用一张图和一段短视频各完成一次本机Comfy真实入口；核对输入与本次workflow/任务/结果关联；在页面查看、编辑并复制或导出；核对人工稿保护、关键失败不伪成功和临时产物清理。一次聚焦独立审查后交给用户体验。

这是一条可用性证明，不是总体模型质量统计，也不新增性能分数、样本量、资源阈值或模型动作预算。不得拼接不同候选证据。MVP体验通过不代表V0.2、完整V1或发布PASS。

Q01 12图+6视频、Q16和50预览引用继续属于正式质量/版本出门路线。它们从个人MVP前置移出，但没有删除、缩小固定分母或改写历史失败。

## 判定与证据

PASS实际执行达标；FAIL执行未达标；BLOCKED缺可验证前置；NOT_RUN未执行。每个用例有前置、步骤、断言、测试类型、证据和资源指标，机器真源在plans/acceptance_cases.json。所有产品状态初始NOT_RUN。

必须记录git/环境/插件/模型digest、配置、样本哈希、命令/截图/输出及哈希、计时和资源。模拟测试只证明逻辑分支，不能证明真实推理质量、断网无外联、GPU停止、外部项目可用。发布检查器可检查证据结构，不能证明人为证据真实。

## 验收分层

1. 单元：确定性编译、6×4组合、Schema、时间换算、CAS冲突、权限判定。
2. 集成：真实SQLite、文件/媒体处理、API错误、崩溃与恢复；故障注入显式标识。
3. UI：对应真实V0宿主或React产品，键盘/缩放/响应式、工作稿保护。
4. 硬件/本机服务：由目标机器的 ComfyUI 与模型完成真实调用；A06 安全边界按 ADR-30 检查 LVW 自身 loopback connector、请求身份绑定和共享队列不干扰，不推断用户管理的 Comfy 插件具备 OS 级断网隔离。
5. 业务质量：独立标注的原始模型结果；不以修改后结果自证模型正确。
6. 跨项目：V3真Navia/Narralens/Comfy版本和权限，不能用HTTP mock通过。

## 版本门槛

V0-Min 固定五组：V0-A01/A03/A04/A05/A08。V0.1 累加 A02/A07/A09/A10；V0.2 累加 A06/A11/A12，等于原 V0 十二组。旧 V0 门槛作为 V0.2 兼容别名保留。V1原A01–A12/F01–F05+Q01+X01–X03；V2 A13–A17/F06+X04–X06；V3 A18–A22/F07+X07–X09。所有版本继承前序正式合同回归，详细集合见release_gates。

## 业务评分

每样本主体/环境、光线/构图/风格、动作/时间或静图不虚构、事实/创作分离、Prompt可用性五维各0–2。≥8/10且零关键幻觉才可用。V0图8/10、视频5/6；V1起图10/12、视频5/6。禁止把未提供的真人身份、年代/地点、科学结论写成确定事实。原始响应与人工稿分别评分；样本/评分表测试前冻结，由用户或独立人员签注。

V2切镜算法独立评估：至少20个人工标注切点+连续镜头，±2源帧容差，precision/recall各≥0.90；困难淡入/闪白失败必须展示并可人工校订。PTS“精确”指实际帧时间基映射，不表示算法切点永不错误。

## 性能与离线方法

各10次热模型图/视频；P95 nearest-rank，第10值；冷加载各另报。1s或更细采样总GPU与系统可用RAM，Private Bytes标明进程集合。默认自动卸载，热测试后恢复配置。仅图像响应HTTP结束不证明模型卸载；用/api/ps+显存稳定3次采样。

本机冷启动：预置权重/依赖保留，浏览器缓存清理；验证首屏/分析/编辑/导出。A06 对 Comfy 的安全 Oracle 按 ADR-30 验证 LVW 自身 loopback endpoint、provider 路由与共享服务非干预；对用户管理的 ComfyUI/custom nodes 不做进程级外联阻断或尝试观测。

## 迁移与负例

跨目录/用户名、中文路径、WAL活跃快照、包篡改/zip-slip/符号链接、缺素材重绑定、schema升级失败回滚。原始媒体hash不变；所有revision_id/content_hash相同；不要只复制.db遗漏WAL。

## 发布结论

Vn_ACCEPTED要求该版本全部必选及累计回归PASS。V0-Min 不要求视频质量集；它只证明最简单图与人工闭环。V0.1/V0.2 才分别承担视频和完整发布质量。缺独立质量最多ENGINEERING_READY/QUALITY_PENDING；缺对端V3_INTEGRATION_BLOCKED。NOT_RUN/FAIL/BLOCKED/PASS_CANDIDATE_FOR_REVIEW不能当PASS；诊断性optional用例须在执行前声明而非失败后改为可选。

## 执行覆盖与变更边界

V0 全部十二项的生产 owner、Oracle、负例和清理映射见 [24｜执行总纲](24_EXECUTION_MASTER_PLAN.md)。最新运行进度与历史签署分别读取 execution-control 与原收据；本文件的“初始 NOT_RUN”不覆盖真实签署。

### A06 当前范围（ADR-30，2026-12-08）

V0-A06 的现行 Oracle 是验证 LVW 自身的 loopback ComfyUI 连接边界、生产 connector 与本次 `prompt_id`/history/结果绑定、共享队列等待行为、LVW 路径不调用云端或下载，以及只清理 LVW-owned 工件。LVW 不得清空共享队列、全局 interrupt/free、卸载模型、停止或重启用户管理的既有 ComfyUI。ComfyUI/custom nodes/启动器/其子进程属于用户管理的受信任本机依赖；LVW 不声称对它们实施 OS 级外联阻断或完整尝试观测，也不声称整台主机离线。该范围变更只更新 A06 的安全保证与验收 Oracle，不改变十二项分母、质量样本/阈值、预算、授权或 Gate0 状态。旧进程级离线方案及旧结果保留为历史，不重解释为符合当前 Oracle。详见[ADR-30](adr/ADR-30-SHARED-USER-MANAGED-COMFY.md)。

[25｜提速提案](25_PLAN_OPTIMIZATION_PROPOSAL.md)中的轮数/校验策略尚未批准，现行门限保持不变。对A09方法的任何后移必须新版本化、明确披露S2与S3的证据分工，不能三次冒充十次P95，也不能改写历史NO_GO。


## 2026-11-11批准的V1范围与角色修订

V1原21项保留，加MS01–08为29；V2/V3继承38/47；原Q01阈值与样本分母不降。 权威执行索引见[新版V1计划](30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。


## 2026-12-03可移植性门槛重映射

V0仍固定12项、S3质量16项；A06现行范围按ADR-30检查LVW自身loopback连接与共享Comfy非干扰，不要求换路径安装或Comfy进程树级断网。V1当前本机门禁28项，A11从V1累计中移到V3；V1项目导入导出X02/X03、本机SQLite一致性快照恢复（X03）和LVW自身本地调用安全仍验收。V2当前本机累计37项。V3累计48项，新增PORT01并包含A11跨目录/配置恢复、A21升级回滚、X09供应链恢复。没有第二台物理机器时只允许声明并验证Gate0冻结的同机隔离支持配置；不由文档校验推断移植PASS。完整映射见[ADR-28](adr/ADR-28-PORTABILITY-TO-V3.md)、[ADR-30](adr/ADR-30-SHARED-USER-MANAGED-COMFY.md)和`plans/release_gates.json`。

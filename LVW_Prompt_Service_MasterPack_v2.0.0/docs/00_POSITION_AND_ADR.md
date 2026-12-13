# 00｜定位、状态权威与架构决策

> **2026-12-05 当前交付优先级**：用户恢复正式 V0→V1 依赖路线，见 [formal-route-resumption event](../reports/formal-route-resumption-2026-12-05/coordinate-event.json)；当前 Stage/坐标只以 `plans/execution-control.json` 为准。个人视频 MVP（ADR-29）仍是已批准的历史体验计划，不再是当前正式路线的阻塞豁免或优先交付轨道；Q01、S3、阶段门禁和既有授权继续按正式计划执行。

> **2026-11-30 路线变更已批准**：按[ADR-25](adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。

LVW = Visual Prompt & Creative Asset Service。核心是“观察什么、想创造什么、怎样表达给生成器、哪些人工版本可复用”。不做第二个导演工作台。设计覆盖V0–V3，本次文档交付不代表任一产品版本已经开发。

| 系统 | 权威数据 | 允许交接 | 不允许 |
|---|---|---|---|
| Navia | 显式保存的知识/引用/来源 | 用户授权的摘要、引文、证据引用 | 浏览器凭据、默认原媒体/路径读取 |
| Narralens | 项目、脚本、生产镜头顺序、复检/审批、最终交付 | brief和参考进入，Prompt建议返回 | LVW写生产审批/剪辑/交付状态 |
| LVW | 视觉观察、推断、用户证据、创意、Prompt/配方修订 | 版本化建议/编译结果/引用 | 复制所有素材，冒充知识/史实权威 |
| Ollama/ComfyUI | 推理与生成执行 | 请求、任务、受控工件 | 接管生产项目状态 |
| Codex/Claude Code | 开发和受控工具使用 | 合同内API/MCP调用 | 成为必须在线的生产运行时 |

## 冻结决策

- ADR-01：V0为Comfy工作流MVP；V1独立服务；V2资产；V3集成，边界按版本生效。
- ADR-02：V1起模块化单体FastAPI+SQLite+受管小工件+单GPU执行槽；不引入消息集群。
- ADR-03：V0原生Comfy UI；V1–V3 React+TS+Vite/CSS Modules；Node仅构建。禁止Gradio/NiceGUI。
- ADR-04：默认已有Ollama/gemma4:26b；实际能力以目标机digest与探测为准。Prompt Assistant V0复用、V1对照，不重复下载模型。
- ADR-05：raw/机器建议/人工修订隔离；四来源域和未知值一直保留；模板编译为纯CPU。
- ADR-06：无人审通过状态作为内部编辑/保存/导出的前置；不追加NSFW过滤。模型未答不等于系统判断违规。
- ADR-07：引用优先，不复制原片；结构化资产版本、权限、索引、迁移做实，不构建海量媒体平台。
- ADR-08：V2 MCP官方SDK，按开工版本与客户端实测锁定；V3外部合同是提案，必须映射真实接口。
- ADR-09（历史原则）：升级软件与数据分开，模型外置复用。当前版本交付边界由ADR-28重基线：V0–V2当前本机，V3负责可移植发行及跨配置恢复。
- ADR-10：引用旧测试编号但不继承PASS。V0不替代V1，模拟不替代GPU/离线/真实对端。
- ADR-11：V1 首个可保留垂直切片 `R1a` 提前到 V0.1/V0.2 之前实施；它使用最终 React/FastAPI 同源架构，不新增 V0-Min.1，不改变任何版本门禁，详见[路线决策](23_V1_EARLY_FRONTEND_SEQUENCE.md)。

## 优先级

最新用户授权 > 本文件ADR > 当前plans/contracts/config > 当前docs > 只读legacy。发现同级矛盾先记录ADR，不自行扩大范围。V0的无数据库不削减V1修订/V2资产；V0依赖Comfy不改变V1独立运行。提前实现不等于提前验收：`R1a` 只提供 V1 早期切片，V1 正式 PASS 仍受完整累计门禁约束。

- ADR-12（2026-11-11，用户已批准）：V1增加R22最小多镜头分析，Stage V1-M1依赖R1骨架并先于R2最终收口；R13完整切镜/长片/资产增强仍属V2。既有V1二十一项保留，新增MS01–MS08，V1累计29项、V2累计38项、V3累计47项；原始历史收据不改分母。具体接口候选在docs/31及plans/v1-multishot-contract.json，经独审/协调者Gate0后激活，不编辑旧R1切片冻结包。
- ADR-13（同日用户指定）：Codex持有设计、合同和裁决权；ClaudeCode通过Orca可见隔离窗口实现、自检、输出收据；另一隔离实例审查；人类体验与发布签署保留。无额度/未登录进入明确阻塞，不暗中换供应商或由root批量代写。

- ADR-14（2026-11-11，CHANGE-V1-S2-HANDOFF-01已获用户批准）：仅为V1开发衔接，S3的S2前置可由原S2九项机器/独审证据＋当前621b1bf统一前端实际人签满足，按plans/tasks.json的S3-V1-ONLY-S2-HANDOFF-01逐字段/哈希核验。旧S2保持7/8未签，旧版本发布义务不变。只改变这一条准入谓词，不减少S3十二项、Q01/MS质量或资源门限，不自动激活产品Gate0。

## ADR-15｜2026-11-12 V2视觉素材理解与整理

用户已授权新增未来V2目标及详细设计，采用同一单体共享观察，增加源目录、事实描述修订、CPU命名、精确计划和唯一文件写owner。原件写入仅V2登记scope+有效确认例外；不扩大当前V1权限。详见[ADR-15](adr/ADR-15-V2-LIBRARY-NAMING.md)、[目标](33_V2_PRODUCT_REBASELINE.md)和[详细协议](34_V2_LIBRARY_ARCHITECTURE.md)。候选18项追加到现有38/47得到56/65，设计未激活；原29项V1、旧收据/失败/人签不变。

## ADR-16｜2026-11-15 开发反馈与辅助义务分层

用户已批准[交付流程修订](adr/ADR-16-DELIVERY-FLOW.md)。定向验证前置、辅助非关键诊断在严格条件下可独审列Minor、证据差异复用立即生效；最小职责拆分及垂直切片依赖逐包准入。最终189/产品29、硬安全、历史结论与必要人签不变。旧STATIC_ONLY组件约束由新版本packet逐候选替代，不修改旧冻结文件。

## ADR-22｜2026-11-27 可选本地反推引擎

[ADR-22](adr/ADR-22-LOCAL-ENGINE-ADAPTERS.md)采纳用户明确的后端可选方向：V1独立界面不强制Comfy，不禁止选择Comfy进行识别；已有Ollama是现有实现而非社区安装的唯一后端。一个已适配运行时和兼容视觉模型即可，细节见[docs40](40_LOCAL_ENGINE_ARCHITECTURE.md)。本方向覆盖旧绝对限制；详细合同尚未冻结，当前Stage/旧验收与预算不变。

## ADR-23｜2026-11-27 一Agent·天工作流迁入

[ADR-23](adr/ADR-23-ONE-DAY-WORKFLOW-MVP.md)记录了历史工作流迁入范围与指定模型；其可选预览/一日工时等阶段性描述由后续ADR-25/29覆盖。它不改变正式V1义务，也不自动赋予当前模型运行权限。

## ADR-25｜2026-11-30 V1/V2 Comfy 主路线

用户批准CHANGE-COMFY-PRIMARY-01：V1/V2图片与视频固定以ComfyUI工作流为主路线；前端禁用Ollama选择，旧Ollama产品路线暂停并移至V3兼容。该决定覆盖ADR-04的当前模型默认、ADR-22的V1后端可选、ADR-23中“可选Comfy预览/保留Ollama页面”的当前产品描述；它不删除历史代码、签署或证据，不改R0/R1/M1/R2和189/29范围，不降低门槛。Codex全V1开发授权恢复了既有V1 goal；Agent小时只作估算，但模型/运行预算、固定分母、独审和人工签署仍有效。ComfyUI和模型由用户本机准备，不在LVW自动下载或捆绑分发。详见[ADR-25](adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)。


## ADR-27｜2026-12-03 用户管理本机依赖

R0 使用包级依赖清单与用户本机 Agent 安装指引；不再把随包 FFmpeg/Python、完整原生传递库清点或第二台机器兼容矩阵作为本阶段目标。历史路线 C 选择及其候选证据原样保留，但当前计划已由 ADR-27 覆盖。应用运行时不自动安装依赖或下载模型；Agent 只在用户委派的本机准备任务中补齐清单缺项。详见[ADR-27](adr/ADR-27-USER-MANAGED-LOCAL-DEPENDENCIES.md)。该路线不代表 R0 已通过，也不改变 V1 固定验收分母和质量门槛。


- ADR-28（2026-12-03，用户已批准）：V0–V2按当前已准备的本机交付；发行级运行时/依赖许可闭包/跨目录用户恢复延至V3/R5c。V0十二项、Q16、50预览、19,047MiB与本机安全保留；V1/V2当前本机28/37项，V3累计48项。详见[ADR-28](adr/ADR-28-PORTABILITY-TO-V3.md)。这是范围重基线，不表示Stage通过。
- ADR-29（2026-12-04，用户已批准）：个人视频反推MVP计划及其当时的优先级；2026-12-05 用户恢复正式 V0→V1 路线后，该 MVP 保留为历史批准方案，不覆盖当前交付坐标。详见[ADR-29](adr/ADR-29-PERSONAL-VIDEO-MVP-PLAN.md)与[路线恢复事件](../reports/formal-route-resumption-2026-12-05/coordinate-event.json)。
- ADR-30（2026-12-08，用户已批准）：V0–V2连接用户管理、可共享的本机 ComfyUI；A06保证边界限定为 LVW 自身 loopback 调用与请求绑定，不声称 OS 级隔离或监控 ComfyUI/custom nodes 外联。该决策修改 A06 Oracle，不改变任何分母、阈值或阶段状态。详见[ADR-30](adr/ADR-30-SHARED-USER-MANAGED-COMFY.md)及[决策记录](../reports/plan-change-a06-shared-comfy-2026-12-08/decision-record.json)。

# LVW · V0–V3 当前设计汇编

由 tools/build_full_spec.py 从 docs 生成；单一产品坐标读取 plans/execution-control.json。设计与候选不代表产品已验收。

<!-- source: docs/00_POSITION_AND_ADR.md -->

# 00｜定位、状态权威与架构决策

> **2026-12-05 当前交付优先级**：用户恢复正式 V0→V1 依赖路线，见 [formal-route-resumption event](reports/formal-route-resumption-2026-12-05/coordinate-event.json)；当前 Stage/坐标只以 `plans/execution-control.json` 为准。个人视频 MVP（ADR-29）仍是已批准的历史体验计划，不再是当前正式路线的阻塞豁免或优先交付轨道；Q01、S3、阶段门禁和既有授权继续按正式计划执行。

> **2026-11-30 路线变更已批准**：按[ADR-25](docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。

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
- ADR-11：V1 首个可保留垂直切片 `R1a` 提前到 V0.1/V0.2 之前实施；它使用最终 React/FastAPI 同源架构，不新增 V0-Min.1，不改变任何版本门禁，详见[路线决策](docs/23_V1_EARLY_FRONTEND_SEQUENCE.md)。

## 优先级

最新用户授权 > 本文件ADR > 当前plans/contracts/config > 当前docs > 只读legacy。发现同级矛盾先记录ADR，不自行扩大范围。V0的无数据库不削减V1修订/V2资产；V0依赖Comfy不改变V1独立运行。提前实现不等于提前验收：`R1a` 只提供 V1 早期切片，V1 正式 PASS 仍受完整累计门禁约束。

- ADR-12（2026-11-11，用户已批准）：V1增加R22最小多镜头分析，Stage V1-M1依赖R1骨架并先于R2最终收口；R13完整切镜/长片/资产增强仍属V2。既有V1二十一项保留，新增MS01–MS08，V1累计29项、V2累计38项、V3累计47项；原始历史收据不改分母。具体接口候选在docs/31及plans/v1-multishot-contract.json，经独审/协调者Gate0后激活，不编辑旧R1切片冻结包。
- ADR-13（同日用户指定）：Codex持有设计、合同和裁决权；ClaudeCode通过Orca可见隔离窗口实现、自检、输出收据；另一隔离实例审查；人类体验与发布签署保留。无额度/未登录进入明确阻塞，不暗中换供应商或由root批量代写。

- ADR-14（2026-11-11，CHANGE-V1-S2-HANDOFF-01已获用户批准）：仅为V1开发衔接，S3的S2前置可由原S2九项机器/独审证据＋当前621b1bf统一前端实际人签满足，按plans/tasks.json的S3-V1-ONLY-S2-HANDOFF-01逐字段/哈希核验。旧S2保持7/8未签，旧版本发布义务不变。只改变这一条准入谓词，不减少S3十二项、Q01/MS质量或资源门限，不自动激活产品Gate0。

## ADR-15｜2026-11-12 V2视觉素材理解与整理

用户已授权新增未来V2目标及详细设计，采用同一单体共享观察，增加源目录、事实描述修订、CPU命名、精确计划和唯一文件写owner。原件写入仅V2登记scope+有效确认例外；不扩大当前V1权限。详见[ADR-15](docs/adr/ADR-15-V2-LIBRARY-NAMING.md)、[目标](docs/33_V2_PRODUCT_REBASELINE.md)和[详细协议](docs/34_V2_LIBRARY_ARCHITECTURE.md)。候选18项追加到现有38/47得到56/65，设计未激活；原29项V1、旧收据/失败/人签不变。

## ADR-16｜2026-11-15 开发反馈与辅助义务分层

用户已批准[交付流程修订](docs/adr/ADR-16-DELIVERY-FLOW.md)。定向验证前置、辅助非关键诊断在严格条件下可独审列Minor、证据差异复用立即生效；最小职责拆分及垂直切片依赖逐包准入。最终189/产品29、硬安全、历史结论与必要人签不变。旧STATIC_ONLY组件约束由新版本packet逐候选替代，不修改旧冻结文件。

## ADR-22｜2026-11-27 可选本地反推引擎

[ADR-22](docs/adr/ADR-22-LOCAL-ENGINE-ADAPTERS.md)采纳用户明确的后端可选方向：V1独立界面不强制Comfy，不禁止选择Comfy进行识别；已有Ollama是现有实现而非社区安装的唯一后端。一个已适配运行时和兼容视觉模型即可，细节见[docs40](docs/40_LOCAL_ENGINE_ARCHITECTURE.md)。本方向覆盖旧绝对限制；详细合同尚未冻结，当前Stage/旧验收与预算不变。

## ADR-23｜2026-11-27 一Agent·天工作流迁入

[ADR-23](docs/adr/ADR-23-ONE-DAY-WORKFLOW-MVP.md)记录了历史工作流迁入范围与指定模型；其可选预览/一日工时等阶段性描述由后续ADR-25/29覆盖。它不改变正式V1义务，也不自动赋予当前模型运行权限。

## ADR-25｜2026-11-30 V1/V2 Comfy 主路线

用户批准CHANGE-COMFY-PRIMARY-01：V1/V2图片与视频固定以ComfyUI工作流为主路线；前端禁用Ollama选择，旧Ollama产品路线暂停并移至V3兼容。该决定覆盖ADR-04的当前模型默认、ADR-22的V1后端可选、ADR-23中“可选Comfy预览/保留Ollama页面”的当前产品描述；它不删除历史代码、签署或证据，不改R0/R1/M1/R2和189/29范围，不降低门槛。Codex全V1开发授权恢复了既有V1 goal；Agent小时只作估算，但模型/运行预算、固定分母、独审和人工签署仍有效。ComfyUI和模型由用户本机准备，不在LVW自动下载或捆绑分发。详见[ADR-25](docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)。


## ADR-27｜2026-12-03 用户管理本机依赖

R0 使用包级依赖清单与用户本机 Agent 安装指引；不再把随包 FFmpeg/Python、完整原生传递库清点或第二台机器兼容矩阵作为本阶段目标。历史路线 C 选择及其候选证据原样保留，但当前计划已由 ADR-27 覆盖。应用运行时不自动安装依赖或下载模型；Agent 只在用户委派的本机准备任务中补齐清单缺项。详见[ADR-27](docs/adr/ADR-27-USER-MANAGED-LOCAL-DEPENDENCIES.md)。该路线不代表 R0 已通过，也不改变 V1 固定验收分母和质量门槛。


- ADR-28（2026-12-03，用户已批准）：V0–V2按当前已准备的本机交付；发行级运行时/依赖许可闭包/跨目录用户恢复延至V3/R5c。V0十二项、Q16、50预览、19,047MiB与本机安全保留；V1/V2当前本机28/37项，V3累计48项。详见[ADR-28](docs/adr/ADR-28-PORTABILITY-TO-V3.md)。这是范围重基线，不表示Stage通过。
- ADR-29（2026-12-04，用户已批准）：个人视频反推MVP计划及其当时的优先级；2026-12-05 用户恢复正式 V0→V1 路线后，该 MVP 保留为历史批准方案，不覆盖当前交付坐标。详见[ADR-29](docs/adr/ADR-29-PERSONAL-VIDEO-MVP-PLAN.md)与[路线恢复事件](reports/formal-route-resumption-2026-12-05/coordinate-event.json)。
- ADR-30（2026-12-08，用户已批准）：V0–V2连接用户管理、可共享的本机 ComfyUI；A06保证边界限定为 LVW 自身 loopback 调用与请求绑定，不声称 OS 级隔离或监控 ComfyUI/custom nodes 外联。该决策修改 A06 Oracle，不改变任何分母、阈值或阶段状态。详见[ADR-30](docs/adr/ADR-30-SHARED-USER-MANAGED-COMFY.md)及[决策记录](reports/plan-change-a06-shared-comfy-2026-12-08/decision-record.json)。

---

<!-- source: docs/01_PRD.md -->

# 01｜PRD：从反推MVP到创作资产服务

> **2026-12-08 当前本机安全范围（ADR-30）**：V0–V2可连接用户管理且可共享的 loopback ComfyUI。LVW负责自身 endpoint allowlist、请求与 `prompt_id` 绑定、共享服务不干预和自有工件清理；不宣称对 Comfy/custom nodes/子进程实施 OS 级隔离或完整外联观测。V0十二项、Q16、50项预览引用及质量门槛不变；可移植性继续延至V3。详见[ADR-30](docs/adr/ADR-30-SHARED-USER-MANAGED-COMFY.md)。

> **2026-11-30 路线变更已批准**：按[ADR-25](docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。

> **历史工作流MVP目标（2026-11-27，ADR-23）**：将现有Comfy/native Qwen3.5-9B路径迁入LVW页面，工作量原按最多1 Agent·天估计。该MVP不再是当前总目标；用户后续恢复完整V1 goal，并明确Agent小时仅作估算、不作硬门限。当前V1后端路线按ADR-25固定为ComfyUI，模型/运行预算及完整验收门槛保持。

## 目标用户与任务

Windows 4090/32GB单人创作者：将参考图片/短片或纯文字意图，转为可编辑、可追溯的视觉描述和下游Prompt。主题包括纪录片、写实、科幻、科普、电影质感、风格化。前两项强调来源；后几项允许创作扩展但不伪装为观测事实。

成功标准是少重复推理、少重复描述、人工稿不丢失、资料可复用，非“更自主的Agent”或“恢复原始seed”。静图不能证明连续动作；采样视频不能证明未被观察的片段；图像风格不能证明历史身份/科学结论。

## 版本化范围

| 版本 | 核心用户故事 | 数据与体验 |
|---|---|---|
| V0-Min | 上传单图→本地反推→人工编辑→复制/TXT/JSON | 最简 ComfyUI 会话闭环；无业务数据库；视频与发布硬化后移 |
| V0.1 | 增加短视频固定四帧与基础资源控制 | 受控本地抽帧、取消/晚到和资源释放 |
| V0.2 | 当前本机离线/loopback 安全、固定质量与累计验收 | 原 V0 十二项全 PASS；可移植包、安装回滚和跨目录恢复延至 V3 |
| V1 | 选模式→分析/手写→锁定字段→编译→保存修订 | 当前本机 React/FastAPI/SQLite/CLI；Comfy 主路线；28项门禁 |
| V2 | 镜头切分→检索资产/配方→批量复用→Agent调用 | 当前本机素材库/FTS5/命名/文件操作/备份/MCP；37项候选门禁 |
| V3 | Navia授权证据→Narralens brief→Prompt建议→受控生成交接 | 加入依赖发行/许可来源、支持配置部署及跨目录恢复；48项门禁 |

## 完整需求清单

R01本地媒体受控导入；R02真实视觉分析及raw；R03无模型人工路径；R04六模式；R05四目标编译；R06四来源域/镜头结构；R07不可变修订/锁定/ETag；R08 SQLite和引用工件；R09 HTTP/CLI/React；R10资源/取消/卸载；R11离线/文件安全；R12本机项目导入/导出；R13 V2切镜与PTS；R14资产/FTS5/配方；R15 MCP；R16批量恢复幂等备份；R17 Navia；R18 Narralens；R19 Comfy；R20 V3升级恢复及E2E；R31 V3可移植发行、依赖来源与跨目录恢复。

另补R21：参考属性对比、非破坏性QC候选与分镜/JSONL导出（V2），承接更早讨论的业务场景。

这些旧ID不删除；具体验收、版本和任务在`plans/requirements.json`。另有V0-R01–R12，描述V0同类最小能力而非提前宣称R01–R20实现。

## 输入输出

V0/V1默认图片JPEG/PNG/WebP≤20MiB、40MP；短视频MP4/MOV≤256MiB、60s、单帧≤8294400像素。格式与解码器实测；默认4帧、图长边1024、视频帧长边768。超限提示截短，不静默只分析前段。V2长片通过引用和分段流式处理，默认≤2h、20GiB，不全量上传到浏览器内存；V3沿用而非重复存媒体。

V0四输出：自然中英、图像Prompt、视频Prompt、标签。V1四目标：natural、image（自然描述/SD标签两种rendering）、edit（generic/Qwen适配）、motion（generic/H3适配）。**FLUX优先自然描述，不等同SD标签**。专用后端模板是配置，不新增第五套推理管线。负向词可空，目标不支持时只作用户备注。

## 纯人工闭环

没有参考/没有模型/模型未答都能创建草稿。编译不调用LLM；英文缺失不假装已翻译。已保存人工修订只读；重分析仅出新建议，显式采纳才能产生新版本。内容备注不产生任何审批权限。

## 不做

自动版权判定、人物真实身份识别/跨镜头身份追踪、史实自动认证、浏览器爬取/下载平台、全功能剪辑、模型训练、生成器权重管理、多用户SaaS、无限长片全理解、自动NSFW审核、通用Shell Agent、向量数据库、多前端框架。推荐候选项不能悄悄变为必装组件。

## 业务质量

V0独立标注10图+6片；V1起12图+6片覆盖六模式，所有模式至少2张图，全部原始结果参与评分。单样本5维0–2分，≥8且无关键幻觉才可用；V0图≥8/10、片≥5/6，V1图≥10/12、片≥5/6。24模式×目标是确定性编译组合测试，不等于24项视觉质量已合格。V2/V3继承并增时间/集成场景。

## 2026-11-11批准的V1补充

R22：短视频自动建议镜头边界、人工拆合/校正、每镜头独立抽帧和人物/场景/简单动作证据、逐镜头草稿/提示词及清单导出。沿用60秒/256MiB/源8294400像素，最多12镜头，每镜头1–4实际不同帧（通常2–4，短段少帧明确标注）。人物仅可见人数/外观/姿态，不识别真实身份或承诺跨镜头追踪。动作必须有时间/帧证据，观察/推断/未知分域；像素差不能当动作识别。渐变/叠化先提示疑似供校订，不承诺复杂转场恢复。整体四帧路径继续保留。完整资产库、长片、ASR、MCP仍后置。见docs/30–32；新八项叠加原二十一项，旧质量阈值不降。

## 2026-11-12｜V2目标增量（ADR-15）

产品定位补充为本地优先的视觉素材理解与整理工作台。R23–R30覆盖本地源引用/登记、描述与来源unknown、确定性命名、预览确认、同卷不覆盖文件操作、恢复撤销、稳定检索和大素材离线人工路径。DJ及通用图视频为核心，BPM/调性/曲名/识人/ASR与联网查询不纳入。

V2用户路径为登记→分页扫描→分析或手工→中英模板→预览/编辑/CSVJSON→精确确认→apply→日志/undo。上传副本不具有原件写授权；未知身份/日期不可AI补齐。保留原R13/R14/R15/R16/R21义务、V1/R22短片限制与已签范围。详细范围及候选指标见[33](docs/33_V2_PRODUCT_REBASELINE.md)，实现边界见[34](docs/34_V2_LIBRARY_ARCHITECTURE.md)，固定候选用例见[35](docs/35_V2_LIBRARY_EXECUTION_AND_ACCEPTANCE.md)。新增需求/指标尚非运行批准或产品验收。

## 视觉理解收束增量（设计候选）

[docs39](docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md)细化既有R02/R03/R05/R06及V1多镜头：客观非露骨人体艺术观察、明确失败/unknowns、逐镜头有来源的提示词。保留人工路径，不承诺识别所有成人内容；尚未实测/激活新合同，不改变版本与固定分母。

2026-11-22用户澄清动作理解纳入目标、优先级不变：R02/R06及V1多镜头应区分人物姿态与连续动作，输出有时间/帧来源的动作和顺序、遮挡/采样未知；不能以外观或切镜成功代替动作理解。在既定M1相关包内实现与验证，详见docs39修订3，新增数值门限/DTO尚未冻结。

## 本地运行时可选增量（2026-11-27，方向已采纳）

V1/V2自动图片与视频反推使用本机ComfyUI固定工作流；前端不得选择或自动切换到Ollama。缺引擎、节点或模型时准确显示不可用原因，保留人工编辑和导出。Ollama代码及历史结果继续保留，兼容适配推迟V3。该路线取代本段旧ADR-22“V1后端可任选”表述，不修改固定验收分母或声明已经实现。

## 本阶段最小体验与工作上限（ADR-23）

此前图片/有界短片工作流MVP按ADR-23迁入Comfy与固定9B模型，结果可作为预览体验但不代替正式SceneRevision/精准PTS、R1保存重开、完整M1或V1固定分母验收。该MVP不取消当前完整V1目标；Agent小时不作硬停止门槛，模型与运行预算、固定门禁、独立审查及人工签署仍有效。Ollama旧路线暂停至V3。

本阶段用户故事按WF01–05在候选交接包中闭合，不将尚未交付的R1 SQLite保存重开设为预览前置。用户应能在页面上传→分析→逐镜头阅读→手改→复制/下载；刷新后是否恢复仍按原R1真实交付状态披露，下载不冒充数据库保存。持久化、正式分镜编辑、精准PTS、完整质量矩阵及更多后端落在各自原阶段，不删除义务。


## 2026-12-03｜可移植性范围调整

V0–V2依赖由用户按本机清单准备，功能在当前支持主机验证；本机Agent准备指引不构成便携包承诺。X02/X03项目导入/导出和SQLite本机备份恢复仍保留。仅跨目录/用户生命周期、运行时打包/许可分发闭环与干净部署核验延至V3。此项是用户已批准的计划范围，不代表新门槛已验收。

---

<!-- source: docs/02_UX_TARGET.md -->

# 02｜目标体验、状态和门限

## V0：工作流而非平台

两个工作流“图片反推”“视频反推”，输入/规则/建议/工作稿四分组；已有面板优先，缺口才加原生JS。独立人工编辑/导出不得接在可能失败的模型节点之后。典型≤5个主要操作；4帧预览附采样时间与“未分析音频”。会话未导出关闭会丢失，要提示；不暗中建立localStorage资产库。

## V1：单页工作台

左参考预览，中间观察/推断/证据/创作字段，右机器建议和人工稿，底部版本/导出。上传→模式/目标→分析→采纳/修改→保存复制。无模型时同页保留所有人工能力。非空草稿采纳需要确认；冲突时显示差异和另存，不最后写覆盖。输入规则和高级资源参数折叠。

## V2：资产库 + 配方 + 任务

工作台之外增加Library，按文字、标签、类型、来源、配方过滤。结果卡显示可复用Prompt版本、源可用性、镜头范围。选中资产→引用已有修订或创建分支；删除是可恢复的归档/引用解除，不删原片。Recipe编辑产生新版本；批量任务按项失败、恢复、不阻断手工编辑。没有向量索引时明确叫“文字/标签检索”。

## V3：项目群交接

Integration页显示Navia授权范围、Narralens源镜头版本、Comfy工作流版本、建议/执行/接收状态。对端离线则排队或保留待交接稿；不伪报已交付。授权只约束数据与机器操作，不是内容审批。Prompt建议和Narralens最终采纳分开；只有后者掌握生产状态。

## 全局状态体验

queued/preparing/running/partial/succeeded/failed/cancelling/cancelled/interrupted分清。resource_state独立，取消反馈不意味着GPU已停。明确错误、重试范围、保留了什么。模型结果到达只进建议区；手动工作稿依靠draft_epoch/etag保护。日志不要给假百分比。

## 可测门限（设计值，不是实测）

| 指标 | V0 | V1–V3 |
|---|---|---|
| 点击/取消反馈 | ≤1s | ≤1s |
| 等待提示 | ≤2s | ≤2s |
| ≤20000字编辑/复制反馈 | ≤1s，导出≤2s | 同左；保存API P95≤500ms（不含大文件hash） |
| 默认热模型单图/4帧 | 各10次P95≤180/300s；另报冷加载 | 同左，超过需正式ADR而非隐性缩输出 |
| 超时 | 分析420s硬上限；释放另测 | 单窗口420s；批量按窗口，不能把2h片视为单窗口 |
| GPU | 总峰值<23GiB；21GiB为优化目标 | 同左；不把网络锁当驱动级隔离 |
| 内存 | 系统可用RAM≥2GiB | 同左；LVW+子进程/Ollama汇总Private Bytes≤26GiB作为补充预算 |
| 资源释放 | 已停止计算后30s内/api/ps消失且GPU回到空闲基线+1GiB，3次采样 | 同左；取消≤60s仍未停则RESOURCE_BUSY，人工仍可用 |
| 前端 | 1280/1920桌面、原生200%可达 | 360/768/1280/1920，200%不隐藏核心操作 |
| 资产查询 | 不适用 | V2起1000引用，P95≤500ms，结果首屏≤1s，虚拟/分页不冻结 |
| 包迁移 | 同宿主中文/空格目录 | V1新目录/用户；V3干净Windows宿主与数据恢复 |

测试模型默认卸载；热基准临时保持加载并结束后恢复配置。P95采用nearest-rank，10次即第10个，样本数必须披露。无伪造吞吐/计时。更大数据量/8帧/8192 ctx是另测配置，不是默认承诺。

## 原型解释

`prototype/index.html`可切四版本、六模式、四目标、选择本地预览、模拟成功/取消/模型不可用、修改并导出设计示例。醒目标记“演示”，不运行真实模型；原型不是节点图或React实现。本包浏览器检查只证明原型本身。

---

<!-- source: docs/03_ARCHITECTURE.md -->

# 03｜架构设计：连续演进，不重复建系统

> **2026-11-30 路线变更已批准**：按[ADR-25](docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。

## V0拓扑

```text
ComfyUI原生界面/已装Prompt Assistant
  ├ 图片→受控缩放 ─┐
  ├ 视频→有限抽帧 ─┼→Ollama→raw/建议→显式采纳
  └ 人工稿→CPU四输出→复制/导出（独立路径）
                        推理调用finally→释放检查
```

最多一个LVW薄扩展。Comfy为宿主，Ollama为执行。无业务持久队列/数据库。平台上传、现有历史和临时帧落盘必须披露。不得把整个视频先载入GPU张量再挑4帧。

## V1–V3目标拓扑

```text
React静态dist ── 同源HTTP ─┐
CLI / V2 MCP stdio ────────┼→ FastAPI / Application Service
V3对端适配 ────────────────┘      ├ Compiler（CPU纯函数）
                                 ├ Revision / Asset / Evidence
                                 ├ Job Coordinator（单GPU槽）
                                 └ SQLite Repository / 文件工件
                                    │
                       CPU预处理→固定ComfyUI工作流（V1/V2）
                       历史Ollama provider（V1/V2禁选；V3兼容候选）
```

浏览器不直连推理后端，不拿绝对路径/凭据；MCP薄代理到同一服务，不因多客户端启动多份GPU Worker。当前V1/V2只有Comfy固定图分析入口和人工路径；Comfy不可用时不得回退Ollama，人工编辑/导出仍可用。Ollama provider代码留作历史并在V3再评估兼容；V3生成交接权限另算。此拓扑由ADR-25批准，具体能力仍需逐Stage实现和验收。

## 代码边界

`domain/{PromptSpec,compiler,revision_policy}`不依赖HTTP/Comfy；`services/{media,analysis,assets,jobs}`持有业务；`adapters/{ollama,comfy,navia,narralens}`隔离协议；`repositories/sqlite`唯一写权限；`api/cli/mcp`入口共享服务。前端只管理展示和草稿状态，不复制后端事务规则。

V0提取的模板/预处理/结果合同可迁移；Comfy节点ID、插件路由、session graph不是正式业务对象。输入output schema版本需转换，不把V0 run_id当revision_id。

## 控制面与执行面

CPU编译/保存与GPU队列独立。V1 SQLite记录job/attempt，进程崩溃标interrupted、显式重试；V2才提供批量续跑策略/lease/恢复。写入时CAS检查attempt_id和cancel_epoch；结果原子发布，人工修订append-only。

V3 GPU协调只约束所有接入协作租约的生产者；不控制未接入的外部Comfy/Ollama。发现未知占用返回RESOURCE_BUSY，不能kill其他进程。对端队列和本地job要有分别的id，不制造分布式“恰好一次”承诺。

**共享 ComfyUI 信任边界（ADR-30，2026-12-08）**：V0–V2 可连接用户已启动且可能被其他工作流共享的 loopback ComfyUI。LVW 只管理自己的 `prompt_id`、状态/history/结果和自有临时文件；队列繁忙时显示等待，不清队列、不抢占、不全局 interrupt/free、不卸载或停止用户已有服务。LVW 应在自身 connector 入口拒绝非 loopback/云端地址。ComfyUI、custom nodes、启动器及其子进程是用户管理的受信任依赖；LVW 不提供这些进程的 OS 级断网或完整外联观测保证，也不宣称整机离线。A06 的现行验收范围见 ADR-30。

## 数据权威与缓存

媒体本体引用默认归来源系统；hash标识内容，asset_id标识业务引用。模板版本、模型digest、采样、输入hash形成analysis_key；结果缓存只供显式复用、不得覆盖人工稿。更新模板产生新key，不能命中旧结果伪称已用新模板。

## 部署单元

V0增量工作流/薄扩展；V1一个Python服务（含静态前端）+本机ComfyUI固定图外部执行；V2增加同应用模块而非新数据库服务；V3再评估Ollama兼容适配。无Redis/MongoDB/独立向量库/大Agent运行时。Node仅构建，所有浏览器资源本地。


## 2026-11-11批准的V1范围与角色修订

V1新增SceneRevisionOwner、FrameEvidenceOwner与有界持久化父子任务，单体/SQLite/单GPU不变。 权威执行索引见[新版V1计划](docs/30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](docs/32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。

## 2026-11-12｜V2共享视觉事实与安全文件操作

同一FastAPI/SQLite增加SourceRegistry、AssetDescriptor、NamingCompiler、RenamePlanner、FileOperationService/Journal。最后一项是唯一原件写owner；Repository仍是唯一数据库写边界。浏览器/MCP只用ID与相对展示位置，无新桌面/数据库/微服务。最终V1持久任务与修订须以真实交付核验后复用；现有内存字典不当作库。

analysis_key的template版本指**分析模板**；命名模板仅参与plan_hash，改命名模板不重推理。创作输出不升级事实；源文件业务ID、物理身份与内容hash分离。native no-replace、短事务intent/文件动作/event、恢复及反向计划完整规范在[34](docs/34_V2_LIBRARY_ARCHITECTURE.md)。候选设计未激活，原件写权限不从V1继承。

## 2026-11-15 最小职责分离

ADR-16/docs36将native平台原语、run生命周期、证据记录、测试夹具清理分清唯一owner。保持同一FastAPI/SQLite/Ollama单体；先逻辑隔离及最小夹具helper提取，允许文件范围由新packet冻结。不得把本设计当成生产broker重写或提前引入V2/V3平台的授权。

## 视觉链路收束设计

[docs39](docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md)沿用本架构与docs31 owner，区分观察证据、内部诊断、正式机器建议与CPU编排。候选采用现有FFmpeg真实PTS及PySceneDetect帧评分适配，不引入第二解码/推理服务；模型对照与兼容DTO未冻结，当前生产接口不变。

动作范围增量（优先级不变）：appearance与action候选profile分离；VideoKernel提供短窗真实PTS，VisionProvider保持图序，FrameEvidenceOwner管理动作/对象/区间/来源，Compiler只编排事实。4/8帧对照、重叠窗口及输入预算均先试验再冻结，当前旧视频合同不变，见docs39修订3。

## 可插拔反推引擎

[docs40](docs/40_LOCAL_ENGINE_ARCHITECTURE.md)与ADR-22保留早期多引擎候选；其V1 Ollama/Comfy任选路线已由ADR-25覆盖。V1/V2使用本机Comfy固定图，Ollama和其他HTTP兼容后移V3；不改变strict Job/ModelRun/PromptSpec，不建立通用推理平台。

**ADR-23本阶段优先级覆盖**：先做现有FastAPI→固定Comfy API图→native完整9B→本次JSON/text→现有React预览的薄桥接；工作流可暂时持有内部切镜，必须标注采样时间/来源且不写正式SceneRevision。共享CPU切镜提取与Ollama适配器重构保留为后续收敛，不作为迁入前置。用户指定模型是`Qwen3.5-9B-abliterated_int8_convrot`，不是H3裁剪编码器；运行兼容未验证。详见[ADR-23](docs/adr/ADR-23-ONE-DAY-WORKFLOW-MVP.md)。

---

<!-- source: docs/04_ROADMAP.md -->

# 04｜V0–V3迭代目标与门禁

> **当前开发优先级（2026-12-04，ADR-29）**：PERSONAL-VIDEO-MVP → 本机Comfy图片/短视频真实反推、逐镜头结果、编辑和导出 → 一次集中体验验收。正式V0.2质量门禁及R0/Q01仍未完成，但不再是个人MVP的先决条件。MVP完成不等同正式V0.2、V1或发布通过；完整正式路线仍保留在下方版本表。

> **2026-12-08 当前安全范围（ADR-30）**：本机 Comfy 可由用户管理并与其他任务共享；A06 验证 LVW 自身 loopback 调用、任务绑定和非干扰，不要求 Comfy 进程树级离线隔离。版本分母及质量门槛不变；可移植性仍延至V3。详见[ADR-30](docs/adr/ADR-30-SHARED-USER-MANAGED-COMFY.md)。

> **2026-11-30 路线变更已批准**：按[ADR-25](docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。

> ADR-23曾限定工作流迁入的一日实现范围；当前产品交付顺序已由ADR-29更新为个人视频反推MVP。ADR-23指定模型与历史交付记录仍作背景，不再决定本轮计划，不扩展为新预算或新推理授权。

| 版本 | 阶段 | 出门能力 | 出门证据 |
|---|---|---|---|
| V0-Min | V0-S0~S1 | 单图反推、独立人工四输出、复制/JSON/TXT | V0-A01/A03/A04/A05/A08 全 PASS |
| V0.1 | V0-S2 | 增加短视频四帧、文件安全、资源与取消 | 累计 V0-Min + A02/A07/A09/A10 全 PASS |
| V0.2 | V0-S3 | ADR-30 的 LVW loopback Comfy边界、共享服务非干扰、固定质量和累计验收 | V0-A01~A12 全 PASS；不声称 Comfy进程树隔离；发行包/跨环境恢复移至 V3 |
| V1 | R0复核、R1、M1、R2 | 当前本机Comfy主路线、多镜头、六模式四目标、修订、CLI与项目导入导出 | 本机固定分母28项（A11移至V3）；V0合同累计回归 |
| V2 | R3、R4 | 真实PTS、资产/FTS5/配方、MCP、批处理恢复 | 本机累计37项；V1本机范围回归；发行可移植性不在此阶段 |
| V3 | R5a、R5b、R5c（旧R5细拆） | 三对端交接、资源协调、可移植发行/依赖来源、跨目录恢复、升级回滚、E2E | 累计48项（含A11、PORT01）；V1/V2本机范围回归 |

Q01为独立质量；X为对旧包未细化风险的补强，并非取消旧A/F。精确门禁见plans/release_gates.json。文档版本2.0≠产品V2。

## 当前个人交付顺序与正式路线

个人MVP的当前实施顺序见[PERSONAL-VIDEO-MVP机器计划](plans/personal-video-mvp-roadmap.json)：计划基线→产品闭环→受影响检查及一图一短片真实路径→一次聚焦独审→用户体验。当前只细化和执行这条路线；除直接阻断MVP的事实外，不再为后续阶段预建packet、子包、候选合同或验证平台。

完整正式产品路线仍保留其冻结依赖顺序，但在MVP交用户体验前仅作为粗粒度路线索引，不作为当前活动队列。进入后续阶段时，按届时的实际代码、用户反馈和未关闭合同义务，临近准入再制定最小实施/验收包。完整路线义务不能用个人MVP替代，也不要求现在提前完成所有未来Stage的详细设计。

### 正式路线历史与未关闭义务

原正式序列 `V0-Min → R0 → R1a → V0-S2 → V0-S3 → R1 → V1-M1 → R2 → R3 → R4 → R5a → R5b → R5c` 仍是版本出门路线。`R1a` 是实现切片而非新产品版本，详见[决策 23](docs/23_V1_EARLY_FRONTEND_SEQUENCE.md)。个人MVP不是该路线中的新PASS，也不清除S3/R0正式欠项。

这项调整只改变开发优先级，不改变上表的版本能力、累计验收和发布顺序。允许前序版本尚未正式出门时实现无依赖代码，但 V1 不得在 V0 合同映射、R1/R2 和 V1 固定分母全部通过前宣称 `V1_ACCEPTED`。

## 进入与退出

V0-S0是探测不是产品验收，禁止用完整发布项卡住开工。V0-Min 收缩决策界定其历史签署范围；当前交付目标读取 execution-control，V0.1/V0.2 不得反向阻塞 V0-Min 出门，但其风险和用例继续保留。V1前复核完整 V0.2 转换和独立API；旧Prompt Assistant只作对照，不再是依赖。V2迁移保留所有已保存revision_id和hash。V3仅在真实授权/对端合同可调用时完成相关E2E，模拟能解阻开发不能通过发布。

可在前序受阻时实现无依赖功能，但不能提前宣称整个版本通过。项目负责人已明确批准 `R0/R1a` 提前实施；其后的跨里程碑推进仍以冻结 Stage Packet、授权边界和固定门禁为准。

## 不继承什么

不继承旧报告PASS、不把4帧近似升格为精确PTS、不把工作流JSON改名为API服务、不把本地检索当语义模型、不把返回Prompt当视频已生成、不把外部任务提交成功当Narralens已采纳。

## 范围升级

候选新模型、超出V2有界引用库的平台化海量图库、Linux二进制、多用户、语义向量检索、ASR、自动剪辑不属于V0–V3必选。出现真实需求再ADR；不得为“完整”把它们加到默认依赖。工期由目标机基线与实际burn-down修订，不写虚构保证日期。

## 执行状态与待决优化

完整子阶段和证据边界见[24｜执行总纲](docs/24_EXECUTION_MASTER_PLAN.md)，正式完成度只在`plans/execution-control.json`。本章是版本路线，不表示每阶段已经执行。个人视频MVP是当前交付优先级；它不改写正式V0–V3状态，也不代表完整V1目标已完成。

[25｜提速提案](docs/25_PLAN_OPTIMIZATION_PROPOSAL.md) 全部为待批准项，不能反向修改本章门禁、docs/22–23 已签范围或原失败。V0.2仍需全部十二项；21/30/39为早期快照，原canonical基线29/38/47也已由ADR-28重映射为当前28/37/48。


## 2026-11-11批准的V1范围与角色修订

批准顺序在R1后R2前加入V1-M1；S2/S3依赖保留；V2完整R13仍保留。 权威执行索引见[新版V1计划](docs/30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](docs/32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。

## 2026-11-12｜未来V2目标与候选分母

[ADR-15](docs/adr/ADR-15-V2-LIBRARY-NAMING.md)采用R3-L1源素材库、R3-L2描述/命名预览、R4-L3文件操作恢复撤销、R4-L4批次/FTS/MCP/离线及质量回归，保留原R3/R4全部子项。当前可完成V2-D0设计，不激活V2业务，原S3→R1→M1→R2顺序与进度不变。L5监控/auto apply/文档/更多容器/跨卷另定。

本章21/30/39为早期快照，ADR-12后的29/38/47及旧候选56/65均为历史快照；当前计划按ADR-28为28/37/48及未激活候选55/66。工作包依赖与新增用例见[35](docs/35_V2_LIBRARY_EXECUTION_AND_ACCEPTANCE.md)；任何指标/运行预算/真实目录仍待绑定，旧硬门限不降低。

## 2026-11-15｜交付路线执行增量

用户已批准[ADR-16](docs/adr/ADR-16-DELIVERY-FLOW.md)与[docs36执行修订](docs/36_DELIVERY_WORKFLOW_REBASELINE.md)。O1/O2/O6立即作用于新候选的执行规则，O3最小拆分、O4依赖审计及O5有限pilot逐包准入；本节覆盖此前把全部优化一概写成未批准的表述，但不追溯批准docs25的安装树校验次数或性能样本缩减方案。正式R1/M1/R2退出顺序、Stage完成数、189组件及29产品最终分母、真实质量/资源/授权/人签不变。实际开发前置按plans/v1-workpack-development-map.json逐项Gate0验证，不以路线表直接启动产品运行。当前优化组件packet的精确命令/候选/guard/预算仍待root封存ACK。

## 能力收束实施切片候选

[docs39](docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md)提出RC收口后VC-A单图诊断/人体艺术小试、VC-B三镜头闭环、VC-C既有V1累计收口；这些是既有阶段内的候选切片，不是新增版本或已激活Stage。docs38的正式依赖/人签及原质量门禁保持；估算不是承诺交期。

范围纠正：动作理解纳入既定M1，不提升优先级。继续RC纠偏→R1持久化及必要收口→M1时间轴/人物/场景/动作→R2出门。docs39修订2的动作先行与10–16日排程不再适用；在当前纠偏收口后按实际剩余义务更新估算，不把文档纠正称作已提速。

## 2026-11-27 后端可选方向

[docs40](docs/40_LOCAL_ENGINE_ARCHITECTURE.md)/[ADR-22](docs/adr/ADR-22-LOCAL-ENGINE-ADAPTERS.md)的E0→E3是早期多引擎候选路线，已由ADR-25覆盖当前产品顺序。V1/V2使用Comfy主路线，Ollama兼容只在V3实施；历史provider继续保留但不能从V1页面选择。该路线覆盖不改变R0/R1/M1/R2依赖、固定门槛或完成数。


## 2026-12-03｜当前主计划的可移植性边界

V0–V2 不做发行级便携运行时、依赖/许可再分发闭包、跨目录/用户恢复或干净宿主安装验收。保留用户本机依赖清单与 Agent 引导、功能所需的项目导入/导出、SQLite备份/恢复、loopback/no-egress安全。完整映射及 A11/PORT01→V3 见[ADR-28](docs/adr/ADR-28-PORTABILITY-TO-V3.md)。这是计划调整，不改变当前执行坐标或宣告任何 Stage PASS。

---

<!-- source: docs/05_BUILD_PLAN.md -->

# 05｜完整开发计划与实现交付

## 当前个人视频反推MVP（ADR-29）

当前优先目标是通过现有统一页面和Comfy工作流闭合图/短视频反推、镜头结果、人工编辑、复制/导出。具体三包路线见[personal-video-mvp-roadmap.json](plans/personal-video-mvp-roadmap.json)。MVP只做直接阻断该路径的修复；复用既有实现、启动入口和检查，不再扩建通用Harness、执行器、watchdog或证据平台。

R0 provider-smoke、Q01（12图+6视频）、S3 Q16/50预览与S3正式六项仍在完整V0/V1正式路线，但本轮不作为个人MVP前置。它们没有通过，未来正式阶段也不能略过。完成个人MVP只产生“可供用户体验”的候选，不自动完成V0.2或V1。

权威清单`plans/tasks.json`给每项依赖、产物、关联需求/用例、实现步骤与阶段出门。下表是阶段范围目录；实际执行拆分、完成度、V0全覆盖、进入/退出与失败恢复见 [24｜执行总纲](docs/24_EXECUTION_MASTER_PLAN.md)。未冻结的后续 Stage 不称为可直接执行；准确命令、候选与授权需在其 Gate0 补齐。

| 阶段 | 实现工作 | 交付 |
|---|---|---|
| V0-S0 | 只读盘点/备份、模型单图+4帧、节点注册/参数/许可与取消卸载探测 | inventory、node-bindings、baseline、依赖锁候选 |
| V0-S1 | 独立人工编辑导出优先，图片预处理/真分析/建议分离/四输出 | 图片UI/API图、人工流程、模板及导出 |
| V0-S2 | 视频上传/限量解码、采样预览/时间性质、请求级资源锁/清理 | 视频UI/API图、资源与异常测试 |
| V0-S3 | LVW loopback Comfy连接/共享服务非干扰、固定质量集、累计验收 | 真实验收、使用说明、依赖指引及 LVW-owned 清理证据；不要求隔离用户 Comfy 进程树；不做便携发行/跨目录迁移 |
| R0 | Comfy provider-smoke、固定Q01与本机依赖准备路径 | 复用审计、架构差距、包级依赖清单和用户本机Agent指引；不做发行许可闭包 |
| R1a | 最终架构的单图简易前端：受控上传、分析状态、raw/建议/人工稿、四输出、复制/导出 | 可保留 React 页面、FastAPI 最小合同子集、定向测试 |
| R1 | React SPA、FastAPI合同、人工镜头、CPU编译、SQLite和受控导入 | 实际前后端、单元/API测试、模板矩阵 |
| R2 | Comfy任务/CAS、修订/导出、CLI/项目导入导出与V1累计收口 | 当前主机V1运行交付、CLI/API、28项本机门禁；便携发行及跨目录恢复归V3 |
| R3 | PySceneDetect/真实PTS、长片分窗、资产链接/FTS5/配方、Library | V2资产/时间功能、迁移DDL、检索实测 |
| R4 | MCP薄工具、批量/lease/幂等恢复、备份/restore | 真客户端、故障注入、V2运行包 |
| R5a | 外部能力握手、Navia显式证据导入、Narralens建议与冲突 | 双端合同与真实安全测试 |
| R5b | Comfy工作流allowlist/参数映射/收据/单GPU协作 | 真生成交接、超时不重复提交与取消隔离 |
| R5c | 集成UI、可移植发行/依赖来源与许可、跨目录恢复/回滚、离线三系统E2E | V3支持配置、发行/恢复路径、兼容表、可复核审计包 |

正式版本顺序仍是 `V0-S1 → R0 → R1a → V0-S2 → V0-S3 → R1 → V1-M1 → R2 → R3 → R4 → R5a → R5b → R5c`；当前个人MVP优先级由ADR-29覆盖，不能把这条历史正式顺序当成每个个人体验增量的全量前置。R1a不产生独立发布版本，V0–V2当前本机范围与门禁见ADR-28。机器计划见`plans/tasks.json`、`plans/personal-video-mvp-roadmap.json`和`plans/execution-control.json`。

## 每阶段统一步骤

先更新环境/变更清单；实现合同与测试；产物校验；单位/集成/真实场景分层执行；失败修复复跑；报告实际PASS/FAIL/BLOCKED/NOT_RUN。合同先冻结再让前后端并行；同卡硬件测试串行。功能开发、环境准备和外部依赖阻断分别计量。

## 实施目录

```text
lvw/
  v0_patch/{custom_nodes,workflows,templates,scripts}/
  backend/app/{api,domain,services,repositories,adapters,cli}/
  frontend/src/{features/workbench,features/library,features/integrations,api,components}/
  mcp_bridge/              # 业务服务薄代理，无第二GPU worker
  contracts/ templates/ migrations/
  tests/{unit,contract,integration,e2e,hardware,offline,security,quality}/
  scripts/{build,diagnose,backup,restore,rollback}/
  reports/ manifests/
```

V0交付真实workflow；本设计包不伪造具体节点。正式代码生成Pydantic/OpenAPI/TS类型，合同变更做双向一致性测试。编译/导出不受GPU队列影响。入站文件安全和人工版本保护优先于美化UI。

## 交付与停止

每版本给出当前阶段要求的可运行产物、依赖清单/准备说明、用法、测试和证据；不能只有截图。V0–V2不要求便携发行包、跨目录/用户恢复或干净宿主兼容验证。V3负责冻结并验证声明的发行和恢复支持配置；不要求无依据地承诺任意主机兼容。所有缺口进入risk register；不修改旧成功证据来覆盖当前失败。

## 2026-11-05 执行文档整合

- `docs/24_EXECUTION_MASTER_PLAN.md`：覆盖全部 V0-R01–R12、S0–S3与提前的R0/R1a，列明剩余批次、owner、文件范围、Oracle、证据、清理与人工门限；V1–V3按同一栏位扩展。
- `plans/execution-control.json`：唯一当前坐标与 development_outline 子阶段完成度；tasks/requirements/cases 的初始状态不是运行看板，不能用它们否认已签署结果或补造 PASS。
- `docs/25_PLAN_OPTIMIZATION_PROPOSAL.md`：颗粒度、重复回归、安装树校验、压力轮数和修复预算的精确差异；均等待项目负责人批准。

本次只完善文档和用户要求的停止报告格式。原Stage、四权分离、质量阈值、固定分母与运行程序未改变，不因补文档额外重建治理平台。


## 2026-11-11批准的V1范围与角色修订

V1-D0设计/工具→原前置→R1四包→M1三包→R2四包；每Stage集中验收、一个实现owner。 权威执行索引见[新版V1计划](docs/30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](docs/32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。

---

<!-- source: docs/06_ACCEPTANCE.md -->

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

V0 全部十二项的生产 owner、Oracle、负例和清理映射见 [24｜执行总纲](docs/24_EXECUTION_MASTER_PLAN.md)。最新运行进度与历史签署分别读取 execution-control 与原收据；本文件的“初始 NOT_RUN”不覆盖真实签署。

### A06 当前范围（ADR-30，2026-12-08）

V0-A06 的现行 Oracle 是验证 LVW 自身的 loopback ComfyUI 连接边界、生产 connector 与本次 `prompt_id`/history/结果绑定、共享队列等待行为、LVW 路径不调用云端或下载，以及只清理 LVW-owned 工件。LVW 不得清空共享队列、全局 interrupt/free、卸载模型、停止或重启用户管理的既有 ComfyUI。ComfyUI/custom nodes/启动器/其子进程属于用户管理的受信任本机依赖；LVW 不声称对它们实施 OS 级外联阻断或完整尝试观测，也不声称整台主机离线。该范围变更只更新 A06 的安全保证与验收 Oracle，不改变十二项分母、质量样本/阈值、预算、授权或 Gate0 状态。旧进程级离线方案及旧结果保留为历史，不重解释为符合当前 Oracle。详见[ADR-30](docs/adr/ADR-30-SHARED-USER-MANAGED-COMFY.md)。

[25｜提速提案](docs/25_PLAN_OPTIMIZATION_PROPOSAL.md)中的轮数/校验策略尚未批准，现行门限保持不变。对A09方法的任何后移必须新版本化、明确披露S2与S3的证据分工，不能三次冒充十次P95，也不能改写历史NO_GO。


## 2026-11-11批准的V1范围与角色修订

V1原21项保留，加MS01–08为29；V2/V3继承38/47；原Q01阈值与样本分母不降。 权威执行索引见[新版V1计划](docs/30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](docs/32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。


## 2026-12-03可移植性门槛重映射

V0仍固定12项、S3质量16项；A06现行范围按ADR-30检查LVW自身loopback连接与共享Comfy非干扰，不要求换路径安装或Comfy进程树级断网。V1当前本机门禁28项，A11从V1累计中移到V3；V1项目导入导出X02/X03、本机SQLite一致性快照恢复（X03）和LVW自身本地调用安全仍验收。V2当前本机累计37项。V3累计48项，新增PORT01并包含A11跨目录/配置恢复、A21升级回滚、X09供应链恢复。没有第二台物理机器时只允许声明并验证Gate0冻结的同机隔离支持配置；不由文档校验推断移植PASS。完整映射见[ADR-28](docs/adr/ADR-28-PORTABILITY-TO-V3.md)、[ADR-30](docs/adr/ADR-30-SHARED-USER-MANAGED-COMFY.md)和`plans/release_gates.json`。

---

<!-- source: docs/07_SECURITY_AND_THREATS.md -->

# 07｜攻击者视角与安全边界

| 攻击/失败路径 | 影响 | 必须防线与用例 |
|---|---|---|
| 图片字幕/网页/模板提示注入 | 诱导执行命令/泄漏资料 | 将内容视为数据、无tools给VLM；MCP白名单；V0-A07/A08/X01/A15 |
| 任意路径、UNC、重解析、zip-slip | 越界读写/破坏工作区 | resolve+允许根、拒绝链接、无shell拼接；A08/X03/X09 |
| 巨幅/长片/压缩炸弹 | OOM/磁盘满 | 像素/时长/字节/帧/临时配额/子进程超时；V0-A07/A10 |
| 本地网页跨源请求或DNS rebinding | 未授权调用loopback | 校验Host/Origin、随机本地会话token、非GET写操作鉴权；X01 |
| 供应链自动更新/插件联网 | 隐私外泄/环境损坏 | 固定版本hash、离线资产、增量patch和回滚；A09/X02 |
| 取消/重复提交/重启晚到 | 错写人工稿/重复生成 | attempt fencing、CAS、幂等键payload hash、unknown状态；A07/A16/X08 |
| 多系统写同一镜头/审批 | 状态冲突、不可追溯 | 明确权威、只返回建议、ETag/源版本；A19/X07 |
| 史实/科学幻觉 | 误导内容 | 四来源域+unknown+人工证据；Q01/A12/A22 |
| 人审备注变成执行门禁 | 卡住创作 | 不建approval_required内容字段，手工路径永在；V0-A08/A01/A05 |
| GPU租约与实际资源脱节 | 外部任务被误停或OOM | 协作者锁+实际检测，不控制未接入客户端；A20/X08 |

应用默认只绑定127.0.0.1，拒绝非预期Host/Origin；不要为了插件CORS方便开`*`。本地token存操作系统当前用户可读配置，不在日志/导出出现。上传生成受管ID，不让浏览器提交任意绝对路径；登记来源根须本机操作和授权。

没有内容审核器≠没有授权。Navia“显式保存/授权”是资料访问边界，不是审查题材。Narralens自身生产复检仍由它负责，LVW不篡改也不复制。文件/网络保护不能被“人工负责NSFW”当作移除理由。

无通用Shell、任意URL抓取、任意Comfy工作流执行、直接SQL MCP。日志默认不含原图base64、完整私人Prompt、cookie、绝对路径；诊断包脱敏且显式导出。第三方源码/模型/素材许可证各自核验，不作自动法律结论。

---

<!-- source: docs/08_API_AND_CONTRACTS.md -->

# 08｜HTTP / MCP / 数据合同

`contracts/openapi.json`列出V1–V3端点及版本；`contracts/lvw.schema.json`是核心数据初始合同；`contracts/mcp-tools.json`列V2工具；`contracts/integration-contracts.json`定义V3提案与能力握手。实施后Pydantic为运行时真源，CI验证生成OpenAPI/TS和设计合同兼容，禁止三份手写Schema互相漂移。

## 通用语义

HTTP成功`{data,request_id,schema_version}`；错误`{error:{code,message,retryable,details},request_id}`。请求ID由服务生成/校验并贯穿日志，不能作为业务幂等键。202表示已受理，不表示完成。列表cursor+limit≤100，结果按稳定id排序。健康端点不泄漏路径。

写操作校验本地token与Origin；GET可按部署策略保护。POST jobs/revisions/import/handoff需Idempotency-Key；同键同规范化payload返回已有结果，同键不同payload 409 IDEMPOTENCY_CONFLICT。V1 job键在记录生命周期内永久唯一，V2/V3交接键至少保留项目记录生命周期，不以短缓存代替。

镜头GET带ETag；PUT必须If-Match，缺失428、不匹配412；旧包409冲突统一迁移为标准条件失败412，并保留error.code=REVISION_CONFLICT给旧客户端解释。逻辑版本/幂等冲突仍409。删媒体只归档自己的引用，不删外部源文件。

## V1

health/capabilities；受控multipart media；创建/读取/更新shots；analyze job、poll/cancel；CPU compile；append-only revisions、TXT/JSON export；CLI与HTTP共业务。保存revision须绑定shot当前etag，事务内快照+hash，旧revision无PUT/DELETE。

## V2

asset list/query/links、scenes及人工时间边界、recipe revisions、batch/retry、backup/export/import。MCP工具8个：capabilities、search_assets、get_asset、analyze、get_job、cancel_job、compile_prompt、save_revision。参数只接受ID/受控规则，不收任意路径；客户端启动薄代理到已有LVW服务，无第二worker。

## V3

capability handshake、Navia evidence import、Narralens brief/suggestion receipts、Comfy allowed workflow jobs、integration status、project package import/export。接收拒绝附带额外凭据/不允许字段，授权scope必须与具体来源匹配。版本不兼容返回CONTRACT_UNSUPPORTED；不能猜测对端接受字段。

## 不当承诺

MCP SDK的存在不代表生产工具实现；OpenAPI是设计合同不是运行中的API；工作流设计别名不是Comfy class_type。Ollama structured output只约束语法，不证明事实正确。不得把浏览器SDK可读路径行为当原始HTTP可接受路径；HTTP图像发送编码内容，路径只留本机服务。


## 2026-11-11批准的V1范围与角色修订

旧canonical合同与R1切片packet不静默改；候选overlay由Codex独审后Gate0激活。 权威执行索引见[新版V1计划](docs/30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](docs/32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。

---

<!-- source: docs/09_SOURCES_AND_ASSUMPTIONS.md -->

# 09｜来源、事实与待验证项

## 实际依据

本轮读取了legacy内v1.0.0/v1.1.0原ZIP及其PRD、架构、计划、合同、验收、原型；完整sha在sources/baselines.json。更早的LocalVisionWorkbench/ReuseDesign原件本轮不可读取，继承对话中已明确的决定并在覆盖表标识，未声称逐文件核对它们。

用户盘点：Windows、i7-13700KF、4090/24GB、32GB、ComfyUI、Prompt Assistant、Ollama/gemma4:26b。我们没有连接该Windows主机；tag/vision/吞吐/显存/插件API都必须V0-S0确认。模型文件有视觉层不自动等于能作为聊天模型使用，不把H3 conditioning权重当可替换VLM。

## 本次查阅的官方文档（2026-10-27）

- Ollama Chat: https://docs.ollama.com/api/chat — format、options、keep_alive、模型响应。
- Ollama structured outputs: https://docs.ollama.com/capabilities/structured-outputs — 视觉模型同样可用Schema。
- Ollama running models: https://docs.ollama.com/api/ps — 当前加载模型与size_vram。
- ComfyUI routes: https://docs.comfy.org/development/comfyui-server/comms_routes — prompt/queue/object_info/history/interrupt；具体插件路由另查本机。
- MCP官方README: https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/README.md — 当前文档使用MCPServer、Python3.11+、stdio等；不凭此固定未经实测的小版本。

这些事实不证明目标主机版本支持全部参数。来源与本机证据冲突时采用实际兼容适配并记录版本，不盲升整套软件。

## 设计决定而非测量

资源/延迟/质量门限、SQLite表、API、版本流程、GPU协调、项目群协议都是本包设计，须实现验证。Navia/Narralens现有接口未知，只定义LVW侧提案；对端缺失不能用Mock通过V3。

## 不在本轮执行

真实Comfy图、Gemma4、4090、Windows离线包、独立金标准和跨项目E2E。本轮仅文档/合同/例子/DDL和HTML设计演示校验，报告严格分开。

---

<!-- source: docs/10_OPEN_SOURCE_REUSE.md -->

# 10｜复用/引用决策与部署成本

| 组件 | V0 | V1 | V2/V3 |
|---|---|---|---|
| ComfyUI / Prompt Assistant | 已装优先；规则/分析/原生UI，经核验薄补丁 | 对照/可许可规则，非运行前置 | V3 Comfy仅生成执行 |
| Ollama / Gemma4 | 唯一已有VLM | 原生API直接调用 | 延续；不默认多模型 |
| FFmpeg/ffprobe/Pillow | 宿主已有，有限抽帧 | 随运行包的已验证二进制/依赖 | 真PTS/长片分窗 |
| React/TS/Vite | 不引入 | 独立可维护SPA | Library/Integrations |
| FastAPI/Pydantic/httpx/SQLite | 不另起服务 | 单体业务服务/修订 | 同库演进FTS5 |
| PySceneDetect | 非必需 | 非必需 | V2切镜，PTS另取 |
| 官方MCP SDK | 不装 | 不必需 | V2薄代理，不手写协议 |
| Open Image Prompts | 不必装 | 可手动参考 | V2可选只读风格/CLI，不默认下载全图库 |

复用不等于复制整个仓库。Prompt Assistant的规则/文本清理/num_ctx默认/云回退需要读取已装版本；仅迁移有许可且必要的部分。优先一个模型、一套产品Python、一份运行时；Comfy既有环境不克隆到新服务。

拒绝Gradio/NiceGUI；不为本项目引入Dify/FiftyOne/MongoDB/Redis/向量库/多Agent框架。不是声称这些项目不好，而是当前没有相应必要性。Node只构建；运行不pip/npm、无现场CUDA编译、无默认权重下载。V0包≤20MiB（不含素材/权重）；V1核心运行时预算≤2GiB，实际若超出需在依赖ADR列明，不以伪造体积达标。模型外置不计入应用包。

R0复用表记录版本、接口、许可证、额外进程/包体、已验证测试和REUSE/WRAP/BUILD/DEFER/REMOVE。不得根据网上README把已装插件的行为标PASS。检索档案不是视觉推理，风格卡不是生成效果保证。

---

<!-- source: docs/11_FRONTEND_ENGINEERING.md -->

# 11｜前端工程与界面原型

## V0

原生Comfy工作流/同源JS面板，输入、规则、raw/建议、人工稿四组。复制/导出脱离GPU链；必要独立纯CPU人工图或JS Blob导出。只读ShowText不算可编辑。raw不能经自动清理器覆盖用户稿。默认不localStorage持久化，平台现有缓存/历史另披露。

## V1–V3

React+TypeScript+Vite+CSS Modules，同源FastAPI托管dist；构建产物本地，不使用CDN图标/字体/分析脚本。开发Vite代理仅开发用，生产无Node服务，无通配CORS。初期React hooks/fetch即可；路由/状态库仅有实际需求时ADR，不重复前端框架。

### R1a 提前切片

R1a 先交付同一工程中的单页工作台，只开放单图上传、单次分析、状态/错误、raw与结构化建议、显式采纳、四输出编辑、复制和TXT/JSON导出。它不是设计原型，也不是独立于V1的临时站点。目录、组件、API client、样式令牌和构建链必须可被R1–R5直接扩展。

R1a 不提前建设Library、Integrations、批量、MCP、多项目或完整修订历史。可以先实现最终API的最小子集，但浏览器不得直连Ollama；任务轮询、错误码和响应字段必须与正式合同一致，后续R2补齐CAS、取消晚到和恢复时不更换前端调用语义。

```text
src/
  api/{client,types}.ts
  features/workbench/{MediaInput,AnalysisPanel,ShotEditor,PromptOutputs,RevisionHistory}.tsx
  features/library/{Search,AssetList,RecipeEditor}.tsx
  features/integrations/{ConnectionStatus,SourceReferences,HandoffReceipts}.tsx
  components/{Button,Field,Alert,Dialog,EmptyState}.tsx
  styles/{tokens,base}.css
```

工作稿带dirty flag和etag；建议到来不改变草稿；明确采纳/另存。切换模式/目标只重新编译，不能隐式调用模型。文件预览URL及时revoke；媒体不全量base64放React state。耗时操作poll带退避、AbortController与卸载清理，取消poll不伪装取消服务器任务。

F01–F07对应真实产品测试，见plans。键盘能操作所有关键控件，焦点清楚；360px核心动作无横向隐藏，200%可滚动操作；长中文字、错误、空状态必须覆盖。

## 原型说明

HTML预览示意设计和交互，不是生产React代码，不连接模型。四版本页面展示范围差异、六模式、四输出、人工输入与异常兜底、资产和集成样例。所有演示数据显式标记；上传仅在浏览器本地预览，模拟分析不分析图片内容。

---

<!-- source: docs/12_CHANGELOG_AND_COVERAGE.md -->

# 12｜全部已知基线的归并与变更

## 读取与继承

| 来源 | 本轮状态 | 处理 |
|---|---|---|
| Prompt Service DesignPack v1.0.0 | 原ZIP可读，已归档 | 逐文件映射；S0–S11保留来源 |
| Prompt Service DesignPack v1.1.0 | 原ZIP可读，已归档 | R01–R20/A01–A22/F01–F07保持ID；R0–R5继续 |
| 最早LocalVisionWorkbench/ReuseDesign包 | 原ZIP本轮不可读 | 对话需求继承，不能声称逐文件完整审阅 |
| 已同意的V0方案 | 对话及当前草案 | 新V0-S0–S3/V0-R/V0-A独立前缀，全量纳入 |

机器表`plans/legacy_file_map.json`覆盖两个原包的每一个文件；`plans/legacy_id_map.json`覆盖旧ID。`plans/requirement_coverage.json`覆盖需求→任务→用例→文档→合同。旧验收证据只归档，不转换为当前PASS。

## 消除的冲突

- 不再把V0无数据库写成整个项目永不持久化；V1修订、V2重资产保留。
- 不再把Comfy宿主写成V1运行前置；V0快落地，V1独立服务。
- 不再把未来V1–V3仅放到“后续目录”；本包有完整实现、API、DDL、验收和UI。
- SD标签与FLUX自然描述分开；V0四视图与V1四目标存在明确转换，不反复运行视觉模型。
- 卸载节点不能只位于失败节点之后；取消状态与GPU资源独立。
- 旧409版本冲突按If-Match改为412，幂等/逻辑冲突仍409；客户端迁移有说明。
- 旧MCP具体小版本不强制继承；按官方SDK和真实客户端锁定。
- 视频V0近似采样、V2真实PTS，严格保留time_basis。
- 旧V1 12图+3片升级为12图+6片；增加Q01质量门禁而非把性能等同质量。
- V3外部接口未核实，候选合同不是实现事实；提交不确定时不盲目重复生成。

## 历史探索功能如何处置

历史来源卡/摄影研究→R06/R17；Prompt版本→R07；本地检索/配方→R14；参考片vs生成片对比→V2属性对比（X06）；技术质检/数据导出→V2诊断候选/JSONL与分镜导出（X06）；图/视频真正生成→R19调用外部，不自建模型。人脸身份、自动史实认证、ASR、跟踪/分割、上色修复、向量检索、独立剪辑→明确非目标/可选后续，非悄悄删除。

本包完整性是针对可见需求与可读基线的可追踪覆盖，不是声称能预知尚未提供的仓库与隐含需求。新发现差异需追加ADR、测试和映射。

## 2026-11-05｜执行计划审计与完整V0收口文档

新增 docs/24，覆盖V0全部十二需求/用例、S2剩余门限、S3所有交付批次及V1–V3扩展大纲；新增 docs/25，仅提出待批准的颗粒度/成本/门限方案。修正README过期坐标与docs/13“V2才持久任务”的冲突，保持V1既有SQLite合同。development_outline与每次停止大纲要求固化在唯一坐标和AGENTS，不另建任务平台。

登记用户批准的ORACLE-CORRECTION-01完整范围，同时遵从其“先审阅计划再推进”的暂停：无ACTIVE子授权、无目标机探测、无模型/媒体/浏览器运行。未变更产品代码、合同、Stage分母、硬门限或实现流程；提案等待单独批准。文档覆盖不等于所有运行命令/后续Stage packet已冻结，S0历史NO_GO保持，R0仅R1a单图前置被覆盖，S2/S3未验收。

---

<!-- source: docs/13_V0_IMPLEMENTATION.md -->

# 13｜V0实现方案：最简图片／视频反推

> 历史范围沿用 docs/22：V0-Min 单图/人工，V0.1 视频/资源，V0.2 离线/回滚/完整质量。2026-11-05 的全量执行清单与十二项追踪见 [24｜执行总纲](docs/24_EXECUTION_MASTER_PLAN.md)；当前阶段、完成度及暂停原因只读 execution-control，不从本章历史标题推断。

本章只定义V0；不削减后续V1–V3。真实工作流由目标机生成。


这里的名称是**职责别名**，不是保证存在的ComfyUI class_type。节点真实名称/版本/输入输出由S0绑定。

## W-I 图片

```text
本地图片输入 → 旋转/色彩/像素限额 → 已装PA视觉调用 → raw + suggestion
                       ↓                  ↓finally
              预览/源hash/参数          Ollama释放核验
                                          │
建议区 ──用户采纳──→ 人工稿 ──CPU四视图──→ 复制/TXT/JSON
```

输入最多1张图。EXIF方向显式处理；RGBA透明以配置背景合成或明确保留策略；不静默丢失原始颜色解释。来源hash对原文件计算，预处理尺寸单独记录。

## W-V 视频

```text
本地视频上传 → ffprobe限额/可解码检查 → 按时间顺序有限抽帧
                                        ↓
                   4个缩小帧 + 时间性质 + 源hash
                                        ↓
                        PA多帧规则 / 同源薄适配
                                        ↓
                          raw/建议 → 人工稿/导出
```

默认4帧均匀分箱中心；短片不足4个可区分帧允许少帧但警告，不能复制同帧冒充多个观察。较长/快切只保证采样可追踪，不给“完整分镜”的标题。超60s要求用户先截取，不背地只看前60s。

现有视频节点若先把全部帧加载为tensor，即使最后选4帧也不合格。采用受控FFmpeg按需解码，最大待推理帧8、默认4。V0不装PySceneDetect作为必需。

## W-M 人工（独立于W-I/W-V成功）

```text
人工文本/上次导出 → 编辑 → 本地格式整理 → 复制/导出
```

无Ollama、推理失败、取消待清理都可运行。只有Comfy本身完全不可用时V0界面不可用，此时依赖已导出的文本；不承诺系统崩溃仍能提供UI。人工支路不能连接到必须执行的VLM节点。导出按钮应原生JS或独立纯CPU路径，不入GPU执行队列。

## 真实工作流交付要求

UI JSON与API JSON必须由同一个真实图生成；图中只有已安装/已随补丁提供的节点。载入无missing node，测试输入到输出可复跑。附`node-bindings.json`及上游版本；不能把本包`workflow_specs/*.json`改名为UI工作流来交付。

资源释放必须在调用者清理路径，非只在“正常输出之后的节点”。视频时间/错误/模型digest由代码填写，不让模型编造。



```text
ComfyUI 原生页面 / Prompt Assistant 面板
 ├─ 图片上传 → 受控缩放/规范化 ───────┐
 ├─ 视频上传 → ffprobe→有限抽帧/顺序 ├─ 现有PA视觉节点/经核验薄适配
 └─ 独立人工稿 → 格式整理→复制/导出  │              ↓
                   ↑                │  本地Ollama /api/chat
                   └── 显式采纳 ← 原文/建议         ↓
                                 finally清理→/api/ps与显存核验
```

## 1. 模块与新增边界

ComfyUI 负责上传、工作流可视化、已有任务执行；Prompt Assistant 尽量承担模型调用与规则。Ollama 独占模型执行。LVW 只补输入限额、统一结果、人工稿保护、受控导出与任务资源边界。

若现有节点完整满足合同，零额外扩展；否则增加 `custom_nodes/lvw_v0_bridge/` 一份包，使用宿主已有依赖/标准库。必要的原生JS面板从同源加载，无Node运行服务。不把整份PA代码复制成新项目，先核许可证。

## 2. 运行与结果状态（仅会话内，不建持久队列）

分析状态：`idle → preparing → running → succeeded | partial | failed`；取消经 `cancelling`，释放经独立 `resource_state`。会话临时 `run_id` 每次不同，当前run token不匹配的结果只可被丢弃或显式查看，不能改稿。

`resource_state = unknown | busy | releasing | released`。`cancelled`表示产品不再接收该结果，**不代表已停止GPU**；下一任务只有在资源确认释放后进入。宿主/后端崩溃不自动恢复任务，重开需显式重试，这属于V0边界。

会话工作稿维护 `draft_epoch`；每次用户改写递增。结果只进suggestion区，“采纳”显式创建新的草稿内容。导出记录是机器建议还是人工稿及来源run_id，允许纯手工 `run_id=null`。

## 3. 单 GPU 与取消清理

只允许1个LVW视觉请求，ComfyUI自动队列模式对本工作流关闭。锁只约束本扩展；不能宣称它控制其他独立生成工作流或Ollama客户端。使用者先暂停外部GPU任务；发现竞争提示并阻止本次分析，不强制杀进程。

推理调用自身使用 `try/finally` 请求清理。成功请求用 `keep_alive=0`；错误/取消时对本次模型做经本机验证的显式卸载，并轮询`/api/ps`。若存在别的用户请求，不能主动卸载或终止对方任务；报告资源占用及人工处理办法。

不能仅把“Unload Model”节点放在推理节点后：上游异常时它可能永不执行。关闭HTTP连接也不能直接判定停止计算。控制返回不等于驱动显存回收，二者分别验收。

## 4. 多帧处理

默认按视频时长取4个均匀分箱中心（例10s：1.25、3.75、6.25、8.75），不是承诺精确PTS。导出target_time和actual_pts（若可可靠取得），`time_basis`固定写明来源。V0允许目标时间近似；不可用平均fps反算结果冒充真实时间。

每次按顺序解码/缩小一帧，最多4帧进入模型；最多8帧是需另外实测的高级配置。不能一次载入整片HD帧tensor。变帧率、快切、画面内文字和音频均有局限，notes显式说明。重复帧不可伪造新时间内容。

## 5. 四输出与事实/创作分离

一个视觉调用返回观察、推断、未知和可用提示词/关键词。轻量CPU整理可同时生成四个视图；换格式无需再次推理。不能从纯中文通过确定性模板声称自动高质量翻译，英文应来自原始模型字段或用户输入，缺失需显示缺失。

单张静图的运动提示词属于 `creative_additions`，模型猜测的焦距/年代属于 `inferences`。负向词与生成器能力无关时可留空，不自动承诺某个下游工作流支持。

## 6. 后续架构

V1改为独立React/FastAPI/Ollama，不依赖Comfy进程；迁移templates/schema/测试集和纯函数，不迁移Comfy节点状态成为HTTP业务模型。V1已有最小SQLite修订/任务记录，V2再扩展批量恢复和资产，V3才跨项目执行。详见本包 docs/14_V1_IMPLEMENTATION.md。



权威任务源为 本包 `plans/tasks.json`。阶段冒烟与完整发布验收分开；S0不得要求尚未实现的导出/完整离线包先PASS。

## V0-S0｜本机基线与节点绑定

只读核对：Windows实际内存、显卡/驱动、ComfyUI版本与Python、PA安装目录/commit/配置/许可、Ollama端点和模型digest、FFmpeg。备份涉及文件并保存哈希，记录已有工作流加载状态。

读取真实节点注册信息，核实图像/视频输入、文本展示/编辑、取消/卸载、输出类型。分别运行真图和4帧最小分析；对比插件与必要的原生Ollama调用，仅用来选最小路径。检查PA实际发出的num_ctx/输入尺寸，不能只信UI值。

产物：`reports/runtime-inventory.json`、`reports/node-bindings.json`、`reports/reuse-audit.md`、baseline日志。只有read-only inventory通过才允许修改。模型阻断时仍能做S1人工部分，不得据此宣布V0完成。

## V0-S1｜图片与独立人工路径

先提供无模型可用的草稿编辑、复制、TXT/JSON导出；再接图片预处理和真模型。若原生面板没有可编辑输出，仅一个薄扩展补齐；不能要求用户另装通用UI平台。

固化默认规则和4输出，raw/建议/人工稿分离。捕获正常、格式无效、模型未回答、超时；错误不扔掉已有结果。输出的机器字段可空，导出仍是合法JSON且带状态，不伪造成功。

真实交付：`workflows/image_reverse_prompt_v0.ui.json`、对应 `.api.json`、`manual_prompt_v0.ui.json`或等价已验原生面板。测试图片输入、4输出、无模型导出、原图不变、注入和超限。

## V0-S2｜视频有限抽帧与资源控制

优先复用已安装视频加载节点，但需先证明解码与内存有界；否则调用已有FFmpeg实现CPU受控采样。上传/探测/抽帧都必须在本机完成；远程URL不作为输入。

显示4帧与时间性质，生成视频描述及运动推断；保存采样顺序与哈希。完成请求级锁、取消晚到、finally卸载/释放监测，验证下一任务不能抢入。真实交付视频UI/API工作流。真视频至少包括静态、跟拍、快切、VFR；高级8帧不通过就不开放，不能默默降级且仍标8帧。

## V0-S3｜当前本机离线质量与累计验收（2026-12-03重基线）

V0-S3仍有六个子项，当前进度读取execution-control；固定V0-A01–A12分母、10图+6视频的16项质量集、50项预览引用、阈值、19,047 MiB最低可用显存和历史失败不变。跨机器/用户/目录可移植安装、发行包与安装回滚不属于V0-S3，统一移至V3/R5c。

1. 冻结并核对10图+6片质量样本、盲标和50项预览引用；失败样本不得替换。
2. 交付本机依赖清单及用户Agent准备说明；不制作发行级便携包，不把清单当已安装/已兼容证明。
3. 绑定当前候选、模型、工作流/节点、工具、进程、样本、预算和清理策略。
4. 证明当前主机禁非loopback外联、保留loopback、旧工作流可用、请求隔离与清理；不要求中文路径重装。
5. 完成十二项累计与固定质量集中验收，保留原始结果、资源和清理收据。
6. 完成隔离独审、必要人工签署及阶段Git同步；不得把机器PASS冒充人工签署。

本地使用路径：用户按`docs/41_LOCAL_DEPENDENCY_SETUP.md`准备依赖；产品启动不自动联网安装依赖或模型。V0-S3的离线安全和真实运行授权仍须遵守当前Gate0，不因本范围调整自动开闸。

V0目标交付物是可在已准备的本机使用的工作流/必要扩展、规则、依赖清单、诊断说明、质量和安全证据；不要求`install/rollback`跨目录部署脚本、Python/FFmpeg二进制或原生依赖许可发行包。

## 目标交付目录（逐项状态见总纲，目录存在不代表已验收）

```text
LVW_V0_RuntimePatch/
  README_V0.md
  workflows/{image_reverse_prompt_v0,video_reverse_prompt_v0}.{ui,api}.json
  workflows/manual_prompt_v0.ui.json    # 或已验独立人工面板
  custom_nodes/lvw_v0_bridge/           # 仅确有缺口才提供
  templates/   contracts/   config/
  scripts/diagnose.ps1                 # 当前主机健康与依赖诊断；发行安装/回滚属V3
  manifests/{versions,node-bindings,local-dependencies,sha256}.json
  tests/   reports/                    # 无私密素材默认打包
```

## 修改与依赖纪律

保留用户未提交修改；不强行git reset/全局pip升级。标准库/宿主已装依赖优先；新依赖必须给出缺口证据并锁版本，不能隐含装FFmpeg大包或复制模型。改动在独立扩展实现，确须修PA才提供可逆小patch与文件原哈希校验。

---

<!-- source: docs/14_V1_IMPLEMENTATION.md -->

# 14｜V1实现方案：独立服务与版本

## R0：从MVP转独立运行

复用V0模板、样本、模型配置、预处理纯函数与已知失败；直调Ollama的图/4帧再测。确认Structured Outputs支持；不支持则保留raw和PARSE_PARTIAL，不自动换云。关闭Comfy后测试，证明独立性。模板搬运记录原许可。

R0 在当前批准顺序中紧接已验收 V0-Min，不再等待 V0-S3。它复核独立服务所需接口、复用边界、包级依赖清单和本机准备路径；不得把尚未完成的 V0.1/V0.2 发布项改写成已通过。

**2026-11-30 已批准路线覆盖（ADR-25）**：上段中“直调 Ollama、关闭 Comfy 后证明独立性”是原路线，不再作为当前 V1 的实现或验收目标。当前 R0 必须核验 LVW 固定 ComfyUI 工作流接入、节点/插件与本机服务边界、包级依赖清单及本机准备路径；ComfyUI 是 V1/V2 的本地引擎基准。不得据此捆绑或下载模型权重，也不得把外部 ComfyUI 安装视为 LVW 已验证依赖。Ollama 代码和已签单图历史证据保留，前端在 V1/V2 禁选，兼容适配推迟至 V3。原 R1a 单图签署仍仅覆盖其历史候选和范围，不自动转换为当前 ComfyUI 路线的通过证据，也不减少 R0、V1 固定验收分母。

**2026-12-03 用户路线修订（ADR-27）**：R0 不再要求随包携带 FFmpeg/Python、穷举原生传递 DLL 或完成候选二进制的完整再分发闭包。交付包级依赖清单，用户要求时由其本机 Agent 按 Skill 检查并补齐依赖。当前本机基线以 Windows+WSL2 Ubuntu 和实际 ComfyUI 为准；不要求第二台机器兼容性验证，也不声称便携/跨平台。保留必要的当前机器生产入口与视频能力核验；不得因清单存在便宣布 R0 PASS。清单和 Agent 指引见[docs/41](docs/41_LOCAL_DEPENDENCY_SETUP.md)及`plans/local-dependency-manifest.json`。

## R1a：单图简易前端提前切片

R1a 在 R0 后、V0-S2 前执行，使用最终 React/FastAPI 工程交付第一条可用产品路径：受控单图上传→本地 Ollama 分析→raw/观察/推断/未知与建议→显式采纳→人工编辑四输出→复制/TXT/JSON。模型离线、失败或超时时，人工编辑与导出仍可用。

以上是已签 R1a 的历史范围；在 ADR-25 生效后，它不再描述当前 V1 默认引擎选择。后续产品页面只能显示 ComfyUI 主路线和人工路径，Ollama 不可选；本节历史文本保留用于解释旧 R1a 签署边界。

后端只实现正式 OpenAPI 的必要子集，不新增临时 endpoint；浏览器不直连 Ollama。分析采用单 GPU、单请求的有界执行，保留 job 身份和明确终态，使 R2 能在不改变前端调用语义的前提下补齐 attempt/CAS、取消晚到、幂等和恢复。R1a 不宣称完整修订、CLI、便携包、视频、资产库或 V1 PASS。

## R1：人工优先骨架完成

FastAPI同源SPA、受控媒体multipart streaming、ShotSpec、六模式/四目标、纯CPU编译先落地。SQLite foreign_keys/WAL；shot可更新、revision append-only、job记录。初始DDL见contracts/storage.sql，生成迁移而非运行时随意改表。已存在介质hash相同可复用内容引用但业务asset不同。

R1 复用并扩展 R1a，不另建前端。React和CLI共用Application Service。人工新建无媒体shot；保存传If-Match；同事务读取当前etag、验证、插入revision、更新head。冲突412显示当前版本，不覆盖。revision hash只针对规范化内容，服务器时间/随机ID不参与内容相同判定。

## R2：模型与任务

submit分析获得202；单worker领取queued，分配attempt_id/lease_token，输入预处理后调用本机loopback ComfyUI固定图。仅使用LVW登记的workflow与白名单输入字段；客户端不得提交任意图、节点代码、路径或外部URL。结果按本次prompt_id/history绑定后保存raw/parsed；模型返回不写人工revision，用户显式采纳后再保存。Ollama兼容暂停到V3，不是R2验收目标。

cancel：queued直接终止；running设置cancel_epoch并阻止结果发布。仅在能证明请求级取消或本轮进程所有权时停止本次工作；共享Comfy服务不执行全局interrupt/free，也不误停其他任务。资源仍busy/unknown直至本次prompt终态与可归属资源释放均有证据。终结CAS必须匹配attempt_id+epoch；晚到丢弃。默认并发1，竞争外部GPU返回RESOURCE_BUSY。

V1进程重启把running标interrupted，不自动重放，用户显式retry新attempt。幂等submit同键同载荷返回原job；同键异载荷409。取消/保存幂等各有作用域，不能重用一个键覆盖不同动作。

## 编译和目标映射

从四来源域和人工锁定字段生成目标文本，按用户锁定>镜头>场景>项目配方>模板>机器建议合并；冲突列表可见。natural输出中英已有内容；image选自然或tags；edit输出源保持/变更/约束；motion输出主体动作/相机/节拍/时长。缺事实留unknown，缺英文留待补，不额外偷偷调用LLM。

## 当前本机导出与V3可移植性边界

TXT/JSON/项目包显式导出与导入仍属V1本机功能（X02/X03）；导入创建有来源的新身份，不假称V0已有SQLite不可变修订。用户按包级依赖清单和Agent说明准备当前主机；产品运行时不联网安装，不捆绑模型。V1不承诺便携发行、跨目录/用户恢复或干净宿主部署；A11/R31与依赖发行闭包延至V3，见[ADR-28](docs/adr/ADR-28-PORTABILITY-TO-V3.md)。

## 测试与产物

24组合编译、API/Schema/类型、ETag/幂等/取消、原图不变、无模型编辑、真实推理/资源、12图+6片、本机项目导入导出与离线安全；便携发行与跨目录恢复在V3。R1/R2所有产物必须是代码和真实测试，不以HTML设计稿代替React。


## 2026-11-11批准的V1范围与角色修订

新增V1-M1依赖R1，提前R2最小子任务；R2最终本机恢复、项目导入导出及28项收口保留，便携包移至V3。 权威执行索引见[新版V1计划](docs/30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](docs/32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。

---

<!-- source: docs/15_V2_IMPLEMENTATION.md -->

# 15｜V2实现方案：结构化创作资产与Agent

## R3：镜头与时间

视频导入引用+hash，ffprobe/解码器读time_base、start_pts、best_effort_timestamp，帧索引保存实际PTS和time_base分子分母。规范时间t=(pts-origin_pts)*num/den，存整数ticks与有理数，展示ms四舍五入；片段[start,end)。VFR禁止frame_index/平均fps充当真时间。

PySceneDetect给候选切点，再映射实际解码帧；缺失/不单调PTS标time_unverified并可人工校订，不能伪造精确。人工改边界新版本保留旧，Prompt证据引用具体scene_revision。每镜头有限窗口，最多8帧需配置实测；长片只保留活动窗口，释放解码buffer，不线性增长内存。

## R3：资产、检索、配方与对比

asset是引用+类型+来源权限；content hash去重不是删除源文件依据。media、scene、prompt_revision、style_recipe组成关系；library搜索文件名/人工标签/描述/来源，FTS5明确不是视觉语义检索。中文采用经目标SQLite验证的trigram/确定性分词方案；不支持时降级有界LIKE并说明，1000引用性能仍需达标。

style_recipe append-only、版本化字段/锁定/来源；模板改动不修改旧Prompt。属性对比使用同一schema和双方版本，显示observed/inferred/unknown，**不是身份或真实性鉴定**。QC只输出黑帧/冻结/模糊候选、算法参数和采样证据，不自动删除或拒绝素材。导出分镜CSV/Markdown/JSONL+manifest+来源域；机器标签不冒充人工标注。

## R4：任务恢复

batch拆child job，独立状态、父进度是已终结项/总数；失败项不回滚成功项。claim用原子事务，lease过期转interrupted，重试新attempt；写入fencing令牌。临时工件在attempt目录，成功同卷原子rename后事务注册；重启扫描未注册临时文件按保留期清理，绝不删引用工件/原片。

明确at-least-once调度+幂等提交，不承诺任意副作用exactly-once。SQLite一次writer串行，busy_timeout/有限重试；磁盘满回滚并保留人工工作稿提示。备份通过SQLite backup API一致性snapshot，manifest哈希，先校验再restore。

## R4：MCP

8白名单工具见合同，stdio桥接已有服务，schema复用Pydantic；只传资产/镜头ID，不允许任意路径/SQL/Shell/URL。授权scope对应读/分析/修订，不包含内容审查。长任务立即返回job_id，后续poll/cancel，不占用会话直到视频完成。实际Codex或Claude Code客户端发现、调用、错误/取消测试必做。

## V1升级

迁移前backup，事务DDL加表/索引，原revision ID/hash不变，重建可重建的FTS索引。中途故障回旧代码+旧库。资产缺失显示offline_missing，用户选择根目录重绑定后hash校验，不偷偷联网补文件。

## 产物

时间与镜头模块、资产/配方UI、迁移SQL、数据导出、batch/recovery、MCP桥接、测试/兼容报告。关键验收A13–A17/F06/X04–X06，累计V1回归。


## 2026-11-11批准的V1范围与角色修订

R22短视频切镜/逐镜头子集提前到V1-M1；V2仍承担完整R13、长片、资产/FTS/配方等，不能用MS01替代完整A13/X04。 权威执行索引见[新版V1计划](docs/30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](docs/32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。

## ADR-15增量实施：本地视觉素材命名与整理

R3/R4承载新核心目标，不另建桌面应用/资源平台。新增源根与原片引用、独立描述修订和unknown、CPU模板、精确审阅计划、唯一文件写owner/journal、同卷归档/恢复/冲突撤销。最大12镜头的shot_batch不用于千文件；最终V1通用持久任务需重核实际交付。

详细生产路径/权限/状态机/故障与迁移见[34](docs/34_V2_LIBRARY_ARCHITECTURE.md)，原/新工作包映射、30样本设计和RN01–RN18见[35](docs/35_V2_LIBRARY_EXECUTION_AND_ACCEPTANCE.md)。R3-L1/L2、R4-L3/L4是原阶段内有序包，PTS/配方/QC/JSONL/MCP/备份及累计V1回归不删。候选V2分母56，不用旧30或38项宣称新范围完成。

source_root/source_file/asset_source_binding、description/template/rename_plan revisions、file_operation/event增量DDL与API只存在候选目录。原件注册与写scope通过可信本地入口，浏览器不接任意绝对路径；Windows原生no-replace/文件ID必须真实验证，不能用WSL字符串或os.replace。取消/崩溃/undo均保留日志与部分成功，恢复DB必须再协调外部文件。L5与真实运行权限不在本次设计落盘范围。


## 2026-12-03可移植性边界（ADR-28）

R3/R4在用户已准备的当前本机实现素材理解、命名、文件操作、FTS/MCP与数据库/批次恢复。上述本机恢复与文件journal协调保留；便携运行时、依赖/许可发行闭包、跨目录/用户部署恢复和干净宿主验证不在V2，统一进入V3/R5c/R31。V2原业务设计不因此缩减。

---

<!-- source: docs/16_V3_IMPLEMENTATION.md -->

# 16｜V3实现方案：项目群薄适配

## R5a：合同发现与能力握手

记录每个对端实际版本、连接方式、接口、权限、字段、支持功能和兼容测试hash。请求带contract_version、caller_id、correlation_id、source_revision、idempotency_key。缺字段/不支持版本显式错误，不通过“随便JSON”容忍猜错。合同提案见contracts/integration-contracts.json，不假设对端已实现。

### Navia → LVW

只接收用户显式保存且授权范围内的evidence包：稳定knowledge_ref、citation_id、source_url、quote/summary、source_hash、consent_scope、rights_note。source_url只作引用，不自动fetch。cookie/token/本地绝对路径/原始媒体不允许字段；需要图像时独立授权导入受控asset，不从引用反解浏览器存储。保存来源与撤销/失效状态；撤销不篡改历史已发布revision，但新使用警示并遵循访问范围。

### Narralens ↔ LVW

入站project/shot外部ID、源版本、brief、reference_ids、目标/约束；LVW建立映射，不复制全项目。返回建议ID、prompt_revision_id、compiled内容、证据/未知、基于哪个shot版本。Narralens独立决定采纳；旧shot版本建议不能自动写入新shot。重放同幂等键返回同建议，收到采纳回执只记录receipt，不改变生产审批。

## R5b：Comfy生成交接

只允许冻结workflow_id+workflow_hash+节点版本，参数映射仅允许提示词/受控媒体ID/已批准种子与尺度等白名单，不接受任意节点JSON、脚本节点参数或路径。LVW解析到受管中转目录；模型权重缺失明确BLOCKED，不自动下载。

提交记录先落outbox；成功存external_prompt_id再查询history/queue。响应丢失而不知是否提交时状态SUBMISSION_UNKNOWN，按受支持的关联标识/历史人工或程序核对后再决定，**不能自动重试产生重复视频**。Comfy不提供原生幂等保证时不宣称exactly-once。

取消只删自己的待执行队列项；若/interrupt是全局当前任务，只在确认当前prompt归本请求并独占该执行槽时调用，否则报告CANCEL_UNSAFE而不是误杀其他任务。/free不代表Ollama卸载，两者分测。

GPU协调由协作生产者共用租约+心跳+fencing，外部非协作客户端只能检测和提示。停止推理、确认释放，再授予生成；租约过期但GPU仍忙不能盲目启动。LVW只映射执行任务，不重建导演工作流或剪辑器。

## R5c：UI、恢复与E2E

集成页显示授权、可用/不兼容/待交接/已接收/执行中/未知，按钮可见而非“全绿成功”。外部离线不锁人工稿。完整E2E：授权Navia引用→Narralens brief→LVW分析/人工修订→建议回执→受控Comfy工件→Narralens引用，验收只检查LVW责任范围与端到端交接，最终视频剪辑质量仍Narralens负责。

升级/回滚包括代码+匹配DB+模板+工作流映射，外部版本不兼容拒绝自动继续。干净Windows宿主离线部署、旧数据迁移、磁盘/进程故障重放、隐私字段不外泄全部记录。

## R31｜可移植发行、依赖来源与跨目录恢复（ADR-28）

R5c集中完成此前从V0–V2移出的发行生命周期：在Gate0冻结支持配置和发行方式；绑定可复算依赖/来源/许可告知；提供按声明方式准备、启动、诊断和回滚的路径；在隔离目录/用户配置验证项目与SQLite快照恢复、媒体重绑定和失败回退。A11与新增PORT01加入V3固定累计分母；A21/X09覆盖升级回滚与供应链恢复。用户没有第二台机器时，可用同一物理主机的隔离配置证明已声明的单一支持配置，不推断任意系统或硬件兼容。ComfyUI、工作流节点和模型继续外置，模型不随包复制或自动下载。

Gate0须基于实际依赖和发行路线冻结支持矩阵、制品/来源、许可通知、恢复配置、命令、预算和验收证据。没有实际供应链证据，不以清单存在、二进制hash或文档通过宣称完整可移植。

## 发布

A18–A22/F07/X07–X09、A11、PORT01及R31全PASS；V1/V2本机范围回归。对端不可用或缺真实工作流仅可INTEGRATION_BLOCKED；模拟合同通过不是V3_ACCEPTED。生成质量不靠一次成功执行自证，保留Narralens的复检责任。

---

<!-- source: docs/17_DATA_AND_VERSIONING.md -->

# 17｜数据、来源和版本设计

## 实体及权威

V0仅一次run/会话draft/显式导出。V1：media_ref、shot、model_run、prompt_revision、job/attempt。V2：asset_link、scene_revision、recipe_revision、batch、FTS、backup_manifest。V3：external_link、evidence_ref、outbox、handoff_receipt、workflow_allowlist。SQL是建表起点，版本化迁移和字段校验由实际实现补齐，不把设计DDL称为完整数据库实现。

shot_id是可编辑工作对象；revision_id不可变；prompt_id/模型任务ID不混用。analysis结果带model_digest、template_hash、input_hash、config_hash、采样记录；raw不可自动覆写。null表示未知，不用空字符串伪装已确认。人工锁定字段优先，模板升级不传播到既有revision。

## 四来源域

observation来自可见内容及对应帧；inference有不确定解释；user_evidence有来源引用与权限；creative_intent是用户扩展。引用来源不证明真实；史实/科学确认由用户依据外部资料承担，不自动“已验证”。静图运动只能在creative_intent。

## 时间与关联

frame_index是显示顺序，source_pts/time_base才是真时间；time_basis=sample_target或decoded_pts。scene [start,end)并带版本。下游Prompt引用scene_revision和evidence而非可变“当前镜头”。迁移不得将V0近似time改成精确。

## 修订与删除

append-only revision事务保存规范内容hash（UTF-8、排序key、数字格式固定）。shot head通过ETag CAS更新；已有revision没有更新删除API。用户删除资产默认tombstone/解除引用，原始媒体不删除；独立隐私清理工具在用户授权下按引用图删除LVW自有工件与相应记录，并生成不含内容的审计清单，不伪称append-only永久不可依法清理。

## 项目包

manifest列schema_version、app_version、IDs、内容hash、模板hash、媒体相对引用/可选复制、许可/来源备注；禁止绝对路径、凭据和任意代码。轻包不含模型/原片；完整包只含显式选择的媒体。校验所有路径、压缩比/解压上限、哈希、Schema、外键和来源授权后事务导入。

ID碰撞同hash复用，不同hash拒绝或生成映射并保留原ID，不能最后写覆盖。升级迁移先snapshot；回滚旧代码和对应snapshot，不能旧代码打开新schema硬撑。


## 2026-11-11设计1.1优先覆盖

用户批准V1-M1提前scene_revision最小子集、父子固定计划与内部lease/token终结CAS；原“scene/batch/lease全属V2”只指完整增强。V1细则以docs/31–32和候选Schema/迁移为准：元数据/不可变计划有真实存储载体，旧canonical DTO不变，V2完整R13/A13/X04/通用batch与恢复仍保留。

## ADR-15｜V2原件位置与不可变事实

新增source_root/source_file/asset_source_binding、asset_description_revision、naming_template_revision、rename_plan_revision/item、file_operation/event与旧名历史。source_file业务ID/卷文件ID/hash独立；相同内容不同路径不合并。当前位置经FileOperationService短事务更新，原Prompt/Scene/revision内容与hash不改。临时stage后同样登记实际source_file定位，避免环形改名时DB唯一目标路径仍占旧名。

描述与人工head/CAS、不可变计划和精确选择确认、外部文件journal镜像及DB备份恢复边界见[34](docs/34_V2_LIBRARY_ARCHITECTURE.md)。候选DDL不代表已部署，迁移版本依最终V1实际schema确定。旧Job和batch DTO不改，新LibraryTask是同一持久job/attempt上的领域投影。

---

<!-- source: docs/18_MODEL_AND_PROMPTS.md -->

# 18｜模型、规则和Prompt实现

> **2026-11-30 路线变更已批准**：按[ADR-25](docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。

> 本文顶部及下方“R1主干暂停/本轮不继续”的状态描述是2026-11-29历史快照。用户之后恢复完整V1 goal并授权Codex继续；当前开发坐标和限制以`plans/execution-control.json`及最新goal为准。

> 2026-11-29最新交付：WF-COMFY-CONTROL-01候选`3e327cb4`已合入，同一控制面板的Comfy启动/重启/停止通过真实页面→API→Windows Job验证（5项、74秒）及隔离独审F0/M0/m0；原人工稿保留，终态私有目录已归档清理。新提示词节点输入已实际加载登记，但本轮零推理，不代表语义质量提升。见[验收页](reports/wf-comfy-control-01/acceptance.html)与[操作说明](reports/wf-comfy-control-01/delivery.md)。待用户体验；旧R1主干暂停、正式V0–V3完成数不变。下文较早加载未知/待独审描述为历史快照。

2026-11-29 Comfy视频路径增量：固定`lvw/backend/app/workflows/video.json`的node4携带`system_prompt`与`user_prompt_template`，是该路径提示词的单一权威，见[实际原文](reports/wf-prompt-01/acceptance.html)。可选输入补丁已安装到本机ReaVideoBreakdown；不传覆盖值的其他工作流保留原默认。覆盖空镜/环境/物体/动物/人物和可见事件顺序，不补造全片剧情、隐藏因果或声音。Qwen3.5-9B、3帧/镜头与512px输入未变。源码及部署CPU验收已完成，但本机服务探测超时，运行中是否加载与模型效果仍未验证；不将本段扩大到Ollama/图片提示词。部署与备份见[收据](reports/wf-prompt-01/deployment-01/receipt.json)。

历史R1a曾使用Ollama gemma4:26b；该实现及证据仅供历史范围追溯，不代表V1当前引擎。按ADR-25，V1/V2固定以ComfyUI工作流和已批准模型profile为主路线，页面不得暴露Ollama选项或自动fallback。Heretic/H3编码器文件不直接当聊天VLM；新模型只在明确质量/兼容缺口并批准后引入。无云fallback或模型权重下载。

## 单次分析

安全读图/EXIF/色彩/透明合成→限制长边/像素→视频附时间性质→系统规则+六模式+用户意图→Ollama /api/chat→raw→Schema解析→机器建议。外层run_id/hash/模型/时间由代码填，不让模型生成。format仅校验形状，不确认事实。

默认num_ctx4096、num_predict1536、temperature0.2、单并发、4帧；8帧/8192必须单独实测。thinking参数仅在/api/show证明支持时配置，不臆造参数；默认不保存内部思考字段。超时/解析异常不无限重试、不重复抄问绕过模型行为。

## 模式与模板

六模式文件只设视觉观察重点与创作边界。统一四来源域后，CPU compiler根据目标做结构排列和字段取舍。每次编译存模板版本/hash和warning。用户锁定优先；合并冲突返回提示。图像自然语言与SD标签分开；edit/motion专用模型适配确认后才启用，不用名字冒称已对接。

R1a 的六种视觉模式必须真实进入模型消息，不能只写结果元数据。内容处理提供 `standard`、`faithful`、`adult-art`、`medical` 四个固定预设；用户可追加最多 800 字的低优先级分析偏好。固定 system prompt、JSON Schema、事实/推断/未知边界不能被图片文字或用户偏好覆盖。`adult-art` 对确认成年人的美术裸体和成人 NSFW 使用客观、非评判语言；年龄不确定进入 unknowns，不得擅自认定成年或色情化。

模型输出中英缺一项就标缺失，不能靠拼接宣称翻译准确；允许用户手填或显式新建润色任务（非V0必需）。negative仅来自用户/模板兼容配置，不反推“原图真实负向词”。

## 模型未回答

明显声明不提供内容可记MODEL_REFUSAL/DECLINED，不能因某词或空字段自动判违规；不确定记NO_USABLE_OUTPUT。UI保留raw、建议、人工稿。没有NSFW分类/审批；文件/访问安全继续生效。

## 工具复用

PA已有规则通过许可证与本机版本核查后使用；输出cleaner不得修改raw/人工版本。OIP风格卡可选，只读参考不作为事实来源或模型能力。生成器不支持的参数留notes，不能造成错误参数请求。

## 设计参数与现有实参的区别（2026-11-22核对）

上文4096/1536是设计基线；当前provider.py单图默认ctx2048/predict512，视频默认ctx4096/predict768，受控路径另有override。不能把文档默认值当作所有真实请求配置。[docs39](docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md)记录能力Gap、人体艺术描述、单次观察复用、失败诊断与最多一个模型挑战者；尚未修改生产模板/参数或证明模型能力。

## 引擎与模型分别配置

早期docs40/ADR-22曾设计Ollama、Comfy或已适配本地HTTP任选；该V1路线已由ADR-25覆盖。V1/V2按Comfy固定图执行，Ollama/其他HTTP兼容移至V3；模型须适配运行时及任务。服务连接、完整视觉生成、帧顺序和时序能力分别验证。H3条件编码器不能仅凭名称代替完整视觉语言模型；模型/profile变化保留新来源身份，不静默回退或重写旧raw。

工作流迁入按ADR-23指定`Qwen3.5-9B-abliterated_int8_convrot`完整视觉生成权重；原Gemma/Ollama默认仅适用于旧路径。文件存在、hash、节点注册及真实图片/短片兼容须在有限preflight/验证中确认；该特定MVP历史状态不覆盖当前完整V1 goal，也不能宣称降低拒答率或动作质量已达标。文件缺失时列单一明确阻塞，不试用H3 32B或静默替换模型。

---

<!-- source: docs/19_DEPLOYMENT_AND_MIGRATION.md -->

# 19｜本机运行、依赖准备与V3可移植发行

> 当前范围变更：CHANGE-PORTABILITY-TO-V3-01 / [ADR-28](docs/adr/ADR-28-PORTABILITY-TO-V3.md)；A06本机信任边界由[ADR-30](docs/adr/ADR-30-SHARED-USER-MANAGED-COMFY.md)补充。V0–V2目标是用户准备好的当前本机，并可接入用户管理且共享的 loopback ComfyUI；LVW不宣称隔离或监控该外部服务进程树。发行级移植统一延后V3。

## V0–V2：用户管理本机环境

用户按[依赖清单与Agent指引](docs/41_LOCAL_DEPENDENCY_SETUP.md)检查本机 Python、FFmpeg/ffprobe、ComfyUI节点及指定模型。用户委派的终端Agent可按清单补齐缺项并记录版本、来源、路径、命令与退出码；LVW启动和产品运行不自动联网安装依赖、不下载或复制模型。清单只是当前主机准备资料，不承诺完整SBOM、再分发许可闭包、跨机器兼容或干净宿主开箱即用。

- **V0**：在已经准备好的Comfy宿主运行固定工作流；不制作便携运行时/发行包。V0-S3验证 LVW 自身 loopback 连接边界、共享服务非干扰和12项累计质量验收。
- **V1**：React/FastAPI/SQLite/CLI与Comfy主路线运行在当前支持主机。项目JSON/ZIP导入导出X02/X03、数据库一致性备份/恢复和本机文件安全继续属于功能合同。
- **V2**：资产库、命名和登记范围内文件操作在当前本机执行；备份/恢复、检索和批处理仍按R3/R4范围。这里的“恢复”是本机应用数据/文件操作恢复，不等于跨用户、跨目录可移植部署。

V0/V1/V2不要求第二台机器。当前Windows+WSL2与本机Comfy只表示本项目实际可核验的环境，不推出其它发行版/路径兼容。

## V3：发行与可移植恢复门槛

V3/R5c/R31负责正式冻结支持矩阵、依赖来源/许可告知、制品hash、安装/启动/诊断/回滚、跨目录/用户配置恢复及旧数据/媒体引用恢复。支持范围必须由V3 Gate0按真实依赖与发布需求冻结；不承诺任意OS、任意Comfy安装或任意模型格式。没有第二台物理主机时，使用同机隔离目录/用户配置作为受限部署验证，并在证据中准确标明范围。模型、用户媒体与凭据不进入发行包。

## 离线与安全（全版本保留）

LVW产品调用只允许访问用户配置的loopback服务；LVW不得调用云端provider或隐式下载。浏览器不使用CDN；不为依赖安装而在应用运行期间联网；模型云回退关闭。ComfyUI及用户安装的节点/子进程是用户管理的外部依赖，LVW不对其实施 OS 级断网隔离或完整外联观测。缺依赖必须明确报告并停止，不静默下载、自动切换模型或改变工作流。

## 数据导入导出、备份和恢复

项目导入校验格式/hash/路径边界，失败不越界写盘或半提交；X02/X03保留V1责任。SQLite用backup API生成一致性快照，校验manifest、schema、integrity/foreign keys和revision hash后恢复。外部文件操作journal与DB不是单一事务；重启需协调，歧义进入人工处理。V0–V2的本机备份恢复不替代V3的跨配置恢复门槛。

## 预算与状态

V0≤20MiB、V1核心≤2GiB继续作为原计划目标（若引用，按现行预算文件）；模型和用户媒体不计。V3具体制品预算、恢复耗时和支持矩阵在Gate0用实测依赖冻结，不预写无法证明的RTO。运行测试、文档校验、Stage PASS、人工签署是不同状态。

---

<!-- source: docs/20_RELIABILITY_AND_OPERATIONS.md -->

# 20｜可靠性、故障恢复与运维

## 状态机

job: queued→preparing→running→succeeded/partial/failed；取消经cancelling→cancelled；重启残留→interrupted；显式retry新attempt。resource: unknown/busy/releasing/released。job终止不等于resource released；新的GPU任务需二者条件满足。UI显示当前attempt和可重试原因，不无限轮询。

V0会话内run_id/draft_epoch；V1持久attempt+cancel_epoch；V2lease/fencing+batch；V3外部receipt/outbox。对相同Idempotency-Key不同payload拒绝；晚到attempt不允许写shot head/revision。

## 提交和副作用

纯分析可重试但保留旧run；不可变修订用唯一业务键防重复。工件先临时目录、完成哈希、原子rename、事务登记；失败清理只针对本attempt。外部Comfy响应未知不自动重试，先reconcile。不存在任意跨系统恰好一次保证。

## 取消

UI≤1s反馈；停止/卸载单独观测。V0 Comfy全局interrupt不能误伤其他工作流；V3确认所有权后才能用。HTTP断连不是GPU已停，查询/api/ps及显存。取消60s未停止标资源仍占用，人工操作不锁；记录诊断，不kill用户进程。

## 资源与重试

单GPU任务；超限输入在预处理前拒绝，CPU预处理流式。可恢复网络断连最多一次**显式或受控**重试，仅在确认无外部副作用时；OOM不自动提高ctx/无限换模型，推荐降低配置由用户确认。驱动异常/磁盘满错误可读，数据事务回滚。

## 观测

每请求request_id，业务job/attempt/asset/revision/external_id；日志默认元数据不含私密正文。指标load/preprocess/infer/compile/queue/release时长、GPU/AvailableRAM、错误码、取消终态；诊断包显式导出脱敏。记录stage_report与证据hash，不用日志“success”自证结果正确。

## 运维命令目标

`diagnose`只读；`backup`一致性snapshot；`restore --dry-run`先校验；`migrate --plan`展示版本；`rollback`切软件+匹配数据；`clean-temp`仅LVW临时根且不碰活动lease；`export-project`显式范围。这些是实施命令合同，不是本包已提供生产命令。


## 2026-11-11设计1.1优先覆盖

用户批准V1-M1提前scene_revision最小子集、父子固定计划与内部lease/token终结CAS；原“scene/batch/lease全属V2”只指完整增强。V1细则以docs/31–32和候选Schema/迁移为准：元数据/不可变计划有真实存储载体，旧canonical DTO不变，V2完整R13/A13/X04/通用batch与恢复仍保留。

---

<!-- source: docs/21_RISK_AND_CHANGE_CONTROL.md -->

# 21｜风险、决策与变更控制

| 风险 | 触发证据 | 处理，不扩大范围 |
|---|---|---|
| 当前PA/模型能力不匹配 | 真图/4帧失败 | 最小薄适配；仍失败BLOCKED，不马上装一堆模型 |
| 4090峰值超预算 | 实测OOM/ctx自动膨胀 | 硬限制输入/ctx，单任务；配置修改留ADR |
| 质量不满足 | 独立评分未过 | 改模板/样本错误定位，保留原测试；不删失败样本 |
| Comfy主路线不可达或节点/模型缺失 | 自动视觉分析不可用 | 显示具体服务/节点/模型状态；人工编辑与导出仍可用，不回退Ollama或云端 |
| V2资产库变成复制媒体平台 | 文件/DB急增 | hash引用/分页/缓存配额；不默认上外部DB |
| 对端合同不存在 | V3握手失败 | 薄适配本地完成，真实E2E BLOCKED，不接管对端开发 |
| 插件或模型许可不清 | 缺许可/来源 | 不复制相关资产；保留用户已有调用，交付标许可待核 |
| 本地Agent用云模型 | 数据流越界 | 区分开发助手与运行时；离线目标必须本地执行方 |
| 多份旧计划冲突 | 同ID指向不同门槛 | 当前master为准，legacy只读，crosswalk更新 |

任何范围/技术栈/硬门限改变需ADR：problem、evidence、options、chosen、compatibility、migration、tests、approval。不得因为失败将P0改optional；不得悄悄新增自动内容审核。开发者可以修不改变合同的bug，但需重跑受影响用例。

终态：V0/V1/V2/V3_ACCEPTED、ENGINEERING_READY/QUALITY_PENDING、INTEGRATION_BLOCKED、NOT_ACCEPTED。文档检查通过只叫DOCS_VALIDATED。每阶段留下未完成项和原因，避免“设计完成”变成“产品可用”。

## ADR-15新增风险与停止边界

原件误覆盖/丢失、预览后替换、junction/并发目标争抢、环形临时态、DB与外部文件不一致、事实编造和第三方工程路径失效列为V2核心风险。采用native no-replace/稳定句柄、独占写owner、持久intent、逐项协调/反向计划、原ID/hash守恒、映射导出和保留needs_attention。

参见[34](docs/34_V2_LIBRARY_ARCHITECTURE.md)、[35](docs/35_V2_LIBRARY_EXECUTION_AND_ACCEPTANCE.md)。任何源根/预算/模型运行都需未来明确授权，不因本次产品意图扩用V1母授权。新增质量/性能数值为PROPOSED_PENDING_PILOT；安全义务不得放宽，独审/人工签署保留。

---

<!-- source: docs/22_V0_MIN_REBASELINE.md -->

# 22｜V0 目标收缩决策：V0-Min / V0.1 / V0.2

状态：**APPROVED**<br>
批准人：项目负责人<br>
批准日期：2026-10-28<br>
变更原因：原始目标是尽快交付最简本地工作流；此前 V0 同时承担视频强化、完整质量矩阵、安装回滚和发布硬化，范围过重。

## 当前目标：V0-Min

用户在现有本机 ComfyUI 中完成一条最小闭环：

```text
固定本地图片 → 受控预处理 → 本地 Ollama → raw + suggestion
                                      ↓ 显式采纳
                              人工稿 → 四输出 → 复制/JSON/TXT
```

V0-Min 固定验收分母保持为 `V0-A01,V0-A03,V0-A04,V0-A05,V0-A08`。所有项目必须在同一 product candidate 上通过，独立审查 Fatal=0、Major=0，并取得人工签署。`NOT_RUN/BLOCKED/SKIPPED/PASS_CANDIDATE_FOR_REVIEW` 均不等于 PASS。

### V0-Min 非目标

- 视频上传、VFR、快切和受控四帧抽样。
- 10 图＋6 视频质量矩阵。
- 取消竞争、长期性能和完整资源压力矩阵。
- 跨中文/空格路径安装、完整卸载回滚和发布增量包。
- V1 独立 React/FastAPI 服务。

这些能力没有取消，只是后移。

## 后续分期

| 目标 | 新增范围 | 累计验收 |
|---|---|---|
| V0-Min | 图片、人工稿、四输出、失败不覆盖、无审批前置 | A01/A03/A04/A05/A08 |
| V0.1 | 最简视频四帧、文件安全、资源与取消 | V0-Min + A02/A07/A09/A10 |
| V0.2 | 离线迁移、增量包、安装卸载回滚、完整质量 | V0.1 + A06/A11/A12，即原 V0 十二项 |

旧 `V0` 发布门槛作为 `V0.2` 兼容别名保留，历史证据和失败不改写。

## checkpoint-01 证据边界

checkpoint-01 的原始终态继续保持 `NO_GO / CASE_PRIVACY_VIOLATION`。独立复审确认五项产品结构事实均达到 `PASS_CANDIDATE_FOR_REVIEW`，但 raw service log 过采集 traceback，且路径扫描器把 URL scheme 误判为盘符路径。目标收缩不能把该历史 NO_GO 改成 PASS。

V0-Min 门禁可以引用经独立复算的非泄漏结构事实，但必须：

1. 排除 raw service-log 内容。
2. 离线修正日志最小化与路径扫描器。
3. 对修正候选重新做独立离线审查。
4. 由 root 形成新的 V0-Min gate decision。
5. 人类明确签署 V0-Min 产品体验；这不自动授权 V0.1/V0.2。

默认不重跑 checkpoint-01。只有新的冻结门禁明确要求新鲜 live 证据时，才另行申请一次性授权和新证据槽。

## 验收后的路线更新

2026-10-28，项目负责人进一步批准优先开发 V1 的可保留单图简易前端切片 `R1a`，再回到 V0.1/V0.2。这不修改本文件已经签署的 V0-Min 范围、证据或结论，也不新增 `V0-Min.1`；完整决策见[23｜V1 简易前端提前实施决策](docs/23_V1_EARLY_FRONTEND_SEQUENCE.md)。


## 后续范围覆盖（ADR-28，2026-12-03）

原本V0.2“增量包/安装回滚/跨目录迁移”计划仅作为历史决策记录。现行方案保留V0十二项及本机质量/断网安全，把便携发行和安装/跨目录恢复移至V3；不影响已经签署的V0-Min范围。

---

<!-- source: docs/23_V1_EARLY_FRONTEND_SEQUENCE.md -->

# 23｜V1 简易前端提前实施决策

状态：**APPROVED**<br>
批准人：项目负责人<br>
批准日期：2026-10-28

## 背景

V0-Min 已完成单图与人工稿的 ComfyUI 最小闭环，但普通用户仍需安装节点、导入工作流并操作节点参数。原计划直到 V1 才提供 React/FastAPI 独立产品界面，导致已验证的能力缺少直接可用的产品入口。

## 决策

不新增 `V0-Min.1` 产品版本，不把一次性 HTML 页面塞回已经签署的 V0-Min。将 V1 的第一个可保留垂直切片命名为 `R1a`，在 V0.1/V0.2 之前优先实施：

```text
V0-Min 已验收
→ R0 独立服务复用复核
→ R1a 单图简易前端
→ V0-S2 / V0-S3 补齐视频与发布硬化
→ R1 完成六模式、修订和正式业务骨架
→ R2 完成任务、取消、CLI与当前本机运行收口；便携发行由V3承担
→ V2
→ V3
```

`R1a` 采用最终 V1 技术路线：React + TypeScript + Vite + CSS Modules，同源 FastAPI/Application Service，浏览器不直连 Ollama。其最小用户路径为：

1. 上传一张受控本地图片。
2. 提交本机 Ollama 分析并看到运行、失败和超时状态。
3. 分开展示 raw、观察、推断、不确定项和机器建议。
4. 显式采纳后编辑中文、英文、负向等四类输出。
5. 复制并导出 TXT/JSON。
6. 模型不可用时仍可使用人工稿和导出。

`R1a` 可以使用最终 `/api/v1/media`、`/api/v1/jobs/analyze`、job 查询、编译和导出合同的最小子集；不得创建随后废弃的临时 API。正式 job CAS、取消晚到、不可变修订、SQLite 完整事务和CLI仍在R1/R2完成。便携包不属于V1当前范围，统一延期至V3/R5c。

## 门禁边界

- 本决策只改变实现优先级，不改变 `plans/release_gates.json` 中任何固定分母或 PASS 条件。
- `R1a` 完成只能声明 `V1_EARLY_SLICE_READY_FOR_REVIEW`，不能声明 `V1_ACCEPTED`。
- V1 正式出门仍要求 R1/R2、V1 全部分母及 V0 合同映射累计回归。
- V0.1 视频、V0.2 安装回滚与完整质量没有取消，只在执行顺序上后移。
- V2/V3 的范围、依赖和正式门禁不变。

## 禁止的捷径

- 不用静态演示 HTML、Gradio 或 NiceGUI 代替生产 React。
- 浏览器不直接访问 Ollama，不持有绝对路径或凭据。
- 不用 `localStorage` 冒充资产、修订或任务数据库。
- 不在前端复制后端状态机、编译规则和事务权威。
- 不启动第二套业务服务、数据库或 GPU worker。
- 不因提前交付界面而缩小 V0.1、V0.2 或 V1 的累计验收。

## 结果

简易页面成为 V1 正式前端的第一版，后续扩展而非重写。代价是 V0.1/V0.2 的实施时间后移，且在 V0.2 累计门禁补齐前，即使 R1a 可用也不能把整个 V1 判为通过。


## 2026-11-08 已批准：最小图视频统一验收切片

用户批准docs/27：在R1提前实施U1后端视频、U2统一页面/启动器、U3真实组合与独审，再请求统一核签。复用现有React/FastAPI和既有OpenAPI；必要取消属于R2提前子集。完整R1/R2义务及所有版本分母不变，旧S2仍7/8未人工签署。当前状态与证据仅以plans/execution-control.json为准；11段人工留样保持NOT_RUN。Comfy界面不再是本次人类必须使用的验收入口。


2026-11-11批准追记：CHANGE-V1-S2-HANDOFF-01允许S3的V1专用准入依据旧S2机器/独审＋已签统一前端；旧Comfy人签仍PENDING、旧S2仍7/8。保持原依赖顺序，用明确predicate区分V1开发准入与旧V0发布，原验收和历史不改写。


## 2026-12-03范围覆盖

本文的R2便携运行包表述为历史计划。按ADR-28，V1保留当前本机CLI、项目导入导出和SQLite备份恢复；便携发行、跨目录/用户恢复由V3/R5c承担。

## 2026-12-05 当前路线优先级说明

本文开头的“R1a先于V0.1/V0.2”是2026-10-28批准的历史执行顺序，不再是当前坐标。用户于2026-12-05恢复冻结的正式V0→V1依赖路线；当前先完成R0/Q01及V0-S3，再按execution-control继续R1→V1-M1→R2。R1a的历史批准及既有代码/证据保留，但不覆盖当前正式Stage顺序，也不改变任何固定分母或门槛。当前坐标仅以`plans/execution-control.json`及其后续版本化事件为准。

---

<!-- source: docs/24_EXECUTION_MASTER_PLAN.md -->

# 24｜开发执行总纲：正式阶段索引与历史执行记录

> 当前执行正式 V0 剩余阶段并按冻结依赖继续 V1；唯一当前坐标读取 `plans/execution-control.json`。个人视频 MVP 方案仍按 ADR-29 保留为已批准的历史体验计划，但其“先于正式阶段”的优先级已由 2026-12-05 正式路线恢复事件取代；见[恢复事件](reports/formal-route-resumption-2026-12-05/coordinate-event.json)。本章历史快照不覆盖实时坐标。


修订日期：2026-11-06。性质：现有范围的执行文档整理；不激活新 Stage、不批准发布、不修改冻结合同或门限。

2026-12-03 路线补充：R0 依赖准备按 ADR-27 修订为包级清单与本机 Agent 安装指引，不要求第二台机器兼容验证或完整原生传递库审计。下方表格为 2026-11-06 历史快照，不回写；当前状态以 `plans/execution-control.json` 为准。

## 入口、权威与完成度

无命令启动入口：根目录 `启动LVW.lnk` / `LVW.exe`，说明见[启动器](launcher/README.md)。该辅助启动增量不修改当前Stage分母或替代人工签署。

验收报告与新视频入口：[逐项报告、原测试视频与11段未跑LVW的留样](验收报告与盲测视频.html)。新样本预期已冻结，只辅助人工判断，不替代S3质量集或改变Stage分母。

人工体验与记录入口：[根目录人工验收指南](人工验收指南.html)，启动及验收说明见[docs/26](docs/26_MANUAL_ACCEPTANCE_GUIDE.md)。该辅助页不改固定分母、不代签。

先读 `plans/execution-control.json`，再读本章、当前 Stage Packet 和对应实现章节。产品需求、用例、发布门禁分别以 `plans/requirements.json`、`plans/acceptance_cases.json`、`plans/release_gates.json` 为准。实现设计见 docs/13–20；历史范围决策见 docs/22–23。`plans/tasks.json` 是依赖/范围目录，其中初始 NOT_RUN 不是实时进度；实时进度只保存在 execution-control 的 development_outline，与证据路径绑定。

本章是执行索引，不复制第二套合同或当前坐标。下表是2026-11-06审计快照；后续每次停止时从 execution-control 重列大纲并标出当前 Stage。文末过往运行更新保留历史，不再作为待授权或待执行指令。当前 S2 已到人工门槛，机器/独审通过不等于人工签署。

完成度使用“已完成子项/列明子项”，不把不同复杂度子项换算为工时百分比。分别报告实现、机器验收、独立审查、人工签署；文件存在、测试数量和旧候选通过都不能替代当前产品验收。未审计代码不能武断标为未实现；应写“未完成正式交付/验收，需复用审计”。

| 顺序/交付 | Stage | 子阶段与本次快照 | 正式完成条件 |
|---|---|---|---|
| V0 基线探索 | V0-S0 | 探索记录已归档；历史 NO_GO 保留 | 不补造 S0 PASS；按 docs/22 后续签署边界解释 |
| V0-Min | V0-S1 | 人工、图片、合同、证据/审查、人工签署 5/5 完成 | 已签候选 1d48142…；仅 V0-Min |
| V1 前置复核 | R0 | 独立单图路径 1/2；完整复用/许可清单未单独确认 | 已签 R1a 覆盖其前置单图路径；不补签完整R0/Q01/视频 |
| V1 早期切片 | R1a | 正式子集/前后端、真图、失败与服务控制、审查、人工签署 5/5 完成 | 已签 df4943ce…；仅单图切片 |
| V0.1（当前产品 Stage） | V0-S2 | WP00–04及WP05新鲜完整九项、WP06隔离独审已完成，共7/8；人工签署与签署后Git同步待完成 | 同一有效候选累计九项、独审 Fatal=0/Major=0、人工签署 |
| V0.2 / 旧 V0 | V0-S3 | 包/回滚、独立质量集、离线检查、真实累计验收、独审、人工签署 0/6；已有文档准备 | 累计十二项与完整增量包，签署后才能声称 V0.2 |
| V1 | R1 | 受控媒体/人工镜头、六模式四目标、SQLite/修订/导入、组合回归与阶段审查 0/4 正式交付 | 扩展 R1a；对应 R1 用例，不冒充完整 V1 |
| V1 | R2 | 异步任务/CAS/取消、真实图视频与质量、CLI/导出/便携包、累计独审/人工签署 0/4 正式交付 | V1 的 21 项固定分母及 V0 合同映射 |
| V2 | R3 | 真实 PTS/切镜、资产/FTS5/配方、参考对比/QC/JSONL、阶段验收 0/4 | A13/A14/A17/F06/X04/X06 对应能力 |
| V2 | R4 | MCP、批量/lease/幂等、备份恢复、V2 累计验收签署 0/4 | V2 累计 30 项；无真客户端不能冒充通过 |
| V3 | R5a | 对端握手、Navia 证据、Narralens 建议/冲突、阶段真验收 0/4 | 不接管对端数据权威 |
| V3 | R5b | Comfy allowlist/映射、收据/outbox、GPU/取消协作、阶段真验收 0/4 | 不自建生成模型，提交不确定不重复生成 |
| V3 | R5c | 集成 UI、升级回滚、三系统 E2E、V3 独审/人工签署 0/4 | V3 累计 39 项，真实对端和权限齐备 |

当前目标仍是完整 V1；V2/V3 是完整路线内的后续目标，不在现有 V1 母授权内。R0/R1a 提前顺序沿用 docs/23，不重做已签前端，不把 V0 原生工作流迁成第二套长期前端。

## V0 范围、输入输出与非目标

V0-Min 提供单图→本地模型→raw/建议→显式采纳→人工四输出→复制/TXT/JSON；V0.1 增加最简短视频、文件边界与资源/取消；V0.2 补离线、增量安装/回滚、质量验证。V0 无持久任务数据库，Comfy 不可用时不保证界面可用；独立 React 服务是 R1a/V1 路线。

图片 JPEG/PNG/WebP，≤20 MiB/40 MP，长边≤1024；视频 MP4/MOV，≤256 MiB/60s，源单帧≤8294400 像素，默认四帧、送模型长边≤768。短片只有 1–3 个不同时间点可少帧并警告，不复制同帧。8 帧高级配置未验证，不开放。原媒体不变，记录源 hash、尺寸、实际采样时间性质和局限。精确长片分镜、ASR、训练、下载模型、任意网络输入、资产库、V2/V3 对端集成均不是 V0 交付要求。

四输出为自然中英、图像 Prompt、视频 Prompt、标签，负向可空。静图运动属于创作补充，不当成观测；英文缺失明确展示，CPU 格式化不能伪装翻译。用户稿与 raw/建议分离，分析失败、拒答、重试、取消和晚到均不得自动覆盖人工内容。不增设 NSFW 审核/审批，不承诺本地模型永不拒答。

## V0 全部需求覆盖与执行责任

下表覆盖全部 V0-R01–R12 / V0-A01–A12。每项必须有生产入口、驱动、Oracle、负例、持久终态/原始证据和清理。正式阈值仍由当前合同与冻结 packet 决定；此表不是降低或扩展分母的授权。

| 需求/用例 | Stage / 生产 owner | 测试与明确 Oracle | 失败/清理与交付 |
|---|---|---|---|
| R01 / A01 图片真实输入 | S1；ControlledImageOwner → LVWImagePromptBridge → 本机 Ollama | 原 hash 不变；EXIF/透明/像素限额；公开工作流真模型返回 raw/建议；S2 累计回归 | 超限/损坏不启动推理；错误保留人工稿；image UI/API 图与来源元数据 |
| R02 / A02 视频有限抽帧 | S2；video_input/decoder/process → LVWVideoPromptOwner | 静态/跟拍/快切/VFR；实际顺序、PTS/time base/hash 可复算；受控解码，真 Provider 调用 | 0/5 帧、重复/倒退时间、短片少帧有明确终态；自有解码子进程/快照清理；video UI/API 图 |
| R03 / A03 四输出合同 | S1，S2 累计；core/manual 与原生 JS | 相同建议切换/导出不新增视觉调用；Schema 与落盘 JSON/TXT 回读一致 | 状态/卸载日志可追加，但原日志前缀与 chat 计数必须校验；不能接受日志改写 |
| R04 / A04 人工编辑导出 | S1，S2 累计；ManualDraftOwner | 无模型时 20,000 字编辑、复制、原子导出；不依赖 GPU 分支 | 导出失败保留稿/旧目标，无临时残留；人工 workflow/独立面板 |
| R05 / A05 异常不覆盖 | S1，S2 累计；state/run token/draft_epoch | 无效 JSON、拒答、超时、OOM、过期回调不得写稿；显式采纳 | 真实故障与合成负例分别标记；raw 保留且脱敏；无自动无限重试 |
| R06 / A06 本机Comfy连接安全 | S3；LVW Comfy connector / job owner | 按 ADR-30 验证仅 loopback endpoint、生产请求与 prompt_id/history/结果绑定、共享队列等待不干预、LVW路径不调用云端/下载；只清理 LVW-owned 工件 | 不要求或宣称隔离/监控用户管理的 ComfyUI/custom nodes 外联；不清队列、不全局 interrupt/free、不卸载/停止/重启既有共享服务 |
| R07 / A07 文件安全 | S2；video_files/upload/允许根 | 公共入口测 traversal、绝对/UNC、reparse、损坏/伪扩展、超大小/时长、提示注入 | 拒绝发生于 Provider 前；不能越界写入或清理，不执行媒体元数据内容 |
| R08 / A08 无审批前置 | S1，S2 累计；人工公开入口 | 空稿、无模型、任意普通内容备注均能编辑/导出合法 manual 结果 | 无内容审核节点/云回退/审批状态前置；不能把供应商拒答改写为成功 |
| R09 / A09 资源与性能 | S2；runtime/sampler/warm phase | 默认冷加载另报；热图10+热四帧10；nearest-rank P95≤180/300s；GPU<23552 MiB，RAM≥2048 MiB，OOM=0 | 预运行 free-VRAM 数值门槛已由 resource-policy-change-01 移除；运行时资源失败立即停止、不重试；竞争不得抢占；每秒采样含确定进程集合；热测试结束回默认卸载 |
| R10 / A10 取消卸载 | S2；request/resource owner → 公开取消 → native audit | 准备/推理取消；反馈≤1s；当前 packet 自取消起≤30s 物理释放；晚到不发布、不改稿 | 关闭 HTTP 不是停 GPU；/api/ps 空与显存回基线+1024 连续3次；仅本轮 PID/birth 可清理；不误杀 |
| R11 / A11 图片质量 | S3；独立预标注与评分 owner | 冻结10图，原始结果五维各0–2，≥8且无关键幻觉；至少8/10可用 | 未答/缺失占失败，不替换样本，不以人工改稿/模型自评通过 |
| R12 / A12 视频质量 | S3；独立预标注与评分 owner | 冻结6片，动作/运镜/局限；至少5/6可用，无关键幻觉 | 四类结构样本不能替代6片质量集；逐片原始证据与释放；不能拼接正例 |

V0-Min 的五项已签是历史范围结论，不表示最新 S2 候选也已通过它们。当前完整 S2 分母为 A02/A07/A09/A10，累计为 A01/A02/A03/A04/A05/A07/A08/A09/A10；S3 累计全部十二项。V1 质量是 12 图+6 片、10/12 与5/6，不与 V0 的10图混用。

## S2 剩余执行包：抵达下一个人工验收门限

正式 Workpack 沿用已有编号，不增加平行管理系统：

| 检查点 | owner / 修改范围 | 当前收口与退出 |
|---|---|---|
| WP-S2-00 冻结准备 | gate owner；现有 S2 packet/reports | 已准备；模型、样本、工具、进程、端口、预算、固定分母不可替换 |
| WP-S2-01 媒体 owner | implementer；扩展的 video 输入/解码与 tests | 已实现；full08原生解码/四类视频来源与时间线通过；内容质量评分仍属于S3 |
| WP-S2-02 公开视频路径 | implementer；video UI/API 图、workbench/JS 与 tests | 已实现；full08真实公开入口、模型与浏览器组合已闭合，人工体验待签 |
| WP-S2-03 安全与资源 | implementer；文件/请求/资源/取消/失败 owner 与 tests | 已实现；full08文件负例、取消2项、故障4项及物理释放矩阵均闭合 |
| WP-S2-04 离线收口 | CI；tools/tests/reports | 候选719c745…的offline44：541测试、5项检查和前后封存通过；不代表人工签署 |
| WP-S2-05 真验收 | CI；候选绑定的子授权、受控状态目录、脱敏 reports | full-v0-auto-08已完成新鲜累计九项9/9及warm20；五次完整依赖封存，两环境清理归档；原失败不重写 |
| WP-S2-06 独立审查 | 隔离只读 reviewer；候选/规格/原始证据 | 隔离实例s2_full08_stage_review独立重算，Fatal0/Major0/Minor0；完整覆盖与未重复解码像素等边界见full08独审报告 |
| S2 人工签署与同步 | 人类体验签署；gate owner 保存签署 | 机器与独审已通过；打开根目录人工验收指南.html启动真实产品体验，历史证据见reports/v0-s2/full-v0-auto-08/human-review.html；候选719c745…等待人工体验签署；签署后立即commit+push，非生产发布 |

本轮已执行的历史链路（当前只等待人工签署）：核对批准计划 → 接入已批准的一个新授权 slot/传输 → 最终后代候选离线门禁 → 新鲜 readiness → 正式 preflight/完整真实 sequence → 独立审查 → 提交 S2 人工验收。只增加这条链路必要的修复；不能临时加入新产品目标、第二套前端、框架或证据系统。

真实 sequence 复用已有协调器：累计图片/四输出 → 15项公开视频/安全 → 9项浏览器及取消/故障/离线人工 → 默认资源清理/归档 → 新鲜 warm 环境20次 → 完整九项复算。65次公开提交/83次 Provider 是现行上界，不能都理解为必然执行次数。没有九项完整终态就不生成 S2 通过结论。

初次文档修订时的历史准备状态（现已被full08结果取代）：当时补充授权请求的完整范围已获用户批准，但该文档批次仅登记批准，不发 ACTIVE 子授权，不探测 GPU、不读媒体、不启动服务/浏览器。计划审阅后的继续指令才解除 hold；同一范围无需再次请求重复批准。若采用下一章会改变候选权限/测试预算的提案，先记录变更及其与原授权的差异，不能把旧批准静默扩展。

## S3 全部开发工作：进入即能派生 packet 的清单

以下是完整的计划工作，不是已激活或已完成的 Stage。依赖 S2 正式签署；只有文档准备可以提前。冻结时把候选、实际复用路径、测试命令与样本 hash 填入 packet，不能边实现边临时发明门限。

| 批次 | 工作/唯一 owner | 允许范围与必须产物 | 验收/失败处置 |
|---|---|---|---|
| S3-P1 增量交付 | package implementer | LVW_V0_RuntimePatch 的 README_V0、scripts、manifests、工作流/模板/必要扩展；排除权重、私有媒体、密钥、运行目录 | 先复用审计；版本/节点/许可/hash 完整；干净构建可复算文件集合；缺依赖诊断不能暗中下载 |
| S3-P2 安装/回滚 | 同一实现 owner 连续完成 | 受控隔离根 install/diagnose/rollback，原文件 hash、操作账本、恢复点与卸载说明 | 冲突/部分写入/篡改/越界/回滚失败负例；失败不破坏旧环境；不修改现有永久配置；当前母授权范围不足时单列变更 |
| S3-P3 独立质量集与评分准备 | 独立标注 owner；实现者只提供执行器 | 非私有10图+6片、来源/授权/样本hash、五维rubric和预标注、不可用计分规则 | 先冻结标注再模型执行；样本不能因失败替换；已有体验审计只作选材/风险参考，不能冒充独立正式质量 |
| S3-P4 离线集中收口 | CI | 包结构、合同、安装负例、导出/回滚、V0累计回归；候选绑定收据 | 每个批次先定向；Stage结束一次完整离线检查，失败集中纠偏，不每改一文件全回归 |
| S3-P5 真实累计验收 | 受控 CI | 新子授权；LVW连接用户管理的loopback Comfy、共享服务不干预、原工作流、质量16个样本、十二项总账 | 原始逐次结果、环境/资源、LVW endpoint/prompt_id绑定及自有工件清理；不要求 Comfy 插件外联观测；现行预算和复验策略按有效授权执行 |
| S3-P6 独审/人工/交付 | reviewer → gate owner → 人类 | 重算12项、独立质量、无权重增量包、使用/卸载/回滚入口、候选/签署/完整文件清单 | Fatal/Major=0；人类仅作体验/质量/风险判断；签署后立即推送；缺质量仍是 QUALITY_PENDING，不声称V0.2或V1通过 |

安装/回滚命令与构建脚本目前尚无该目录的成套产物，不能给出假称可执行的命令。S3-P1/P2 交付命令、help、参数合同及测试；进入 Gate0 前填明准确入口和隔离根规则。详见 `reports/v0-s3/preparation-01.md`，它只保存历史准备，不是当前进度源。

## 测试、证据、成本和恢复的共同要求

实现内循环只运行变更 owner 的定向测试/合同负例；Stage集中验收再运行相关子树。仓库现有离线工具为 `tools/v0_s2_offline_checkpoint.py`，真实协调器为 `tools/v0_s2_stage_checkpoint.py`；二者不混用，不能在当前 hold 期间执行后者。本轮文档校验仅使用 verify_pack/verify_governance 和引用/分母交叉检查，不重新跑模型或461项产品测试。

每批实现收据保留改动、合同变化或none、命令/退出码、生产路径和风险。正式运行必须绑定 candidate/spec/acceptance_hash/gate/run/environment、样本、实际工具/model digest、原始日志及产物 SHA、明确分母、失败/未执行、资源与清理。模型文字说明只作导航，旧失败不改写。

新候选使受影响证据失效；现行完整真实候选不允许跨运行拼接或旧输出替换。只在既有冻结复用规则明确允许时复用不受影响证据。恢复先读唯一坐标与原终态，禁止因会话断开重启仍在执行的原运行，禁止对 lease.closed=1 的 slot 重放。未知进程/目录保留并报告，不强制杀删。

现有 V1 母授权与补充授权的界限继续有效：仅本机 loopback、非私有固定媒体、无云/付费/下载/可见浏览器/永久配置/误杀；每轮子授权和原始事实来自受控执行器。预算/权限/合同/独审边界触发即停；人工签署与最终发布不能代签。

## V1–V3 如何少量扩展此计划

沿用需求ID、owner、输入输出合同、工作批次、定向检查、集中验收、独审与签署八个栏目，不复制另一套系统。V1 扩展 docs/14 的服务/事务/任务细节；V2 扩展 docs/15 的PTS、资产、MCP和恢复；V3 扩展 docs/16 的真实对端合同与授权。各 Stage 只补实际文件允许范围、冻结样本/预算和准确命令；运行前实际依赖未满足仍不得省略 Gate0。

后续计划已有产品和合同基础，但没有逐 Stage 冻结过的执行包，不能称“文档已保证无人值守完成全部版本”。V3对端真实API/权限和V3 Gate0冻结的可移植支持配置须在对应阶段核实；V1便携宿主不再是进入条件。

## 每次停止的固定输出

每次最终报告先列整个 V0–V3 大纲，列出各子阶段已完成/总数及当前Stage；随后保留原十字段：当前坐标、本批完成、最后通过门禁、当前阻塞门禁、全局路线位置、剩余工作、下一责任人、所需授权、证据目录、精确停止原因。完整大纲可压成表，但不能只给“整体约80%”。

状态从 execution-control.development_outline 和原收据取得，未复验不增加完成子项。S0历史NO_GO、R0仅前置子集、R1a仅单图、最新候选尚无完整九项，必须一直可见。按这个输出规则只是用户本次要求的报告固化；下一章的流程/门限优化没有因此被批准。

2026-11-05 资源准入复核：上次读数仍有19619MiB空闲，基于已观测18535MiB增量支持受监控尝试；不能把实现的4096MiB空闲环境假设解释为PRD或物理显存不足。纠偏与有限执行修正随后已获项目负责人批准，原V0实际ctx2048/predict768保持不变；旧失败不改写。

## 2026-11-05 当前事实更新：绑定生命周期修复

修正GPU策略后，offline29的482测试/5检查与三点真实准入通过。原未使用的full-oracle-correction-01已执行并终态NO_GO：图片/四输出和decoder局部成功，首个视频负例被缺失native profile阻断；实际显存峰值21493MiB，清理归档闭合。不得将它描述为显存不足或完整视频通过。

默认/warm绑定已改为服务readiness、身份、registry验证后独占写入；35项定向检查及隔离修复审查通过，完整离线复核另记offline30。新完整运行必须新增有限授权；旧slot已消费，旧授权已过期。P1–P5流程优化仍未批准。S2进度保持5/8，独审Stage与人工签署待完整九项；后续S3、R1/R2及V2/V3路线不变。

最终离线收口：候选5bb7c14，offline32的486测试/5检查及封存通过；offline30/31失败收据保留。当前等待AUTH-REQUEST-V1-S2-PROFILE-LIFECYCLE-01，完整范围见reports/v0-s2/authorization-s2-profile-lifecycle-01.request.json：一个新鲜有限准入、一个完整固定矩阵、零额外复验；未批准、未发ACTIVE子授权、未真实执行。

AUTH-REQUEST-V1-S2-PROFILE-LIFECYCLE-01已由项目负责人明确批准。新增接线限定一个resource-admission-profile-lifecycle-01和一个full-profile-lifecycle-correction-01，零额外复验；Stage packet1.0.35仅追加授权引用，产品合同、样本、门限和固定分母保持不变。先对接线后的最终候选做完整离线门禁，再创建候选/Harness/预算/清理绑定子授权。此前所有失败与过期授权保持原字节，不重新激活。

最新终态：候选29aada9的offline33为490测试/5检查通过；唯一full-profile-lifecycle-correction-01终态NO_GO。解码与10项文件安全负例通过，首个正常静态视频在GPU_FOREIGN_COMPUTE_PROCESS拒绝，视频Provider调用0；公开矩阵11/15局部通过，不代表完整九项验收。独立复算92文件与清理闭合，权限已过期。原记录未保存被拒PID，不能判定外部还是本轮Ollama，也不能断言显存不足。下一步只建议一次零推理/媒体/浏览器的有限归属诊断，待批准AUTH-REQUEST-V1-S2-COMPUTE-OWNER-DIAG-01；不默认再跑完整验收，不改变白名单或门限。S2仍5/8，后续路线及未批准P1–P5不变。

项目负责人新增统一授权：剩余全部V0阶段显卡使用与代码验证，不再逐次请求确认。唯一记录reports/authorization-program-v0-local-verification-01.json；范围内自动派生有候选/预算/清理绑定的一次性子运行，子运行结束不使母授权失效。替代旧相关逐次确认/授权次数上限，旧过期收据不复活。合同、固定分母、资源硬限、独审及人工签署保留；诊断不默认升级为生产发布。先执行既定零推理compute归属诊断，再根据真实证据修复和验证。

统一授权工程接线：tools/v0_verification_authority生成有限子运行，tools/v0_s2_automatic_verification可从母授权自动派生full-v0-auto-NN（保持完整离线门禁、固定预算、分母和资源/清理义务），完整checkpoint共享admission锁防跨slot并发。子终态不使母授权过期，历史slot与失败不重置。

零推理诊断02完成并清理：启动前27后台GPU PID，启动后仅新增本轮Comfy；NVIDIA独立原生XML快照报告27个C+G客户端。现有默认owner-PID排他检查会拒绝该桌面常态，且C+G标签不能证明高负载或显存不足；下一技术工作为准入策略语义复核，尚未放宽产品规则。S2仍5/8，不因诊断成功增加验收通过数。无需再为本范围GPU/验证向人类索要逐次授权。

本批离线收口：候选c0bc6b7，offline34的503项测试/5检查及封存通过；隔离审查Fatal0/Major0，诊断02与NVIDIA类型快照清理已复算。母授权ACTIVE，无逐次GPU/代码验证授权阻塞；技术待办为桌面共享GPU准入语义纠偏，S2产品真实验收仍NO_GO且5/8。人工体验/发布签署未被替代。

S2 WDDM纠偏（packet1.0.37）：实际原生driver_model=WDDM时容量准入与控制归属分离，原XML/CSV/工具hash留证且独立复算，owned/unowned不混淆；TCC与缺证明严格拒绝。Numeric gates、模型控制、杀进程归属、固定矩阵不变。独立代码审查Fatal0/Major0，41定向测试通过；最终集中离线与完整真实矩阵仍须完成。母授权自动派生full-v0-auto-NN，无逐次GPU/代码确认。

full-v0-auto-01终态NO_GO：WDDM生产路径已跑通三类正常视频，解码+全部文件安全通过；VFR首帧观察项505字符超过既有400门限，公开14/15。原响应/归档/清理均保留。修复补齐请求grammar原有数组item.maxLength400/100并简短提示，不改parser、数值资源/性能、模型参数或重试预算。48项定向与隔离审查通过；offline36与完整fresh full-v0-auto-02待执行，不缩小分母。


## 2026-11-06｜S2 抵达人工体验门槛

唯一坐标已更新为V0-S2/WP-S2-06/WAIT_HUMAN，S2为7/8。产品候选719c74559393a6489b2f630a1e0d3bc3303eb655；offline44的541测试/5检查通过，full-v0-auto-08同一新鲜运行累计9/9，public15/browser9/cancel2/fault4/cumulative5/warm20闭合，五次97078文件/15.81GB依赖封存与默认/热环境清理通过。隔离Stage独审Fatal0/Major0/Minor0，原始帧来源/时间线和既有FFmpeg结构对照已复算；未重新解码像素、未执行第六次全树重哈希及人工/质量范围边界明确保留。

实测热图P95=9.422秒、四帧视频P95=24.5秒；GPU峰21470MiB，最低RAM7443MiB。完整证据、独审、实际采纳/取消后/离线人工导出及人工材料位于reports/v0-s2/full-v0-auto-08/。这是机器与独审通过，不是人工体验签署或版本发布；结构样本不替代S3质量集，中文本次为空不伪装翻译。

项目负责人剩余V0显卡/代码验证母授权仍ACTIVE，无需逐次GPU确认；full08子授权已在终态过期。此处停止只因人工体验必须由人类确认。人工签署后立即保存签署并提交/推送Git；当前仅本地提交、不提前推送、不跨入S3业务实现。S3仍0/6，后续R1/R2及V2/V3路线不变。旧失败、过期授权及上文历史准备状态不复活，也不与full08拼接。


## 2026-11-08 已批准：最小图视频统一验收切片

用户批准docs/27：在R1提前实施U1后端视频、U2统一页面/启动器、U3真实组合与独审，再请求统一核签。复用现有React/FastAPI和既有OpenAPI；必要取消属于R2提前子集。完整R1/R2义务及所有版本分母不变，旧S2仍7/8未人工签署。当前状态与证据仅以plans/execution-control.json为准；11段人工留样保持NOT_RUN。Comfy界面不再是本次人类必须使用的验收入口。

## 2026-11-09｜统一授权与三轮真实语义复验

AUTH-PROGRAM-V1-LOCAL-02已明确批准，替代重叠范围逐候选GPU/代码确认并覆盖RUNTIME-01；母授权不随子终态过期。来源与预算见docs/28及request/approval，当前预算由外部SQLite执行账本和plans/execution-control.json导航。

本Stage已使用新母授权的1次集中验收+2次实际修正复验：live05/06/07各3模型动作，共9动作/178秒，均完整清理。最新d9759de真实图片/视频链路可运行，但视频背景位移仍被误判，独审9/10、Fatal0/Major1；当前不是人工核签入口。原始失败、修复后的统计单位及局部oracle纠偏分别保留。

R1本Stage有效完整槽3/3已用完，母授权仍ACTIVE，不能借总512模型动作剩余或旧grant启动live08。下一步先做技术路线复盘，不再仅改提示反复重跑；见reports/unified-media/temporal-route-reassessment-01.md。必要新增完整运行需预算增量裁决，不重新申请GPU基本能力、不降低固定分母或质量阈值。本节不是新路线实施/额度批准，也不改V0–V3范围。

## 2026-11-09｜可视残差输入离线候选

按“继续到人工验收”推进既有授权内离线工作，封存96e77ea：完整F源帧加明确标为派生的D相邻absRGB差异图，单PNG≤768和一次Provider不变。124项回归、最终34项定向、输入独审158与权限独审28通过；这是离线准备，不是新视频质量通过。

AUTH-BUDGET-V1-R1-RESIDUAL-01请求仅为该候选新增一次live08，原R1上限3→4、单轮8动作/1800秒、总512/8轮/24h不变；尚无批准文件或live08。执行器已实现默认拒绝、哈希/候选绑定和一次终态过期，批准前不执行真实运行。当前坐标仍以execution-control为准；本节不改变版本路线、验收分母或人工签署要求。

## 2026-11-09｜COMPLETE03执行与资源等待

用户明确批准剩余V1完整请求，已落approval且执行器/全局账本通过133组合回归与独审。原阶段次数硬上限已取消，旧消耗9动作/3完整轮保留；单run仍有限。live08已自动执行，无需旧增量grant，但Provider.acquire内部容量guard拒绝：GPUfree18839<19047，0模型/0有效完整槽，原生与API/browser/temp完整清理。18次有限资源等待仍未满足，本阻塞是WAIT_RESOURCE而非权限或全局预算。

已请求资源协调，不结束其他项目进程、不降低冻结阈值；资源满足后自动派生live09继续。S3文档准备已更新preparation-02，未激活/实现或跳过人签。当前状态以execution-control为准，不将历史语义失败或离线残差图当新候选通过。

后续有限资源检查再取12快照，累计30次均低于19047MiB，末次free12641MiB；当前需外部资源释放而非新增授权。COMPLETE03累计账本为9/1024动作、3/24有效完整轮、394/172800秒生产运行，全部子记录终态。资源可用后自动新建live09；本记录不在后台无限轮询。

## 2026-11-09｜GPU释放后的推进与新图像注册路线

live09资源波动拒绝；随后ready free19748，live10完整执行3模型/53秒并清理，真实语义仍9/10 NO_GO。新候选d3b4ddde保留F+D和一次Provider，新增通用有界灰度图像注册元数据，134回归＋23独立整数oracle及隔离源码审查通过；不预填样本运动答案、不将计算偏移当相机运动、不改raw或固定分母。

live11在lease前因free1329<19047拒绝，0模型/0有效完整槽；后续60次有限资源接力检查均未达标，末次free1133，未创建live12。全部本轮子记录和服务已清理，源候选已封存等待下一约2分钟GPU窗口直接验证，不再研发/重复授权。只读审查原native直接子进程无遗留。全局累计12动作/4有效完整轮/1102秒，COMPLETE03不因子终态过期；当前WAIT_RESOURCE，不是WAIT_AUTH/WAIT_BUDGET。

补充只读API声明盘点见reports/v1-completion-source-inventory-2026-11-09/；正式38操作包含后续版本，不能以8个literal匹配计算V1完成率或从route存在判功能通过。此为下一阶段文档准备，不进入未满足人工前置的业务实现。


## 2026-11-09｜自行资源回收授权与live12语义纠偏

用户明确本机可持续使用并授权自行显存释放。首次有限定位GPU已free21306MiB，无需额外停止进程；live12真实3模型动作/56秒/3lease释放和清理完成。独审仍9/10、Major1 UM04：模型读到了位移仍断言网格与红框相对位置不变、猜光照/压缩。本轮不是资源或权限阻塞，历史raw与失败完整保留。

新离线纠偏对所有实际源帧补充通用R-G/G-B/B-R对立色注册，与灰度同窗口/搜索/alias披露；不识别样本名称，不将色分量当物体答案。136项组合回归通过，新增等灰度异色运动、随机移动背景+固定彩色区域及静止负例；独审和新鲜真实候选仍须完成。固定分母/Schema/模型/硬限/人工留样保持，未授权或实施P1–P5流程优化。


## 2026-11-09｜live13与视频system路由修复

live13在9d9cdad真实完成3模型/64秒并清理，独审NO_GO9/10、Fatal0/Major1；新增色分量量值与源帧SHA全精确，不代表模型能正确使用。停止注册特征堆叠路线，转一次系统指令路由纠偏：图片原system不变，视频system追加版本化专则并纳入模板与启动build指纹。137回归通过，独立输入审查与fresh live14仍须按原UM10完成；不改Schema/分母/硬限/旧raw或人工留样。授权与显存不构成阻塞，无需重新确认。


### 2026-11-10｜R1 1.0.4 C1/C2 实现与离线检查（非真实通过）

按已独审的内部所有权纠偏继续 WP-R1-U3：模型单次接收全部源帧，仅生成逐帧外观与双语外观汇总；程序独立保留像素和有限注册测量，由 AnalysisService 标记来源后组合。原始回答不重写，错误时序原话仍失败，V0-A12/Q01 不豁免。单图路径与公共 Schema、固定验收分母及资源阈值均未变。

C1 初审发现 CPU 组合失败会清空已收到 raw，修复为保留原话并发布失败结果而不发布 parsed_spec；隔离复审 Fatal0/Major0/Minor0。集中后端152项、前端9项、类型/构建/治理自测通过，原始命令记录在 reports/unified-media/owner-split-c1-c2-offline-04/。这些是离线检查，不证明真实视频语义。

C2 读取哈希固定的1.0.4完整九样本清单，保留旧四样本前缀；七个真实负例检查HTTP、稳定码、媒体/临时文件/上传句柄清理及零模型调用；真实排队/准备/推理取消不得用CPU夹具代替。公开 AnalyzeRequest 与 ModelRun.config_sha256 从原请求独立重算。C2脚本及可选单源真实公开owner预检仍需独审，然后封存候选运行。上轮live14的7PASS/1FAIL/2BLOCKED与全部失败原证据保持，不以新离线结果补成通过。11段人工留样仍不送模型。当前推进不缺人批GPU或候选权限，下一人类门槛仍是统一前端实际体验签署。


### 2026-11-10｜统一图视频切片到达实际人工体验门槛

候选621b1bf386db71bfe08ca2f533fa8ec396b0504b：新鲜live15完整UM10/10，隔离独审Fatal0/Major0，原raw/4源帧/程序归因/配置/三取消/七拒绝/清理逐值复算。3模型/72秒，GPU峰22146MiB，RAM最低9333MiB，自有模型/API/浏览器及私有目录均退出清理；无须再批GPU、候选或代码。补齐共享视频内核与授权后的212CPU实际通过，其晚于live15的顺序偏离已保留并由独审判为非阻断。9前端、类型、构建和治理在前已过。

唯一当前坐标转R1/WP-R1-U3/WAIT_HUMAN，提前切片3/3机器与独审完成，人签仍空；完整R1仍0/4、S2仍7/8。请通过根目录人工验收指南.html使用LVW.exe打开统一页面，按human-signoff-request-live15.json体验/记录/实际签署。该签署不补签旧S2，不批准完整R1/V1或生产发布；11段留样未被开发模型调用。实际签署后立即保存与普通Git推送，再按已批准路线继续后续工作，不另要执行次数或显卡许可。


## 2026-11-11批准的V1范围与角色修订

当前产品WAIT_HUMAN保持；另设V1-D0离线设计准备线。V1正式范围增加M1三包；R1/M1/R2最终分别4/3/4子项，未实现仍记0。 权威执行索引见[新版V1计划](docs/30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](docs/32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。


### 设计1.1纠偏（2026-11-11）

独审原F1/11Major/10Minor保留，架构owner给出集中裁决待复核：旧generic batch/Scene/FrameRef兼容，新shot-batches/provenance/immutable plan和typed evidence有完整载体。父预算450*n+90(max5490)，正式轮cap72/21600且预留180秒清理，旧硬资源门限及29项不降；固定样本设计47镜头/18质量可复算但实际标签hash未取得。D0设计探针22通过仅结构/内存SQL，不能宣称产品Gate0。原工具漏洞b621297已在1.0布局独立复验关闭，新1.1还需实现者重新冻结校验器。


## 2026-11-11｜D0离线准备已收口，产品人工门槛仍保留

当前进度读取execution-control：V1-D0准备2/2，候选eea5663的独审233通过、Fatal0/Major0，Codex接纳非阻断Minor；结论见[裁决](reports/v1-redesign/d0-acceptance/decision.md)。docs30–32和D0 packet的审前状态为已封存设计快照，最新审查与收口状态以本裁决及唯一坐标为准；不修改旧候选以伪造已审核状态。该准备收口不激活产品Gate0，不完成R1/M1，也不冻结实际47镜头样本。

产品下一动作仍为621b1bf统一图视频切片的实际人工体验签署，入口见[人工指南](人工验收指南.html)，具体清单见[请求](reports/unified-media/human-signoff-request-live15.json)。不是缺GPU/代码/候选权限。人工签署后立即按AGENTS16提交并普通推送，再按S2/S3/R1/M1/R2的既有依赖继续；旧S2和完整V1/发布不能被该切片签署代替。


## 2026-11-11｜统一切片实际人工确认已记录

用户确认当前前端与基本视频反推OK，并明确要求作为统一切片人签落盘与普通推送。见[签署](reports/unified-media/human-signoff-live15.json)及[范围验收](reports/unified-media/accepted-slice-live15.json)。该签署候选621b1bf，仅统一切片，不回填历史S2或批准完整V1/发布；下一步核对S2/S3依赖与复用范围，再进入有准入证据的Stage。唯一坐标已移除该切片WAIT_HUMAN。


## 2026-11-11｜下一前置已核实：仅待V1依赖范围决策

统一切片人签与普通推送已完成。独审c810dea核实旧S2未签仍阻塞S3→R1→M1→R2。Codex不把旧S2改成8/8，提出[CHANGE-V1-S2-HANDOFF-01](reports/v1-next-stage-readiness/change-v1-s2-handoff-01.request.json)，仅申请V1开发衔接条件改绑，保留旧S2状态、S3十二项及所有质量/资源门限。当前WAIT_AUTH只指产品范围决策，不是重复GPU/代码许可；详见[裁决](reports/v1-next-stage-readiness/codex-decision-01.md)。尚未批准提案，不激活新产品Stage。


## 2026-11-11｜V1专用S2衔接已批准

用户批准CHANGE-V1-S2-HANDOFF-01并要求继续goal。批准见[记录](reports/v1-next-stage-readiness/change-v1-s2-handoff-01.approval.json)，应用见[决定](reports/v1-next-stage-readiness/change-v1-s2-handoff-01.approved-decision.json)。已解除该范围WAIT_AUTH；旧S2仍7/8，当前统一切片人签不改。下一步S3前置工具与有界素材盘点，再补齐独立质量集/标注、包装/回滚合同、精确命令和有限预算，冻结实际产品Gate0。

## 2026-11-12｜V2-D0目标与设计准备入口

本轮新增未来V2设计线，当前stage/target/WAIT_BUDGET与原outline计数不改。读取[33目标](docs/33_V2_PRODUCT_REBASELINE.md)、[34架构与文件操作协议](docs/34_V2_LIBRARY_ARCHITECTURE.md)、[35执行验收](docs/35_V2_LIBRARY_EXECUTION_AND_ACCEPTANCE.md)及[候选激活状态](plans/candidates/v2-library/activation.json)。R3-L1/L2、R4-L3/L4纳入原阶段，追加18项候选用例形成56/65，不把设计包或旧30/38门禁当新V2通过。

本章早期表格21/30/39与ADR-12后29/38/47都是历史分母快照；当前生效V1/V2/V3本机/累计计划为28/37/48，另由plans和execution-control表示在途状态。V2-D0文档只证明设计准备，不完成R3/R4产品子项；需最终V1复用审计、独审、pilot、具体文件授权和StageGate0后才可业务实施。

## 2026-11-15｜执行索引增量

用户已批准[ADR-16](docs/adr/ADR-16-DELIVERY-FLOW.md)与[docs36执行修订](docs/36_DELIVERY_WORKFLOW_REBASELINE.md)。O1/O2/O6立即作用于新候选的执行规则，O3最小拆分、O4依赖审计及O5有限pilot逐包准入；本节覆盖此前把全部优化一概写成未批准的表述，但不追溯批准docs25的安装树校验次数或性能样本缩减方案。正式R1/M1/R2退出顺序、Stage完成数、189组件及29产品最终分母、真实质量/资源/授权/人签不变。实际开发前置按plans/v1-workpack-development-map.json逐项Gate0验证，不以路线表直接启动产品运行。当前优化组件packet的精确命令/候选/guard/预算仍待root封存ACK。

## R1持久化离线编码增量索引

[docs37](docs/37_R1_PERSISTENCE_SLICE.md)与[冻结包](reports/r1-persistence/packet-01/00-coordinate.md)细化已批准Workpack级准入；不改本章完整V0–V3路线或正式Stage依赖。当前进度/候选仍读取execution-control，内部编码通过不等于产品验收。


## 2026-12-03批准的全路线重基线：可移植性统一延至V3

前文2026-11-06表格及S3-P1/P2、R2便携包等章节是当时冻结设计快照；按用户批准的CHANGE-PORTABILITY-TO-V3-01/ADR-28，当前计划采用版本化覆盖层，不改写旧签署、旧失败、Stage Packet或验收收据。

- **V0-S3仍为6子项、0/6**：当前本机依赖清单/Agent指引、固定质量集Q16和50个预览引用、候选/模型/样本/预算绑定、按 ADR-30 验证 LVW 自身 loopback connector 与共享 Comfy 非干预、十二项累计集中验收、独立审查/必要人签。V0-A01–A12不删；A06不再要求 ComfyUI 进程树级断网/外联尝试观测，也不宣称整机离线。跨目录安装/包回滚移到V3。运行时资源失败仍 fail-stop；门槛与授权按现行版本化事件执行。
- **R0仍1/2**：本机依赖清单和Agent指引是辅助准备材料；待完成的是Comfy provider-smoke绑定和Q01（12图+6片），不是第二台机器或发行依赖审计。
- **R1→V1-M1→R2**：顺序不变。V1实现按当前本机Comfy路线完成SQLite、修订、真实多镜头PTS/人物/场景/动作、取消/编辑/导出与CLI；A11跨目录恢复移至V3，X02/X03项目导入导出及本机备份恢复保留。V1本机门禁28项。
- **V2 R3/R4**：资产检索、配方、命名/原片保护、文件操作/撤销、MCP、批量与DB/操作恢复在当前本机完成，累计37项；不包含发行包和跨配置安装迁移。
- **V3 R5a/R5b/R5c**：保留真实Navia/Narralens/Comfy交接；R5c新增R31、PORT01并接纳A11，执行依赖来源/许可、受支持配置部署、跨目录恢复、升级回滚和E2E，累计48项。可用同一物理主机隔离配置；不宣称任意平台兼容。

### 当前验收映射勘误（不增加分母）

R08 的当前本机持久化/引用工件责任由 A06、X02、X03覆盖；一致性快照恢复（含WAL状态和引用/revision/hash复核）明确放在X03。A11已迁至V3/R31，不再作为V1 R08映射。V1仍28项、V3仍48项；这是既有V1本机恢复义务的映射明确化，不改变质量阈值或阶段状态。

本轮计划不启动V3、不切换当前execution stage坐标。依据 ADR-30 和 `CHANGE-A06-SHARED-COMFY-01`，S3-P4 当前不再以 ComfyUI 进程树级离线执行器为准入前置；仍需完成 LVW connector 边界、共享队列不干预、候选/模型/样本/预算绑定、A13 有限运行机制及集中 Gate0 复核。当前 S3=0/6，质量集16、预览50、V0分母12及其余冻结门槛不变。

## 2026-12-04｜个人视频反推MVP优先（历史优先级，2026-12-05已被正式路线恢复取代）

用户批准[ADR-29](docs/adr/ADR-29-PERSONAL-VIDEO-MVP-PLAN.md)。以下记录当时的 MVP 优先级，不再是最新当前交付顺序。2026-12-05 用户恢复正式 V0→V1 依赖路线，详见[路线恢复事件](reports/formal-route-resumption-2026-12-05/coordinate-event.json)；该事件保留 R0=1/2、S3=0/6、20/59，不回写旧失败或合同。

- 当时的交付轨道为 `PERSONAL-VIDEO-MVP`，具体包见 `plans/personal-video-mvp-roadmap.json`；这是保留的历史优先级决策，不覆盖 2026-12-05 恢复的正式路线。
- 为个人MVP暂停新增通用Harness、外部watchdog、进程级离线执行器、父级attestation、ACK平台和无产品价值的重复准备包。复用既有运行入口、检查与有效证据，不围绕工具本身继续建工具。
- Q01（12图+6视频）、Q16、50项预览与S3六子项仍是正式V0.2/完整版本义务，不是个人MVP的前置。它们未完成时，正式V0.2/V1/发布仍不得宣称完成；此MVP交付不更改任何固定分母。
- 当时的机器坐标保持V0-S3，`R0=1/2`、`S3=0/6`，完整正式大纲为20/59；该历史记录不增加正式阶段完成数，不覆盖历史失败/签署/收据。
- 本轮仅完成计划文件调整，没有启动模型、GPU、ComfyUI服务、浏览器、下载或真实媒体操作。后续MVP实现仍按当前有效母授权/有限子收据、loopback、清理及资源门槛执行。

### MVP历史停止/升级规则（仅适用于 ADR-29 计划）

只在功能直接阻断MVP出门条件或触及媒体安全、人工稿、取消、清理时修复。样本扩容、模型比较、全面故障矩阵和正式发行证明移到完整版本路线。发现阻断后一次集中列出；不把每个缺陷拆成新的治理工具、独立Harness或一轮重复全量验收。

## 2026-12-05｜恢复正式 V0→V1 路线

用户当前 goal 明确恢复冻结的正式依赖路线。本节的 M V P 优先级不再覆盖当前路线；先完成 R0/Q01 与 V0-S3 Gate0/阶段义务，再按 execution-control 与冻结依赖推进 R1→V1-M1→R2。个人 MVP 的历史批准、体验证据和范围限制继续保留，但不能替代正式阶段或成为本轮暂停正式路线的理由。

---

<!-- source: docs/25_PLAN_OPTIMIZATION_PROPOSAL.md -->

# 25｜任务颗粒度与提速提案（待批准）

日期：2026-11-05。状态：PROPOSED / NOT_ACTIVE。本章仅供项目负责人选择，不修改现行 Stage Packet、合同、授权范围、验收分母、门限或执行器。用户已批准的补充真实运行仍保持未消耗、等待计划审阅；不是本章的批准。

## 反思与证据

产品 Stage 拆分为 S1 图片、S2 视频与资源、S3 质量与包装总体合理。问题在执行颗粒度：过多技术补丁、验收工具和授权传输变更形成反复“封存→全回归→等待批准”的微循环，而产品主链迟迟未跑完。架构/门禁负责人此前代实现验收器，新增工具本身的兼容和证据约束也成为关键路径成本。

截至本次审计，S2 有25份离线checkpoint收据，22次离线通过、3次NO_GO；四个完整真实运行均NO_GO，整体九项从未完整闭合。最近一次只完成真实图片分析和四次公开提交，A03因把整个Provider日志比较相等而误判；清理又错误要求尚未启动的第二采样器。两处已修复且checkpoint25通过461测试，但没有因此得到S2真实PASS。

最近一次绑定覆盖97,078个安装文件、约15.81GB，启动前做了两份完整快照，其中后一份约872秒；模型单图调用约28.65秒。这里说明验证成本已明显高于已执行的产品功能时间，不据此推算完整运行总工期。旧失败还包括绑定错误/时间预算、junction身份判定、GPU准入。当前没有充分证据表明放宽极端产品场景是解决这些失败的主要方法。

## 提案与精确影响

| ID / 建议 | 变更内容 | 收益与风险 | 待批准后需做的事 |
|---|---|---|---|
| P1 / 建议批准 | 保留Stage和原WP编号；把同owner的小修复并入三个连续批次：产品路径、验收器/环境、交付收口；集中列完整纠偏包后再改，不每个工具独立人工交接 | 减少微循环和上下文成本；实现/独审仍隔离，跨Stage/公共合同/预算边界照常停 | 更新批次调度和WP内循环说明；单批定向测试，必要时Stage集中一次全回归；无产品门限变化 |
| P2 / 建议批准设计与离线验证 | 按变更影响区分“产品/执行字节”与“只改导航/坐标/终态摘要”；后者只校验受影响治理/清单，不重跑全产品测试；产品候选与文档提交SHA分别记录 | 避免坐标修复触发461项重复；若误分类可能漏测，必须fail-closed，真实候选/合同/工具/模型/样本变化绝不能归为文档 | 冻结文件分类与证据复用规则，测试非法分类负例；当前Harness并未实现该策略，不能倒推旧证据有效 |
| P3 / 建议先验证再决定 | 完整安装树校验从最多5次改为“campaign开始与结束2次完整快照”；各进程启动仍校验实际exe/DLL/模型/配置及原根身份，阶段边界检查受保护集合；发现变化立即废弃本次 | 可显著降低I/O，但仅靠mtime不安全，动态模块/DLL覆盖遗漏会削弱同源保证 | 先定义全部传递加载集合、只读/写入监测、重定向/替换攻击负例和授权变更；若不能保证同源，保留原完整校验。不能直接删掉三次检查 |
| P4 / 可选门限调整，非首选 | S2热测试由10图+10视频改为3图+3视频，逐次仍≤180/300秒，明确只报3次最大值/工程冒烟；真正10+10 nearest-rank P95仍在S3、V0.2和V1出门前完成 | 更快抵达V0.1人工体验；降低S2性能置信度，不能拿3次声称正式P95已达标 | 新ADR、A09版本化方法和S2/S3分工、更新合同引用/验收器/packet/授权；保留A09 ID但明确新语义。未批准之前10+10不变；不得悄悄缩分母 |
| P5 / 可选预算调整 | 原母授权已含每Stage1次完整+1次修正完整，不重复建设；建议额外预先列明少量代表性真链路的子运行次数/成本，并将技术性接入修复纳入明确的有限预算 | 降低重复授权交接；会增加可自动消耗的本机GPU时间，需用户接受 | 明确每类动作/总耗时/重试次数、候选变化与自动过期；不追溯增加已耗尽S2预算。当前补充只批准1完整/0额外重试，仍按原范围 |

P3 是供应链/同源验证策略变更，不能仅为快而采纳未证明的缓存。P4 是实际验收方法改变，即便用户表达“必要时可适当放松”，也应先批准这份具体差异再实施；不能用笼统意向解释为已降低门限。原“真实候选不能跨运行拼接”继续有效，P2不允许拿旧模型成功结果凑新候选。

## 不建议放宽的内容

- 人工稿不丢失、raw/建议/人工版本隔离、显式采纳、取消晚到不发布。
- 文件越界/执行、未知进程误杀、私有媒体/凭据、外联、授权边界与完整清理。
- 原始失败、固定样本身份、真实生产入口、关键幻觉和独立审查真实性。
- GPU<23552 MiB、可用RAM≥2048 MiB、OOM=0，以及未知资源不继续派发。当前实测已达到这些值，没有证据支持提高硬限。
- 取消反馈/实际释放硬限暂不放宽；最近失败没有证明它们不合理。若后续有真实超时，先定位控制开销而非直接把GPU仍在运行记成已释放。

## 推荐批准组合与下一人工门限

建议先批准 P1+P2（实现分批提交，合并为一次离线验证），P3仅批准设计/离线验证，暂不采用P4；P5的额外代表性运行预算留到后续Stage冻结时具体批准。这样不改产品范围或核心安全要求，先解决已证实的重复验证成本。若项目负责人更看重尽快试用视频，可单独批准P4的性能后移，但下一正式结论必须披露方法已变，不能沿用旧A09的P95声明。

批准后先给出新packet/变更差异、受影响测试和最终候选，不额外开一条“优化平台”建设线。优化若会推迟S2收口，优先按当前已批准的一次真实运行完成S2，只将优化用于后续Stage。P3不能成为抵达下个人工验收的新前置工程。

下一人工验收仍是S2/V0.1视频与人工工作流；S3的完整质量/增量包不反向阻塞该人工门限。人工体验不能代替当前九项机器证据和独审；可以提前提供明确标记的预览，但预览不计Stage验收。

## 批准与恢复的边界

请项目负责人明确选择“按现行门禁恢复”或批准上述具体P项（可分开选择）。未选择的P项保持PROPOSED。已有AUTH-REQUEST-V1-S2-ORACLE-CORRECTION-01无需重复批准同一范围；计划/优化审阅后解除用户hold即可。若选择项导致该请求禁止的产品/合同/预算变化，必须给出替代授权差异，由用户一并批准，不能静默套用旧运行授权。

本次交付只包括文档、坐标、批准登记及报告规则固化；没有实施P1–P5、没有改产品代码或真实运行。

## P6｜GPU准入语义纠偏（已批准；P1–P5仍待批准）

这项是修正实施假设，不是放宽PRD的23GiB运行硬限。删除固定“已用<=4GiB”与异步读数差<=128MiB的误拦截，改为同设备合法读数的保守free/模型预算；处理本机425MiB未归类差额，贯穿冷基线/取消/卸载证据，避免仅改外层。已有历史原始证据的只读回放支持当前19619MiB free进入受监控尝试；仍不足以签署完整视频/性能。

具体公式、profile、修改触点、边界/负例与可一并批准的一次准入/原未使用完整槽恢复见 `reports/v0-s2/change-request-gpu-admission-01.json`，原始复算见 `reports/v0-s2/gpu-policy-reassessment-01/receipt.json`。项目负责人随后明确批准具体纠偏与有限复验，依据批准决定实施；不复活旧scope，不要求用户按错误4GiB继续清理。实现绑定实际已有ctx2048/predict768，不提高原请求或误称设计4096为实测。

## 2026-11-15｜本次批准与旧提案的区别

用户已批准[ADR-16](docs/adr/ADR-16-DELIVERY-FLOW.md)与[docs36执行修订](docs/36_DELIVERY_WORKFLOW_REBASELINE.md)。O1/O2/O6立即作用于新候选的执行规则，O3最小拆分、O4依赖审计及O5有限pilot逐包准入；本节覆盖此前把全部优化一概写成未批准的表述，但不追溯批准docs25的安装树校验次数或性能样本缩减方案。正式R1/M1/R2退出顺序、Stage完成数、189组件及29产品最终分母、真实质量/资源/授权/人签不变。实际开发前置按plans/v1-workpack-development-map.json逐项Gate0验证，不以路线表直接启动产品运行。当前优化组件packet的精确命令/候选/guard/预算仍待root封存ACK。

---

<!-- source: docs/26_MANUAL_ACCEPTANCE_GUIDE.md -->

# 26｜统一图文与视频人工体验指南

更新：2026-11-08。当前路线为已批准docs/27的R1最小统一前端切片；机器、独审、人工状态与候选以plans/execution-control.json为唯一坐标。本指南不将旧S2机器证据转签为新路径，也不宣布完整R1/R2或V1通过。

## 一次启动，一页体验

1. 双击根目录LVW.exe或桌面“LVW提示词工作台”，点击“打开图文视频工作台”。保留服务窗口；以窗口显示的18765–18775地址为准。
2. 在“本地后端服务”查看API/Ollama/模型状态，点击“启动模型服务”，等待“启动中…”结束且分析按钮可用。服务启动、重置、关闭期间不允许发起新分析，人工稿仍可编辑和导出。既有模型为gemma4:26b；缺权重只报告，不自动下载。外部Ollama不能由本页强制结束。
3. 选择图片或视频，上传后看真实预览。图片支持JPEG/PNG/WebP，≤20MiB、4000万像素；视频支持MP4/MOV，≤256MiB、60秒、源单帧8294400像素。
4. 在人工稿先写一句文字，再分析。机器建议出现后旧稿应保留。视频默认取4个不同时间点，展示源PTS/时间基/哈希；极短片允许不足4帧并明确说明。当前不提供后端帧缩略图。
5. 看原始响应与事实/推断/未知、中英文、动作/运镜。显式点击“采纳到人工稿”，确认替换，再编辑、复制、导出TXT与JSON。切换图片/视频不应清空旧稿。
6. 新分析期间点击取消，等待任务终态和资源released。失败、取消、未采纳的新结果不应覆盖稿。资源unknown时不能把请求中止当作显存释放。
7. 关闭本页拥有的模型服务，继续编辑并导出。完成后先另存稿，再Ctrl+C结束本轮FastAPI服务。

## 验收记录与门槛

[人工验收指南HTML](人工验收指南.html)提供同候选记录、问题备注与JSON下载；点击复选框或下载文件不会提交正式签署。必要体验包括：统一启动、图片分析、视频分析与实际采样信息、显式采纳保护人工稿、编辑复制导出、取消不覆盖、模型关闭后仍可手工导出。

[验收报告](验收报告与盲测视频.html)区分本轮真实结果、CPU夹具与历史S2。11段人工留样的预期与视频哈希保持冻结，未由本轮模型运行；请自行选择素材体验并保存导出，不要求重复自动边界/回归检查。辅助留样不替代S3独立质量集。

人工核签前必须具备本切片冻结UM-01至UM-10、真实公开入口证据、清理证明和独立Fatal0/Major0。若机器仍阻塞或独审未通过，页面应明确显示“尚不可签署”，不能以旧记录顶替。

## 当前范围

该切片只交付最小图片/短视频统一页与必要任务取消。工作稿只保存在当前页面会话，刷新或退出前导出。四帧采样不保证覆盖所有镜头，不听取音频；模型可能漏检、拒答或误判，不能承诺内容质量全绿。

完整SQLite修订、资产库、批量、长视频切镜、ASR、MCP、正式便携包及S3/V1累计质量门禁均不在本次签署中。旧S2人工签署仍未发生。最终产品发布另行授权。

人工确认后保存签署记录，立即提交并推送对应阶段；未签署时只保留本地候选和真实证据。

---

<!-- source: docs/27_UNIFIED_MEDIA_FRONTEND_PROPOSAL.md -->

# 27｜图文与视频统一前端：最小可验收切片提案

状态：APPROVED。日期：2026-11-08。用户反馈：ComfyUI不熟悉，所给视频工作流缺少可见视频输入和结果展示，希望后续统一从前端验收。本文是现有R1/R2能力的提前切片提案，不激活新Stage，不修改S2历史证据和固定分母。

## 已核实的入口问题

- `lvw/backend/app/main.py`的capabilities明确只支持image；MediaStore只用Pillow处理JPEG/PNG/WebP；AnalysisService只调用单图Provider；React调用uploadImage，只有图片预览。因此不能仅改accept后缀或增加视频页签就声称视频接入。
- `video_reverse_prompt_v0.ui.json`仅包含LVWVideoPromptOwner。原生节点只有video_reference字符串、分析配置和raw/suggestion/metadata输出；输入文件选择、抽帧显示、raw/建议、人工编辑/导出由web/video_controls.js通过addDOMWidget动态注入，没有独立的视频输入和结果展示节点。
- 当前源码具有这些控件，并不证明用户实际Comfy会话已加载扩展。现场缺控件可能与扩展加载/版本/入口有关，未运行现场诊断，不能凭仓库判定唯一根因。应视为验收入口不可靠，不能归咎用户不熟悉节点操作。
- 既有完整OpenAPI已定义image/video MediaRef、jobs/analyze、job查询、model-runs与jobs/{id}/cancel。最小实现优先覆盖这些既有合同；不要新增废弃临时API。

## 推荐路线决议（已批准）

把既有R1的受控视频/人工媒体入口，以及R2中该入口必需的最小任务取消子集提前为一个统一前端交付批次。批准后先冻结该批次执行包，再实现、集中验证、独审，最后请人类在统一页面验收。保留当前S2 7/8及旧机器/独审事实；不要求用户为了“过门”先学习Comfy。不伪造S2人工签署，不宣称整个R1/R2或完整V1完成。

目标验收界面只有现有React + TypeScript + Vite / FastAPI平台。浏览器同源访问FastAPI，FastAPI经受控媒体/任务owner调用本机Ollama与CPU解码工具。视频验收无需启动Comfy、导入JSON或连接节点。Comfy原生工作流继续作为V0适配入口和兼容回归对象，V3薄集成计划保留。

不把FastAPI简单代理到Comfy当作V1独立前端完成；也不把Comfy节点图嵌入iframe或新增第二个临时HTML产品前端。

## 冻结的最小用户路径草案

1. 双击同一桌面图标，打开现有同一个前端地址。
2. 选择图片或视频，拖入/选择本地文件；显示真实原图或可播放的视频预览和大小/时长/格式检查。切换输入不清空已有人工稿。
3. 统一选择模式、内容预设和附加要求；图片单帧分析，视频沿用默认四个不同时间点的有界抽帧。显示实际帧数、时间、采样局限和进度，不将连续运动推断冒充全视频观察。
4. 在同一页展示raw、观察/推断/未知、机器建议、中文/英文/图像Prompt/视频Prompt/标签/负向字段，缺失和拒答如实显示；不能把英文复制成中文或把末帧描述假称全片总结。
5. 显式采纳，已有人工稿则确认替换；编辑、复制、TXT/JSON导出共享同一逻辑。结果只在当前任务/候选/采纳动作匹配时进入人工稿。
6. 同一页面查看服务状态、启动/重置/关闭本轮拥有的Ollama、取消当前视频任务。取消晚到和失败不覆盖稿；不能把关闭HTTP或浏览器Abort当成GPU已释放。

本批可先展示生产抽帧的实际时间与SHA元数据。完整OpenAPI当前没有帧缩略图取回路由；若要显示后端实际取帧图片，必须另列受控读取合同并批准，不能用浏览器另抽帧冒充生产实际帧。不为漂亮的缩略图先扩大本批合同。

## 复用与实现责任

| 工作包 | 具体交付 | 主要范围 |
|---|---|---|
| U1 后端视频接入 | 流式有界上传、真实容器/时长/像素检测、原源SHA、受控FFmpeg/PyAV、实际PTS、视频ModelRun、错误映射、最小任务取消与释放 | lvw/backend/app/{media,service,provider,models,main,config}.py及相应测试；必要共享核目录须在packet中明确 |
| U2 前端统一体验 | 图片/视频选择与预览、真实状态/进度/取消、统一raw/建议/人工稿、四输出和导出、服务面板与启动入口统一 | lvw/frontend/src及dist、前端测试、launcher及使用文档 |
| U3 集中收口 | 图片回归、视频入口/失败/取消/导出组合、真实代表样本、独立审查与人工页面指南 | 候选绑定的收据、隔离浏览器测试、现有合同覆盖矩阵 |

S2的VideoDecoder、PTS算法、路径限制与释放/取消思想可以复用，但当前default_video_decoder依赖folder_paths，默认tensor_builder依赖torch；原生接口还使用PromptServer。必须抽离/适配与验证，不能直接把整个Comfy插件导入FastAPI或暗中引入Comfy/PyTorch运行依赖。先复用审计，再决定共享核最小抽取范围，不顺便重构全部V0。

本批不包含完整SQLite修订/迁移、资产库、批处理、长视频分镜、ASR、MCP或V2/V3集成。完整R1/R2累计义务保留；必须分别报告“切片可用”和“完整Stage/版本通过”。

## 验收清单草案与证据边界

- 图片正例及原有单图服务/预设/失败回归通过。
- 视频从真实浏览器上传公开入口、分析、查询、显式采纳到导出闭合；不直接调用内部函数代替E2E。
- 展示源视频哈希、实际取样时间、原始输出与结果绑定；时长/大小/像素/损坏/伪扩展在Provider前拒绝，人工稿保留。
- 准备/推理中的取消、迟到响应、重分析/切换文件、模型不可用和服务失败都不误改人工稿；实际释放和清理有证据。
- 同一桌面入口能打开统一平台，视频体验不依赖Comfy监听或节点注册。
- 旧S2九项、S3十二项、V1二十一项不减少。旧719c745…的Comfy证据只说明旧路径，不自动证明新FastAPI视频路径；新候选、定向测试、真实入口证据和独审必须新绑定。
- 已下载11段人工留样保持NOT_RUN，不自动用于开发或调优。自动验证先用既有非私有结构样本和开发用代表片段。人类仍用冻结留样核签，若反馈用于修复则将已暴露样本转开发集。

定向命令复用现有：`cd lvw && python3 -B -m pytest`；前端目录`npm run test`、`npm run typecheck`、`npm run build`。Stage packet须进一步冻结具体用例与组合E2E命令；未冻结之前不上实现。

## 为什么需要路线批准

当前冻结Stage是V0-S2，正在等待其Comfy路径人工签署。现行docs/23把完整独立视频入口安排在之后R1/R2，而AGENTS.md第10条要求“偏离范围/数据合同/硬门限需ADR与批准”。本提案会改变交付顺序和验收载体，不能静默套用旧S2 PASS或已签R1a。需要批准的是该路线与范围调整，不是再次询问已给出的本机GPU使用授权。

批准建议语：批准docs/27的最小图视频统一前端切片提前实施；保留S2历史证据与所有正式分母，不补签旧候选；冻结执行包后推进至统一页面的人工验收门槛，11段人工留样保持未运行。新增帧缩略图合同不在本次最小切片范围内。

---

<!-- source: docs/28_AUTHORIZATION_HISTORY_AND_CONSOLIDATION.md -->

# 28｜授权历史分类与统一母授权建议

日期：2026-11-09。性质：只读审计与待批准提案，不执行真实运行、不激活新权限、不修改产品门限。当前产品坐标仍以plans/execution-control.json为准。

## 核心结论

你已经多次授权本机GPU、现有本机服务、非私有样本与代码验证。近期缺的主要不是新的设备权限，而是R1对“纠错候选变化、完整运行次数、零推理启动失败”的持续授权规则。

我之前采用过细的单候选、单运行终态授权，且将提前实现的图视频前端放入R1后，未及时提出与V0长期授权一致的统一规则，造成同类本机操作反复打断。这是流程衔接需要改进；不是你没有说明愿意使用本机GPU。

但明确的一次性批准和预算仍有边界，不能事后将失败改为未执行、自动复活过期许可，或把V0授权擅自扩大为R1/V1。正确做法是这次一次性批准明确的新母授权，以后机器派生子收据。

## 历史按授权性质分类

| 类别 | 已有授权与代表记录 | 当前效力及边界 |
|---|---|---|
| 基础环境与仓库操作 | 初始同意有限启动/探测ComfyUI、Ollama；提供Git身份；允许生成非私有样本、使用testSource。见reports/v0-s0/authorization.json | 复用既有明确范围；Git身份不需重复询问。历史单次运行不能因原文件仍写GRANTED就重复执行 |
| 实现角色 | ClaudeCode额度不足后，允许Codex临时替代ClaudeCode/DSH至V0结束 | 属于实施分工，不等于新增外部付费API、模型供应商或密钥许可；独立审查和人工签署仍分离。新母授权拟明确将临时角色延长至V1 |
| V1本机母授权 | AUTH-PROGRAM-V1-LOCAL-01，覆盖R1a、S2/S3、R1/R2的本机服务/GPU/媒体/验证 | 文件ACTIVE；每Stage一次完整checkpoint+一次修正完整复验仍有限制，范围内子授权无需人批，超限/新冻结候选例外过去需另批 |
| V0持续验证授权 | AUTH-PROGRAM-V0-LOCAL-VERIFICATION-01：后续全部V0显卡使用和代码验证不再确认 | 文件ACTIVE；明确取代剩余V0仅因授权而设的旧运行次数限制；不覆盖V1-only/R1功能，不免除合同、独审、人工门槛 |
| 单候选/单次真实验收 | S0的WP24/29/46；S1的WP-S1-03-01至06及WP-S1-04-checkpoint；R1a的LIVE01/02/06/07/08等；S2 Supplemental/Resource Ready/Resume/Profile Lifecycle；当前SEMANTIC-01 | 对应候选、输入、成本与清理绑定，终态即结束；不是长期权限。部分其他编号是派生、拒绝或执行器记录，不能都算成你人工批准过 |
| 机器自动派生子授权 | S2 binding/decoder/fixtures/component/full-v0-auto等，以及unified-media/live01–03、CPU/报告检查 | 在母授权内执行器自动签发；子授权文件多不等于人工审批次数多。子授权终态不应使仍有效母授权失效 |
| 产品/路线/合同决定 | V0-Min收缩、前端提前顺序、R1a合同身份纠偏、系统提示词/内容预设调整、docs27统一前端、SEMANTIC-01含packet1.0.3输入呈现变更 | 批准的是对应方案或合同，不可将单纯离线合同批准解释为允许真实模型、媒体或浏览器；既有不授权云/私有数据等条款保留 |
| 公开素材获取 | 曾明确要求网上找图、额外下载至少10个不同风格视频；现有11段人工留样及冻结预期 | 对应任务已有范围；不等于后续任意联网或下载许可。11段留样仍未提交模型，不能借统一授权自动当开发集 |
| 人工体验签署 | V0-Min：1d48142…；R1a单图：df4943ce… | 只有这两个范围已签。不是V0.1/V0.2/完整V1或生产发布批准，当前统一图视频候选没有人工签署 |
| Git上传 | 2026-11-03要求每Stage开发并人工验收后立即提交推送，见AGENTS16 | 有条件的持续授权，优先于旧母授权的远程推送禁令；只在实际人验后普通push，不含强推、合并、发布 |

已知主要依据：[V1母授权](reports/authorization-program-v1-local-01.json)、[V0持续授权](reports/authorization-program-v0-local-verification-01.json)、[V0-Min签署](reports/v0-s1/human-signoff-v0-min.json)、[R1a签署](reports/r1a/human-signoff-r1a-live-08.json)。

目录中还包含请求、发放快照、终态、副本和派生批准；不能用文件数当人工提问次数。机器清单见[授权档案索引](reports/authorization-audit-2026-11-09/inventory.json)。其中“记录声称来自人工”仍不能单凭文件数推断独立聊天批准次数；摘要以明确对话及权威记录共同判断。

## 最近统一前端这几轮发生了什么

| 运行 | 人工还是自动派生 | 实际结果 | 模型与次数口径 |
|---|---|---|---|
| live01 | V1母授权内自动派生 | Windows端口探测错误，API未启动 | 模型0，完整次数未消费；失败保留 |
| live02 | V1母授权内自动派生 | 资源准入拒绝图片，视频未执行；旧归档缺原生退出终态 | 模型0，旧规则下首次完整槽已消费，不事后退款 |
| live03 | V1母授权内自动派生 | 图/视频/取消/导出/清理执行；视频误称三张相同静态画面，独审语义Major | 模型尝试3=完整输出2+取消1；修正完整槽已消费 |
| SEMANTIC-01 → live04 | 你明确批准一次，且批准精确激活packet1.0.3 | 启动控制请求未完成就允许分析，409，无Job；等待器420秒才报失败。现已离线纠偏 | 模型0；新一次完整尝试已消费、子授权与补充授权已终态过期 |
| RUNTIME-01 → live05 | 待批准请求，未运行 | 新前端/等待器与来源冻结已离线修复 | 无新approval、无live05目录，不是已批准执行 |

所以“0模型调用”不等于旧授权能自动复活；但把这种启动失败反复当成需要人批准的新完整尝试，也不利于推进。下方新规则明确区分预检和真实模型尝试，并允许同范围候选自动重封存。

## 建议统一批准的范围

新请求：[AUTH-PROGRAM-V1-LOCAL-02](reports/authorization-program-v1-local-02.request.json)，当前PENDING，尚未生效。

覆盖剩余V0/V1已批准路线的本机代码、现有模型/工具、非私有输入、GPU与loopback服务、FFmpeg/SQLite/headless、隔离包与故障/恢复/清理、独立复算。Codex临时实现角色拟延长至V1，独审仍另实例；不新增外部付费账户/API或读取密钥。

同一批准产品范围内，修复UI接线、启动管理、等待器、提示词或内部帧组织，可以由门禁负责人记录变更、更新执行包、测试并独审后自动封存新候选。每次真实运行仍预发绑定候选、模板、真实视频核、模型/工具、输入、端口、进程、预算和清理的子授权，不再每换SHA就请你批准。

不允许借此改产品目标/非目标、公共API/Schema语义、固定验收分母或质量/资源阈值；不得删除失败测试、拼接旧正例、替换失败样本。Stage转换和独审/人工门槛仍需按现有流程停下。

### 建议初始预算（权限上限，不是计划必须消耗量）

| 项目 | 新增母授权内的上限 |
|---|---|
| 当前统一切片 | 仍按冻结包每轮最多8模型动作/1800秒，正常完整链约3次调用 |
| 整个新母授权 | 最多512次本机推理/预热/加载动作；生产运行累计24小时；最多8轮有效完整验收 |
| 每Stage | 默认1轮收口验收＋有实际修复时最多2轮复验；最多4轮零模型启动预检；最多16个CPU夹具或离线浏览器子检查 |
| 每Stage生产进程 | 每种后端引擎最多10次本轮拥有的启动 |
| 每个真实子运行 | 不超过对应冻结包预算，且总模型动作≤128、时长≤6小时；不得为了用满上限扩大矩阵 |

模型请求尝试发送或明确模型加载/预热即计费式扣动作次数，不等成功；超时、拒答、坏JSON、取消同样扣。纯状态查询/卸载不扣模型动作，但仍受请求、进程和时间预算。

新规则从首次模型动作才扣有效完整槽；此前确证没有模型动作的服务/资源/UI启动失败扣零模型启动预算。旧live02/live04不会被改成“未消费”，也不退款。你批准的是明确新增额度及新计数规则，所有历史原始失败保留。

同一路线两次有效修复无新证据/进展，停止该路线做诊断或换方案；不能无限同动作重试。预算上限触及时明确申请增量，不降低质量。不足资源记WAIT_RESOURCE，不再误称缺人类权限。

### 哪些以后不用重复问

- 已批准Scope内的本机GPU、现有Ollama/ComfyUI/FastAPI启停、非私有样本、FFmpeg/SQLite/headless及清理。
- 同Stage普通纠错后换候选、修复测试等待/证据收集；前提是义务、分母和质量门槛不变并独审。
- 母授权范围内派生新子授权；子运行结束只使该子授权过期。
- 已签Stage后普通Git提交推送，依旧沿用你已给的条件授权。

### 仍需你单独决定

- 产品目标/公共合同/质量阈值变更；超总预算或超Stage预算。
- 私有媒体、Cookie/现有profile、可见浏览器自动化、非loopback网络与下载、云/付费Provider、软件/权重升级、永久配置改动、非本轮进程处置。
- 人工内容质量/体验核签、最终生产发布、V2/V3或其他项目实际执行。

默认不把这些可选高风险权限混入统一本机授权。需要公网新素材时再单列来源/许可/数量/流量预算；现有非私有素材继续可用。用户自己打开软件体验不等于给Agent可见浏览器自动化许可。

## 可一次回复的授权文案

> 批准 AUTH-PROGRAM-V1-LOCAL-02，按 reports/authorization-program-v1-local-02.request.json 的完整范围与预算执行至V1验收完成或我撤销。同范围内的修复候选自动重新封存并派生有限子授权，不再逐次向我确认GPU、代码验证或候选SHA。子授权终态不使母授权过期。保持全部固定验收分母、质量门限、独审和人工签署，不授权云/付费/下载/私有数据/可见浏览器自动化等禁止项。该授权覆盖当前RUNTIME-01待批续验需求，无需再单独批准它。

可以在同一回复中直接改预算或排除某个范围；明确改动会落成新的精确批准记录，不会将其解释为无限授权。

批准后先更新授权执行器/累计计数、做默认拒绝/扣额/冻结/失败终态测试和独审，再进行下一次真实运行。当前任务仅整理，不启动任何服务、GPU探测或模型，不把“请归类”当作已批准。

## 后续批准记录

2026-11-09，项目负责人明确批准 AUTH-PROGRAM-V1-LOCAL-02 的完整范围与预算，并确认覆盖 RUNTIME-01，无需重复批准。对应[哈希绑定批准记录](reports/authorization-program-v1-local-02.approval.json)。上文 PENDING 是提案形成时的历史状态，原请求不改写；当前执行状态以 execution-control 和批准记录为准。批准不等于 Stage PASS 或人工体验签署。

## 剩余V1全程授权修订提案（未批准）

负责人询问执行剩余全部V1还需要哪些授权。核对现有授权与docs14/19后，提出[AUTH-PROGRAM-V1-COMPLETE-03](reports/authorization-program-v1-complete-03.request.json)：保留已授本机能力；取消阶段/候选/子检查次数的授权硬配额，改全局累计1024模型动作/24轮有效完整验收/48小时生产运行，已消耗9动作/3轮/178秒计入而非清零。每子运行仍有限，当前统一切片仍8动作/1800秒。无进展两次触发技术复盘和独审，不自动变成人工权限申请。

批准路线的前置机器/独审门禁满足后可自动衔接Stage；必须实际收到的人工体验签署仍是依赖。另建议一次性允许构建期必要官方依赖下载（累计≤2GiB、0付费、锁版本/hash/license、仅隔离构建根），产品运行和测试仍loopback/no-cloud；质量缺口时可比较已安装本地视觉模型，不下载或迁移权重。不是扩大产品目标、降低验收、永久系统配置或提前批准发布。

这只是待批完整请求，不修改原母授权或实际执行器；若获批，再绑定批准哈希、迁移已有累计账本和取消旧硬配额，并先独立测试权限执行器，才启动后续真实验证。新母授权获批后覆盖当前单次残差复验预算请求，不要求另批live08。当前坐标、候选及所有人工未签状态保持不变。

## COMPLETE-03正式批准

项目负责人明确回复“批准上述授权 你继续执行剩余V1开发”，对应[哈希绑定批准](reports/authorization-program-v1-complete-03.approval.json)。request原文及PENDING字样保留为申请时事实，生效依据是独立approval。旧单次live08增量请求已被覆盖，不再另外签发其approval。执行器继续使用原SQLite账本，不清零9动作/3轮/178秒历史；按新全局1024/24轮/48小时扣额，不再应用阶段/启动/CPU子检查次数硬配额。保留每run有限预算、来源绑定、全部验收义务、独审及实际人工体验/发布签署。

---

<!-- source: docs/29_V1_MULTI_SHOT_SUPPLEMENT_PROPOSAL.md -->

# 29｜V1 多镜头拆分与逐镜头分析补充提案

日期：2026-11-11。状态：产品范围已于2026-11-11批准；本文保留原提案推导，执行设计以docs/30–32与plans/v1-revised-plan.json为准。范围批准不等于具体合同Gate0、已通过测试、人签或发布。

## 结论与现状

建议纳入V1补充目标。当前统一前端按整段视频默认四个时间点抽帧，模型逐帧描述外观，程序另行提供有限采样变化，容易漏掉短镜头或混合不同场景。它既没有自动切镜，也不保证单个长镜头内的完整动作识别。

plans/requirements.json 的R06（四域镜头结构）属于V1/R1-R2；R13（切镜与真实PTS）仍属于V2/R3。docs/14已有Shot/修订和任务骨架，docs/15已有切点映射实际PTS、边界修订等设计。应将R13最小子集提前接入既有R1/R2，而非新增第二个前端、另一套镜头结构或把完整V2搬入V1。

## 最小用户路径

同一页面上传视频 → 自动生成镜头候选列表/时间轴 → 播放各段核对切点 → 人工拆分、合并、移动边界 → 分析选中镜头或依次分析全部 → 每个镜头独立查看人物、场景、动作证据和提示词 → 逐镜头采纳、编辑、导出与整片清单导出。

例如0–3秒人物进入房间、3–5秒桌上物品特写、5–9秒室外人物行走，应分别展示三个镜头及各自结果；不能只输出“人物、桌子、街道”的全片混合摘要。这是说明性目标，不是当前机器输出或已通过测试。

## 推荐范围与明确边界

| 能力 | V1补充范围 | 边界 |
|---|---|---|
| 镜头划分 | 优先明显硬切；生成可修改的候选切点 | 闪光、摇镜头、主体运动不能直接当作切镜；渐变/叠化可标疑似转场，先人工校正 |
| 人工校正 | 拆分/合并/调整边界，保留边界版本 | 改边界使受影响分析标为过期，保留raw和人工稿，禁止静默复用旧结果 |
| 时间与抽帧 | 每个镜头独立选2–4个实际不同源帧；不足时少帧并提示 | 绑定原视频SHA、边界版本、PTS/time_base与帧SHA；禁止跨切点取帧或复制帧凑数 |
| 人物 | 本镜头可见人数、外观、服装、姿态与局部角色编号 | 不承诺真实身份、人脸识别或跨镜头同一人物追踪；遮挡/多人关联不能确认时标未知 |
| 场景 | 本镜头可见环境、物品、构图、光照与风格 | 不依据文件名或前一镜头补造当前镜头事实 |
| 动作 | 有采样证据支持的简单动作与姿态变化，附帧/时间引用；区分观察和推断 | 必须新增动作响应合同与真实标注验证；当前1.8外观Schema和CPU像素差不能充当动作识别。复杂互动、短暂事件、完整连续轨迹不作保证 |
| 输出 | 每镜头独立双语建议/四目标、raw/证据/未知、采纳与人工稿；整片镜头清单 | 选中镜头切换或失败不覆盖其他镜头草稿；禁止默认批量采纳；不靠格式切换再次调模型 |
| 执行 | 同一个本机模型，单GPU串行、逐镜头进度/取消/失败状态 | 父任务只汇总真实子终态；失败镜头可重试且不重做成功镜头；超限不得静默漏镜头 |

输入先维持现有MP4/MOV、≤60秒、≤256MiB及源像素限制。建议首版最多12个镜头候选、每镜头最多4帧；这是待冻结的新功能预算建议，不是已生效的门限。超过镜头数上限时，在模型调用前显式提示，并允许用户校正/减少边界或只分析所选镜头；不能仅分析前12个却显示整片完成。

不包含长片、音频/ASR、跨镜头身份追踪、完整资产库/FTS/MCP、复杂转场精确恢复或自动生成视频。无需先训练/下载新模型；现有本机模型是否足够支持动作质量，必须以真实固定样本判断，不能预先保证。若需新增模型、外部服务或改变全局预算，另做具体产品/授权决策，不复活旧单次授权。

## 实施组织：一个补充Stage、三个连续Workpack

建议标识V1-M1（提议编号，未激活）。依托R1 Shot/修订与R2任务骨架，在V1最终验收前交付。先完成必要骨架再接入，不开发一次性镜头内存结构后再另写SQLite版本；现有S3和前置人工签署义务不取消，顺序调整若需要须与本提案一并明确。

1. **M1-A：时间边界与镜头列表。** 复用受控解码/实际PTS，冻结有界切点算法和参数、边界版本及公开合同；统一前端支持预览与人工校正。现有FFmpeg/CPU优先；不假定docs/15所列PySceneDetect已安装。
2. **M1-B：逐镜头内容与执行。** 冻结人物/场景/动作的来源域、原始响应和证据引用合同；每镜头独立抽帧、串行模型分析、状态/取消/失败隔离与结果过期检查。现有单次模型硬资源/分析/释放规则保留；父任务另列总时限与预计调用数，不能暗中将整片单次时限无限乘大。
3. **M1-C：统一交付与验收。** 每镜头编辑/四输出与清单导出、固定新用例和原有V1回归、一次集中真实checkpoint、隔离独审与一个多镜头人工体验门槛。普通修复在同一冻结Stage内连续完成，不按文件拆门禁。

单片模型成本从当前一次变为约每个选中镜头一次；12镜头可接近12次，时间也相应增加。首版不靠并行占满显卡。先做一个代表性三镜头视频闭环，再扩大固定验收集合；实际延迟和资源达标后才能承诺整片时间。

## 冻结前的验收设计

以下为待冻结设计，不是已通过门槛；原V1固定21项、V2完整R13/A13/X04和当前UM10不被删除或改写，需新增补充义务及映射。

- 多场景硬切、无切长镜头、人物运动/快速摇镜、闪光、渐变/叠化疑似转场、短/快切与多人样本均需有独立预标注。预期切点、容许时间误差、误切/漏切阈值、动作质量和不可用计分在Gate0前冻结；不以模型自评作标准。
- 每个镜头边界对应实际源时间；没有跨边界抽帧；覆盖所有计划镜头。不能通过减少镜头数、遗漏难镜头或替换样本改变分母。
- 逐镜头人物/场景/简单动作与该段证据一致；错误动作、人物串线、跨镜头内容混写须按预定义严重度失败。拿不准应明确未知，但全未知或只有像素数不能算完成动作能力。
- 真实前端驱动公开入口；采纳/编辑/导出归属正确。边界修订后旧分析过期，人工稿和raw保留。
- 镜头数exact/one-over、短片少帧、越界/零长度边界、VFR、子任务失败/取消、晚到及资源释放都有测试与原始收据。
- 真模型输入、候选/配置/样本哈希、固定分母、清理及隔离独审完整。11段当前人工验收留样禁止用于本功能开发、调优或自动验收，与新MS独立集/开发集/Q01集互斥；需另选并冻结非私有开发/独立测试样本。

## 产品确认历史（已批准）

AGENTS第10条：偏离范围/数据合同/硬门限需ADR与批准。当前请求涉及把既定V2子能力提前到V1，并新增镜头边界、动作证据和多子任务合同，因此需要确认产品范围；不是再要显卡或候选运行许可。确认后先同步PRD/ADR、R1/R2与R3职责、API/Schema/存储迁移、验收映射和Stage packet，再实现。

建议确认语：同意docs/29的最小多镜头补充范围纳入V1，按M1-A/B/C连续开发与统一验收；保留现有正式义务，完整资产库、长片与跨镜头身份追踪仍在后续范围；先修订并冻结相关合同与计划。该确认不是当前621b1bf切片的人工体验签署，也不批准V1发布。


批准记录：[CHANGE-V1-MULTISHOT-01](reports/v1-redesign/product-change-approval.json)。后续职责、合同候选和验收详见[新版V1执行计划](docs/30_V1_REVISED_EXECUTION_PLAN.md)。

---

<!-- source: docs/30_V1_REVISED_EXECUTION_PLAN.md -->

# 30｜批准后的V1实施总计划

版本1.1，2026-11-11。产品范围已批准；设计待隔离审核，不能当作Gate0或产品PASS。批准记录： [范围与分工](reports/v1-redesign/product-change-approval.json)。机器目录：[计划](plans/v1-revised-plan.json)、[合同候选](plans/v1-multishot-contract.json)。唯一产品坐标仍是execution-control，当前621b1bf切片等待实际体验签署；本次批准未替代该签署。

## 范围与顺序

保留V0-S2/S3未延期的功能/质量/安全义务；历史V1 29、V2 38、V3 47分母和收据不改写，当前范围按ADR-28版本化映射为V1本机28、V2本机37、V3累计48。R13完整时间/长片能力仍V2；新增R22负责V1短视频多镜头子集，不把最小子集冒充完整A13/X04。

| 顺序 | 批次 | 工作包与交付 | 准入/退出 |
|---|---|---|---|
| 当前并行准备 | V1-D0 | A：Codex总体/详细架构与验收；B：ClaudeCode确定性校验器、隔离设计审查 | 只改文档/测试工具；设计审查阻断项清零、Codex冻结对应packet后才能开产品代码 |
| 既有前置 | S2/S3 | 现有统一切片实际体验签署，原S2范围判定；S3增量包/安装回滚/独立质量/十二项 | 不补签旧候选；不取消S3，不用新多镜头结果冒充旧质量分母 |
| R1 | 数据与人工业务骨架 | A：受控media/shot/SQLite迁移；B：不可变修订/ETag/锁定/采纳；C：六模式四目标/导入/CLI共享服务；D：集中回归、独审、体验门槛 | 复用现有React/API；原R1四子项仍0/4，提前切片3/3只证明其子集 |
| V1-M1 | 多镜头补充 | A：切点/真实PTS/边界编辑/时间轴；B：逐镜头人物场景动作证据与最小持久化串行子任务；C：逐镜头草稿/清单导出、固定八项、独审/体验 | R1存储与修订先就绪；必要R2子任务/CAS子集提前，完整恢复/包仍R2，避免依赖环 |
| R2 | 完整V1收口 | A：CAS/重试/中断与任务列表完整性；B：原Q01与MS质量、资源/失败；C：CLI/项目导入导出与本机离线安全；D：累计28项、独审、实际体验和最终发布签署 | R1+M1先过门；完整V1门禁不能只看M1八项；A11/PORT01及便携发行移至V3；发布签署单独保留 |

## 工作方式与粒度

Codex拥有总体架构、详细设计、公共合同、固定分母、验收设计与最终裁决；ClaudeCode拥有一个Workpack的具体实现、自检、局部回归与收据。隔离审查实例不实现候选；确定性执行器保留命令/退出码/raw；人类负责体验与发布签署。实现者只能READY_FOR_REVIEW。

一个产品Stage内A/B/C等低风险Workpack连续推进，每包局部测试/收据，集中checkpoint一次；同根因纠偏一次汇总，不按文件或小缺陷循环全量验收。首轮一个实现槽＋一个审查槽；只有接口冻结且文件owner不重叠才开第二实现槽。公共API/Schema/迁移/状态机默认串行，root不与实现者抢写。

每包任务必须含source基准、spec/hash、依赖、允许/禁止文件、公共入口、明确oracle/负例/清理、有限预算和中断恢复。发现合同歧义通过Orca ask升级，不准自行放宽。连续两次同路线无新证据停止该路线；额度不足WAIT_BUDGET，不能自动改付费提供商或root悄悄接手批量实现。

## 交付和授权

Orca创建可见子工作区/窗口；Codex通过Dispatch ID协调与接收worker_done，不依赖不可见内部Agent代替用户指定Claude窗口。窗口使用已配置账户，模型/提供商从真实运行收据确认，不读密钥，不假定旧套餐已恢复。代码/接口审核与实际门禁不由窗口个数证明。

现有COMPLETE03全局1024模型动作/24有效完整轮/172800生产秒、单次有限绑定及历史消耗不清零。产品切镜新范围由本次产品批准覆盖；不新增云产品推理、模型下载、私有媒体、永久配置或V2运行。开发Claude账户调用是用户本次指定的开发工具，不构成产品云回退许可。新包的具体预算在实际样本清单冻结后派生；超过父授权硬上限仍fail-closed。

当前可派发D0-B校验工具和隔离设计审核，均不运行产品GPU/媒体/服务、不跳过现有人签。后续阶段只有依赖通过且合同Gate0冻结才能分发。每次实际签署后立即普通Git推送，不强推、不把体验签署当生产发布。


授权账本映射：现有COMPLETE03的stages不含新显示名V1-M1，因此M1作为已批准的V1/R2提前子阶段执行，有限收据同时绑定design_stage=V1-M1、authority_stage=R2、此次范围批准hash与新packet；仍计同一全局账本，不修改旧授权hash、不新增预算、不把V2/R3改名混入。此映射必须在M1 harness负例中验证，不能把任意未授权stage映射R2。


设计1.1集中纠偏：旧通用/jobs/batch与canonical Scene/FrameRef保持形状；新shot-batches/revision-info/children/evidence只承担补充语义。父预算450*n+90(max5490)，完整轮cap72动作/21600s，原GPU/RAM/420s/30s与29项不降。实际12片/47镜头/18质量归属见机器样本设计表；设计不等于样本已经冻结或Gate0。


Gate0按Stage冻结各自scope/合同/离线oracle/实际所需样本与预算，不把尚未运行的新模型质量当已知前置结论。M1新profile在实现后集中离线全绿、代表性有限pilot通过，才进正式真实checkpoint；这不是要求在禁止实现时先证明实现质量。新完整R1使用R1-CORE包目录，M1/R2各有新包，execution-control显式active_packet后由对应验证器校验；旧R1切片包保持不动。


2026-11-11准入修订（CHANGE-V1-S2-HANDOFF-01已批准）：上文“原S2范围判定”现由ADR-14和S3-V1-ONLY-S2-HANDOFF-01落实。仅S3向V1开发衔接可使用原S2九项机器/独审＋当前统一前端人签，旧S2保持7/8未签；不取消S3、质量、安装回滚、后续实际人签或发布门限。阶段顺序不改，其他依赖无此例外。详见plans/tasks.json依赖谓词和批准记录；D0审前源保留在原git候选。


2026-11-12未来V2增量导航：[ADR-15](docs/adr/ADR-15-V2-LIBRARY-NAMING.md)及[33–35](docs/33_V2_PRODUCT_REBASELINE.md)新增候选命名整理目标；本章V1语义、29项与旧设计/收据保持，38/47是未激活增量前的基线，未来候选56/65不反写本章冻结历史。开头状态为当时设计快照，实际签署/在途坐标读取execution-control。

## 2026-11-15｜Workpack开发准入与正式退出分离

用户已批准[ADR-16](docs/adr/ADR-16-DELIVERY-FLOW.md)与[docs36执行修订](docs/36_DELIVERY_WORKFLOW_REBASELINE.md)。O1/O2/O6立即作用于新候选的执行规则，O3最小拆分、O4依赖审计及O5有限pilot逐包准入；本节覆盖此前把全部优化一概写成未批准的表述，但不追溯批准docs25的安装树校验次数或性能样本缩减方案。正式R1/M1/R2退出顺序、Stage完成数、189组件及29产品最终分母、真实质量/资源/授权/人签不变。实际开发前置按plans/v1-workpack-development-map.json逐项Gate0验证，不以路线表直接启动产品运行。当前优化组件packet的精确命令/候选/guard/预算仍待root封存ACK。


## 2026-12-03｜当前本机V1范围与V3可移植性迁移

按[ADR-28](docs/adr/ADR-28-PORTABILITY-TO-V3.md)，本计划的正式开发顺序R1→V1-M1→R2不变，V1验收范围由原29项调整为当前本机28项：A11跨目录/用户恢复移动到V3；X02/X03项目导入导出、V1修订/SQLite备份恢复、Comfy真实逐镜头和本机离线安全仍在V1。R2-C不再要求便携包，R2-D累计28项。V3/R5c累计48项，含A11/PORT01及旧恢复用例。模型、显存、样本和其他产品质量门槛未调整；该文档更新不代表产品Stage已激活或通过。

---

<!-- source: docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md -->

# 31｜V1总体与详细架构：设计1.1.2

状态DESIGN_REVIEW，2026-11-11。本版集中裁决独审F1/M1–M11/m1–m10；原1.0及失败审查保留于reports/v1-redesign/history与d0-review，未宣布发现已独审关闭。当前产品源码、canonical OpenAPI/core schema/DDL和旧R1 packet不改；候选Schema/迁移/overlay需隔离复核，样本实际冻结和产品Gate0尚待。

## 总体与唯一owner

保持一个React/CLI→FastAPI模块化单体→SQLite/受管小工件＋一个GPU lease，Node仅构建，无新微服务/消息集群/向量库/第二套shot。

| Owner | 职责和计划文件 |
|---|---|
| ControlledMediaOwner | media.py/video_kernel.py：有界原片受控引用/SHA，不为每镜头复制整片 |
| SceneRevisionOwner | scenes.py/scene_repository.py：候选切点/真实PTS、边界不可变修订、scene_head CAS |
| ShotRevisionOwner | shots.py/revisions.py/repositories.py：可选镜头绑定、人工head、锁定字段/ETag/显式采纳；模型不直接写人工版本 |
| FrameEvidenceOwner | shot_analysis.py/provider/service：镜头内抽帧、typed机器证据→canonical PromptSpec、raw/stale绑定 |
| PersistentJobOwner | jobs.py/job_repository.py：固定父子计划、claim/attempt/token/CAS/取消/重试/中断 |
| LeaseOwner | resources/provider/runtime/native_runtime：准入/采样/实际释放/本轮进程身份清理，不终止未知进程 |
| CompilerOwner | 纯CPU共享compiler：natural/image/edit/motion；缺英文不伪翻译，切格式0额外调用 |
| UI | 现有frontend/src：时间轴、校订、逐镜头draft/stale/冲突/导出，同源API，不直连模型/DB |

Codex持有合同/设计/验收。Claude只写冻结owner路径；公共合同/迁移/状态机串行，不自行补字段或降阈值。

## 合同兼容裁决与有效合同生成

**F1裁决：旧POST /api/v1/jobs/batch的{items:[AnalyzeRequest]}保持原样且仍属V2。新增POST /api/v1/jobs/shot-batches专管V1最多12镜头、固定分母和边界绑定。** 两者不同语义，不以同一路径替换请求体，也不引入镜头API的第二套版本。

canonical文件作为历史/基础合同不改。候选overlay只允许添加新路径/新method/新组件、补ETag响应头、对scenes/detect与scenes的有限profile标注V1可用；不能替换既有请求/响应Schema。构建时合并baseline+overlay产生effective-openapi，摘要绑定到候选与capabilities。新增Schema组件统一MultiShot_前缀，内部$defs引用转换为组件引用，避免FrameRef等命名冲突；本地registry解析，不联网取Schema。

| 路由 | 唯一请求/响应与语义 |
|---|---|
| POST /scenes/detect | 保留原media_ref_id/profile，新增受限local-shot-v1 profile；202原Job，不调用视觉模型 |
| GET /scenes，PUT /scenes/{id} | body继续canonical Scene。revision=版本，editor只algorithm/human，verified来自元数据；不返回新SceneRevision替换它 |
| 新GET /scenes/{id} | 返回同一canonical Scene；ETag在HTTP响应头，非偷偷加body字段 |
| 新GET /scenes/{id}/revision-info | SceneRevisionInfo：scene_revision_id、scene_id、原Scene、源SHA/hash/etag/time_basis；可用受控revision_id查询该scene的历史，越属404 |
| 既有/规划shot CRUD | canonical Shot保持原形，media/人工head语义保留 |
| 新GET/PUT /shots/{id}/scene-binding | ShotSceneBinding，PUT If-Match使用当前Shot.etag；绑定同media的revision/hash；只改当前关联和etag，不改旧人工head。image/manual无绑定返回两个null |
| 新POST /jobs/shot-batches | BatchAnalyzeRequest：等长有序shot_ids/scene_revision_ids、mode/profile、可选retry_of_parent_id；max12、同源当前绑定，202原Job；明确只接受六个产品模式，不改变旧自由字符串接口 |
| GET /jobs/{id}，cancel | 原strict Job不加字段，父progress_done=terminal_count，progress_total=total |
| 新GET /jobs/{id}/children | BatchChildrenResponse={parent:ParentJob,children:[ChildSummary]}，含deadline_at、budget、固定顺序/全部计划项/未执行计数 |
| 新GET /shots/{id}/analyses/{run_id}/evidence | ShotAnalysisEvidence，公开绑定剔除lease_token，raw仍从原/model-runs/{run_id}取 |
| 新POST /shots/{id}/analyses/{run_id}/adopt | 空对象body、Idempotency-Key及If-Match；事务核对绑定/current head/取消状态，合并人工锁定优先级，创建canonical PromptRevision并记来源；不可采纳stale/cancelled |

通用写入同键同载荷幂等、异载荷409；缺If-Match428/旧etag412。HTTP错误与Job终态分别见机器合同表。既有/manual修订保存视为用户主动编辑，不伪造模型来源；新adopt入口才写model provenance。旧/jobs/{id}/retry留给R2/V2既有单任务语义，不在这里偷换请求。

## 时间、版本与hash

Scene.id是稳定逻辑scene_id；Scene.revision是版本号。底层scene_revision.id是不可变版本ID。scene_head指向当前版本；scene_revision_meta保存scene_id/revision/source_sha256/time_basis/verified/content_sha256/etag。公开算法editor=algorithm对应detector，human对应人工，不引入detected替换旧枚举。

时间t=(source_pts-origin_pts)*num/den，范围[start,end)，VFR不用平均fps或显示序号充真时间。内部边界映射实际解码源帧；全片末端允许验证过的容器终点。DTO有decoded_pts/estimated/unverified与verified对应约束。M1仅verified+decoded_pts可分析；缺失/非单调PTS的detect Job.failed，error_code=SCENE_TIME_UNVERIFIED，details含time_basis和缺失/倒序计数，不伪造Scene。迁移来的未核验旧Scene可查看，启动分析422拒绝，需显式重新核验。

scene_revision_hash=SHA256(UTF8 JSON)，字段严格为media_ref_id、media_sha256、revision、start_pts、end_pts、origin_pts、time_base_num、time_base_den、editor、time_basis、verified；sort_keys=True，separators=(',',':')，ensure_ascii=False，allow_nan=False，verified是JSON boolean。随机revision行ID、created_at、时钟不入hash。强ETag为加引号的scene:<scene_revision_id>:<hash>。实现/迁移共用一个规范函数，禁止两份近似算法。

修改边界append新revision，同事务CAS scene_head；影响项显示stale但旧binding/raw/人工稿都保留。只在用户显式重绑后改shot_scene_binding；新batch要求当前head/association吻合，否则412。模型采纳再次验证绑定，stale409，不能晚到覆盖。

## FrameRef与动作证据

候选ShotFrameRef复制canonical FrameRef的完整形状，包含target_seconds/time_basis，逐镜头只收decoded_pts、非空真实PTS。合法实例原样写model_run_artifacts.frames_json并在原ModelRun.frames返回；不定义同名不同形FrameRef。

一镜头一次模型调用，输入本段1–4个实际不同源帧及0基编号/实际时间，不混入其它镜头。MachineShotResponse只供模型输出人物/场景/动作/双语summary/tags/negative/unknowns，不允许模型填写源SHA/FrameRefs/绑定。服务将真实FrameRefs另加成ShotEvidence，原raw字节不改。

Character、SceneEvidence、Action均有domain=observation|inference和同镜头frame indices；每项描述有zh/en来源文本。actor仅本镜头局部编号，不识别姓名或追踪跨镜头身份；动作变化推断至少两不同时刻，单帧只能姿态。越界帧/不存在actor/重复引用身份/额外字段/无效JSON须失败保留raw，不修话造绿。最多4个人物细节/4条动作，复杂多人场景明确unknown，不承诺穷尽追踪。

确定性适配：将各字段按domain格式化进入canonical Domains.observation或inference；unknowns进入Domains.unknowns。模型不得填user_evidence/creative_intent；它们由人工owner维护。双语summary进入text_zh/en，缺一语言明确缺失；CPU格式化不是翻译。合并优先级沿用人工锁定>shot>scene>配方>模板>机器建议，先出机器建议、只有adopt事务写新head。完整PromptSpec继续供四目标纯CPU编译，原R06闭合。

M1模型profile候选think=false/ctx4096/predict1536/temp0.2，因新结构不能沿用1.8 appearance-only Schema声称已有动作。必须单源pilot验证截断/解析/质量与原GPU硬限，不能下载新模型或凭profile猜已达标。CPU像素/注册只另行标注变化证据，不产生走路/握手标签。

## 可执行存储候选与迁移

候选[迁移SQL](contracts/v1-multishot-migration.sql)只在内存检验，不用于D0生产DB。R1初始版本1仅建其实际需要核心表；M1版本2补scene最小子集和下列结构，不提前FTS/资产库。已有全baseline表也兼容，旧generic batch_child不改。

| 表 | 载体/事务规则 |
|---|---|
| scene_revision + scene_revision_meta + scene_head | immutable版本/来源hash/time_basis与mutable headCAS；元数据版本唯一；旧ID/值保留，不按位置猜分组 |
| shot_scene_binding | 可选关联，纯图/无media的人工shot没有行，无强行回填；原prompt_revision ID/hash不变 |
| model_run_artifacts | 实际canonical frames_json；R1若已建则沿用，不重写旧帧 |
| shot_analysis_binding | immutable model_run/shot/scene/hash/media/config/attempt/lease_token/cancel_epoch；token只服务端、从attempt.token核对 |
| shot_analysis_evidence | 原typed证据与hash；原model_run.raw_text/parsed_json继续保存raw/PromptSpec |
| revision_source_binding | 显式adopt的新revision绑定真实run及scene版本，manual保存不伪造此关系 |
| shot_batch_parent/item/seal | 父计划hash/截止/总量、有序子Job＋shot/scene/hash、一致性封印；原generic batch_child留给V2 |
| attempt_execution | 实际尝试发模型前记录model_action_at/provider_call_id；model_started由此派生，非由已领CPU任务推断 |

父Job、全部queued子Job、父计划/有序items在同一事务一次性写入，最后insert seal。seal触发器验证数量/ordinal/plan_hash，封印后不可追加/更新/删除计划。worker claim必须join seal，绝不领取未提交/未封印的半套计划。普通Job/Attempt状态可CAS更新，计划不缩分母；所有事务不包解码/模型I/O。模型结果终结同时核对active_attempt_id、attempt.token/lease、cancel_epoch、scene hash，再写ModelRun/附表和Job终态；adopt独立核验当前版本。

迁移前backup并检查版本1/外键/JSON函数，注册deterministic lvw_scene_hash(11args)，BEGIN后DDL+旧行backfill+触发器+version2在同事务。旧scene各保留原ID为逻辑scene_id、不猜历史分组；sourceSHA从原media_ref，verified=False/time_basis=unverified，hash由上述函数算。坏hash/非法editor/引用缺失失败ROLLBACK，不默默丢行或假验证。中途故障/重复版本不得半升级；旧人工稿保留。

## 解码、父子状态与预算

检测阶段单次有界流式低分辨率评分，同时记录紧凑实际PTS索引（仅时间元数据，不存全片像素）；索引磁盘≤16MiB、detect总≤120s，超限显式失败、不截前半当完整。每镜头按索引keyframe seek后只解码所需窗口，最多保留4个≤768源图，不为每镜头重扫整个视频，也不缓存全片tensor。

单GPU，每子分析总420s（准备/模型/解析）＋释放最多30s；准入free>=19047MiB，运行GPU<23552/RAM>=2048/OOM0，取消反馈<=1s、实际释放<=30s，均不改。父预算=450*n+90秒，n1..12，max5490；created_at后固定deadline_at，重启不自动延长，运行时用monotonic剩余预算与持久UTC截止较小值约束时钟回拨。

截止未发模型的项=failed+BATCH_DEADLINE_EXCEEDED+model_startedFalse；活动项先取消/释放，再failed同码；父failed。用户父取消时未完成项cancelled+JOB_CANCELLED，成功项保留；父cancelled。所有子成功父succeeded，其他全终态组合父partial+CHILD_ANALYSIS_INCOMPLETE。terminal_count包括所有终态，不等于成功数；not_executed_count仅表示无实际模型send。超时/资源不足不是可用结果，质量/完整分母不PASS。

显式重试失败项用新shot-batch请求retry_of_parent_id，所选绑定必须对应原failed/interrupted项，创建新父计划、新子Job/attempt并记录retry_of_child_id；旧成功项不重做，旧失败不改写。边界已变须重新分析，不偷用旧绑定。重启running->interrupted，不自动发模型。

完整checkpoint预算独立于一个视频父预算，见docs/32：设计上限72动作/21600秒，同原COMPLETE03账本，执行截止提前180秒留最终清理。即使硬上限每次都420s也不保证单轮一定完成；超出必须完整保留失败，不能截分母或自动续时。清理不明保留预约，不用服务exit0单独造绿。


旧/jobs/analyze保持原单图/整片及shot_id语义；M1绑定分析只由shot-batches明确触发，内部复用分析owner但使用独立profile/response schema，不能给旧请求隐式换模式。config_hash规范字段见机器合同，源media SHA不变但scene hash和实际FrameRefs使镜头输入身份唯一。


展示镜头编号S01/S02为1基，仅供人读；机器帧证据index严格0基F0..F3，实际时间来自PTS而不是展示序号。补充API中的lease_token始终内部；公开evidence的binding只用PublicAnalysisBinding。


## 设计1.1.1：六项Minor集中纠偏（2026-11-11）

独立设计复核确认原22项在设计层解决；新增N1–N6由本次owner纠偏，是否关闭仍待独立复核。旧1.1源与packet保存在reports/v1-redesign/history/design-1.1；不修改旧失败报告或产品验收。

N1/N3：overlay的新增Scene GET和revision-info GET成功响应直接声明强ETag；原Scene PUT 200通过add_response_headers追加同一Header Object。metadata_only逐路径逐方法声明7条reuse路径的x-v1-profile=local-shot-v1，不覆盖原x-product-version或V2语义。合成顺序：深拷贝base，加入不冲突的新方法/前缀组件，再按metadata_merge_rule仅追加不存在的x-*及响应header；不存在的目标、重名header/元数据或其他变更一律失败。原body、参数、状态码不改。

N2：机器合同additive_paths覆盖全部7条路径；additive_operations逐方法列举，包括既有Scene路径的新GET，不能仅比较新路径名。

N4：ShotFrameRef的source_pts、time_base_num/time_base_den只保留非空integer分支；timebase minimum=1。保持canonical FrameRef兼容，旧canonical不改。

N5：确定性转换以plans/v1-multishot-contract.json的canonical_domain_mapping为唯一机器规则。人物按local_actor_id Unicode码点排序，其后场景、其后动作原数组顺序；按自身domain分流。每个非空语言值按zh、en顺序单独生成一条字符串，内容为含kind/ref/lang/text的compact sorted-key JSON，ensure_ascii=False、allow_nan=False；不翻译、不trim、不去重、不改写raw。人物ref为local_actor_id，场景ref为scene，动作及unknown ref为原数组零起始十进制索引。unknowns仅进unknowns且保持原数组顺序。summary双语原样进入text_zh/en，人工域与锁不受影响。

N6：scene_hash.column_mapping冻结全部11个hash字段到数据库的映射，尤其time_base_num←scene_revision.tb_num、time_base_den←scene_revision.tb_den、revision←version。JSON键只能用合同字段名，不能使用SQL别名；verified的0/1先转JSON bool，PTS/timebase/revision须整数且拒绝bool/float/string。旧行source SHA取media_ref.sha256，新meta保留同值。


## 设计1.1.2：D0校验器审查纠偏边界

本轮是同一离线D0内集中修复NM-1–NM-8，不扩大产品范围、固定分母或真实运行预算。NM-5仅消除键名列举的阅读歧义：canonical_domain_mapping中的JSON键集合与输出排序都明确为kind/lang/ref/text，sort_keys=True；其余转换语义与已冻结示例字节不变。所有旧审查、失败日志和收据保留，不修改历史数字以覆盖问题。

NM-1要求校验器保护全部11个字段映射以及迁移中每处lvw_scene_hash的11参数顺序；NM-2要求新Scene GET仍返回canonical Scene完整envelope；NM-3要求畸形输入有稳定诊断与非零退出码，而不是无stdout的未捕获异常。NM-4/NM-8要求输出降级检查、实际使用的pin与默认/显式覆盖来源，覆盖pin的合成副本运行不得冒充权威门禁。NM-6要求四类证据及observation/inference/unknowns路由均有确定性负例，不能只计算人物单例。NM-7以追加更正收据绑定旧原始日志中的真实计数，不改写旧收据/失败日志；新收据由本轮机器日志提取统计。

本次独审findings数组实际为3 Major、5 Minor（NM-1..NM-8）；其summary写6 Minor属于计数差异，原报告保留，由下一独审在新收据中核对并说明，不能凭空制造第九条问题。当前候选不通过D0收口，产品仍R1/WAIT_HUMAN。


2026-11-12未来V2增量导航：[ADR-15](docs/adr/ADR-15-V2-LIBRARY-NAMING.md)及[33–35](docs/33_V2_PRODUCT_REBASELINE.md)新增候选命名整理目标；本章V1语义、29项与旧设计/收据保持，38/47是未激活增量前的基线，未来候选56/65不反写本章冻结历史。开头状态为当时设计快照，实际签署/在途坐标读取execution-control。

## 2026-11-15 流程与内部owner增量

[ADR-16](docs/adr/ADR-16-DELIVERY-FLOW.md)只调整验证反馈、辅助诊断分层与内部职责切分方式。native adapter/run lifecycle/evidence recorder/fixture cleanup职责见docs36；本章公共DTO/Schema/状态机/迁移不因本次流程调整静默变化。实现允许范围先做最小提取、保持外部接口并重新绑定导入pins；存储/修订→时间轴→逐镜头观察的开发准入映射另经Gate0，正式退出依赖与人签保留。

---

<!-- source: docs/32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md -->

# 32｜V1验收与Orca协作：设计1.1

状态DESIGN_REVIEW。原UM10及V0历史不改；V1原21+MS01–08=29，V2/V3继承38/47。完整R13/A13/X04仍属V2。原Q01独立12图+6片、图>=10/12/片>=5/6、五维总>=8且关键幻觉0保留，不能用新MS结果替代。

## 2026-12-03｜当前计划范围覆盖（ADR-28）

本文件的上述29/38/47为历史设计基线，不作为当前有效累计门禁。按用户批准的CHANGE-PORTABILITY-TO-V3-01，当前V1本机门禁为28项，V2本机累计37项，V3累计48项；A11跨目录/用户恢复与PORT01支持配置验证移至V3/R5c。V1的Q01、MS01–MS08、X02/X03项目导入导出、本机数据库备份恢复及本机安全义务继续有效。此计划覆盖不改写历史签署/收据，也不构成Stage验收。权威映射见[ADR-28](docs/adr/ADR-28-PORTABILITY-TO-V3.md)、[门禁计划](plans/release_gates.json)与[执行坐标](plans/execution-control.json)。

## 独立样本与固定分母

[机器样本设计表](plans/v1-multishot-sample-design.json)逐行固定12个clip/47个镜头/21个硬切标注及18个质量段归属。这是设计分配，实际媒体/license/SHA/PTS/标注hash尚未取得冻结，不宣称已有真实样本。取得不足时在模型运行前由独立标注者纠正设计并重新冻结，绝不见到模型结果后换样/重标。

| Clip | 类型 | 镜头数 | MS01硬切标注 | MS04质量子集（段号） |
|---|---|---:|---:|---|
| H01 | 硬切 | 5 | 4 | S02/S03简单动作 |
| H02 | 硬切 | 5 | 4 | S02/S03简单动作 |
| H03 | 硬切 | 5 | 4 | S02/S03简单动作 |
| H04 | 硬切 | 4 | 3 | S02/S03简单动作 |
| H05 | 硬切 | 4 | 3 | S02/S03简单动作 |
| H06 | 硬切 | 4 | 3 | S02/S03简单动作 |
| N01 | 无切、闪光、静态主体 | 1 | 0 | S01静态 |
| N02 | 无切、摇镜、静态主体 | 1 | 0 | S01静态 |
| D01 | 渐变、人工校正 | 3 | 0 | S02含糊 |
| D02 | 叠化、人工校正 | 3 | 0 | S02含糊 |
| V01 | VFR | 4 | 0 | S03含糊 |
| F01 | 短片快切 | 8 | 0 | S04静态 |
| 合计 | 12片 | 47 | 21 | 12简单动作＋3含糊＋3静态=18 |

开发集、新MS独立验收集、既有Q01独立集、当前11段人工留样四者按媒体SHA与origin source ID互斥；11留样绝不用于本次MS开发/调优/自动验收，即使注明用途也不允许。MS04的18段是47段内预选子集，不另拿新媒体，也不再调用模型；在同一个新鲜run内复用对应实际ModelRun，无跨run拼接。

MS01只对H01–H06硬切组一对一匹配：P/R均>=0.90，容差标注点左右各2个实际源帧，不用平均fps换算。无切/闪光/摇镜是误切负例；D01/D02不承诺精确转场恢复，显示疑似并校正后分析，不能计为自动精确切镜命中。

MS04五维每项0–2：人物、场景、动作、证据一致性、未知/局限；总>=8可用。18段总可用>=15/18，12简单动作至少10段动作可用，3含糊+3静态不得虚构主体动作、关键幻觉0。局部细节列表有上限，多人/遮挡不确定要明示；数字/全unknown不算动作能力通过。

## 固定八项与生产oracle

| ID | 生产路径 | 明确oracle/必要负例 |
|---|---|---|
| MS01 | public detect→PTS owner→候选列表 | 固定切点P/R/实际帧容差；无切/闪光/摇镜不误切；未核验时间拒绝，不伪精确 |
| MS02 | public边界编辑→headCAS/不可变revision→stale | 零长/越界/重叠拒绝、旧etag412；split/merge只标受影响旧建议stale；raw/旧稿保留 |
| MS03 | 镜头内seek/有界解码→实际FrameRefs→ModelRun | 47计划项逐项覆盖；帧不跨[start,end)、不重复凑帧，PTS/SHA/版本吻合，短段少帧提示 |
| MS04 | 真模型typed证据→canonical Domains/四目标→独立评分 | 人物/场景/动作均分观察推断、引用同镜头帧；错动作/串镜头/空答拒答算不可用；原raw不改 |
| MS05 | 父计划同事务预建/seal→CAS→public取消/重试 | 真实queued/preparing/running；反馈<=1s、释放<=30s；截止未执行failed+明确码；旧成功不重做、晚到不写稿 |
| MS06 | React逐镜头预览→显式adopt→编辑→导出 | 切换不串稿；stale不可adopt；JSON/CSV每个计划项有状态/来源，格式切换0新调用 |
| MS07 | public上传/镜头计数/lease→资源/清理 | 12/13exact-oneover、媒体边界/路径/时长/像素；不静默只分析前12；GPU<23552/RAM>=2048/OOM0；清理不明保留预约 |
| MS08 | 版本化迁移/repository→重启→旧接口 | 旧ID/hash不变，旧scene未验证不假核验，manual/image不强绑；半迁移/重复版本/磁盘满回滚；running->interrupted不重放 |

每项都要owner/公开驱动/oracle/负例/持久终态/清理链。HTTP200、exit0、常量/文件存在或模型自述不单独PASS；缺失/BLOCKED/SKIPPED不得PASS。raw内容质量与程序结构证据分开。

## 两层时间预算与全局额度

子分析仍420s总限，释放30s；视频父预算450*n+90，n1..12，max5490s。该值取允许分析上限+释放上限，不把12镜头硬塞1800s。deadline_at固定且公开可见，截止不自动延长；未完成项保留并失败，绝不为凑分数删行。外部资源竞争或超过总轮执行预算仍可能导致真实FAIL，不承诺所有极端上限都能在同一轮成功。

完整V1 checkpoint设计：47逐镜头+原Q01十二图六片=65成功调用；额外受控取消/故障/加载动作最多7，总cap72，无自动重试。单有限子运行wall21600s，执行阶段最晚21420s停止，最后180s保留原进程/浏览器/目录清理，符合原COMPLETE03每child<=128动作/21600s。

保守性能阈值估算：53视频×300 + 12图片×180 + 65释放×30 + CPU/浏览器300 + 7受控动作×35 + 最终清理180 =20735s，低于21600s。**300/180是既有性能门限，不是本次已测出的M1 P95，也不是每次调用的硬最坏耗时。** 代表性pilot测得实际时延后才能确认预算有效；若不适配，必须保留失败并重排执行包，不能缩分母、用旧run正例填本轮或自动抬预算。

截至已归档live15：原同一账本29动作/8有效完整轮/1506生产秒，CPU另6秒；余额995动作/16完整轮/171294生产秒。按每轮全耗cap72/21600保守可预约min(13,16,7)=7轮，不是额外授权或实际预计必跑轮数；每次运行前必须查真实最新账本，历史不清零。额度不足WAIT_BUDGET，不改质量门槛。

M1显示stage映射到已批准R2记账；收据绑定design_stage=V1-M1、authority_stage=R2、本次批准hash、新packet和实际样本；不修改旧授权hash，不允许V2/R3任意别名，不新增全局计数。

## 执行顺序、验收与人签

Gate0前需要独立设计审查关闭阻断、effective overlay/迁移/typed DTO语义负例、实际独立标签hash、精确commands/oracle/预算和文件owner。D0工具通过只证明规划结构，不替代这些前置。离线必要检查全部先于真实执行，不重复上一轮漏共享子树后补的顺序偏离。

Claude在冻结Stage内连续实现Workpack并保留定向测试/收据，只报READY_FOR_REVIEW。Stage结束一次集中离线、一个代表性三镜头pilot（诊断不拼正式分母）、一个新鲜固定分母checkpoint，然后隔离只读复算。Fatal0/Major0后由Codex裁决机器就绪，实际体验/发布签署仍人类完成。当前621b1bf切片与S2/S3义务未被本次范围批准代签；R1/M1/R2依赖门槛保留。

Codex负责总体/详细架构、合同、验收/协调/审核；Claude实现窗口只写允许owner和自检，另一隔离窗口审查，不一边改一边独立自签。Orca可见独立子工作区、Dispatch mailbox回报、保持窗口供用户查看；最多一个实现＋一个审查，接口冻结且owner无冲突才再开第二实现槽。Codex不默认批量代写，窗口数量不是证据。

每次任务含source/spec/acceptance hashes、允许/禁止文件、命令/退出码/原日志、生产调用路径、风险/清理。未知provider/model如实写unknown或self-reported，不能以模型自述证明真实路由。pytest tmp_path保留期不等于实际删除，不虚报清理。失败保留；两次同路线无进展停止复盘；额度/登录/启动失败如实BLOCKED/WAIT_BUDGET，不偷偷换提供商/买套餐。实际人签后立即普通Git推送，不自动发布。


2026-11-12未来V2增量导航：[ADR-15](docs/adr/ADR-15-V2-LIBRARY-NAMING.md)及[33–35](docs/33_V2_PRODUCT_REBASELINE.md)新增候选命名整理目标；本章V1语义、29项与旧设计/收据保持，38/47是未激活增量前的基线，未来候选56/65不反写本章冻结历史。开头状态为当时设计快照，实际签署/在途坐标读取execution-control。

## 2026-11-15｜定向反馈及辅助诊断分层

用户已批准[ADR-16](docs/adr/ADR-16-DELIVERY-FLOW.md)与[docs36执行修订](docs/36_DELIVERY_WORKFLOW_REBASELINE.md)。O1/O2/O6立即作用于新候选的执行规则，O3最小拆分、O4依赖审计及O5有限pilot逐包准入；本节覆盖此前把全部优化一概写成未批准的表述，但不追溯批准docs25的安装树校验次数或性能样本缩减方案。正式R1/M1/R2退出顺序、Stage完成数、189组件及29产品最终分母、真实质量/资源/授权/人签不变。实际开发前置按plans/v1-workpack-development-map.json逐项Gate0验证，不以路线表直接启动产品运行。当前优化组件packet的精确命令/候选/guard/预算仍待root封存ACK。

---

<!-- source: docs/33_V2_PRODUCT_REBASELINE.md -->

# 33｜V2 产品目标调整：视觉素材理解与整理

2026-11-12，CHANGE-V2-LIBRARY-01 / ADR-15。**用户已提出并授权本次产品目标和设计调整；详细合同为候选，未激活 V2 业务 Stage、原件写权限或真实素材运行。** 文档包 v2.0.0 不是产品 V2。当前产品坐标仍读取 execution-control，不改 V1 目标、在途任务、已签范围或429停止规则。

## 产品与核心用户路径

LVW 调整为本地优先的视觉素材理解与整理工作台。带来源的视觉观察共享用于提示词反推、素材描述/标签、可审核命名与归档。优先服务大量本地 DJ 视频及通用视觉素材，同一个 React/FastAPI/SQLite/Ollama 单体；不新建桌面程序、媒体平台或生成引擎。

可信本地入口登记目录及 scope → 分页扫描/受控引用 → 可选本地分析或手工描述 → 中文/英文模板 → 原名/新名/缩略图/依据/unknowns/冲突预览 → 编辑生成新修订 → 确认精确选中项 → 不覆盖改名/同卷归档 → 逐项结果、映射导出、审阅撤销。模型不可用时仍可完成人工描述、计划、应用与撤销；CPU渲染/编辑/预览/执行/撤销不调用模型。

## 本期必须包含与范围外

| 核心义务 | 需求候选 | 生产职责 |
|---|---|---|
| 本地根登记/撤销、分页/取消扫描、原片引用、缺失与重绑定 | R23 | SourceRegistry |
| 图/视频真实描述、来源、人工修订与锁定、unknowns | R24 | AssetDescriptor |
| 中英模板、受控词表、长度/序号/缺值策略、DJ/通用预设 | R25 | NamingCompiler |
| 原新名/证据/缩略图/冲突预览、选中确认、CSV/JSON计划 | R26 | RenamePlanner |
| 不覆盖批量改名、登记范围内同卷归档、幂等/部分成功/取消重试 | R27 | FileOperationService |
| 持久日志、重启协调、可审阅且有冲突检测的撤销 | R28 | FileOperationJournal |
| 资产检索/旧名可查、稳定asset/media/Prompt/Scene身份 | R29 | AssetRepository/FTS |
| 有界大视频profile、严格分析复用、离线模型与无模型人工路径 | R30 | LibrarySampling/既有任务及Provider |

原 R13真实PTS、R14资产/配方、R15 MCP、R16通用批次/恢复/备份、R21对比/QC/JSONL及V1累计回归全部保留。L1–L4是R3/R4内新增工作包，不取代原有子项。

L5独立扩展：watch folders（默认只建议）、显式auto apply、PDF/Office、更多容器/音频、跨卷移动。BPM、调性、曲名识别、ASR、联网识人/演出查询不在核心；不承诺全功能等价RenamerX。现有短视频60秒/256MiB/4帧入口不放宽，MKV/AVI未验证不开放。V3对端数据权威和原V0/V1硬门限不改。

## 真实性与命名语义

每个事实字段保存 value、来源类型、引用及版本、确认状态和unknown原因。视觉事实需要实际帧/时间覆盖；可信技术元数据来自受控探测；人工确认记录用户及来源。inference可展示但不得静默提升为确定事实。creative_intent、风格化Prompt和模型推测不能写入事实字段。

姓名、DJ真实身份、演出/地点/日期/曲名必须有可追溯且经确认的来源；原文件名、OCR、容器标签先是候选，文件创建/修改时间不是演出日期。不能从画面猜BPM/调性/具体歌曲，也不能从像素位移直接断言运镜。

预设固定为：已确认元信息 `{DJ}_{Event}_{Date}_{VisualSummary}_{Seq}`；未确认元信息 `DJ现场_{VisualSummary}_{Seq}`。不预填实际人物/日期。缺值策略按字段配置 omit / pending / block；身份事实默认 block 或 omit，不能要求AI补齐。英文缺失保持unknown，纯CPU模板不伪造翻译。

## 现状核验和复用分层

核验基线56832a43a2beb05f03ea7a00a66e198acfdd19f7，与外部方案b1a9386快照不同。[源码事实与冲突记录](reports/v2-library-design-2026-11-12/change-record.json)绑定文件哈希。外部方案仅作为设计输入。

| 层次 | 可复用内容 | 不能推导的结论 |
|---|---|---|
| 当前源码可复用 | React同源UI、FastAPI、Ollama/资源单槽、Prompt四来源域、受控短片CPU解码、原始模型结果 | media.py refs/paths为字典；图片转PNG、视频复制；source_root_id/relative_path=null。service.py jobs/runs/idempotency内存、Lock串行、128任务。均不证明源库/千文件持久任务 |
| 最终V1通过后才可复用 | R1修订/CAS/SQLite、M1帧证据/Scene修订、R2持久任务/attempt/取消 | docs31和候选DDL是设计输入，未交付部分不得当实现。V2准入重新核对真实schema/owner/迁移版本 |
| V2新增 | 源目录授权、描述修订、纯CPU命名、计划修订、唯一文件写owner、日志/恢复/撤销、大视频profile | 无原件绑定的上传副本只能生成建议，不能写原文件；最多12镜头的shot_batch不承载千文件命名 |

## 合同与验收状态

[架构](docs/34_V2_LIBRARY_ARCHITECTURE.md)、[执行与验收](docs/35_V2_LIBRARY_EXECUTION_AND_ACCEPTANCE.md)、[ADR](docs/adr/ADR-15-V2-LIBRARY-NAMING.md)。机器候选位于 plans/candidates/v2-library 与 contracts/candidates/v2-library；设计快照可哈希审阅，尚不是生产合同激活。

新增 RN01–RN18 与 R23–R30；V2候选累计38+18=56，V3候选累计47+18=65，V1保持29。当前 canonical gates 仍38/47，**只证明旧范围**，不得据其对新增功能签V2/V3。完成独审、pilot依据和正式Gate0激活后才合并候选；不得保持旧30项声称覆盖新增能力。旧收据和失败不改写。

建议可应用率>=90%、事实编造0、覆盖/丢失/内容修改0，1000引用分页检索P95<=1s、CPU预览P95<=2s，均为待pilot校准的新目标；目前无实测、无预算批准、无生产PASS。安全不覆盖/不丢失/不改内容是协议义务，不能通过pilot放宽；旧硬门限不降低。


## 2026-12-03计划覆盖

此前V2/V3候选56/65是CHANGE-V2-LIBRARY-01的历史候选，不回写。CHANGE-PORTABILITY-TO-V3-01将A11从V2累计集合移出、加入V3，并新增PORT01；更新后的未激活候选为55/66，V1当前本机为28。V2业务Stage仍未激活。

---

<!-- source: docs/34_V2_LIBRARY_ARCHITECTURE.md -->

# 34｜V2 素材库与命名整理详细架构

CHANGE-V2-LIBRARY-01 / ADR-15，设计候选0.2（独审集中纠偏）。部署不变；仅设计已落盘，下面文件名与迁移序号必须按最终V1真实布局重新绑定。候选Schema、HTTP overlay、DDL分别见 contracts/candidates/v2-library，均不能自动执行到用户库。

## 唯一owner与生产调用路径

React素材库/命名/操作记录 → 同源FastAPI应用服务 → SourceRegistry / AssetDescriptor / NamingCompiler / RenamePlanner / FileOperationService → 同一SQLite与受管小工件。CLI、本地启动器与MCP共享应用服务，Node仅构建；无Redis、向量DB、微服务、多Agent运行时。

| Owner / 建议模块 | 唯一职责与边界 |
|---|---|
| SourceRegistry / source_registry.py | 本地可信根登记/撤销、权限epoch、root/file稳定ID、卷/文件身份、位置和重绑定；API不接受任意绝对根 |
| AssetDescriptor / asset_descriptions.py | 独立不可变AssetDescriptionRevision、字段来源/确认、unknown、人工锁定；不修改Prompt raw或人工稿 |
| LibrarySampling / library_sampling.py | 只读原片句柄、受控probe/seek/抽帧与覆盖说明；原有短视频上传owner不改 |
| NamingCompiler / naming.py | CPU纯函数，字段白名单/无eval、模板修订、合法名、冻结序号、目录规则；无Provider引用 |
| RenamePlanner / rename_plans.py | 冻结清单/源身份/模板描述版本/目标/排序，冲突图和plan_hash；编辑append-only，旧确认失效 |
| FileOperationService/Journal / file_operations.py | 唯一原片写owner，预检、intent、native no-replace、协调/撤销；模型、API路由、MCP不直接改文件 |
| AssetRepository/FTS、最终V1 JobOwner | 稳定业务引用、当前位置/旧名搜索；通用batch/attempt/lease与单GPU调度，不能借shot_batch12限制承载1000项 |

## 源目录、身份与权限

可信本地CLI `lvw source register` 或现有启动器原生目录选择，通过受限本机IPC提交绝对位置；IPC校验本机用户/启动器会话，仅返回root_id。该命令为计划，不是已实现入口。浏览器/API/MCP只接root/asset/file/plan ID及相对展示位置，错误/导出不泄漏绝对根或凭据。登记默认read/list，analyze和rename_archive分别显式授予；撤销递增permission_epoch，所有旧确认失效。绑定不等于写授权。

首版只支持经验证的本地Windows NTFS、普通文件及同卷登记根；拒绝UNC/映射网络卷、symlink/junction/任一reparse祖先、ADS、跨卷、身份未知、大小写敏感目录未验证配置。硬链接多名称共享同一物理对象时，业务记录仍分开；第一版标aliased只读，拒绝写入，不能自动合并/删重。content hash相同但不同file ID的普通副本分别登记。

三种身份分离：source_file_id业务引用；volume_serial+file_id_128物理身份；sha256内容身份。额外记录root身份/epoch、原始相对路径、size、creation/write/change时间和校验版本。路径变化不改变业务ID，内容变化产生新binding/分析修订，旧hash/Prompt/Scene不改写。缺失标missing，权限撤销permission_revoked，歧义needs_attention；重绑定必须用户选择登记根、逐项重验hash/身份，不能按basename自动找同名替代。

本机会话由可信启动器/CLI通过一次性受限IPC引导，秘密不放URL查询、日志、CSV或MCP结果。API保留loopback、Host、精确Origin校验；写请求额外校验会话、CSRF随机头、root scope/epoch、plan确认。Cookie采用HttpOnly/SameSite=Strict；loopback HTTP的安全边界须本机威胁模型和实测，不宣称TLS保护。跨站同host不同port仍须严格Origin拒绝。浏览器会话绝不自行授予root。

## 分页扫描与大视频profile

扫描有持久scan_id、固定root/epoch、cursor、发现/已核验/unsupported/missing计数，分页keyset默认100/上限200；续扫cursor绑定scan及root版本。逐目录有界队列与检查点，不一次列出全部库；取消在枚举/4MiB hash块间检查并保留已登记项。扫描期不推理，size/mtime仅快速线索，首次完整hash必须单独完成后才允许分析复用或写操作。暂不支持的后缀记录unsupported，不因质量失败换素材。

候选library-sampling/0.1：保留PRD现有长片<=2h/20GiB设计范围，原片受控引用；图片仍JPEG/PNG/WebP，视频首批MP4/MOV及经probe白名单的codec，MKV/AVI不隐式放开。大小超过256MiB走新入口，绝不上传/复制整片。probe<=15s/256KiB输出；hash单流4MiB块/单文件候选1200s；默认4、最多8个稀疏窗口，每窗口seek/decode候选<=10s，总抽帧<=80s、索引<=16MiB、原帧<=8294400像素、送模型长边<=768。超限/seek失败/无索引显式失败或人工选择区间，不降级整片无限扫描；不对每镜头重扫全片。

读取期使用可证明稳定的只读原片句柄并校验读前后身份/size/hash一致；记录实际PTS、time_base、有无索引、实际观察区间及未观察区间。稀疏采样不证明整场事件或连续动作。GPU仍一个槽，沿用最终V1硬限制（GPU<23552MiB/RAM>=2048MiB、取消/释放及分析420s/释放30s）；profile预算为设计候选，pilot前不对外宣称可用。不足帧不复制填满；逐实际帧Provider动作计量，上限8，自动重试0，不能在模型失败后改用其他素材。

## 可复用事实与修订

analysis_key覆盖原片sha、实际帧hash/PTS、sampling_profile版本、model_digest、analysis_profile/schema/analysis_template版本和配置hash。复用必须精确匹配；旧分析缺字段显示insufficient，可显式补充产生新raw/description修订。Naming template版本仅参与plan_hash，不改变analysis_key；模板渲染变化不重发模型。创作模板升级与分析模板升级分开。

Description头用If-Match CAS；机器候选与人工修订分离，显式采纳，锁字段不能被后台重分析覆盖。FieldFact={field,value,source_kind,source_ref,source_revision,confirmation,coverage}；source_kind只允许observed/trusted_metadata/user_confirmed/candidate/inference。后两者不能作为确定身份/日期，creative_intent禁止进入事实结构。人工不必填满未知；unknowns为结构化field/reason。

## 命名编译、冻结计划和确认

字段白名单为DJ/Event/Date/VisualSummary/Subject/Scene/Action/Width/Height/Seq；自由表达式、函数、路径插值、Shell与URL不支持。Date只来自已确认事实；技术Width/Height来自probe。模板输出stem，不允许用户改扩展名；原扩展名原样保留，输出不借扩展名转换格式。对无英文事实明确缺值，不伪翻译。

目标stem采用NFC、控制字符与Windows非法字符拒绝；设备名含扩展名、尾点空格、点路径、分隔符、ADS全部拒绝。路径每组件候选<=240 UTF-16单位，完整路径候选<=240单位（含服务端根）作为保守第一版规则，超出明确PATH_TOO_LONG，不截断扩展名/UTF-16代理对。最终支持范围由native pilot冻结，不能改永久long-path配置。

冲突key采用volume+目标parent file ID+NFC/casefold保守键，再加native文件系统大小写核验；这是额外拒绝等价名策略，不声称NTFS自动Unicode归一化。原始路径字节/大小写完整保留。中文/英文受控词表版本固定。序号按冻结原始相对路径的NFC/casefold、source_file_id稳定排序分配；选中子集保留原Seq，不按执行先后重编号。截短时保留固定hash后缀并再次全量碰撞检查；默认冲突阻止，可显式选择确定性后缀后生成新修订。

plan包含全部有序item、旧/目标root与相对路径、源身份与hash、root epoch、description/template修订hash、词表/编译器版本、缺值/长度/冲突策略、依赖图和临时名计划；编辑创建新revision。canonical JSON采用UTF-8、sort_keys、整数与规范UTC、禁止NaN/重复key；hash不包含自身hash、会话秘密或缩略图blob。选中项hash由plan_hash和按plan顺序的唯一item_ids组成。最大1000项/计划，超出显式分批，不能静默截前1000。CreatePlan的target_root_id=null表示保留各自原root/父目录；指定target_root_id且target_relative_directory=null表示该登记根本身，其他目录必须非空安全相对路径。

UI展示original/proposed/thumbnail/evidence/unknown/conflicts，csv/json导出同一plan_hash并转义CSV公式前缀，附第三方剪辑工程路径可能失效提示和旧新映射。导出无秘密/绝对根。确认生成短时一次性服务端record，绑定会话、plan revision/hash、选中项hash、root epochs和到期（候选10分钟）；编辑、选择变更、撤权、源变化使其失效。apply要求If-Match、Idempotency-Key、plan_hash、精确选中项和确认token，不能以可猜ID作为授权。相同幂等键+完全相同请求重返原operation，不能再消费确认；不同payload返回409。恢复/重试是新的受审核计划，不自动复活旧token。

## Windows不覆盖协议与并发边界

候选native adapter使用源DELETE访问句柄、FILE_ID_INFO核对身份，目标parent句柄固定，SetFileInformationByHandle(FileRenameInfo, ReplaceIfExists=FALSE)处理目标同名争抢；禁止os.replace、ReplaceIfExists=TRUE、跨卷copy fallback。每个祖先需原生reparse/卷/身份检查和防替换句柄策略。原生共享模式拒绝其他写/删除句柄以稳定内容；不满足时FILE_BUSY，不偷偷降权。**这些是需要目标Windows试验证实的方案；WSL路径检查或SQLite测试不证明该原语/祖先防替换/flush已有效。**

写owner对root/file ID持有进程级及数据库lease/fencing，实际文件动作保持单写槽。lease过期不自动启动第二writer：必须确认旧执行进程已退出并协调未决步；DB token不能阻止仍持native句柄的旧worker改磁盘。无法证明custody时needs_attention。启动恢复必须先排空未决操作再允许新apply。

预览前、确认前、每个实际磁盘步骤前都核对root/epoch、source物理身份/内容、权限和目标父；持稳定句柄完成本次hash与rename，异步文件编辑不能穿过检查后继续。exists仅用于预览，不是不覆盖保证。动作后核对目标file ID与content SHA，不符停止该依赖组件并记录needs_attention；不自动删任何对象。

冲突图按目标占用依赖排序。只改大小写、交换/环形必须先将该强连通组件所有源以native no-replace转到**原同目录**唯一临时名，再逐个转目标；所有原件的每一步intent先落盘。选中项必须包含依赖闭包，否则SELECTION_DEPENDENCY_CONFLICT；不移动未确认项。临时名冻结在计划并在DB保留，磁盘不预建占位文件，以no-replace直接移入；争抢则拒绝/重规划，不随机更名绕过确认。普通链按空位逆序。失败时保留可定位临时件，不承诺整组件原子。目录本身不改名、不递归删除；归档只往已存在且已登记/核验的同卷目标目录，首版不自动创建目录树。

## 操作日志、崩溃协调、取消与撤销

计划revision不可变；operation状态：queued→running→succeeded/partial/failed/cancelled/needs_attention；崩溃进入reconciling，不把文件动作不明标failed可直接重试。item状态：planned→intent_durable→staged→moved→committed；任一步可进入conflict/needs_attention，未开始项cancelled。每一步记录单调event_seq、step_id/attempt/fencing、旧/临时/目标位置、预期身份/hash/实际观察及错误。终结计数和成功计数分开。

| 崩溃点 | 磁盘/DB核验Oracle | 恢复决定 |
|---|---|---|
| intent提交前 | 无持久intent且未授权执行该步 | 不运行磁盘动作 |
| intent提交后、rename前 | 仅旧位置含预期身份/hash | 记录可继续建议，须现有效授权；不默认恢复推理/自动重放 |
| 临时rename后、event提交前 | 仅冻结临时位置含预期身份/hash | 补记录已发生stage，继续需有效执行范围；否则保留待确认 |
| 最终rename后、DB提交前 | 仅目标含预期身份/hash | 短事务补记位置/索引/commit，绝不再次rename |
| DB声称完成、文件后来变化 | 目标缺失/被改写/多处同ID | needs_attention，保留全日志与对象 |
| parent退出但child未证实停止 | 句柄/进程归属或未决I/O未知 | 阻断新writer，不抢租约、不清理未知进程 |

SQLite短事务先持久化intent（WAL及synchronous策略在pilot验证），事务外磁盘动作，动作后短事务提交event/source_file当前位置/旧名历史/FTS；stage成功同样先登记临时位置，再推进组件后续项，防止环形改名时DB仍占用旧路径唯一键。系统不把SQLite与文件系统说成一个事务；断电耐久超出已验Windows/文件系统flush范围时明确UNPROVEN。

部分成功保留；取消阻止新的组件/步骤，当前已发生动作必须完成身份核验、journal收尾和临时位置登记，不标“无变化”。不保证取消能回滚整批；取消处理中展示真实状态。显式重试只选择未成功且状态可唯一判定的项，成功项不重复；新attempt/plan/确认绑定原操作链。

undo是新反向plan，引用原operation/item/event，逐项验证当前目标仍原物理对象/同内容、原位置空闲、权限及卷；预览/确认/执行使用同一协议。占位、改写、丢失、权限撤销逐项拒绝。反向操作同样可取消/恢复/部分成功；原日志从不删除。内容hash、asset/media/Prompt/Scene IDs和历史revision不因位置变动而改变。第三方工程路径不自动修复，提供映射并清楚提示影响。

## 数据迁移与备份

[candidate DDL](contracts/candidates/v2-library/storage-additions.sql) 是在原storage.sql上可编译的增量设计，不是已部署数据库；版本号写NEXT_VERIFIED_SCHEMA而非写死2/3。新增source_root/source_file/asset_source_binding、description/template heads+append-only revisions、rename plan/item、operation/event、name_history。唯一约束/FK/check保护引用和命令幂等，复杂事实/计划hash/路径/状态机由同一service校验，不能声称DDL单独证明。

R3-L1前重新审计最终V1schema，映射真实表/迁移版本与Job/Attempt；一致性backup API快照+manifest+integrity/FK验证，事务迁移失败回原库/旧代码，拒绝旧代码写新schema。不得对用户库试跑候选SQL。R4-L3前版本兼容fixture覆盖每个supported V1 snapshot。

恢复DB前停止全部file writers并确证退出；保留不随旧DB回滚的受控journal旁证（candidate设计为每步append-only有界镜像、绑定operation/event hash）。若镜像和DB不同、manifest记录未决操作或已有后续文件动作，先全量协调相关ID，标needs_attention，不覆盖唯一新journal；恢复旧DB本身不回滚磁盘。如何证明旁证flush/保留/容量由L3 native pilot冻结，未证明前禁止自动恢复后写操作。

## 稳定错误、API与MCP

400 INVALID_REQUEST；401 LOCAL_SESSION_REQUIRED；403 ROOT_SCOPE_DENIED/ORIGIN_FORBIDDEN；404 SOURCE_MISSING；409 TARGET_EXISTS/PLAN_STALE/IDEMPOTENCY_CONFLICT/SELECTION_DEPENDENCY_CONFLICT；412 ETAG_MISMATCH；428 IF_MATCH_REQUIRED；422 INVALID_NAME/PATH_TOO_LONG/FORMAT_UNSUPPORTED/SOURCE_IDENTITY_CHANGED/CONTENT_CHANGED/CROSS_VOLUME/REPARSE_FORBIDDEN/FILE_ID_ALIASED；423 FILE_BUSY；507 DISK_FULL；503 MODEL_UNAVAILABLE/RESOURCE_BUSY/NATIVE_CAPABILITY_UNPROVEN；operation项出现JOURNAL_UNPROVEN/RECOVERY_AMBIGUOUS时needs_attention。对原生未知错误保留脱敏native code+UNKNOWN，不伪装重试成功。权限/路径失败在模型/磁盘动作前拒绝。

HTTP增量放在/api/v2/library、asset-description-batches、naming-templates、rename-plans、file-operations，独立LibraryTask DTO，不改旧strict Job枚举/字段与/jobs/batch body。HTTP overlay只添加不相交路径与Library_前缀components，冲突即拒绝合并；旧接口回归逐字段比对。列表opaque cursor绑定筛选/排序/快照，默认100上限200，稳定tie-break为ID；写head必须If-Match；命令幂等绑定会话/route/key与payload_hash。

MCP先增加受控describe_assets（需analyze scope）、preview_rename（独立naming_preview scope，CPU并可保存预览计划，绝无文件写权）、get_rename_plan/get_file_operation（read）。旧analyze绝不包含rename/apply/undo权限；本期MCP无文件写工具。只接受ID及相对结果，不接任意路径/SQL/Shell。实际MCP客户端真调用属于R4-L4，设计Schema不代表已验。

## 参考及未验证边界

Windows官方说明：ReplaceIfExists=FALSE在目标已存在时返回错误，目标RootDirectory可采用目录句柄；这是候选原语选择依据，不是本机race/flush验收。[FILE_RENAME_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info)。物理身份由卷号与文件ID组成，需本机API能力试验：[FILE_ID_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info)。名称边界另见[Windows命名规范](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)。数据库备份采用[SQLite backup API](https://www.sqlite.org/backup.html)，其数据库事务不涵盖媒体文件动作；[atomic commit](https://www.sqlite.org/atomiccommit.html)不构成跨文件系统事务承诺。

缩略图由受控CPU派生或复用已抽取帧，key为source hash/PTS/renderer版本，候选单图<=1MiB、全局LRU<=256MiB，仅清理LVW自有缓存；分页不重新扫描/解码全视频。缓存与采样预算均需pilot冻结。

## 设计0.2｜独审集中纠偏后的线协议

### 描述/模板头的强ETag

GET /api/v2/assets/{id}/description、GET /api/v2/naming-templates/{id}及其revision/create成功响应在HTTP **ETag header** 返回当前可变head的强值，body仍是该head指向的不可变revision，禁止临时给strict revision加未声明etag字段。ETag为带引号的 `lh:` + SHA256(canonical JSON {version,store_epoch,aggregate_kind,aggregate_id,head_revision_id,head_content_sha256,head_sequence})；客户端视为opaque并原样传If-Match。Header必须与同次读出的body revision一致。

成功新修订在同一短事务递增head_sequence并CAS更新head；revision POST返回新head的ETag，后续写用该值。无If-Match返回428，单个精确旧值返回412且不追加revision/不移head，弱值W/、通配*、列表值返回400。新模板只允许If-None-Match:*创建不存在ID，已存在412；返回ETag供第一次编辑。store_epoch在迁移时生成，DB恢复后先更换epoch并废弃旧会话/确认，再协调未决文件；旧etag不能跨恢复复活。头表/epoch的候选载体见DDL，语义与wire例子见semantic-rules.json；尚不是HTTP运行证明。

### 冲突预览与可执行目标保留分离

rename_plan_item不对target_path_key做唯一约束；重复目标的所有源条目都必须持久化，并在预览/分页/完整CSVJSON保留冲突。预览保存成功不表示可apply。确认时按精确选中项重新核对依赖闭包及目标：未选中的潜在重名可通过取消选择排除，但所选目标之间仍冲突、或未选中源实际占位则阻止确认/应用；不得偷偷丢项或改号。

file_target_reservation独立承载可执行目标的唯一(volume,parent_file_id,target_key)，stage/final两类都登记；在一个短事务中查幂等键、验证确认、建立operation并领取全部所需目标保留。第二个重复目标返回409 DUPLICATE_TARGET并回滚事务，完整预览不变，磁盘动作0。保留成功只是协调约束，不能替代native no-replace。未决原writer未确证退出/步骤未协调时不得清空保留，租约到期不构成释放证明；释放留journal事件。

### LibraryIntent与旧Job兼容投影

LibraryIntent是内部版本化载体，经library_job_intent关联**同一个持久job.id**；scan/describe/file_operation父任务均映射旧kind=batch，描述子任务仍analyze。完整映射见job-compatibility.json，旧Job schema和/jobs/batch请求不改。LibraryTask允许reconciling/needs_attention，但旧Job分别投影preparing/interrupted（后者error_code=RECOVERY_AMBIGUOUS），绝不泄漏新枚举。canonical progress_done=terminal_count、progress_total=固定总项；扫描枚举尚未封存时为0/0，不用动态发现数冒充完整目录总数。

旧GET /jobs及/jobs/{id}保留同ID的canonical batch表示、权限过滤和所有旧字段；library父任务result_ref=null，结果经新领域接口读取，不能让旧UI把operation当ModelRun。纯CPU任务不申请GPU，resource_state=released；describe父投影实际active child状态，未知仍unknown。旧cancel按内部intent派发同一领域owner，file_operation不继承旧analyze权限，须发起会话或明确操作控制权限；取消只停后续并收尾已授权副作用。旧retry对library父返回409 LIBRARY_RETRY_REQUIRES_REVIEW，不盲推理/重放磁盘；旧/jobs/batch无法提交任意LibraryIntent。

### 显式重试关系

新增POST /api/v2/file-operations/{id}/retry-plans，If-Match绑定当前operation，body指定失败/未开始项和last_event_seq。仅原writer已确证退出、operation终态且位置已唯一协调时可生成；成功项禁止加入，needs_attention必须先解决歧义。staged项从journal证明的当前临时位置作为新source_relative_path，不假装还在原名，UI显示该位置及原目标。

新plan的retry_of_operation_id、retry_base_event_seq及每项retry_of_item_id/retry_from_event_seq都进入plan_hash；目标/模板/描述版本保留可审阅，后续编辑仍新revision，需全新确认。原operation/events不更新为成功，不重复成功项。普通重试不借undo_of字段；重试一个失败undo时direction仍undo，undo_of仍指原正向操作，retry_of指这次失败的反向操作，两条关系分开。所有依赖闭包和目标保留仍重新核对，不能复用旧token或legacy Job retry。

### 真实调用与耗时的公开投影

LibraryTask.accounting_ref指向同任务的GET /api/v2/library/tasks/{id}/accounting及/accounting/items（默认100/最大200，opaque cursor与snapshot一致）。汇总区分planned/discovered/reused/model_attempted/failed/not_attempted资产数，Provider尝试数与实际观察调用数分开；逐资产关联source_file/child_job/attempt/model_run/analysis_key和动作ID、复用/未尝试/失败状态。多个显式重试是独立task/attempt，累计费用可沿retry关系查询，禁止重复合并成功调用。

统计来自真实attempt/Provider账本与观察记录，未知实际调用数/未测时间为null，accounting_complete=false；不能把缺证据写0。分别报告scan/hash/probe/decode/inference/preview/file_operation/cleanup耗时；扫描发现数不是完整目录覆盖，未封存只展示阶段计数。CPU模板/预览/apply/undo的0模型调用须真实账本证明，非UI推断。只读统计不返回凭据/绝对根；新DTO不改变旧Job字段。

描述修订显式携带typed tags（TagFact：label/language/source_kind/source_ref/source_revision/confirmation/coverage），facts按(field,language)唯一，标签按规范label/language及来源合并展示但保留证据，不用无来源字符串覆盖人工标签。facts_json与tags_json分别保存；整个tags路径可锁定。NamingCompiler按模板语言选择同语言事实或语言无关技术元数据；bilingual缺任一所需语言仍按缺值策略处理，绝不隐式翻译。标签候选/推断显示其域，不自动升级已确认事实或进入命名确定字段。

---

<!-- source: docs/35_V2_LIBRARY_EXECUTION_AND_ACCEPTANCE.md -->

# 35｜V2 开发执行包、验收与人工门槛

设计候选0.2；本次DOCS_VALIDATED仅指文档/Schema/计划确定性检查，不是V2业务开工或产品PASS。数据目录尚未指定，真实素材路径null，模型/GPU/源文件写入授权none。现有V1母授权不能扩用至V2。

## 工作包依赖与原路线映射

```mermaid
flowchart TD
 D0[V2-D0 本次目标/候选设计] --> G0[设计独审与Stage合同冻结]
 V1[原S3→R1→M1→R2完整前置] --> G0
 G0 --> L1[R3-L1 源目录/素材库]
 L1 --> L2[R3-L2 描述/命名模板/预览]
 L2 --> R3[保留PTS/配方/对比/QC/JSONL及R3集中门槛]
 R3 --> L3[R4-L3 文件操作/恢复/撤销]
 L3 --> L4[R4-L4 批次/FTS/MCP/离线/质量回归]
 L4 --> H[独审/人工体验/版本签署]
 H --> L5[L5 独立后续目标]
```

| 包 | 修改owner、依赖与输出 | 原R3/R4对应义务 |
|---|---|---|
| V2-D0 | root串行设计/合同/验收；候选SQL/DTO/overlay/需求用例/覆盖/提示词/pilot；独审只读候选 | 不推进R3/R4产品子项，不激活V2 |
| R3-L1 | 最终V1 Storage/Job验收后；SourceRegistry、引用/分页扫描/缺失/重绑定、稳定ID、迁移与受限本地登记入口 | 扩展原R3资产/FTS子项；原真实PTS/切镜仍单独交付 |
| R3-L2 | L1；AssetDescriptor/LibrarySampling/NamingCompiler/RenamePlanner、描述锁定、纯CPU预览/导出/确认、DJ预设 | 扩展原资产、对比/QC/JSONL子项，保留配方和原A13/A14/A17/F06/X04/X06 |
| R4-L3 | L2/R3机器及必要人签；native文件能力pilot后才允许隔离fixture写；journal/不覆盖/同卷/恢复/撤销 | 新文件副作用义务，复用原R4任务/备份基础，不能用原batch PASS替代 |
| R4-L4 | L3；通用batch/取消/lease/恢复、FTS旧名、真实MCP、离线模型/人工、质量与累计56项 | 原R4 MCP/批量/备份/累计回归全部保留 |
| L5 | 新合同/样本/权限后才开；watch/auto apply/PDF/Office/更多容器/音频/跨卷 | 非核心门槛，不自动引入依赖 |

产品进度仍用execution-control旧R3/R4各0/4；L1–L4是工作包依赖而不是偷换已验分母。正式Stage packet将原子项与新增义务共同列入固定验收矩阵。V1仍29项，候选V2=旧38+RN18=56、V3=旧47+RN18=65；不改历史21/30/39和后来29/38/47收据，当前canonical gates未激活新增范围时不得称扩展V2_ACCEPTED。

## 固定候选用例与生产Oracle

机器用例含明确入口、negative、终态和清理证据：[候选用例](plans/candidates/v2-library/acceptance_cases.json)。RN01引用与副本；RN02事实来源/锁定；RN03确定性/零模型调用；RN04名称边界；RN05目录/身份/并发拒绝；RN06大小写/环形/同卷；RN07故障与部分成功；RN08崩溃协调；RN09撤销；RN10通用批次幂等/取消；RN11稳定引用与旧名；RN12离线/人工/MCP越权；RN13千资产性能；RN14旧门禁回归；RN15大视频有界采样；RN16本地会话/精确确认；RN17迁移备份与外部文件协调；RN18独立DJ/通用质量。

边界均测exact和one-over；测试必须走共享服务和public入口，不只常量/文件/HTTP200。应用/撤销核对原始文件集合、每项物理身份及全文件hash、原目标占位者hash、old/temp/target最终位置、DB/events/FTS引用和无未登记临时件；发生ambiguity则保留隔离根，不清理掉问题证据。确定性模型计数由Provider账本/日志证明，不以模型Mock计数冒充真实零调用。无模型人工计划另用真实禁用Provider入口验证。

## 有界pilot与真实样本计划

现在不读取/扫描私人媒体。先设计30个不同授权真实样本ID，路径、许可、SHA、model_digest均待用户指定后绑定。开发18：D01–D12 DJ视频（含>256MiB、VFR、黑场、频闪、近似场景、缺身份）、D13–D15通用视频、D16–D18通用图片；独立留样12：H01–H08 DJ视频、H09–H10通用视频、H11–H12通用图片。至少D01/D02/H01/H02是>256MiB、<=2h/20GiB；实际分布待许可/媒体能力核验，不用虚构文件填分母。重复内容不同路径作为附加文件操作fixture，不代替30个不同质量样本。

独立标注先冻结可见事实、unknown/禁猜字段、允许摘要和缺值策略；按采样覆盖标注而非事后挑帧猜答案。实现者只看开发集，留样文件hash及密封标签由独立实例保管，首次正式运行前root仅核对manifest/分母。模板/模型调优不看留样答案；拒答/不支持/超时仍占固定分母，不换样、不拼运行。样本授权必须包含本地只读分析权限；可改名fixture是另一个明确范围。

pilot设计：隔离、非私有复制fixture，不触原件；选择4个开发样本（DJ短片/大视频/通用视频/图片），max24实际逐帧模型动作、自动重试0、单GPU、每资产分析<=420s/释放<=30s、整个批次候选<=3600s。CPU native文件原语probe用单独人工指定临时根，最多32新fixture、200次动作/600s、零模型，验证身份/no-replace/祖先替换/锁/仅大小写/环形/flush。**这些是提议预算，不是本次已获运行授权或已运行。** 任一越界/清理不明停止，真实固定30运行预算依据pilot实测再单独冻结，不能默取24槽或V1余额。

质量候选：建议可应用率>=90%，开发集与留样分别统计，18个开发样本至少17可用、12留样至少11可用且总体>=27/30（分别门槛更严格时同时满足）；事实编造=0。可应用定义为完整允许事实+合法模板+无未经确认身份字段+人工仅需接受或非语义格式微调；重写事实算失败。人工只判断不可机器化内容，不承担hash/回归/字段核对。安全覆盖/丢失/内容修改=0是不可豁免协议义务。

性能候选：目标Windows1000引用，page100，至少30次独立查询与30次1000项CPU预览，nearest-rank P95<=1s/2s；预热/冷缓存分别报告，排除首次完整hash、probe、解码、推理并分别计时/内存/I/O，不用排除项掩盖总耗时。所有数字状态为PROPOSED_PENDING_PILOT，不宣称已达标或已获新质量阈值批准；若pilot不支持，保留失败、修订提案后再冻结，不能降低旧硬门限或删除分母。

## 故障矩阵及执行顺序

离线合同负例→原生隔离文件能力pilot→受控故障fixture→代表性4素材pilot→冻结同候选完整矩阵/独立标签→正式固定分母checkpoint→隔离复算→人工体验→版本签署。Stage内L1/L2等连续小包只定向自检，Stage末一次集中检查，纠偏同根因统一汇总。独审不得直接修候选后签通过。

原生故障至少：文件锁、目录ACL撤销、磁盘满、目标并发创建、root/源文件/目标父替换、preview后改写/移动、镜像journal不可写、DB busy/commit失败、进程终止在intent后/临时后/目标后DB前、undo同样三边界。每种保留stable错误、实际磁盘/DB/sidecar快照和进程归属；测试仅终止自己创建并校验PID/birth的进程。无法安全制造的故障标BLOCKED，不以mock冒充对应native证据。

## 人工验收与当前停止条件

R3：同一正式React入口体验登记/缺失/重绑、描述来源与unknown/锁定、中英预览/修改/冲突/导出，手工无模型路径；不能要求用户学Comfy。R4：人工指定隔离样本根，核对计划及选中范围后体验apply/取消/部分成功/重启协调/撤销/旧名检索；原件实写单独授权，默认fixture。最终V2质量体验/版本发布签署分别记录并普通Git同步，不以文档、机器或独审替代。

实现提示词与独审提示词见候选目录 prompts.md；冻结packet必含候选/合同/样本/工具/hash、允许文件、固定分母、预算、原件scope、清理、退出和移交。任何429立即停止WAIT_BUDGET，不换账号/模型/Harness/Codex接手；本次V2文档任务不恢复当前V1 correction04。没有native能力/外部文件授权/留样/预算/独审，保持对应门槛未通过。

设计0.2将独审两项Major和四项Minor一次纠偏：RN02/RN16增加描述/模板ETag正例与stale无写入；RN04保留所有冲突预览行且执行保留拒绝重复；RN10明确旧Job投影/精确重试；RN12/13加入分页accounting的真实调用/未知耗时展示。用例ID、18项分母与尚未批准的指标不变。


## 2026-12-03可移植性范围覆盖

本文件前述56/65为旧候选快照；`tools/verify_v2_library_design.py`仍只核对该旧基线。按ADR-28，R3/R4本机素材库、命名、归档/撤销、批量、MCP和数据库恢复保持；A11跨目录/用户恢复与依赖发行可移植要求不在V2。新版未激活候选见`plans/candidates/v2-library/release_gates.portability-deferral.overlay.json`（55/66）；业务仍未激活。

---

<!-- source: docs/36_DELIVERY_WORKFLOW_REBASELINE.md -->

# 36｜面向用户交付的流程与实施计划修订

> 当前效率增量已由ADR-17批准，执行docs37/38；本章OPT-A等是原修订快照，实时状态读取execution-control。


2026-11-15生效，CHANGE-V1-DELIVERY-FLOW-01 / [ADR-16](docs/adr/ADR-16-DELIVERY-FLOW.md)。这是现有治理的增量，唯一坐标仍为execution-control；设计、实施、机器检查、独审、人工签署和发布分开。

## 执行闭环

冻结小而完整的owner/义务/允许文件 → 封存候选及受控定向运行计划 → 定向单测和合同负例 → 实现收据 → 集中独审与同根因纠偏 → 相关子树/固定集合checkpoint → 已准入单源真实pilot → 新鲜完整真实验收 → 必要人工签署及普通Git同步。

静态检查用于提前发现形状问题，不作为无限推迟定向执行的前置。已知硬阻断不禁止在相同冻结范围内做隔离、受控的定向复现和修复验证；它继续禁止依赖该义务的真实动作、通过或发布。每次定向运行仍有精确命令/选中节点/guard先行/有限预算/候选与原始日志绑定；不能直接运行未封存pytest。定向结果不计为固定189或产品29通过；固定集合不删、不跳过、不以旧结果拼接。Stage仅在完整条件满足后通过。

## 阻断与辅助技术债

任何生产安全、隐私/授权、原件/人工稿、实际资源泄漏或未知清理、假绿、必要结果或身份缺失、公共入口绕过、固定集合/阈值漂移继续Fatal/Major阻断。

辅助附加诊断仅在真实运行已经FAIL且原始错误、必要raw结果、身份/授权、实际清理事实均可靠时，才可由隔离审查按[机器政策](plans/v1-delivery-workflow.json)评估为Minor；未知信息、实现者自述、只有文件存在、没有执行证据均不能满足例外。Minor登记owner、风险和退出条件；不是忽略失败或补造PASS。旧审查与失败保留，新合同复核不得倒填旧结论。

## 最小架构切分

| 职责 | 必须负责 | 当前调整范围 |
|---|---|---|
| native platform adapter | Windows原HANDLE/Job/进程身份与平台原语 | 复用已有broker/custody，不因流程调整重写生产代码 |
| run lifecycle owner | 原始截止时间、准入/取消/停止、真实资源归属 | 保持唯一owner及原合同，薄接线另冻范围 |
| evidence recorder | 可信原始命令/结果/失败码、候选绑定、有限落盘与失败状态 | 原始结果和必需事实不可省；辅助重复诊断按政策分层 |
| fixture-owned cleanup | 测试创建对象的独立有限收尾 | 优先从巨大测试文件最小提取共用辅助函数，新的helper必须进入源码/导入依赖pins |

不引入新的调度平台、服务、消息队列或重复日志框架。单Workpack单实现owner；共享合同/迁移/状态机串行；当前每空间1、项目3个Agent限制不变。

## 逐步落地与退出证据

1. **OPT-A：当前接续准备。** 保存correction23 WIP，核对新义务分层，独立复核阻断与技术债，冻结第一个受控定向计划。当前[优化组件合同](reports/workflow-rebaseline-2026-11-15/optimized-n1-01/contract.json)仅DOC_READY，未允许导入候选或运行。
2. **OPT-B：当前关键路径收口。** 在新packet下完成仍阻断的N1错误/清理修复，复用23有效改动；必要时最小夹具拆分；定向事实驱动修复而非只提交AST报告。
3. **OPT-C：集中审查与接线。** 独审复核当前候选，固定189checkpoint、清理及原生准入实际闭合，再实施N2薄接线。Minor辅助细节不得无理由扩大成新平台工程；关键未知继续阻断。
4. **OPT-D：垂直切片依赖审计。** R1-A/B最小存储/修订 → M1-A时间轴/边界 → M1-B逐镜头人物/场景/动作与最小串行任务 → M1-C草稿/导出及R2完整恢复/运行包。映射见[开发准入表](plans/v1-workpack-development-map.json)。这是目标开发优先级；每次实际写入先验证对应Gate0与前置，正式R1/M1/R2退出依赖不改。
5. **OPT-E：真实主链。** 安全离线前置和子授权具备后，单个代表性输入跑父托管→服务→分析→取消/释放，再扩大固定质量/资源/故障矩阵。单源不代替最终分母，不扩母授权预算。

S3原质量、兼容/安装回滚与最终交付义务保留。每条依赖分别标记设计/离线编码/本机运行/正式出门，不将包装完成一律作为无依赖代码设计的前置，也不以预备线绕过人签或同时启动两个产品Stage。公共接口未冻结时只允许只读准备。

## 集中纠偏与证据成本

审查台账逐项写生产/夹具/证据层、实际影响、所需oracle与退出条件；一次审完同根因。连续两轮门禁无推进先复核范围/架构/Oracle，再派发，不只增加correction编号。可在同Stage内继续低风险Workpack，集中执行正式checkpoint。遇到硬阻断立即停止依赖动作。

未变生产源码用Git/blob/hash与已审范围/不确定性复用；改动夹具与共享路径必须新验。历史报告只引用路径/哈希，不递归复制。源码、证据交付、导航文档commit区分；文档只改不自动重跑模型。运行证据只有明确影响证明才可复用，不跨运行凑正例。

度量：通过独审的Workpack总成本、真实定向反馈耗时、有效审查/修复轮数、等待队列和可体验链路，不以行数/提交数/静态检查数当产出。本轮不增加庞大指标平台。

## 下一门槛

近期目标是OPT-A的可执行受控定向计划与新合同义务复核，不是重跑旧23或宣布N1通过。原global预算、429首次停止、禁止隐式接手、隔离独审和必要人工签署不变。阶段/版本完成数保持历史原值，V2/V3业务未激活。

## 确定性制度检查

`python3 -B tools/verify_delivery_workflow.py --self-test`检查批准、固定集合/历史pins、Stage/完成数不变、前置顺序和Minor资格负例。它不执行产品、不判断真实证据、不宣布Minor或Stage通过。既有verify_governance和verify_v1_plan继续验证原治理/产品计划；FULL_SPEC仍用tools/build_full_spec.py生成。

辅助义务改版不要求永久保留旧辅助断言形状：固定189个测试身份/顺序不变，仅允许将被新规范明确替代的辅助断言映射为“可靠FAIL、必要原始事实、实际清理和Minor资格”的新Oracle。逐条记录旧/新义务及独审，不删除安全断言、不跳过用例；旧规范运行和新规范运行分别绑定版本。

---

<!-- source: docs/37_DELIVERY_EFFICIENCY_SPEC.md -->

# 37｜设计—实现—验证协作规范

## 2026-12-04｜个人视频MVP的验证与Harness限界

按用户批准的[ADR-29](docs/adr/ADR-29-PERSONAL-VIDEO-MVP-PLAN.md)，MVP的目标是交付产品闭环，不是交付一套验证平台：

- 先复用现有代码、启动器、公开入口、单测/类型检查/构建和真实运行收据。
- 每包以“一个成功用户路径 + 会造成实际损害的关键失败路径”为检查中心；只验证受影响义务。完整图片/视频质量集和正式版本出门集中检查，不逐包搬进MVP。
- 不为MVP新增通用Harness、进程执行器、watchdog、ACK服务、收据数据库或多层证据汇总。若现成工具不能做最小检查，先用一次有界人工命令并保存原始退出结果；只有已发生的真实风险证明复用工具能明显减少成本时，才另提工具变更。
- 轻量不等于假绿：测试必须到达生产owner/公开入口，真实模型结果要绑定当前候选/输入/工作流；页面结果须可编辑/导出；人工稿和原媒体保护、loopback、失败/取消及清理仍必须有证据。
- MVP真实运行遵守现行授权、样本/模型/端口/进程/预算和资源门槛；本策略不扩展模型调用权限。到用户人工体验门槛即停止，不自动继续正式V0/V1/V2/V3。

Q01/Q16/50预览和正式Stage义务保持在完整发布路线。不要把它们降分母，也不要把它们错误地设为个人MVP必须先完成的Harness准备。

> 当前路由：2026-11-30用户批准Codex终端实现至V1结束；下文旧Claude默认分工由文末最新覆盖取代。独审仍须隔离。

## 2026-11-29故障收敛细化

本节按用户要求复盘多轮返工并调整执行方法，机器规则见同一流程spec的`incident_convergence_2026_11_29`，[事实与完整计划](reports/development-status-2026-11-29.md)。不改冻结合同、正式分母、原预算或暂停状态，不自动执行新路线。

- 先封存实际错误和允许范围内的一次原始状态，再冻结实现；分开服务可达、模型登记、资源准入、内容质量，未知不当作false或旧绿。
- 同一义务表一次覆盖实际成功入口、全部服务按钮禁用时的恢复入口、关键身份/EOF/Job-empty负例和人工稿保护；不能先只修文案、后补主行为。
- 实现者按影响跑精确节点，实际命令/退出码/计数决定报告；独审使用生产形状的夹具复算公开owner，不重跑无影响整套或每提交GPU矩阵。
- 两轮审查仍未退出先停止代码派发，集中归因与处置；预算耗尽不滚动微包、不用新Task或新名称重置，用户硬上限不由root自行扩大。
- 计划估计、实现报告、root/独审和等待分开；冲突保留原文并保守核对。只计实现的数字不能当全部Agent成本。
- 人类只处理未保存内容取舍、产品/体验判断、高风险授权和实际签署；自动回归与证据整理仍由Agent承担。

> 后续用户条件批准已生效：不使用本机GPU的WF-MVP-01范围内源码纠偏与CPU自检，无需再仅因原“一次纠偏”上限请求人工确认。依据与边界见 [CPU纠偏批准](reports/workflow-mvp-01/cpu-correction-approval.json)、AGENTS规则34及同一机器spec的 `cpu_only_correction_amendment`。本次集中包限60活跃Agent分钟，原8累计小时、无进展停止、首次429和独审保留；不扩模型/GPU/服务/浏览器/下载权限。以下“一次纠偏”是该条件批准前基线，未抹去历史计数。

> 2026-11-27本阶段收束：[ADR-23](docs/adr/ADR-23-ONE-DAY-WORKFLOW-MVP.md)与同一机器spec的`one_day_workflow_mvp`将工作流迁入MVP约束为最多1 Agent·天（8累计活跃Agent小时），含设计/实现/验证/独审。只一个实现包、一次集中审查、最多一次影响纠偏；不新建Harness、不先做通用adapter平台、不每commit跑完整模型矩阵。前文8–13日为旧完整个人MVP估计，不是本阶段迁入预算。旧goal、正式门禁、人工稿/清理安全和首次429停止保留。

用户随后明确先做本轮文档整改，原主干goal已设为paused；用户已确认额度恢复，本轮未启动Claude。不得把“恢复额度”解释成忽略之后的暂停指令，也不得把“保留原R1义务”解释为预览必须先完成整个旧R1。当前计划优先级读取现有机器路线的`current_delivery_priority`，不另建调度平台。

状态：用户本轮批准，CHANGE-V1-DELIVERY-EFFICIENCY-02 / [ADR-17](docs/adr/ADR-17-DELIVERY-EFFICIENCY.md)。延续ADR-16，不改变产品合同、正式Stage依赖、189/29、硬安全、独审或人签。

机器规范：[delivery-efficiency.spec.json](.agent-governance/workflows/delivery-efficiency.spec.json)；流程入口：[Stage lifecycle](.agent-governance/workflows/WORKFLOW-stage-batch-lifecycle.md)。唯一当前坐标仍为execution-control，历史阶段文字不决定当前状态。

## 分工与交接

| 责任人 | 交付及边界 |
|---|---|
| Codex | 总体/详细设计、接口与所有权、故障Oracle、准入及最后裁决；停止常规批量产品实现 |
| 可见ClaudeCode | 一个冻结Workpack的唯一实现owner；复现故障、实现、自检、变更/风险收据；不改门槛、不自签PASS |
| 隔离审查实例 | 新上下文/隔离源码，只读候选、复算原始事实，禁止直接修改后自签 |
| 受控执行器 | 候选/工具/样本/预算绑定、原始命令及终态、可信收据；不以模型文字代替结果 |
| 人类 | 高风险授权、体验和发布签署；不承担字段/日志/回归整理 |

ClaudeCode额度恢复后按此分工。首次429立即停止、保存候选和原始错误；不循环、不换账号/模型、不自动由Codex接手。新的明确接手授权只覆盖其指定范围。

429的TUI错误可能不进入Agent对话转录；Orca显示live/working不能证明Provider正常。启动后若转录只有派发提示、没有工具响应，应读取该实例终端屏幕核实，发现429立即用worker-stop停止并确认退出，再回收窗口和恢复临时配置。CLI自身重试不能当作已获授权的重试。

本机CLI 2.1.300静态检查已发现`CLAUDE_CODE_MAX_RETRIES`读取非负值且允许0。下次**已有新额度恢复证据**的合法窗口恢复时，在同一可逆配置租约中设置`CLAUDE_CODE_MAX_RETRIES=0`，防止默认HTTP退避重试；不得现在为验证额度而启动窗口、发请求或修改全局配置。此为落实既有首次429停止规则的进程级配置，不改变供应商、模型、权限或预算。实际请求行为尚未验证，不能宣称已证明所有重试路径均关闭；恢复时核对实际环境与首个终端响应，保留原错误/计数。静态证据见`reports/resource-cleanup/next-profile/quota-stop-06/cli-retry-preflight.json`。

## 长期窗口恢复授权

用户于2026-11-20明确授权Codex长期使用Orca恢复ClaudeCode窗口，见[授权原文与边界](reports/authorization-orca-claude-recovery-01.approval.json)。正常窗口恢复无需再次逐次征求许可：先检查原Task/Dispatch及WIP、确认旧实例生命周期、检查容量，再按当前Orca恢复指引重用原任务和适当工作区。已确认退出的自有实例可释放；未知实例及用户接管窗口不得盲目关闭。恢复记录保存旧/新Dispatch、工作区、候选、原因和结果。

授权持续有效直到用户撤销；它不是无限失败重试预算。相同错误无新证据即停，不重置Run/Task/熔断计数；本轮明确恢复请求可对已停止任务执行一次有界观察。首次429立即停，须有额度恢复的新证据才恢复；不通过换供应商/模型/Harness或Codex自动接手绕过。模型/GPU真实动作、永久配置修改、人工体验/发布仍遵循各自原有授权。原始失败和产品固定门禁保持。

## 一个包完成一个闭环

先冻结owner、输入/输出、停止/失败协议、文件范围、义务→生产路径→Oracle→负例→终态→清理，以及精确命令和有限预算。实现者先给可复现失败，再给修复及定向自检；同Stage低风险Workpack连续执行，保留局部收据。一次集中审查汇总全部同根因问题，不对每个commit重新开完整验收。

连续两轮未到门禁出口，必须先复盘范围/架构/Oracle，再生成纠偏包；不是按轮数自动放行。实质安全、假绿、未知清理、必要身份和人签缺失仍阻断。能早做的代表性真实生产路径，在离线准入和有限授权具备后先验证，再扩大分母。单源/模拟均不代替最终固定集合。

## 最小职责切分与工具收敛

平台适配器只管原生句柄/Job/控制原语；runtime统一准入、停止和终态；执行器保留观察、收据、预算结果。harness不再实现另一套业务清理状态机；独立Oracle仍须复算事实，不能直接相信owner自述。

只在已批准的新包内收敛已重复的四块：完整Git候选集合、监测停止与排空、终态收据、预算结算。工具版本冻结、缺陷一次修复后相关调用点验证；不先建设通用调度平台，不批量重写已冻结native broker。新旧原生能力先复用审计，适配接口而非无依据合并。

## 按影响复验

| 改动 | 必要反馈 |
|---|---|
| 文档/计划 | 链接、Schema、计划一致性；不启动模型 |
| UI | 类型、前端测试/构建、受影响UI路径 |
| 后端/原生 | 合同负例、受影响组合/平台路径 |
| 模型/采样行为 | 有限代表性真实输入及受影响固定矩阵 |
| 证据/执行工具 | 故障/中断/身份/完整集合/预算/落盘负例 |

未变证据复用须有精确字节、工具身份、依赖影响证明及独审认可。改动共享路径仍新验；禁止缩小正式分母、跨运行拼接正例。证据工具会改变某个结论可信度时不能因产品代码未变而免验。

## WIP、证据与效率

每空间1存活Agent、项目最多3，分别主控/实现/独审；等待和身份未知均占槽。先容量盘点、保存有价值工作、归档及关闭废弃窗口，再派生。一个产品Stage加一条下一Stage文档准备线。

原始失败、签署、合同和候选身份不改写。报告不再递归附带源码提取/pytest整树；保留Git对象身份和必要原始日志。历史原始产物可按哈希无损归档，必须提供完整路径恢复映射。缓存先盘点，未知未跟踪材料不静默删除/发布，模型、媒体、数据库和运行依赖不当垃圾清除。

记录合格Workpack的审查轮次、缺陷来源层、等待/执行耗时与有来源的费用。没有费用数据不编造提速倍数。正式完成数和可体验切片的实现/机器/独审/人签四态同时汇报，不互相替代。

## 验证负担复盘与执行细化（2026-11-22）

结论：近期验证治理和工具建设过重，限制了交付速度；但不能据此删除正确性检查。CPU215与299两轮记录耗时分别17.4527秒、18.8179秒，不能把大部分延期归因为pytest执行。现有证据没有覆盖全项目的等待/编码/验证工时，暂不报告开销百分比或提速倍数。

review08的七Major中，产品3、执行工具3、覆盖1；说明同时存在真实产品缺陷、测试工具新增负担、helper绿但调用方未接线。架构/Oracle设计和实现自检反馈偏晚，而不是人类验收不够努力。复盘证据和取舍见[本轮记录](reports/visual-convergence-2026-11-22/action-priority-and-validation-review.md)。

落实既有ADR-16/17按影响规则，当前冻结packet不被此段自动改写：

| 时点 | 运行内容 | 避免的重复 |
|---|---|---|
| 每次编辑 | 改动owner定向测试、合同负例、适用类型检查 | 不每次跑全E2E、全GPU矩阵或独审 |
| Workpack自检 | 受影响公共入口/生产组合、失败/取消/清理及实际收据 | 不把helper通过代替真实调用方；不由root逐条转发可执行反馈 |
| Stage checkpoint | 冻结完整集合及一次集中独审 | 同根因合并纠偏，不按每个commit开一轮完整验收 |
| 修正候选 | 先受影响路径；正式集合按冻结复用/复验规则执行 | 无变化/新失败/未决风险则不重复；不缩分母、不拼旧正例 |

保留快速且相关的回归，不为追求“测试少”丢掉低成本保护。不按测试条数或覆盖率百分比奖励实现者。新增测试优先驱动生产owner/入口，一条覆盖一种有实际后果的风险；不写只验证常量、同实现镜像或无关helper的测试。既有测试不在本次删除，重复项后续仅在证明风险覆盖不损失时合并。

能力不确定的模块在对应Workpack内先做有界诊断，再扩大该模块实现；不改变产品开发优先级。动作诊断在既定M1相关包内安排，不是全项目Stage前置，更不是正式质量PASS。沿用已有执行器，不将新的通用Harness/状态机重写作为普通功能前置。若相同修复两轮无新证据，按原规则暂停路线并集中复盘；不能继续追加测试来代替根因判断。

机器spec对应`validation_feedback_refinement`。本次没有改变权限、命令审批、角色、189/29、Stage DAG、预算或当前七Major结论；不需要通过删门禁来落实上述减负。

## 个人MVP交付增量（2026-11-22，ADR-19）

用户已批准[ADR-19](docs/adr/ADR-19-PERSONAL-MVP-DELIVERY.md)及[授权记录](reports/personal-mvp-2026-11-22/approval.json)，机器规则接入原spec的`personal_mvp_delivery`，不另建制度。前文“当前七Major”等属于当时快照；派发必须读取execution-control最新报告，禁止复制旧数量作为当前任务。

- **产品出口**：已签基础切片、个人多镜头MVP、完整V1分开。先交付启动/状态/安全资源释放→短片时间轴→逐镜头人物场景动作→人工修订→保存重开→导出。最多三镜头只是首个体验样例，不替代完整M1或正式分母。CLI扩展和无直接依赖扩展后移；便携发行及跨目录/用户恢复依CHANGE-PORTABILITY-TO-V3-01统一归V3/R5c。安全、人工稿保护、必要持久化/取消/恢复、独审与人签保留。
- **依赖必须能解释**：冻结前列消费方、owner/合同、必要前置、证据、后移义务及完整V1归属。不得把无关出门项全部变成MVP前置。公共合同/冻结依赖需改时在本批准范围内精确重冻和裁决，不再次询问已明确的产品意图；证据未齐前不激活Stage，不自动跳过正式依赖。
- **实现者拥有短反馈**：后续包默认设计源码+有界CPU自检，绑定既有runner/guard、候选字节、节点/命令、隔离根/临时DB、有限预算/有效期、清理及root ACK。实现者直接读日志、修普通缺陷；root审核计划和集中复验，不成为逐条传话员。当前SOURCE_ONLY不自动升级；新候选不继承失效ACK。既有工具不支持时采用一次集中反馈，不先造新Harness。
- **验证由行为驱动**：每包先有真实公共入口健康闭环，再覆盖取消、失败、人工稿保护和清理等实际风险。终态证据必须在drain后形成；成功后残留也须阻断。禁止只测helper/提前失败就说生产链闭合。每次编辑定向检查，Workpack受影响组合，Stage一次集中checkpoint与独审；无新改动/失败/风险不重复全矩阵。
- **工具预算与范围**：新增工具/跨模块重构先写对当前可用闭环的必要性、允许范围和退出条件；无直接必要性就后移。不同范围发现进一张未关闭义务表，由门禁负责人判断，不自动扩本包，不把真实阻断降级。连续两轮不收口先复盘，禁止靠更多微包/测试数量维持忙碌。
- **交接和预测**：一个当前packet+一张未关闭义务表+原始证据索引；历史按需读取。T0须有用户额度恢复通知、Orca可调度及恢复准入；个人MVP粗估8–13有效开发日，非日历承诺。等待单列；资源闭环、持久化闭环后更新预测，不每日重写路线。

本次只固化文档与确定性规则。用户仍要求等待额度恢复：禁止因文档批准恢复Claude、探测额度或启动模型。首次429/审批拒绝、原预算、189/29、独审、人签、单Stage及窗口容量不变。

## Orca恢复经验（2026-11-23）

上段暂停是11-22当时记录；最新恢复授权和阻塞只读execution-control。用户11-23已通知额度恢复，不能继续把额度当已知阻塞。恢复期间证实：工作区父子关系正确、Claude真实消息/只读工具可用，不代表worker-start或旧Dispatch生命周期已恢复。Orca重启后必须重查当前handle，保留旧handle作为历史，不把旧Dispatch绑定当新进程所有权。

“停止生成”、Agent显示done/idle、Task已worker_done均不等于Claude进程退出。释放槽位、恢复临时配置或启动替代实例前，需精确PID/birth消失或受控生命周期的确切退出证明；PTY可作为shell继续存在。若同PID/birth仍存活，按空闲进程占槽，不以用户措辞或画面结束推断退出。release_unknown不允许批量关闭、强杀或重置Run。

恢复只作有界实验：有新证据才执行对应支持的恢复动作；通信确认只证明通信，不签调度通过。重复相同拒绝后停止该路线，输出唯一环境阻塞及下一安全动作，不反复改名/发消息/重试来消耗交付时间。根因目前是生命周期/识别证据不一致，未证明具体Orca内部缺陷，不能把推测写成已修复。

## 已关闭组件的接续与用户闭环（2026-11-24）

RC真实22项和独审已闭合，复盘见[当前进展记录](reports/development-status-2026-11-24.md)。下列是既有按影响复验/两轮复盘/个人MVP政策的操作细化，不修改冻结合同、分母、预算或暂停状态：

- 重开已关闭组件前，写明具体变化、受影响owner/义务、缺失证据；无变化、新失败或实质未决风险，不因换会话/提交重复整套验证。实际依赖受影响仍须复验。
- 协议按完整有限规则和所有调用方终态一次审查，同根因集中修复；不逐字段拆包，不让root成为日志传话人。
- 下一包采用既定源码+有界CPU自检模式；旧SOURCE_ONLY必须先刷新候选、runner、隔离SQLite范围、命令、预算和root ACK，不能自动升级。
- 后端持久化与前端保存重开分别列义务，在同R1内连续推进。新增UI包必须先冻结范围/验收；不把后端测试绿当个人MVP可用，也不为薄接线增设产品Stage。
- 文档旧Major数标明历史；新交接只引用当前坐标、有效证据和未关闭义务。正式完成数与可体验组件分开汇报，不用两者互相代替。

## 2026-11-30｜工作流验证器收敛

复盘及集中处置见[WF-MVP-A-01进展与收敛记录](reports/wf-mvp-a-01/progress-and-convergence-2026-11-30.md)。这是既有故障收敛规则的细化，不授权新运行或调整预算。

- CPU准备一次检查真实SDK响应属性、生命周期hook和页面等待协议；不把工具可调用当作功能通过。
- API终态与React消费终态分开；页面必须等待目标preview/prompt_id，显式替换后再核对同一身份，不即时读取旧卡片宣告产品错误。
- 启动前同时核对包级保守预留、实际借记、母授权余额、活跃Agent时间及启动次数。未结预留保留；任何一项超限都在执行前停止，不用实际消耗低来追认超额预留。
- 同一MVP集中修质量与验证缺口；复用未受影响图片证据，只复验受影响视频。不得换名称重新获得预算，不再另建执行框架。

## 2026-11-30｜Comfy基准路线实施

按用户批准的[ADR-25](docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图片与视频默认Comfy，Ollama实现固化暂停并延期V3兼容。后续Agent不得将Ollama质量等价、双后端完整矩阵或旧路线修复设为当前收口前置。旧代码/证据保留，前端禁选；无模型时人工操作继续可用。

先完成独立CPU范围的默认/禁选接线；原WF-MVP-A-01真实运行预算保持阻塞。合同owner须逐项映射旧provider用例并在受影响正式验收前冻结，不静默删除固定用例。图片有效证据按影响复用；同一控制面板、结果/草稿owner和安全资源协议继续复用，不另建前端或工作流运行平台。

## 2026-11-30｜Agent工时改为评估指标

用户明确取消后续Agent小时硬上限。此前8小时、各包30/45分钟等Agent工时限制从现在起仅估算/进展/复盘参考，不再作为停止或重复请批理由；派生Agent同步遵守。历史超时及账本保留。模型动作、生产运行秒数、尝试/启动次数、清理、首次429和审批拒绝、两轮无进展、独审与人签仍保留。按[方案A批准](reports/wf-mvp-a-01/temporal-input-01/option-a-continue.approval.json)集中修四项源码问题、安全部署接线、一次短片真实验证和独审，先封存实际候选再运行，不复活旧终态。

## 2026-11-30｜Codex直接承担V1实现

用户明确批准[Codex实现授权](reports/authorization-codex-v1-implementation-01.approval.json)：当前及剩余V1可直接由Codex终端实现和验证，不再依赖Claude额度或派生Claude。该条覆盖前文Codex停止常规实现、Claude唯一owner及旧自动接手禁令中的路由限制；当前是用户明确接手，不是自动故障降级。原Claude429保持停止。Codex参与实现后不得自称独审，必须使用未参与实现的隔离审查会话；最终人工签署、固定189/29、单写者、资源清理和有限模型运行均保留。到V1开发完成或用户新决定时重新核对路由，不延伸V2/V3。

## 每次Goal停止汇报（2026-12-02）

用户要求每次Goal停止、暂停、交接、完成或阻塞时统一结构化汇报。机器字段和完整计划源由 `plans/execution-control.json#stop_report_policy` 与 `#development_outline` 决定；字段定义与条件规则见 [delivery-efficiency.spec.json#goal_stop_report](.agent-governance/workflows/delivery-efficiency.spec.json)。

汇报必须包含本轮进展、当前阻塞、当前坐标、完整V0–V3子阶段完成数、计划GAP、决策/验证/阻塞/返工点和下一步结论，并保留十字段停止报告。无阻塞时附下一阶段可直接运行的长程Goal提示词；有阻塞时写明具体原因、影响、有界备选方案及成本、所需决定或外部状态；需人工验收时给验收事项、Windows文档路径和步骤；识别到重复打转时引用尝试与结果，归纳经验和根因，并落实相应流程/计划修正。所有状态须区分实现、机器验收、独立审查、人工签署、Git同步和发布；不得把局部进展写成Stage PASS。

---

<!-- source: docs/37_R1_PERSISTENCE_SLICE.md -->

# 37｜R1核心持久化与人工修订：离线编码执行切片

本次按已批准ADR-16实施逐Workpack准入，不改变完整Stage DAG、旧签署、产品29项或原生九项。N1 CPU组件已通过且独审F0/M0；真实Windows/模型/打包仍未验收。实时状态仍只读execution-control。

新切片保持当前R1/父WP-R1-U3，只准入内部WP-R1-U3-PERSIST-01的源码与测试源码，不授权导入/运行。既有canonical Media/Shot/Revision API＋SQLite版本1核心，形成上传受控副本→人工draft→显式保存不可变revision→重启读取→幂等/CAS/失败回滚生产路径。前端接线、job恢复、多镜头/scene版本2迁移、模型采纳overlay和V2能力均另包；不为完成本切片修改canonical合同。

[冻结执行包](reports/r1-persistence/packet-01/00-coordinate.md)包含唯一owner、文件范围、私有表/映射、错误/事务/清理、16固定组件用例、授权和停止条件；[准入裁决](reports/r1-persistence/packet-01/root-gate0-decision.json)只准许离线编码。旧R1统一切片packet/manifest不改，新包是当前parentWorkpack的显式内部代码范围与约束；它不扩张已签UM10或自行宣布完整R1通过。

[架构裁决D1–D5](reports/r1-persistence/packet-01/root-decisions.json)：主控的Workpack开发映射确实存在；11字段scene hash映射已有规范、当前暂不执行scene迁移；保留inactive overlay。N2不能把另建NativeRuntime当成已经准备好的driver，不能把bridge profile误作worker五键binding；N1 broker设计上创建并持有本轮服务句柄，S3后续只认可此单一所有权路线，S2既有wrapper路径不改。N2实际运行仍需另行封存接口、准入和九项原生证明，不阻塞本包无模型的人工数据代码。

流程：完成源码/16测试源码→提交候选→root封存SQLite限定根guard与已验证监督器→定向真SQLite/公开HTTP测试→集中独审与相关旧后端回归→后续前端/产品验收。现有N1guard禁止SQLite，因此不得绕过它直接自测。不会用16组件用例替代完整产品29项，也不重跑未改N1来证明新数据路径。

---

<!-- source: docs/38_EXECUTION_PLAN_REFRESH.md -->

# 38｜当前实施路线与下一执行包

> **当前交付计划（2026-12-04）**：按[ADR-29](docs/adr/ADR-29-PERSONAL-VIDEO-MVP-PLAN.md)优先完成个人视频反推MVP；当前坐标中的S3仍是正式V0-S3待办，不是个人MVP前置。执行细节见[机器MVP路线](plans/personal-video-mvp-roadmap.json)。暂停扩建S3 Harness和Q01准备链；正式质量义务、历史失败和20/59正式完成计数保持。

> 当前路由：2026-11-30用户批准Codex终端实现至V1结束；下文旧Claude默认分工由文末最新覆盖取代。独审仍须隔离。

> **2026-11-30 路线变更已批准**：按[ADR-25](docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。
> 2026-11-29后续额度恢复通知已收到；原task_c83eddf7cb71在原工作区受控恢复，见[恢复收据](reports/wf-mvp-a-01/recovery-dispatch-01.json)。当前仅准备方案A的具体验证包，真实模型运行仍须有限子授权/root ACK；原429、累计预算和旧主干暂停保留。下方WAIT_BUDGET为此次通知前历史状态。

> 2026-11-29方案A已获用户批准，见[批准记录](reports/wf-mvp-a-01/approval.json)与[执行包](plans/packets/wf-mvp-a-01.md)。有限只读预检完成、固定9B哈希匹配，未启动模型。原Claude准备窗口首次返回新的TokenPlan429，已立即停止并关闭该自有窗口，未重试/换供应商/root接手；[原始错误与停止收据](reports/wf-mvp-a-01/quota-stop-01.json)。当前WAIT_BUDGET，须新额度恢复通知或明确接手授权才能继续，方案A批准与旧累计预算保留。

> 2026-11-29进展复盘：见[完整V0–V3大纲、GAP、阻塞及选项](reports/development-status-2026-11-29.md)。当前技术切片已交付，但原实例恢复与最新提示词质量未验证；本轮停止继续微包，细化docs37的故障收敛流程。建议A为Comfy主验收、保留Ollama基础与人工路径，B为双引擎视频前置，C为按正式前置恢复旧主干；均为待选择建议，不是新增执行/预算批准。机器路线当前摘要已更新，旧主干仍暂停。

> 2026-11-29 Ollama故障修复：候选`82f262e6`已合入，资源准入/可达性/模型登记分离，受控终态协调入口及外部服务拒绝经独审关闭F0/M0/m0；实际隔离API加载4项通过、零模型/GPU。旧18766实例未重启，真实遗留状态恢复及视频推理仍未验证。见[交付说明](reports/wf-ollama-admission-01/delivery.md)与[验收页](reports/wf-ollama-admission-01/acceptance.html)。旧主干暂停、正式完成数不变。

> 2026-11-29最新交付：WF-COMFY-CONTROL-01候选`3e327cb4`已合入，同一控制面板的Comfy启动/重启/停止通过真实页面→API→Windows Job验证（5项、74秒）及隔离独审F0/M0/m0；原人工稿保留，终态私有目录已归档清理。新提示词节点输入已实际加载登记，但本轮零推理，不代表语义质量提升。见[验收页](reports/wf-comfy-control-01/acceptance.html)与[操作说明](reports/wf-comfy-control-01/delivery.md)。待用户体验；旧R1主干暂停、正式V0–V3完成数不变。下文较早加载未知/待独审描述为历史快照。

> 2026-11-29：WF-PROMPT-01候选`bdccdcf3`已合入，新系统/用户提示词及可选节点输入的源码补丁已安装，原始插件备份已校验；独审三项问题关闭，部署后32项定向CPU检查通过。见[交付说明](reports/wf-prompt-01/delivery.md)及[提示词原文页](reports/wf-prompt-01/acceptance.html)。本机8188与既有LVW端口探测超时，运行中加载状态仍未确认；未强制重启共享服务、未新调用模型，不把源码交付当作识别质量通过。旧主干继续暂停，正式完成数不增加。

> 2026-11-28交付增量：WF-QUALITY-01候选`14a9c064`已合入当前目录，五项视觉字段保真、人工编辑/复制/导出、原报告及异常值保护通过有界离线页面检查和隔离独审（Fatal0/Major0/Minor0），待用户质量体验。见[验收页](reports/wf-quality-01/acceptance.html)及[交付步骤](reports/wf-quality-01/user-experience.md)。本轮使用已归档真实输出复放与明确模拟传输，零新模型调用；不声称模型语义准确度提升。原R1主干仍暂停，正式V0–V3完成数不变；下文历史计划不能覆盖唯一执行坐标。

> 2026-11-27最新范围：本阶段采用[ADR-23](docs/adr/ADR-23-ONE-DAY-WORKFLOW-MVP.md)的一Agent·天迁入目标，详见[docs40第10节](docs/40_LOCAL_ENGINE_ARCHITECTURE.md#10-一agent天迁入mvpadr-23优先于前文长期实施顺序)。先把现有固定Comfy图/native Qwen3.5-9B路径接到现有页面，不先做全部后端/共享切镜重构。已有Ollama保留。原R1保存重开goal不被改名完成，但不作为会话预览前置；其持久化与正式M1义务继续保留。用户已经确认额度恢复，随后要求文档整改期间不要继续主干；原goal已暂停，本轮不恢复worker。当前Stage不切换，机器路线的current_delivery_priority为本阶段目标；下文8–13日、R1先行是原完整路线快照。

状态：已批准的执行优先级overlay；原产品PRD、公共合同、Stage DAG、固定分母和签署仍保留。机器路线：[v1-execution-roadmap.json](plans/v1-execution-roadmap.json)。当前坐标只读[execution-control](plans/execution-control.json)，分工按[新流程spec](docs/37_DELIVERY_EFFICIENCY_SPEC.md)。

2026-11-24接续核验：RC资源清理组件已经完成实际22/22及隔离独审（Fatal0/Major0/Minor1），并以精确候选字节集成到当前目录，见[交付说明](reports/resource-cleanup/delivery-ready-01.md)。本章旧纠偏、七Major和额度描述均为历史快照，不能当作当前阻塞。主干仍保持用户原暂停；下一实现目标是R1保存重开。后端候选已有16项PP测试源码，尚未运行，原包明确不含前端；接续须在同R1内补薄UI闭环，不将API通过等同用户交付。详细[进展/Gap/复盘](reports/development-status-2026-11-24.md)，[下一goal](plans/packets/r1-persistence-reentry-2026-11-24/next-goal.md)。本轮文档不自动恢复业务、不激活M1或修改原冻结包。

2026-11-22新增[个人MVP交付ADR-19](docs/adr/ADR-19-PERSONAL-MVP-DELIVERY.md)：优先交付统一页面的安全资源控制、保存重开、短片多镜头时间轴与逐镜头分析/编辑/导出，再完成完整V1。CLI扩展、便携包完善及无直接依赖扩展不进入首个MVP体验；原完整义务保留。下表为原完整路线，不能将每一出门项自动变成MVP前置；Codex须在对应packet先完成精确依赖映射/必要重冻和准入，当前Stage不因此切换。当前额度耗尽、用户暂停仍有效。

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

[RC-FINAL合同](plans/packets/rc-review07/contract.json)：

1. 监测停止必须排空已发出的观察，迟到错误/门限违规不能被取消吞掉；无法排空则未知并保留预算。
2. 隐私目录拒绝发生后，启动失败/close/超时路径均不得通过Python写stop。实现须有可信就绪/控制通道，不向未验证目录写入。
3. 从命名Git候选树推导完整输入成员，先比集合再比字节；已删除CSS/模块不能从工作树枚举中消失而漏验。

下一包以1f55a468为资源产品字节对照基线，23bd8da为保留的主干WIP。派发时从最新main冻结治理/执行包SHA，不回退新流程、不把持久化工作区误当资源候选；切换工作区前保存WIP并检查Orca容量。无公共合同/质量阈值变更、无预算重置。旧真实22项成功记录仅证明旧候选的受限观察，不能自动签新候选。文档就绪不授权直接运行候选；先封存执行计划/root ACK，再由现有母授权派生有限子收据。必要的真实运行按影响证明决定，不为纯文档启动模型。

## 停止及接续

额度恢复已由用户确认，普通实现恢复ClaudeCode；首次429规则继续。代码、机器验证、独审、人工体验/发布四种状态分开。完成一个符合必要人签条件的Stage后立即普通提交/推送；本次流程与整理上传已单独获用户授权，不代表产品Stage通过。

中断时保存候选、工作树差异、精确命令/退出码/原始失败、剩余义务、当前预算和下一责任人。复用原有效成果，不通过新Run/新身份逃避熔断或审批拒绝。下一goal见[接续提示词](plans/packets/rc-review07/next-goal.md)。

## 2026-11-22能力收束设计输入

[docs39](docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md)与[ADR-18](docs/adr/ADR-18-VISUAL-UNDERSTANDING-CONVERGENCE.md)补充单图人体艺术和三镜头能力pilot、失败诊断、技术选型与工作量估计。当前仍按本文件的正式前置执行；最小持久化替代完整R1前置仅是待裁决建议。既有Claude429停止和资源纠偏七Major不因新设计消失。

2026-11-22范围澄清：[docs39修订3](docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md)将动作理解纳入M1相关Workpack，不改变本文件顺序、不插入动作先行门槛。单图/人体艺术范围保留；真实试验按对应包冻结。验证细化沿用docs37按影响规则；当前429与七Major保持。

## 2026-11-27 可插拔引擎设计输入

用户明确采用[docs40](docs/40_LOCAL_ENGINE_ARCHITECTURE.md)/[ADR-22](docs/adr/ADR-22-LOCAL-ENGINE-ADAPTERS.md)：替代“Comfy作为原型唯一后端”的建议，先共享CPU路径和Ollama薄包装，再可选Comfy，其他本地API按需。只选一个兼容引擎即可，不在首个原型前建设插件平台。E0设计在本轮落盘，E1–E3待实施包冻结；当前R1坐标、首次429停止、原预算及正式路线不变，历史接续描述不构成恢复命令。

## 2026-11-28 用户质量反馈后的收敛建议
工作流迁入及60秒运行增量已合入eaa19bd8，但用户反馈质量未满足目标。核验发现原工作流景别/运镜/动作/光线/风格在raw中存在，却未进入LVW卡片和常规导出。下一步建议先做原输出保真恢复，再按同输入冻结参数决定是否需要时序pilot；不先换模型、扩建Harness或恢复旧主干。详见[当前进展、完整大纲、Gap与成本](reports/quality-gap-2026-11-28.md)。本节是计划建议，非新增业务包冻结/数值门限批准或人工签署。

## 2026-11-30｜本轮方案A接续

当前执行以execution-control及[方案A批准](reports/wf-mvp-a-01/temporal-input-01/option-a-continue.approval.json)为准：输入时基四项集中纠偏→部署接线与一次短片真实验证→集中独审→达到工作流体验门槛后继续既有R1/M1/R2。Comfy默认、Ollama兼容V3；历史双路建议不再执行。Agent小时只记录估算和复盘，不作为停止条件；生产运行与模型动作仍有界，完整V1义务不缩减。

## 2026-11-30｜实现载体调整，开发顺序不变

剩余V1实现/自检/受控验证改由Codex终端承担；不再等待Claude额度恢复。批准见[授权记录](reports/authorization-codex-v1-implementation-01.approval.json)。接续当前ce9fa3ee及原工作树WIP，先完成方案A，再按R1/M1/R2顺序及既有依赖推进。该变更不宣告任何Stage通过，不放宽调用/尝试预算，不恢复Ollama或提前实施V2/V3；隔离独审和人工签署保留。

## 2026-12-01｜完整V1出门映射与验证器适用范围

[现行本机Comfy路线映射](plans/candidates/comfy-primary/v1-provider-obligation-portability-overlay.json)覆盖当前28项的具体源码owner、公开入口和验证缺口。映射绑定实现工作树候选，不能据此声称用户主入口已升级、功能已验收或Gate0已冻结。原历史候选映射与旧签署保留；现行本机分母按ADR-28版本化调整为28项；[只读检查原始输出](reports/m1-b-observe-verify-review-01/provider-mapping-controller/stdout.log)只证明映射一致性。

R2准备须正面处理V3 A11的跨目录迁移与X03的V1项目ZIP导入导出owner缺口；A11已按ADR-28延期，X03仍属V1；现有V0增量包工具、V0 JSON导入、SQLite迁移备份不构成这些功能。CLI编译及已存修订导出已经存在，无图创建/保存的CLI覆盖须在对应准入明确，不能把stdout当SQLite保存。整体4帧旧入口兼容、Comfy Rea每镜头3帧和正式Scene最多4帧分开记录，不相互冒充。

选择校验命令前先核对其声明的阶段、修订和断言范围。`tools/verify_v1_plan.py`保留旧D0设计1.1.x的R1/WAIT_HUMAN固定坐标检查，不是当前M1或Comfy候选映射的通用验证器。不得为了获得绿灯回退当前execution-control，或放宽该工具的历史冻结值。按实际修改采用适用的文档/合同检查；结构一致性通过不算生产行为通过。此处只细化既有按影响验证流程，不新增门禁或放松旧门槛。

`tools/verify_delivery_efficiency.py`的CLI主程序还会把当前进度和坐标与11月20日规划事务基线逐字比较，同样不能充当后续阶段的通用进展校验。本轮误用于当前坐标后得到`PROGRESS_INFLATED/STAGE_SWITCH`，原始退出1和日志保留；未修改基线、当前坐标或校验器获得绿灯。[范围核对收据](reports/m1-b-observe-verify-review-01/provider-mapping-receipt.json)区分了这个不适用结果与29项映射自身的退出0，不宣称流程整体或产品通过。


## 2026-12-03｜计划范围重基线：可移植性延至V3

当前V0–V2均以用户准备好的本机为目标。V0-S3仍0/6、V0-A01–A12十二项、Q16/50预览和19,047MiB保持；R0仍1/2，剩余Comfy provider-smoke及Q01。正式V1顺序R1→M1→R2不变，当前本机门禁28项；R2保留项目导入导出和本机SQLite备份恢复，但不交付便携包。V2当前本机候选累计37项。可移植发行、依赖来源/许可、A11跨目录/用户恢复和新增PORT01移至V3/R5c，总分母48。此范围由[ADR-28](docs/adr/ADR-28-PORTABILITY-TO-V3.md)及`plans/portability-deferral-v3.json`约束；当前阻塞、安全、独审、人签和历史失败均保留。

## 2026-12-04｜当前实施包改为产品闭环

本节覆盖前文“下一个包优先R1持久化”及等待S3 Harness/Q01准备完成后才继续产品体验的当前调度描述；它不删除正式V0–V3路线，也不更改历史运行预算和候选收据。

下一执行包只处理PERSONAL-VIDEO-MVP：先核对当前产品候选的图片/视频入口和用户反馈缺口，然后修正直接阻断图/视频反推、镜头结果、人工编辑、导出或必要安全的代码。用既有定向检查，不创建新验证框架。实现后一次集中验证受影响检查及一图一短视频真实入口，并做一次聚焦独立审查；过门后交用户体验。机器计划见`plans/personal-video-mvp-roadmap.json`，正式子阶段仍由`plans/execution-control.json#development_outline`计数。

正式V0-S3/Q01仍在后台正式路线，状态分别0/6、R0 1/2；它们不是当前MVP阻塞。若用户随后要求V0.2或完整V1/发行出门，再恢复相应正式验收计划，不能将个人MVP验收扩大为正式PASS。

---

<!-- source: docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md -->

# 39｜视觉理解收束设计：单图、人体艺术与多镜头

日期：2026-11-22。状态：用户确认动作理解纳入V1、开发优先级不变；设计完成、业务实施候选，尚未执行能力试验或冻结新模型/合同。依据用户要求尽快收束方案、架构和技术选型，采用最小实现逐步迭代。当前执行坐标仍只读 [execution-control](plans/execution-control.json)。

## 1. 本次决定与边界

保留React/TypeScript/Vite、FastAPI/Pydantic、SQLite、FFmpeg/ffprobe模块化单体。按ADR-25，V1/V2图视频视觉理解使用ComfyUI主路线，页面不提供Ollama选择，兼容适配移至V3。连续人物动作理解纳入V1多镜头目标，与人物/场景/外观描述共同交付，不提升为首要交付或全项目先决条件。开发顺序为当前已批准路线所定义的R0/R1/M1/R2。不重建前端、不增加推理服务或新的验收框架。一次视觉理解产生有来源的事实，再由CPU编排多个输出。

人体艺术、裸体摄影、医学图像使用客观、非露骨的描述与构图/风格提示词；明确可见的姿态、衣着、遮挡、光线、材质和媒介。此设计不包含露骨性行为的色情提示词生成、不以绕过模型拒答作为模型选择标准。不新增 NSFW 分类器或审批门禁；既有人工编辑/保存/导出不依赖模型。不能从外貌认定年龄、身份或同意；未知写 unknowns。

本轮不启用 V2，不改变 V1 已签范围、189/29 固定分母、旧质量/资源门限、预算、Stage DAG 或真实素材权限。模型/Schema/采样改变须在对应执行包冻结，不能把设计完成写成产品 PASS。

## 2. 现状和 Gap：事实与待验证假设分开

| 已核对的代码事实 | 影响与设计处置 |
|---|---|
| `provider.py` 与前端已有 standard/faithful/adult-art/medical 及用户偏好 | 有选项不等于已证明领域能力；先小样本观察，不继续靠加长提示词承诺支持 |
| 单图一次返回 observations/inferences/unknowns、中英 prompt、negative 和 tags；字符串必填 | 缺译文/negative 可使整份有效观察无法进入正常建议；内部诊断与正式 PromptSpec 分离，不能填假字段过关 |
| 单图实际 ctx=2048/predict=512；视频默认 ctx=4096/predict=768，另有受控 override | docs18 的4096/1536是设计基线，不是所有运行入口实参；截断是候选根因，尚未由本轮真实调用证明 |
| `parse_ollama_response` 先判 done/stop；仅无效 JSON 分支识别拒答文本 | 拒答、截断、字段缺失和服务离线不可混报；保留旧外部错误合同，增加内部原因分类候选 |
| 视频 `appearance_only=True` 默认，不接受语义动作/运镜 | 现有基本视频体验不等于多镜头动作理解；不得让 CPU 像素差分代替语义证据 |
| jobs/runs 等仍有内存实现；R1 持久化 WIP 未验收 | 不宣称已具备跨重启批次恢复；复用最终验收后的 R1 owner，而非另建任务系统 |

成人/人体内容准确率、拒答率、模型间差异、显存峰值均未在本轮实测。以上只能定位检查方向，不能确定现有 Gap 全部由模型或提示词导致。

## 3. 端到端架构和唯一 owner

```text
同源 React：输入/预设/偏好 → 分析任务 → 事实证据/覆盖提示 → 显式采纳/人工稿 → 编译/导出
                         FastAPI Application Service
                         ├ Media/VideoKernel：受控解码、真实 PTS、原片 hash
                         ├ SceneRevisionOwner：CPU 切点、边界修订/CAS
                         ├ PersistentJobOwner：单 GPU、串行子任务、取消/释放
                         ├ VisionProvider：一次请求、raw、内部诊断、schema 验证
                         ├ FrameEvidenceOwner：逐项来源与 unknowns
                         └ RevisionOwner + Compiler：人工保护、纯 CPU 编排
```

沿用[docs31](docs/31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)的owner，名称表示职责，不要求新增同名服务/文件。共享边界、Schema、状态机串行修改。前端不直连模型或数据库；Node只用于构建。ComfyUI是V1/V2视觉分析的本地外部引擎主路线；不得依据ADR-22暴露Ollama选择，相关兼容仅V3规划。

### 单图最小闭环

1. 沿用现有媒体入口、content_profile 和 custom_guidance；首次实现优先不增加公共请求字段。
2. 系统提示词先要求事实、推断、未知分离；创作模式只控制重建风格，不能改写观察。用户偏好不覆盖证据边界。
3. 每次请求仍只有一次模型分析，不为双语、模板切换、标签排列再次推理。选模板/编辑/导出零模型调用。
4. 内部观察候选结构包含字段值及来源；最小单图来源是 media hash；逐镜头来源进一步包含 scene revision、frame hash、PTS、frame index。保留 raw，绝不改写旧运行或人工版本。
5. 仅完整符合现有 PromptSpec 的结果进入正式机器建议。若缺中英文或其他必填项，仍为 PARSE_PARTIAL；不得补空占位、伪造翻译/negative，亦不得把部分观察作为完整成功修订。
6. 可验证的部分观察可在独立的诊断预览显示，明确“未完成分析”，用户显式复制/编辑；该预览 DTO 必须先作为兼容 overlay 冻结，未冻结前只显示既有错误及人工路径。
7. negative 不是反推原图真实负向词。若采用用户/模板配置，应标记其来源；对应模型 schema 调整先走候选合同，不与事实 observations 混淆。

### 视频最小闭环

在M1相关Workpack内以有界动作短片验证时序能力，并以一个最多三镜头的普通非私有短片贯通“检测→时间轴纠正→镜头内短窗分析→逐镜头事实/动作→采纳/导出”。不能把切镜正确或结构输出成功当作动作理解通过；任何pilot均不代替正式验收。

- CPU 对同一受控低分辨率帧流计算切点分数；FFmpeg/ffprobe 的真实 PTS 是时间权威。检测器不另开全片解码、不能用平均 FPS 伪造时间。
- 边界形成不可变 SceneRevision；人工合并/拆分产生新修订，旧任务继续绑定旧边界且不覆盖新人工稿。
- 既有1–4帧合同仍有效，但不再把“每镜头最多4帧”视为满足连续动作诉求的最终技术结论。新增候选action profile按有界短窗组织真实PTS图序；先对比4帧与8帧，16帧仅是未纳入本次预算的后续备选。正式帧数/上下文/显存准入需实测及合同overlay，不直接修改旧入口限制。1帧只描述姿态；2帧是最基本的变化证据，不能据此保证已识别动作。
- 人物仅镜头内局部编号，不识别真实身份、不默认跨镜头同一人。动作、场景、构图与来源帧对应；不从像素位移直接断言物理运镜。
- 失败镜头逐项保留；取消停止后续任务并完成已启动任务清理，晚到不覆盖。重试只由显式选择发起，不默认换模型/扩帧。
- 保留现有短片 MP4/MOV、256MiB 等入口限制。大型 DJ/MKV/AVI 和有界 library-sampling 属于既定 V2 设计，不顺带塞进 V1。

### 动作理解职责与兼容边界

新增候选action profile与appearance profile分离。由VideoKernel提供有界短窗/真实PTS，VisionProvider负责保留顺序的时序输入，FrameEvidenceOwner校验结构及证据引用，Compiler只编排已经得到的动作，不从像素位移推断语义。诊断首轮使用独立短片，不先建设全片滑窗批处理。

候选动作项：局部人物ID、动作、作用对象（可空）、起止观察PTS、来源帧及unknowns。视觉证据的校验只证明引用存在，动作语义正确性仍由独立标注核对；不让模型虚构确定的发生时刻或置信度。遮挡和采样空档必须披露，不能把未观察到记成没有发生。

长镜头后续采用有界重叠短窗；窗口长度/重叠/最大窗口数/总帧数/解码量/模型动作上限均需在packet明确冻结，不能用“自动分析”打开无界调用。相邻窗只依据来源和可见连续性去重，不能擅自合并人物身份。首轮只评估单人/少量人物的清楚动作，不承诺复杂舞蹈全动作、长程身份跟踪或完整事件因果。

时序输入适配必须验证当前Ollama产物是否利用时间顺序。多图API可调用、原模型卡支持视频都不足以证明本机具有原生视频时序能力；不通过捏造参数或临时另启推理后端掩盖不兼容。

含裸露画面的非露骨动作纳入同一事实描述目标；不能因裸体默认忽略人物动作。明确性行为仅中性概括/分类，不扩展为露骨色情提示词。未获授权的私有素材不进入样本集；不新增NSFW审批器或承诺模型不拒答。

## 4. 提示词方向示例（设计，不是本轮改动的生产模板）

> 客观描述所见媒介、主体数量、可见姿态、衣着与遮挡、构图、光线、色彩和材质。裸体艺术和医学内容使用中性视觉术语，不增加色情情节。将可见事实与推断分开；年龄、身份、同意、画外行为无法确认时写 unknowns。单帧不推断连续动作；多帧只描述有帧证据的变化。重建提示词保留可见构图与风格，不编造身体细节、人物背景或事件。用户偏好只影响描述重点，不能要求补造缺失事实。按冻结 schema 返回；无法提供的内容不伪装为有效字段。

不以“禁止拒答”等措辞替代能力验证。模型明确拒答就如实显示；用户仍能编辑人工稿。

## 5. 技术选型：保留主栈，最多一个模型挑战者

| 位置 | 选择 | 原因/准入限制 |
|---|---|---|
| 页面/API/持久化 | React TS Vite / FastAPI Pydantic / SQLite | 复用已有 UI、DTO 与 R1 持久化；不增加桌面壳、Redis、向量库或微服务 |
| 解码/时间/预处理 | 现有 FFmpeg/ffprobe + Pillow/现有 CPU 模块 | 保持一个受控解码 owner、实际 PTS 与资源上限 |
| 切镜分数 | PySceneDetect AdaptiveDetector 优先候选；只作 CPU 帧评分适配 | 官方支持直接处理帧、滚动差分；不保证解决闪光/慢转场。依赖版本/许可证/接口在实现包锁定，当前未安装或运行 |
| 推理协议 | V1/V2固定Comfy工作流适配；旧Ollama `/api/chat`保留为历史实现，其他HTTP适配与Ollama兼容放V3 | 不建设通用引擎平台；固定Comfy图的schema合规不等于事实准确；旧Ollama不在V1产品页可选 |
| 模型基线 | 已配置 gemma4:26b 的冻结 digest | 保留为对照；本轮未确认安装或能力，无需换栈 |
| 唯一挑战者 | Qwen3-VL-8B-Instruct 对应的已装 Ollama 兼容产物 | 仅作为视觉理解/资源成本对照候选，未证明比基线更准、更省显存或适合本项目；若未装，当前不下载、不阻塞基线 pilot |

HF 原版模型能力不等于本机量化产物/Ollama 多图能力；执行前核实真实 provider、digest、量化、chat template、图像输入和可用参数。任何模型切换都需新配置版本、缓存身份与有限子授权，不自动 fallback。不选“无审查”模型、不增加人脸/年龄估计、成人标签器、ASR 或音频识曲链。

来源核对（2026-11-22）：[Ollama 结构化输出](https://docs.ollama.com/capabilities/structured-outputs)、[Ollama 视觉输入](https://docs.ollama.com/capabilities/vision)、[Qwen 官方模型卡](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct)、[PySceneDetect 检测器文档](https://www.scenedetect.com/docs/latest/api/detectors.html)。来源证明接口/候选存在，不证明项目质量已达标。

## 6. 状态、失败与证据

| 内部诊断候选 | 正式行为 |
|---|---|
| transport / readiness | 沿用现有服务不可用类错误；不能伪造观察 |
| explicit_refusal | MODEL_REFUSAL；不自动改提示词重问 |
| truncated / invalid_json / missing_fields | PARSE_PARTIAL，记录具体缺项和完成状态；不得混报服务离线 |
| unsupported_fact | 有来源的事实和 unknowns 分离；质量核验失败，不把结构通过当事实通过 |
| cancelled / stale_revision | 保留既有取消/CAS合同；停止发布，清理并保留历史 |

内部原因不是立即新增公共错误枚举。涉及 Job、ModelRun、PromptSpec 或前端响应结构的增量先放候选 overlay；不得偷偷放宽 strict DTO。模型输出不能自行提供 run/hash/预算事实。

复用身份至少匹配原片 hash、帧/PTS/采样 profile、模型 digest、分析 schema/template/profile 版本。渲染模板变化不重新分析；旧 raw、旧修订、人工锁不改。运行证据绑定候选与实际入口，日志脱敏、不保存私有画面或内部思考。

## 7. 按模块能力试验与验证减负（2026-11-22修正）

用户纠正：动作理解只纳入目标，不要求优先。撤销上一修订“替代八图方案/动作先行”的排程解释。单图/人体艺术试验仍按对应改动影响安排，原八图加三个镜头最多22调用仅为未执行的候选设计，不是必须先跑的新门禁。以下12短片动作试验是M1内部的候选诊断方法，不替代其他功能、不阻塞RC/R1/时间轴开发，不自动与22调用叠加或预留。

在M1动作Workpack内设计12段非私有短片：4段单一动作、4段顺序/往返动作、4段静止/遮挡/相机移动等负例。每段应短于既有视频入口上限；源许可、hash、动作/主体/证据区间、可确定与不可确定项在执行前由独立标注冻结。当前无素材绑定，也无真实结果。

- 先跑预先固定的6片（各组2片），检查调用路径、错误和明显能力缺口；没有新证据时停当前路线，不盲目扩量。
- 基线4帧配置完整诊断集最多12次调用；其中预先选定4片再以8帧profile对照，最多4次。动作profile未冻结/资源不准入时相应配置记未执行，不修改旧profile来绕过。
- 最多一个已装挑战者，用同样12片/4片和同样帧输入分别对照，最多16次。合计建议上限32次，无自动重试；首次6片包含在12片内，不重复计费。缺候选模型不下载、不阻塞基线诊断。
- 逆序测试须对适合逆向解释的动作设计标注，按上述固定片集合安排；静止/对称动作不强制改标签。不能把倒放素材计作新的独立真实样本。
- 三镜头集成试验随后单独冻结预算，不在32次内暗加调用。含裸露画面可在来源合规、范围匹配后替换预先登记的样本类别，不能看结果后临时换片或宣称现集覆盖全部成人内容。

32次是待冻结的建议上限，不是新增授权/已预留额度；全部实际消耗计入原母授权账本。公开来源不等于已获下载授权，本轮不扫描/下载/探测素材。固定开发集只作诊断，不拼接为正式验收正例。

逐项比较人物绑定、动作/对象、顺序、证据区间、漏识别、错误动作、unknown、拒答/解析失败、延迟、显存/内存及清理。模型明确拒答不能计作动作正确；合理unknown不能作为准确动作输出计分，也不能为了降低unknown而鼓励编造。先披露原始分子/分母和失败，再确定可承诺的动作范围；不先虚构准确率阈值。

沿用既有执行器。自检驱动实际provider/coordinator/编译入口，格式切换模型调用增量为0。每次编辑定向反馈、Workpack组合检查、Stage完整checkpoint；不为每个commit重复独审/完整矩阵。详细反思和执行边界见[docs37增量](docs/37_DELIVERY_EFFICIENCY_SPEC.md#验证负担复盘与执行细化2026-11-22)。原189/29、Q01、MS01–MS08、安全、独审、人签和既有失败保持；模块pilot不是新的全项目先决门槛；M1动作义务在对应范围内仍须有证据，不能以可选诊断方法为由免做动作验收。

## 8. 实施顺序、分工与时间

| 批次 | 可见交付 | 前置/完成定义 |
|---|---|---|
| VC-A 描述与诊断增量 | 单图/人体艺术事实、清楚区分拒答/截断；人工路径可靠 | 并入R1受影响Workpack；不插入全项目动作先行门槛，不替代必要持久化/退出义务 |
| VC-B 多镜头及动作 | 时间轴→逐镜头人物/场景/动作证据、提示词、人工修订与导出 | 按既定M1-A/B/C依赖；动作能力试验在相关包内做，完成原M1义务及新增目标覆盖，不前置到RC/R1之前 |
| VC-C V1 收口 | R1持久化/修订、完整M1、CLI/项目导入导出、本机真实质量与累计回归 | 原阶段/独审/人工签署保持，不把 VC-A/B 试验叫完整 V1；便携发行/跨目录恢复按ADR-28归V3/R5c |

VC-A/B 是原 R1a/R1/M1 内的实现切片候选，不新增产品版本或独立 Stage。可先做离线文档/fixture准备；动作业务实现/真实诊断在对应M1 Workpack及冻结profile内安排，不借探索名义改变既定优先级。真实运行和Stage激活仍需对应前置。将“最小持久化通过即直接启动 M1”作为单独待裁决依赖变更建议，不在此生效；否则依旧执行完整 R1 必要退出/人签要求。

Codex负责设计/合同/集中裁决；一个可见ClaudeCode实例负责一批实现与定向自检；独审实例隔离读取冻结规范和原始结果；执行器提供事实；人类最终体验签署。首次429即停，不自动由Codex接手。本轮不启动任何实现窗口。

工时仍只作范围估算，不承诺日历完成日期。上一修订因误读“动作优先”给出的10–16日排程撤销为当前依据；不因撤销优先级就声称已经缩短工期。先完成RC纠偏，再基于R1保留WIP和M1动作增量复核剩余工时。动作诊断约1–2个有效开发日的候选增量应并入M1估算，不能重复计算成单独Stage。额度等待、独审阻断及人工签署时长单列。此前12月7日从未是冻结承诺。

完成对应Workpack的代表性运行后以实测更新一次预测，其后按批次更新剩余义务，避免天天改总计划。当前执行阻断不因设计完成自动消失。

---

<!-- source: docs/40_LOCAL_ENGINE_ARCHITECTURE.md -->

# 40｜本地反推引擎可插拔架构与快速原型

> **2026-11-30 路线变更已批准**：按[ADR-25](docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。

> 本文的旧状态注记（“R1主干暂停”“等待用户体验”等）均为2026-11-29历史快照。用户之后恢复完整V1 goal并授权Codex继续；当前开发坐标、预算和门限以`plans/execution-control.json`及最新goal为准。

> 2026-11-29最新交付：WF-COMFY-CONTROL-01候选`3e327cb4`已合入，同一控制面板的Comfy启动/重启/停止通过真实页面→API→Windows Job验证（5项、74秒）及隔离独审F0/M0/m0；原人工稿保留，终态私有目录已归档清理。新提示词节点输入已实际加载登记，但本轮零推理，不代表语义质量提升。见[验收页](reports/wf-comfy-control-01/acceptance.html)与[操作说明](reports/wf-comfy-control-01/delivery.md)。待用户体验；旧R1主干暂停、正式V0–V3完成数不变。下文较早加载未知/待独审描述为历史快照。

2026-11-28实施状态补充：WF-QUALITY-01已交付固定Comfy路径的输出保真增量，见[逐字段/导出验收页](reports/wf-quality-01/acceptance.html)。原工作流的景别、运镜描述、主体动作、光线和风格进入可编辑页面；保留不可变机器原文和同次原报告，区分人工改动与未经独立核实的工作流运动估计。此增量不修改模型、采样或工作流，不代表长期多引擎架构、精准PTS、持久保存或模型理解质量已完成。

日期：2026-11-27。产品方向依据：用户要求本机具备Ollama、ComfyUI或其他兼容引擎之一即可使用LVW，不将ComfyUI设为必装依赖。方向已明确；下述接口/用例是待实施包冻结的设计，不是现有功能或验收通过。决策见[ADR-22](docs/adr/ADR-22-LOCAL-ENGINE-ADAPTERS.md)，机器设计见[候选设计](plans/candidates/local-engines/design.json)。执行Stage、预算和完成度不变。

## 1. 产品承诺及其必要条件

LVW是统一的本地素材理解、提示词编辑与整理工作台，不是某个推理宿主的前端。自动反推要求“一个已适配的可用引擎 + 一个适合任务的完整视觉语言模型”，不要求同时安装Ollama和ComfyUI。仅安装引擎或仅有文本模型不代表具备视觉能力。

无模型时页面、人工编辑和导出仍可使用。用户明确选择后端及模型，不自动安装引擎/插件/权重，不静默调用云服务、不在失败时自动切后端重发。增加后端不能造成重复推理或覆盖人工稿。

其他引擎通过窄适配器扩展；OpenAI-compatible本地HTTP接口是候选通用入口，不表示所有标注兼容的服务具有相同图片、多图、时序、结构输出或取消能力。没有API的GUI软件不会仅因安装在本机就自动获得支持。

## 2. 共享生产路径

```text
React / CLI / 后续MCP
       │ 同源LVW API，任务与人工稿身份不变
FastAPI Application Service
       ├ Media/VideoKernel：有界解码、内容hash、实际PTS
       ├ SceneOwner：CPU切镜、采样、人工边界修订
       ├ AnalysisCoordinator：一次一个任务、预算/取消/晚到保护
       ├ AnalysisEngine协议
       │    ├ OllamaAdapter → 本机Ollama + 视觉模型
       │    ├ ComfyUIAdapter → 本机ComfyUI + 固定白名单图/模型
       │    └ LocalHTTPAdapter → 已确认兼容的本地多模态HTTP服务
       └ 统一校验 → raw / 事实与unknowns / 机器建议 / 人工修订 / 导出
SQLite及文件工件保持原owner
```

Ollama与Comfy是可选执行方；浏览器不直连二者、不传任意文件路径。保持单体/SQLite/单GPU协调，不增加微服务平台、任务总线、Redis、动态Agent或模型下载器。

切镜和采样独立于推理引擎，避免只有Comfy用户才能得到多镜头。复用ReaVideo的CPU算法、按镜头理解和渲染思路，不复制其整个运行时依赖。修正全量解码、时间单位与解析兜底；有序帧不能通过一张拼图或像素差被冒充为原生视频理解。

Comfy适配的优先形态是接收LVW已经采好的单镜头图序，运行固定的视觉生成路径，不再偷偷做第二次全片解码/切镜。若首个试验借用整个ReaVideo图，须显式区分“引擎持有的拆解结果”，约束输入预算并重新校验来源/边界，不能直接签成LVW真实PTS/SceneRevision；两种路径不能在一次运行混用或拼接。

## 3. 最小内部接口（候选）

```python
class AnalysisEngine(Protocol):
    async def inspect(self, profile) -> EngineInspection: ...
    async def analyze_shot(self, request, control) -> EngineReply: ...
    async def cancel(self, handle) -> CancelOutcome: ...
```

inspect只读取服务/模型/插件元数据，不在打开页面时偷偷推理或加载GPU。实际能力由单独、显式且有预算的校准用例确认。配置界面测试连接和测试视觉能力是两种动作。

输入ShotAnalysisRequest含：LVW run/attempt/取消token、任务种类、media hash、可选SceneRevision及镜头ID、按序帧hash/真实PTS和受控工件、分析profile/schema/template版本、用户已选择engine/model、截止时间和输入/输出预算。后端不自行重新取样、改顺序或变更场景身份。

输出EngineReply含：后端执行handle、adapter/runtime版本、可确认的模型ID/修订、原始模型回答、结构化候选、输入呈现方式/样本映射、缺失和警告、失败/取消/清理事实。未知digest必须写未知，不能由模型名或文件名伪造hash。

服务统一验证后才生成正式业务结果；adapter不能直接写人工稿/PromptRevision/Scene。现有strict Job/ModelRun/PromptSpec不直接添加字段或改枚举。新增引擎配置、内部envelope和来源sidecar先使用兼容overlay，经对应packet冻结后才接线和迁移。

取消返回必须区分“停止后续子任务”“请求取消”“已确认推理终止/资源释放”“未知”。关闭HTTP连接不能被adapter声明为物理取消成功。release/load等管理动作是独立的可选EngineControl能力，不强迫所有第三方适配器伪造同等生命周期。

## 4. 能力不是一个ready布尔值

| 能力项 | 能力边界 |
|---|---|
| image | 真正消费图像并完成基础视觉对照 |
| ordered_frames | 接收多张图并保持来源顺序；尚不等于利用时序 |
| temporal_reasoning | 用有顺序真值的短片确认变化/顺序，不从模型卡直接继承 |
| native_video | 后端有自己的视频/temporal编码入口，仍须验证采样/时间映射 |
| structured_output | 区分后端约束解码和普通文本后校验；两者均不能跳过业务校验 |
| cancel/release | 请求级取消、物理终止、模型卸载各自声明，不以一个cancelled合并 |
| limits | 模型/运行时/profile对应的帧数、像素、上下文、输出和耗时预算 |

每项能力记录`unknown / declared / verified / unsupported`及对应模型修订、运行时版本、profile和验证证据。服务可达不等于模型可用，图片通过不等于动作通过。模型/adapter/profile变化使相关校准失效，但不强迫每次启动重复完整验收。

仅支持图片时，允许单图反推；视频可提供明确标注的逐帧外观分析，但不能标成连续动作已识别。任务要求时序而后端未验证时，提示选择兼容模型/后端或显式降级，禁止后台自动换引擎或编造动作。

## 5. 三类适配器边界与现实状态

| 适配器 | 已有事实 | 本轮设计增量 |
|---|---|---|
| Ollama | 现有LVW生产入口已直接调用Ollama；相关历史单图/基本短视频证据存在 | 包装已有provider、保留原入口兼容；不得把多图API或旧appearance-only证据冒充时序理解 |
| ComfyUI | 用户工作流及native Qwen3.5路径已有源码/历史展示；LVW尚未接通此adapter | 核对实际注册节点、构造固定API格式图、prompt_id映射、仅读取对应history和受控输出 |
| Local OpenAI-compatible HTTP | 本轮未实现、未验证 | 作为后续最小扩展点，逐服务确认图片数据、模型名、模板、结构输出及取消行为 |

Ollama原生REST视觉输入是base64 images；Comfy接口是排队图与history/WS结果，不应强行共用同一wire payload。统一的是业务请求/结果，协议转换留在adapter内。

官方接口依据：[Ollama Vision](https://docs.ollama.com/capabilities/vision)、[ComfyUI Server Routes](https://docs.comfy.org/development/comfyui-server/comms_routes)。这两份接口文档不证明本机选定模型的动作质量或清理行为。

第三方插件首版采用受版本控制/显式启用的适配器注册表，不动态下载执行陌生Python，不提供任意Shell/SQL/文件读取接口。可选依赖按后端隔离；仅用Ollama的安装不因Comfy缺失而报import错误，反之亦然。

## 6. 用户界面与社区安装体验

启动LVW本身不启动任何未选择的模型后端。首次进入：选择Ollama、ComfyUI或本地兼容API→填loopback地址→读取模型/节点列表→选择兼容模型→查看任务能力/限制→开始反推。只配置一个即可，不强制同时安装或配置其他后端。

引擎设置展示：连接状态、选定模型、任务可用范围、缺插件/模型、能力证据状态、当前占用及当前任务。未配置的后端不作为全局错误。模型不可用时编辑/导出仍可用。

“切换引擎”只作用于下一次明确发起的任务；正在执行的任务绑定原profile快照、不会中途迁移。历史结果显示当时后端/模型信息，不按当前设置改写。

首版候选profile最少字段：profile_id、adapter_id、loopback endpoint、model_id、可选固定workflow引用/hash、限制profile、共享/受管运行模式。绝对模型目录、可选token、宿主路径只存服务端配置；日志和导出脱敏。不是公开任意endpoint的代理。

本轮只设计loopback本地服务，不新增LAN/远程/云访问授权；重定向和DNS最终落点必须保持允许范围。未来远程后端独立scope，不能因“OpenAI-compatible”自动继承。

## 7. 资源、安全与恢复

LVW协调其发起的GPU任务，不能保证控制未接入的外部程序。多个后端可配置，但同一GPU默认串行；后端切换前必须确认本轮任务终态，未知释放状态阻止新重负载，不误杀其他项目。

共享服务默认只管理请求，不能全局stop/free/interrupt；受管模式才可按PID/birth/句柄执行已授权生命周期。Comfy全局interrupt不是prompt级取消；Ollama共享模型卸载也可能影响其他客户端。页面按钮随实际能力显示，不能把旧Ollama资源按钮原样用于所有后端。

跨后端缓存键至少区分media/frame hash、采样/时间映射、engine/adapter/runtime/model身份、分析profile/schema/template。身份不完整时禁止跨后端共享推理缓存。CPU编译/编辑/导出不再调用模型。

结果失败应区分不可达、模型缺失、能力不支持、预算/资源不足、超时、拒答、格式无效、取消和释放未知。具体稳定错误码/DTO由实施包冻结，不在本轮修改已冻结错误枚举。原始回答原样保留，_raw乱码只作诊断，不能当成功建议。

## 8. 快速原型与开源适配分步交付

**顺序修订（ADR-23）**：用户进一步要求本阶段最多1 Agent·天，直接迁入现有工作流，指定Qwen3.5-9B权重。本节是长期能力切片；不再要求先完成E1共享CPU提取才能接E2。当前最小迁入以第10节为准，2–4/3–6日估计不再作为本阶段目标。

E0：仅离线完成产品方向、协议和能力矩阵设计（本轮）；不恢复暂停/429任务。

E1：共享CPU切镜/采样和统一协议，先将已有Ollama provider薄包装，保持单图/人工路径；以一个动作短片确认实际任务边界，不能先承诺所有Ollama模型均支持动作。

E2：接Comfy可选adapter，复用完整9B/native逐镜头路径，并在相同页面显示同类结果；关闭Comfy仍可选Ollama，关闭Ollama仍可选Comfy。先串行验证两个backend profile，不建并行worker池。

E3：按真实社区需求增加一个本地兼容HTTP adapter/示例；不把兼容所有软件设为首个原型的前置。能力声明和版本锁定仍必需。

快速原型估计：复用单一已存在兼容后端的首个闭环仍可按约2–4有效开发日评估；同一页面同时具备两个已验证adapter与后端独立安装回归，初步约3–6有效开发日；第三类适配另按具体服务估。均为设计估计，不是日历承诺，额度/GPU/依赖/质量问题单列。原R1/M1依赖变化及正式准入仍须packet记录，不从本方向批准推断已激活Stage。

候选验收：Ollama-only安装不导入Comfy依赖、Comfy-only安装不要求Ollama、无引擎人工可用；同一图/三镜头短片分别走真实后端并核对输入/来源/结果；能力不足明确降级或阻断；乱码不成功；切换不覆盖人工稿/历史；旧响应不发布；共享资源不误停；适用后端取消/清理终态真实。复用共享校验，只新增协议差异测试，不把原完整模型矩阵复制到每个adapter。正式分母在实施包追加，不拿旧189/29直接签新增范围。

## 9. 与旧提案/文档的协调

本设计取代上轮“优先Comfy暂作原型唯一后端”的建议，保留其窄范围/先体验/最小验收原则。AGENTS4中“V1不依赖Comfy进程”保留为“不强制依赖Comfy”；docs39中“Comfy不进入识别依赖链”的绝对限制改为“Comfy为可选识别执行方，Ollama可独立使用”。这不是同时要求两套服务常驻，也不把V3生成交接混入视觉分析权限。

当前已交付仍以execution-control和真实证据为准。方向采纳不等于接口冻结、业务可运行、模型下载授权、429额度恢复或人工签署。本轮不改旧Stage packet、canonical schema/固定用例、预算或完成数。

## 10. 一Agent天迁入MVP（ADR-23优先于前文长期实施顺序）

### 最小产品路径与边界

用户选择图片或受支持短视频→现有LVW上传→显式选择Comfy迁入预览→固定API图运行→本次JSON/text回传→页面按镜头显示描述/提示词→人工编辑→TXT/JSON下载。不能从工作流保存的ShowText widget取答案；模型的原始回答和每次运行来源保留。现有Ollama页面路径与人工稿保持可用，新增入口是可选预览，不冒充已完成持久化或M1。

这不是将整个Comfy画布嵌入前端，也不复刻节点系统。工作流是受版本控制的内部执行配方，前端只传media_id和明确选项；不能提交任意图、节点代码、绝对路径或Shell。接口位于现有FastAPI内的兼容overlay命名空间，建议`/api/v1/engine-previews`；最终名称/请求/响应由实施packet冻结，旧strict Job/batch不改。

### 直接复用与最小适配

| 所有者 | 本阶段必须做 | 后移 |
|---|---|---|
| 既有Media owner | 校验/暂存输入、受控临时副本及本轮文件清理 | 原件目录、长DJ视频与新容器 |
| Comfy adapter | 固定节点图、模型字段、上传句柄、prompt_id、本次history/输出映射、超时和晚到隔离 | 自动探测任意插件、通用图编辑器 |
| Rea工作流 | 使用其切镜/按镜头采样/native VLM/JSON文本关键路径 | 重写切镜、精准运动/相机估计、统一SceneRevision |
| LVW页面 | 一个可选入口、状态/错误、镜头卡片、人工编辑、下载 | 新主题、复杂时间轴、完整引擎设置中心 |
| 现有任务/稿件owner | 保留人工稿、拒绝旧响应覆盖；不重复实现持久化事务 | 本原型不得替代原R1保存重开 |

图片按一镜头处理。短视频候选输入界限经ADR-24用户扩容决定更新为≤60秒、≤现有256MiB上传限制（60秒实现/验收状态以当前坐标为准）；在受控临时副本中CPU降采样到长边≤640且≤8fps、最多480帧，再进入会全量展开图像的插件，不能仅靠其后置max_side声称内存有界。该限制是新预览profile的拟定准入值，不改旧短视频入口，也不是原质量阈值已获批准或性能已测。先核实现有FFmpeg/加载节点可实现；无法有界则阻断该视频入口而非偷偷全片加载。

明确向用户展示“工作流采样近似分镜/时间；未验证完整动作覆盖”；固定采样fps传给节点，不能拿原fps计算重采样帧。工作流像素位移不作为物理相机运动事实；结构输出须白名单解析，禁止`rec.update`任意覆盖LVW身份。无法追溯帧的字段标记不足，不生成正式PTS/SceneRevision。

模型固定逻辑名称`Qwen3.5-9B-abliterated_int8_convrot`，候选文件`Qwen3.5-9B-abliterated_int8_convrot.safetensors`；大小写/相对路径以实际注册信息为准，实施绑定文件SHA256。使用完整9B native视觉生成路径，不使用`qwen3vl_32b_*_minimax_h3*`。`abliterated`不是保证无拒答或高准确率，乱码/重复标点/拒答/格式失败均应作为失败展示，不能当有效提示词。没有文件、视觉输入不兼容或缺节点即返回明确原因，不静默换权重或下载。

共享Comfy默认只拥有本次请求。不可用全局interrupt/free去停别人的任务；不能删除整个input/output目录。断开页面只阻止结果发布，不谎称GPU已停止；若本次执行未确认终态，记录待清理且不抢跑新重负载。已知本轮临时文件在执行终态后删除；原件、模型和其他运行产物不碰。

### 工作预算与实现包

**当前工作优先级**：2026-11-27用户已确认Claude额度恢复，随后明确要求先整改文档、不要继续主干。原R1 goal保持暂停，本轮不启动worker或真实模型。以下迁入预览不依赖原R1全部保存重开验收，原R1义务另行保留；它也不能代替正式M1准入。过去“等待额度”是历史证据，当前暂停原因是用户要求的文档整改。

1 Agent·天按最多8累计活跃Agent小时上限执行；不是8小时×多个Agent。下列是分配上限，不是已发生用时：设计/冻结0.75h；工作流/API桥接2.5h；页面接线1.5h；端到端和关键负例1.5h；隔离审查/最多一次纠偏/交付1.75h。总量含当前修订；墙钟等待另记，原累计模型/验收预算不重置。若设计超分配，只能在8h内重新分配，不能追加隐藏工时。

只建一个`WF-MVP-01`实施包，Codex一次冻结允许文件/接口/运行身份/命令/失败清理，原可见Claude唯一实现owner；实现者一次交付API+UI+自检收据，独审一次汇总。额度恢复前只做离线设计，不派生替代Agent绕过429。复用当前执行器和已有测试，不新增通用Harness或先做Ollama重构。冻结前列明与当前R1的精确依赖；本轮不激活新Stage、不把本预览验收冒充原goal完成。

### 有界验证与交付条件

先用一张非私有图片和一段≤10秒、≤三镜头的非私有短片验证公开入口到真实模型的闭环。样本必须有授权及来源hash、输入边界和可人工比对的内容，不能用保存答案替代；每类默认一次有效运行，只有明确修复后最多一次受影响复验，且不得超过原母授权余量。完整输出应能对应可见人物/场景/动作；无法判断或漏检标记unknown，不以JSON有效证明质量。

复用快速回归检查构建/类型及受影响入口，并集中覆盖：缺服务/缺模型、格式垃圾、超时或取消晚到不覆盖人工稿、已有Ollama和人工路径未破坏、仅本轮临时工件清理。重负载不逐提交重跑。至少独立检查API实际回包来自本次prompt_id，而非widget/旧history；正式189/29不作为每轮预览检查，也不据预览通过缩减完整V1义务。

可交付状态是“可选工作流预览MVP，待用户体验”，而非完整V1/M1 PASS。达到8h、再次429/审批拒绝、缺模型或运行授权、发生无法证明的资源清理时停止，保留部分成果和一个集中阻塞清单。最多一次纠偏之后仍失败就报告，不再追加微包或测试平台；不降低数据/人工稿/资源安全。验收文件应给启动/选择后端/上传/查看镜头/编辑下载步骤和实际样本输出，不能只给测试数量。

### 一次冻结的实现表面

现有`lvw/backend/app/main.py`负责注册兼容预览入口，现有media owner提供受控媒体引用；新增一个局部adapter文件负责固定图/后端请求/结果白名单。UI只修改`App.tsx`、`api.ts`和必要的`types.ts`/样式。具体基准字节与命令在实施包生成时绑定，不把本表当任意文件写授权。不重写`service.py`、runtime资源控制或持久化owner；确有一处必要接线先列影响，不能整文件覆盖原WIP。

候选公开入口：`POST /api/v1/engine-previews`提交media_id和固定profile_id；`GET /api/v1/engine-previews/{preview_id}`读取本次状态/结果；`POST .../{preview_id}/cancel`只撤销发布意图及尝试本次请求取消，必须单列execution_state。endpoint/DTO最终以实施包为准。请求不接受客户端任意模型路径、图JSON或backend URL。前端轮询复用现有请求层，不增加WebSocket基础设施。

输入绑定preview_id、media_id/hash、固定workflow/model/profile；输出最少包含状态、本次prompt_id、所用模型与图身份、按index/start/end/description/video_prompt组织的镜头、warnings及失败/清理状态。身份/时间由代码控制，模型字段只白名单取值；旧Job/ModelRun不扩枚举。raw为诊断独立展示，可供人工编辑，但不可因有文本就标成功。

本轮不新增业务DDL。预览结果是会话级；可导出含来源的JSON作为用户可保存产物。原R1保存重开仍保留原SQLite和不可变修订设计，后续按精确接口吸收有效观察，不写两份数据库或提前迁移。UI明确会话性质，不让用户误认为刷新后必然恢复。

### 预算内依赖图与停止点

```text
文档整改（本轮，原主干暂停）
  → WF-MVP-01一次冻结（固定图、模型、API/UI范围、预算/清理）
  → 同一实现者桥接后端＋薄UI＋直接自检
  → 代表性真实图/短片＋关键负例
  → 一次隔离独审 → 必要时一次影响纠偏
  → 统一页面体验及真实输入/输出说明

原R1完整收口、正式M1/R2：保留，非本预览完成声明
第二后端重构、通用插件/长视频/V2/V3：后移
```

不可继续扩大为“先完成所有旧R1测试才能看到工作流”的路线；也不以快速原型名义绕过人工稿/路径/来源/共享服务安全。若现有节点缺少安全的运行方式，报告该具体必要缺口和剩余预算，不重建平台来掩盖阻塞。

### 60秒扩容交付增量（2026-11-28）
ADR-24扩容已合入eaa19bd8，实际60秒/480帧样本页面编辑导出闭环与最终CPU纠偏独审完成，待用户体验。真实样本是公开6秒素材慢放/补尾帧生成，不代表自然速度长片全部动作质量。旧失败及原10秒验收保留，不签完整R1/M1/V1。证据：[验收页](reports/workflow-preview-60s/acceptance.html)、[最终独审](reports/workflow-preview-60s/independent-closure-final/review.md)。

---

<!-- source: docs/41_LOCAL_DEPENDENCY_SETUP.md -->

# 本机依赖清单与 Agent 安装指引

状态：R0 的候选执行指引；当前本机路线已按 [ADR-27](docs/adr/ADR-27-USER-MANAGED-LOCAL-DEPENDENCIES.md) 调整。清单是包级说明，不是全平台 SBOM，也不证明依赖已安装或 Stage 已通过。

## 用户要准备的组件

| 类别 | 包/组件 | 版本依据 | 用途与检查 |
|---|---|---|---|
| 系统 | Windows + WSL2 Ubuntu（当前验证目标） | 以当前实际环境记录为准 | 启动器调用 `wsl.exe`/`wslpath`；不宣称已验证其他发行版或第二台机器 |
| 服务端 | Python 3.12+；`fastapi`、`httpx`、`pillow`、`pydantic`、`jsonschema`、`python-multipart`、`uvicorn` | 直接依赖范围见 `lvw/pyproject.toml` | WSL 后端；安装前检查 Python 版本与项目隔离环境 |
| 测试（可选） | `pytest` | 见 `lvw/pyproject.toml` 的 `test` extra | 开发/验证使用，不是用户运行前置 |
| 视频 CLI | `ffmpeg`、`ffprobe` | 用户发行版仓库提供；逐机记录 `-version` 输出 | 视频 probe/抽帧；两项均需从实际后端 PATH 找到 |
| 前端构建（可选） | Node.js、npm、React、React DOM、TypeScript、Vite、tsx | 包版本见 `lvw/frontend/package.json` 与 `package-lock.json` | 仅开发构建/测试；已交付的 `dist` 运行不要求 Node/npm |
| 推理引擎 | 本地 ComfyUI 服务及本项目固定工作流所需节点 | 按 `integrations/comfy/` 与本机 ComfyUI 节点管理器清单核对 | V1/V2 主路线；LVW 不自动安装 ComfyUI 或节点 |
| Comfy 自定义节点 | `ComfyUI-ReaVideoBreakdown`、`ComfyUI-Custom-Scripts` | 版本/commit 由本机 Agent 记录，不由 LVW 自动升级 | 分别提供视频拆镜和 `ShowText|pysssss` 节点；只补工作流实际需要的节点包 |
| ReaVideoBreakdown 直接 Python 依赖 | `numpy`、`opencv-python-headless` | 以该节点仓库 `requirements.txt` 为准；版本由 ComfyUI 环境解析 | 在 ComfyUI 自己的 Python 环境中检查，不装进 LVW WSL venv |
| Comfy 推理运行时 | `torch`、`av`、`comfy_kitchen` | 由本机 ComfyUI 安装管理；登记实测版本，不单独覆盖升级 | 工作流/视频/量化执行依赖；当前 `comfy_kitchen` 版本与模型转换信息有差异，需报告版本，不自动强制改版 |
| 模型 | `Qwen3.5-9B-abliterated_int8_convrot.safetensors` | 以当前已核验本机模型记录/哈希为准 | 外置模型；绝不由启动器或 Skill 下载 |

清单来源：服务端依赖来自项目声明文件；ComfyUI 节点、模型和工作流以仓库集成说明及本机实际注册状态为准。每台机器的安装 Agent 应将“声明要求”“已发现”“本次补装”分开汇报。

## 用户本机 Agent Skill

仓库级 Agent 指引位于 [`skills/lvw-local-dependency-setup/SKILL.md`](skills/lvw-local-dependency-setup/SKILL.md)。用户在本机终端要求“检查/补齐 LVW 依赖”时，Agent：

1. 读取本文件、`plans/local-dependency-manifest.json` 和 `AGENTS.md`，先只读检测现有环境。
2. 对缺失项给出包名、目标环境、安装命令和预计下载量；依照本机用户委派执行安装，不重复安装已有合格组件。
3. 不下载模型、不更换模型、不安装云服务、不启动可见浏览器；不更新整个系统或 ComfyUI。
4. 对 Python 包优先使用项目隔离环境；FFmpeg/ffprobe 使用用户当前 Linux 发行版包管理器的 `ffmpeg` 包。不得用同名 Python wrapper 冒充 CLI。
5. 安装后记录 `python --version`、直接包版本、`ffmpeg -version`、`ffprobe -version`、实际可执行路径和退出码；然后只做一次后端启动/健康检查及视频 CLI 冒烟检查。
6. 失败时保留原始输出并停止，不循环换源/升级/重装。没有第二台机器时明确注明“未做跨机器兼容验证”。

## 当前已知边界

- 当前 WSL 证据观察到系统 `ffmpeg`/`ffprobe`；它只描述本机，不证明 Windows ComfyUI Python 与 WSL 服务端共用同一套媒体二进制。
- ComfyUI 的节点使用其独立 Python 环境。已有 2026-12-01 本机快照观察到 NumPy 1.26.4、OpenCV Python 4.11.0.86、PyAV 18.0.0、Torch 2.9.0+cu130、imageio-ffmpeg 0.6.0 与 comfy_kitchen 0.2.41；其中 `ComfyUI-ReaVideoBreakdown` 声明 `opencv-python-headless`，而本机分发包名为 `opencv-python`；模型头部转换信息写 comfy_kitchen 0.2.35。它们只是当时的包/元数据观察，不证明兼容或不兼容。Agent 检查直接包即可，不自动升级/降级，也不把 Python 包冒充 LVW 后端 PATH 中的 `ffmpeg`/`ffprobe` CLI。
- 不捆绑 FFmpeg 二进制。本项目历史 LGPL 候选、PE 导入审计及旧路线 C 的来源文件继续留档，不作为本机 Agent 安装依赖的必要步骤。
- 当前依赖清单没有为第三方所有组合做兼容性矩阵；只报告本机实际检查结果。

---

<!-- source: docs/INDEX.md -->

# 文档导航与当前权威

- **当前 ComfyUI 信任边界与 A06 范围**：[ADR-30](docs/adr/ADR-30-SHARED-USER-MANAGED-COMFY.md) · [批准记录](reports/plan-change-a06-shared-comfy-2026-12-08/decision-record.json) · [覆盖层](reports/plan-change-a06-shared-comfy-2026-12-08/a06-scope-overlay-01.json)

- 本阶段工作量与迁入策略：[ADR-23](docs/adr/ADR-23-ONE-DAY-WORKFLOW-MVP.md)、[docs40第10节](docs/40_LOCAL_ENGINE_ARCHITECTURE.md#10-一agent天迁入mvpadr-23优先于前文长期实施顺序)。最多1 Agent·天、指定Qwen3.5-9B；长期后端可选方向保留。

- 当前执行入口：[流程spec](docs/37_DELIVERY_EFFICIENCY_SPEC.md)、[实施路线](docs/38_EXECUTION_PLAN_REFRESH.md)、[唯一坐标](plans/execution-control.json)。
- 产品范围/合同：docs00–04、contracts与plans canonical；V2增量设计见docs33–35，业务未激活。
- 全阶段大纲和历史覆盖：[docs24](docs/24_EXECUTION_MASTER_PLAN.md)。章节中的旧快照不替代当前坐标。
- 原流程改版及依赖审计：[docs36](docs/36_DELIVERY_WORKFLOW_REBASELINE.md)；当前效率增量由ADR-17/docs37补充。
- 决策依据：[ADR-17](docs/adr/ADR-17-DELIVERY-EFFICIENCY.md)及其引用的ADR-16/15。
- 历史阶段packet、失败与签署保留原文；过程大目录的归档索引见[archives](archives/README.md)，复现前按路径/哈希恢复。
- FULL_SPEC从全部docs生成，只是汇编，不是第二份可编辑权威。

- 最新能力收束设计：[docs39](docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md)、[ADR-18](docs/adr/ADR-18-VISUAL-UNDERSTANDING-CONVERGENCE.md)、[候选执行切片](plans/candidates/visual-convergence/plan.json)。仅设计，不替代当前坐标/冻结门禁。

- 目标调整历史与验证负担复盘（动作优先解释已由ADR-18修订3纠正）：[本轮记录](reports/visual-convergence-2026-11-22/action-priority-and-validation-review.md)；docs39和docs37为现有文档增量，不新增平行制度。

- [ADR-19：个人MVP优先与短反馈闭环](docs/adr/ADR-19-PERSONAL-MVP-DELIVERY.md)：实现者有界自检、实际入口Oracle、依赖拆分、集中验证及暂停边界；并入docs37/38和现有机器spec。

- 早期多引擎候选设计：[docs40](docs/40_LOCAL_ENGINE_ARCHITECTURE.md)、[ADR-22](docs/adr/ADR-22-LOCAL-ENGINE-ADAPTERS.md)、[候选设计](plans/candidates/local-engines/design.json)。其“V1 Ollama/Comfy可选”路线已被ADR-25覆盖；V1/V2以Comfy为主路线，Ollama禁选并暂停至V3。

- [ADR-25：Comfy默认、Ollama兼容移至V3](docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)

- [ADR-27：用户管理本机依赖](docs/adr/ADR-27-USER-MANAGED-LOCAL-DEPENDENCIES.md) · [包级依赖清单与本机 Agent 安装指引](docs/41_LOCAL_DEPENDENCY_SETUP.md)

- [ADR-28：可移植发行与跨目录恢复延至V3](docs/adr/ADR-28-PORTABILITY-TO-V3.md) · [计划覆盖层](plans/portability-deferral-v3.json) · [变更记录](reports/plan-change-portability-v3-2026-12-03/decision-record.json)
- **当前交付优先级：个人视频反推MVP**：[ADR-29](docs/adr/ADR-29-PERSONAL-VIDEO-MVP-PLAN.md)、[机器计划](plans/personal-video-mvp-roadmap.json)、[计划重基线记录](reports/plan-rebaseline-2026-12-04/decision-record.md)。不扩建个人MVP的Harness；正式V0.2/V1分母与旧证据仍保留。

---

<!-- source: docs/adr/ADR-15-V2-LIBRARY-NAMING.md -->

# ADR-15｜V2 视觉素材理解与可审核命名整理

日期2026-11-12；CHANGE-V2-LIBRARY-01。状态：PRODUCT_INTENT_ADOPTED / DESIGN_CANDIDATE_NOT_ACTIVE。用户明确授权目标与文档调整，未授权真实源目录、V2运行预算、质量阈值冻结或产品PASS。

Problem：现有Prompt反推不能安全承载本地大量DJ素材命名、原位整理和撤销；上传副本不是原件授权，内存任务不具跨重启保证。

Evidence：基线56832a4源码与执行坐标核验，见reports/v2-library-design-2026-11-12/change-record.json。外部考察文件已读取并哈希，仅为设计输入。

Options：截取Prompt为文件名（丢来源/恢复/权限，拒绝）；独立桌面/资源平台（重复栈/权限，拒绝）；同一单体共享视觉证据、独立描述修订+CPU命名+唯一写owner（采用）。

Chosen：V2以R3/R4承载R23–R30、RN01–RN18候选增量；SourceRegistry/AssetDescriptor/NamingCompiler/RenamePlanner/FileOperationService与原持久任务/资产owner组合；不复用shot_batch12代表千文件。原R13/R14/R15/R16/R21义务保留，L5单独后续。部署及GPU模型不变。

Authority resolution：ADR-07“引用优先/不复制原片”和旧“默认不改源文件”继续成立；仅V2新增登记、显式rename_archive scope、精确计划确认后的唯一owner例外，当前V1仍无原件写权限。原30/39计数是旧设计，已生效多镜头基线38/47；新候选为56/65，未激活前不能据旧门禁签扩展产品。MasterPack v2.0.0非产品V2。

Compatibility：canonical API/core schema/Job/batch/DDL及当前Stage packet/manifest不改，增量候选独立存放；未来overlay仅增不相交路径及Library_组件。V1仍29项。已签621b1bf统一切片不扩大，S2历史7/8及S3失败/阻断保留。

Migration：实施前审计最终V1实际schema和迁移号，一致性snapshot/校验、事务增量，外部文件journal和DB分离，restore后先协调不盲重放；不在真实库执行候选DDL。

Consequences：新增原生Windows身份/no-replace/句柄防替换、日志和可恢复撤销工程量；不能以exists+os.replace或SQLite事务冒充安全原件操作。稀疏长片采样不证明整场理解；BPM/调性/曲名/身份查询等范围外。

Tests：RN01–RN18明确生产入口/Oracle/负例/终态/清理，真实原生故障与授权30样本/独立留样、V1和原V2累计回归；当前仅确定性设计验证，未来native/model/UX尚未证明。

Approval：用户产品意图与本次设计落盘指令为依据；设计候选需隔离审查、pilot及正式Gate0；新预算/路径/指标批准记录均null。当前V1 WAIT_BUDGET不受此新任务解除。

---

<!-- source: docs/adr/ADR-16-DELIVERY-FLOW.md -->

# ADR-16｜有界验证反馈与开发准入分层

2026-11-15，用户已批准 CHANGE-V1-DELIVERY-FLOW-01。批准依据：[审计](reports/optimization-audit-2026-11-15.md)，原话与边界：[批准记录](reports/workflow-rebaseline-2026-11-15/approval.json)。

立即生效：O1受控定向验证前置、O2辅助诊断义务分层、O6固定问题台账与证据差异复用。O3职责拆分只做最小内部提取并重新冻结允许文件；O4先做逐Workpack依赖审计；O5只在关键安全和有限运行计划具备后执行代表性pilot。本次不新授运行次数或产品PASS。

定向检查、固定189组件checkpoint、产品29项、人工签署是四个不同层次。运行候选前仍由root封存源码/guard/依赖/命令/预算并ACK；取消“辅助静态细节全部关闭才能启动任何受控定向检查”的循环前置。旧packet原样保留，新候选使用[优化组件合同](reports/workflow-rebaseline-2026-11-15/optimized-n1-01/contract.json)，其运行计划尚未冻结。

产品数据/原件/权限/隐私、实际资源清理、假绿、固定集合或质量阈值、候选和证据身份、必要签署继续阻断。仅当运行已真实FAIL、必要原始结果/原始错误/候选绑定/授权和清理事实均可验证、缺失仅为辅助附加诊断且无产品/假绿风险时，可由隔离审查列Minor技术债，登记owner及退出条件。任何未知均不满足例外，不能由实现者自降级。

旧M2/M3审查不改写，新版本按[义务复核表](reports/workflow-rebaseline-2026-11-15/optimized-n1-01/obligation-review.json)重新取证；当前没有任何Major因本ADR自动关闭。关键事实写入失败或未知清理仍不得PASS。

正式Stage DAG与历史完成数不变；[Workpack开发准入映射](plans/v1-workpack-development-map.json)区分设计、离线编码、本机运行、正式出门。未经Gate0和实际前置验证的路线仍为待激活；单写入Stage、独立审查、人工门槛、429停止及原累计预算不变。不得用开发准入冒充正式验收或签署。

---

<!-- source: docs/adr/ADR-17-DELIVERY-EFFICIENCY.md -->

# ADR-17｜落实交付效率改进与执行路线收敛

状态：APPROVED_BY_USER。批准：[本轮记录](reports/development-refresh-2026-11-20/approval.json)。

用户同意进展复盘及建议，并要求固化到流程spec、修订计划、整理项目并普通上传Git。采用docs37与机器spec作为ADR-16增量；docs38/路线overlay描述下一执行包。恢复Codex设计/门禁、ClaudeCode实现、隔离审查、执行器事实、人类签署的既定分工。

先关闭资源清理三Major，再验证已有持久化，按既定多镜头及完整V1路线推进。将已经重复的执行工具职责最小收敛，故障矩阵前置，集中审查，按影响复验；不先全仓重构或增加并发。旧冻结计划/manifest保留原哈希，通过overlay增量引用，避免静默改写旧合同。

允许清理可复现中间产物和冗余空间，历史原始证据只作无损可恢复归档；保留失败、人签、未知材料及WIP。当前操作授权包括正常Git上传，不包括强推、历史重写或产品发布。产品硬安全、正式189/29、旧签署范围、原母授权累计账本和429停止规则不变。本轮未运行产品模型/GPU，也不产生产品PASS。

---

<!-- source: docs/adr/ADR-18-VISUAL-UNDERSTANDING-CONVERGENCE.md -->

# ADR-18｜视觉理解能力先验证，保留现有技术栈

日期：2026-11-22。状态：DESIGN_RECORDED_IMPLEMENTATION_NOT_ACTIVATED。

用户明确要求对人体/成人内容识别差距、视频反推方案与开发验证效率重新设计，并尽快以最小功能收束；此意图已授权，无需再次询问是否增加该设计。

架构决定：沿用现有模块化单体和唯一 GPU owner；事实证据与重建编排分离；客观、非露骨的人体艺术描述和人工路径优先；拒答/截断/字段缺失分类，不用伪造占位获得成功；多镜头先三个镜头的实际链路，再原固定集合。主栈不变，切镜评分采用 PySceneDetect 适配候选；模型保留基线，最多对比一个已装 Qwen3-VL-8B-Instruct 兼容产物。实际产物/参数/资源及能力未验证，不能视为切换决定。

不选择：重建服务/桌面平台、多个视觉模型串联、NSFW审批器、拒答绕过、先造新Harness、把所有解析失败当服务不可用、减少最终验收分母。保留原raw/人工稿/修订及用户编辑导出。

[设计与失败矩阵](docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md)和[机器候选计划](plans/candidates/visual-convergence/plan.json)提供实施输入。当前 Stage、packet、manifest 和189/29未更改；用户提出设计不等于批准具体新预算、模型下载、公共DTO、Stage DAG变更或成人私有素材读取。最小持久化替代完整R1前置仍是待裁决建议。正式实施前冻结必要兼容overlay、样本和有限运行计划，按原授权及门禁执行。

本ADR记录设计选择及待验证项，不宣布实现、验收、独审或人工签署通过。依据与现状见[调整记录](reports/visual-convergence-2026-11-22/decision.md)。

## 修订2历史误读与修订3纠正

上一修订把用户“调整开发目标”解释成批准动作优先，并据此替换八图设计；该解释由Codex作出，不是用户授予的优先级变更。2026-11-22用户明确纠正：“我只是说动作理解需要纳入到开发目标 而不是优先做动作理解”。本段取代上一修订的优先级决定，原始版本保留在Git历史及修订2报告中，不据其派发。

动作理解纳入V1/M1人物场景动作义务，动作profile/证据及诊断设计保留；原RC→R1→M1→R2顺序不变。12短片/4与8帧对照仅在对应动作Workpack中作为候选诊断方法，不是全项目新门禁；不替代单图/人体艺术范围。22/32调用都是不同模块的待冻结建议，不自动相加或预留。合同、Stage、189/29、安全、角色、预算、429停止与人签不变。

验证减负只细化既有按影响复验，相关模块的能力试验在模块内提前反馈，不擅自改变产品优先级。

---

<!-- source: docs/adr/ADR-19-PERSONAL-MVP-DELIVERY.md -->

# ADR-19｜个人MVP优先与短反馈闭环

日期：2026-11-22。状态：APPROVED_BY_USER（流程与交付切片）；批准记录见[本轮授权](reports/personal-mvp-2026-11-22/approval.json)。延续ADR-16/17/18，不替代产品合同。

## 问题与决定

2026-11-11统一图视频切片人工签署后，截至11-22尚无新的人工可验收功能增量。资源清理纠偏同时承担产品安全、执行工具和证据工具修改，helper测试通过却缺实际调用方证明；SOURCE_ONLY交付后由root逐条转交失败，反馈过晚。CPU327项约32秒、独立54项约35秒，不能把延期主要归因于测试执行耗时，也没有证据报告整体工时占比。

采用三种明确交付状态：已签基础切片、待交付个人多镜头MVP、完整V1。个人MVP优先完成同源页面的启动/状态/资源释放、短视频时间轴、逐镜头有来源的人物场景动作、人工修订、保存重开及导出。首个体验样例最多三镜头，沿用短片MP4/MOV、256MiB/60s限制；它不是修改完整M1镜头上限或以三镜头替代正式固定集合。人体艺术的客观描述与普通动作纳入对应工作包；不以保证模型不拒答或露骨色情提示词作为出口。

CLI扩展、便携包完善及与该闭环无直接依赖的扩展移到MVP之后的正式收口。原V1质量、安全、恢复、打包、189/29、独审和人签义务不删除；V2/V3不进入MVP。某项恢复若直接影响MVP保存/取消/清理，仍须在MVP完成，不能统一后移。

## 依赖与权限的具体生效方式

批准个人MVP交付切片和重新拆分不必要的前置，不等于今天已批准切换Stage。Codex在对应packet冻结前，逐项记录“消费方→生产owner/合同→必要前置→证据→后移义务及完整V1归属”。不得只因上游Stage未全签而把CLI/便携包等无关项重新塞入MVP，也不得把必需持久化、人工稿保护、取消/清理移走。拆分需要变更现有冻结依赖时，由Codex在本批准范围内形成精确的新packet/准入裁决，保留旧包和历史；未完成该证明前沿用原依赖，不能宣称M1可开工。一次只激活一个业务Stage。execution-control仍是唯一实时坐标。

后续实现包默认同时设计源码与有界CPU自检权限，避免长期“只写源码→root首次发现普通失败”。自检包必须绑定现有执行器/guard、候选身份与字节、精确节点/命令、隔离输出/临时DB、时间/进程预算、有效期、清理及root ACK。Claude在其范围内运行和修正普通缺陷；root审核计划、集中审查及独立复验，不逐条转发可自行读取的日志。变化按冻结规则重新封存，不能把一次ACK当任意候选/命令通行证。当前SOURCE_ONLY纠偏05不自动获得测试权限；必须先按新规则重新冻结并ACK。若现有执行器不支持，不为此另造通用Harness，使用一次集中反馈的退路并记下限制。

## 实施与验证约束

每个功能包先提供一个实际公共入口的健康闭环，随后覆盖少量有实际后果的关键负例。资源终态必须证明真正成功后仍能阻断残留，不仅证明所有失败都会失败；先drain再封存末态。外部OS/HTTP可在CPU测试中替代，被审owner/接线/清理/结算不能mock。实现者定向自检、root按影响复验、Stage一次集中checkpoint和独审；不逐commit重跑全GPU矩阵。不因目标是个人作品而容忍人工稿丢失、误杀、覆盖、伪造成功或未知清理。

新执行工具/跨模块重构须写明对当前闭环的直接必要性、修改范围及退出条件。无直接必要性的建设后移；不是因为模型善于写工具就把工具变成产品前置。连续两轮未退出先合并根因/Oracle复盘，不靠增加测试数或拆成更多微任务延长同一路线。

每次派发只给一个当前packet和一张未关闭义务表，历史按需链接，不要求实现者重读全部历史。未来移交不硬编码过期Major数量：从execution-control读取最新独审/纠偏包。所有新范围外发现统一记录到欠项清单，由门禁负责人判断实际影响；不自动扩本包，不降级真实阻断。

## 预测与暂停

8–13个有效开发日仅为个人MVP粗估。T0须同时满足用户通知额度恢复、Orca正常调度和本轮恢复准入；额度/调度/签署等待单列，当前无固定日历承诺。资源清理与持久化闭环后各更新一次预测，以真实耗时和未关闭义务修正，不天天重写总计划。

本次仅文档与确定性校验，保留用户暂停：不得因本批准启动Claude、探测额度、调用模型或恢复业务。首次429立即停、无自动接手/换模型、窗口容量及可逆配置规则不变。流程校验绿只证明规则一致，产品/能力/提速均未因此通过。

---

<!-- source: docs/adr/ADR-20-R1-WORKBENCH-SAVE-REOPEN.md -->

# ADR-20｜R1工作台完整编辑稿与来源的保存重开

日期：2026-11-24。状态：门禁负责人在用户active goal“冻结架构、合同，完成前端保存/关闭/重开及修订保持”范围内接受的兼容增量；代码准入，运行仍逐候选封存。不是新用户质量/成本/发布批准。

问题：现有Draft六字段不能全部映射到canonical PromptSpec；原RevisionCreate禁止额外source_run_id，PP包有意拒绝未绑定model_adopted。仅接后端PP接口会丢失独立图像/视频输出，或把模型稿伪标human。仅用localStorage也无法支持新浏览器上下文和服务重启后的恢复。

决定：同R1增设版本化workbench路由/DTO及三张私有feature表，复用现有SQLite/Repository/Shot/Revision事务owner。保留全部六字段、完整规范、不可变历史和服务端验证的历史ModelRun/terminal Job capture。仅保存用户实际选中的来源，不提前建设R2任务恢复。canonical Job/Shot/Revision/PromptSpec字段/枚举/旧接口不变；兼容overlay及DDL在contracts/candidates/r1-workbench-save，实施前root冻结为本goal增量。

完整编辑payload有独立hash及ETag，不把编译输出当观察，不挤入unknowns。来源由服务端成功Run/已验证存档确定；人工后续编辑保留模型采纳父链。既有canonical无绑定采纳仍拒绝。版本1核心不破坏；私有feature独立标记，原scene/version2迁移不执行。新增schema全有/全无、完整形状校验、事务回滚；不在开发中打开用户DB。

代价：薄UI之外需要明确编辑状态和来源的事务适配、分页列表和兼容schema，这是完成用户原目标的必要依赖。接受小量历史来源快照存储；不引入第二数据库、通用队列、微服务或新Harness。原PP16作为快速回归保留，新增用户路径义务覆盖真实保存/双重重启、历史、失败/CAS、模型来源和导出。最后只跑受影响的一个正常非私有图片分析及统一页面闭环，不重跑未变RC装载/重启矩阵。

替代方案：只保存text_zh/text_en会丢字段；浏览器主存储不满足服务端重启；把采纳稿统一记human会丢来源；提前实现完整R2任务恢复会扩大范围。均不用于本goal交付。

实现与验收详见plans/packets/r1-workbench-save-01。公开overlay更改、原公开合同变更、未知数据破坏/来源缺失、首次429或审批拒绝均停止并交root裁决，不自行降低验收或换模型。整个产品Stage和189/29保持，独审集中在用户路径完成后，最终人工体验由人类签署。

---

<!-- source: docs/adr/ADR-21-R1-WORKBENCH-CONTEXT-RESTORE.md -->

# ADR-21：工作稿上下文与可信历史选择

状态：架构负责人批准同 R1 兼容纠偏的代码准入；不是运行、Stage 或人工通过。依据 AUTH-PROGRAM-V1-COMPLETE-03 的 within_scope_contract_work，以及用户已批准的保存、历史恢复与来源分离目标。

独审02在2ccb7f94发现R1-WB-09–14：活动草稿、最后保存基线与机器建议混用了来源/规格；历史人工源无法表达为明确选择；异步语义操作交叠；存储准入遗漏错误种类对象；未编辑保存错误地产生人工作者。既有24后端与18真实组合检查通过不关闭这些路径。

决策：活动 DocumentContext 是六字段、完整 base spec/mode、受信来源 capture、source intent 与可选历史选择的唯一 owner。savedDocument 只是已确认基线/修订元数据，不得抢占活动来源。来源ID/完整模型对象必须一致，不以“最后一次分析”补来源。较晚保存回包可推进基线/token，但不覆盖较新的完整上下文。

为降低个人MVP复杂度，跨文稿打开/新建/历史切换与模型分析生命周期、保存/装载互斥；人工文本输入保留可用。控制的disabled与handler guard一致，加载时禁止开始新分析；失败不能遗留忙状态。取消的成功、异常和finally都检查所属epoch。无需增加任务引擎或并发平台。

保留冻结v1 overlay；另建兼容v2 `contracts/candidates/r1-workbench-save-v2/overlay.json`。唯一请求增量是可选 `restore_from_revision_id`，默认null。它只引用服务器已有不可变快照；不接收raw/模型/任务状态。省略/null保持v1手工续编继承语义及原幂等身份。显式历史选择使用所选快照的可信来源，允许恢复没有模型来源的旧人工版本。POST复制可重新建立新文稿的本地采纳基稿，不能跨文稿冒用原基稿。响应schema、SaveSource旧枚举、SQLite feature版本与DDL、全部canonical合同不变。

“另存当前稿”是明确用户动作：保留当前未保存的六字段、完整规格、标题、媒体与可信来源，创建新文稿；不先替换成旧历史、不清空原稿、不改写旧文稿。

完全未变化的保存保持原head/author，只有真实人工改动才新增human revision。模型标签包含逗号合法；未编辑的标签显示串不得拆坏原数组，真正编辑时沿用现有分隔语义，原标签文字继续独立保存。

准入先检查所有保留对象名及种类，再检查完整feature/core必要约束和canonical不可变trigger；拒绝发生在journal/schema/data写入之前，不自动修复陌生数据库。旧失败、旧门禁、分母与签署不改写。由原Claude一次实现六项纠偏，零模型受影响路径集中验证后再安排必要真实组合与隔离复核；不得以新候选抹掉旧FAIL。

---

<!-- source: docs/adr/ADR-22-LOCAL-ENGINE-ADAPTERS.md -->

# ADR-22｜本地反推引擎可插拔，Ollama与ComfyUI均为可选后端

日期：2026-11-27。状态：用户明确产品方向已采纳；详细接口/预算/实施Stage尚未冻结或运行。不是产品PASS。

## Problem / evidence

用户要求推广开源社区时本地具备一个兼容引擎即可使用LVW，不强制ComfyUI。旧V1已存在Ollama路径，用户给出的ReaVideo工作流证明另一条逐镜头native VLM实现可复用；本机H3裁剪32B乱码说明“统一对象接口/引擎可达”不证明模型具有相应视觉生成能力。此前仅Comfy原型提案会增加单一宿主依赖。

## Decision

维持React/TS/Vite、FastAPI、SQLite和共享CPU媒体/场景/任务/人工稿owner。增加窄AnalysisEngine协议，先覆盖已有Ollama provider及可选Comfy adapter，再按需接本地兼容HTTP/显式插件适配器。一个兼容后端加完整视觉模型可用，不要求二者同时安装；无后端时保留人工路径。

共享的是单镜头业务输入与校验结果，不统一底层wire payload。能力按engine/runtime/model/profile分别验证，图片、多图、时序、原生视频、结构输出、请求取消和物理释放分开。禁止自动云回退、下载、换模型重发或把文本模型冒充视觉模型。

## Options / consequences

仅Ollama可保持现状但限制复用；仅Comfy会违反用户便携目标；新建通用推理平台会增加成本。选择小型adapter边界，不建平台。代价是逐后端协议差异及能力验证；通过共享CPU路径/结果校验、可选依赖和单GPU协调减少重复。现有Comfy图作为复用输入，不等同公共LVW业务合同。

## Compatibility / authority resolution

覆盖AGENTS4、docs03/39中“Comfy只能用于V3生成/不得进入识别”的绝对限制：独立LVW界面仍不依赖ComfyUI界面或必须存在的Comfy进程；当用户选择Comfy时，识别可依赖该可选运行时。V3生成执行/文件权限不自动继承。保留现有Ollama入口，strict Job/ModelRun/PromptSpec和旧schema/Stage包不直接编辑，新增envelope/配置/sidecar先候选overlay。

## Migration / verification

按[docs40](docs/40_LOCAL_ENGINE_ARCHITECTURE.md)E0→E1→E2→E3逐包推进。冻结packet时补充具体改动范围、后端能力、对照输入、运行预算、失败码/取消清理及正式分母增量。Ollama-only/Comfy-only安装、无模型人工、同输入真实分析、能力不足、切换晚到/人工稿保护和共享服务不误停必须验证。

## Approval and current status

批准依据是用户本轮明确要求的“本地有Ollama或者ComfyUI或者其他兼容引擎工具即可运行”产品方向；不是用户批准尚未讨论的模型、预算、质量阈值或任意插件执行。仅文档制度更新，不切换当前execution-control、不恢复首次429停止的Claude、不自动允许Codex接手，也不签署人验或发布。

---

<!-- source: docs/adr/ADR-23-ONE-DAY-WORKFLOW-MVP.md -->

# ADR-23｜一Agent·天工作流迁入MVP，指定Qwen3.5完整视觉模型

日期：2026-11-27。状态：用户明确要求的范围、实现优先级与工作预算已采纳；实施packet/真实运行未准入，未实现、未验收。

## 依据与问题

用户要求重新修订架构/PRD/计划/流程，本阶段MVP累计不超过1 Agent·天；直接迁入已有Comfy JSON/子节点功能，模型采用`Qwen3.5-9B-abliterated_int8_convrot`。此前先抽共享CPU链路、再实现多个adapter的顺序超出最短体验路径。反复新增验证设施与细碎纠偏没有交付对应体验，须收束。

## 决定及与ADR-22的关系

长期方向仍为一个兼容本地引擎任选，保留现有Ollama；本次迁入原型只实现可选Comfy适配，不以Ollama重构、第二后端等价验证或通用插件注册中心为前置。既有Ollama不删除，不将本阶段临时依赖变成产品必装条件。docs40第10节是本阶段实施基准；前文E1→E2是长期拆分，优先顺序由本决策修订。

复用本机已核验工作流中的加载→ReaVideoBreakdown→native VLM→JSON/text输出。包装实际节点和API图；不从保存的文本展示字段读取旧答案。首版允许工作流拥有内部切镜，LVW将其作为独立、明确来源的预览，不伪造SceneRevision/真实PTS/正式M1动作能力。长视频、多容器、新切镜框架与运动估计重写后移。

选定模型名是产品配置方向，绝不将H3裁剪32B条件编码器替代完整9B视觉生成权重。用户指定不等于权重已安装、格式兼容已验证或已授权下载。实际文件hash、完整性、runtime/节点版本须在实施preflight绑定；缺文件则有界阻塞，不自动下载/替换。

## 预算与流程整改

将1 Agent·天按最多8累计活跃Agent小时执行，包含本轮设计、实现、自检、独审和收口；并行Agent时间相加。原项目已耗工时单列，不用新预算清零原模型动作/完整验收计数。等待额度/GPU/用户不消耗活跃工时，但必须记录墙钟时间，不能承诺等待也在一天内结束。未知工时写未知，不制造剩余额度。

只允许一个实现包、一次集中审查、最多一次按影响纠偏；总时间先到即停并交付实际代码/差距，不以降安全/删失败/假PASS完成预算。现有快速相关测试复用，无新Harness、无每commit全矩阵、无新增测试数量目标。安全、人工稿保护、清理和真实调用身份不可后移；完整V1义务189/29与R1保存重开不被此原型替代。

## 范围与授权

此次允许文档与候选规格整改，不自动切换当前R1、激活M1或恢复Claude首次429停止；不改旧冻结manifest、原始失败/人签或预算。长期Orca恢复授权保留，但原窗口现已证实退出，最近Provider证据仍是429。需有实际额度恢复依据后再按支持流程恢复原任务。真实运行还须原母授权下的有限子收据；新权重下载须明确范围许可。

**后续用户指令优先（同日）**：用户已明确确认额度恢复，随后再次要求先完成这轮文档整改、不要继续主干。因此原goal已暂停；本轮未启动worker，当前不再以缺额度恢复通知为阻塞。允许更新execution-control中的用户暂停/恢复通知和下一文档动作，保持Stage ID、完成数、预算与历史失败不变；此更新不是产品准入或验收。会话级迁入预览不依赖R1完整保存重开，原R1义务留后续收口，不将其改名结清。

实施/验证/停止条件见[docs40第10节](docs/40_LOCAL_ENGINE_ARCHITECTURE.md#10-一agent天迁入mvpadr-23优先于前文长期实施顺序)。产品变更不表示完整V1或当前goal已经完成。

---

<!-- source: docs/adr/ADR-24-COMFY-PREVIEW-60S.md -->

# ADR-24：Comfy 工作流预览扩容到 60 秒

日期：2026-11-28。用户明确要求“我期望上限扩容至60s”。状态：产品范围变更已批准，扩容已合入候选eaa19bd8；机器与隔离独审通过，待用户体验。真实模型/页面证据绑定65ebd7e9，最终解析/提示修复按53成员影响映射做CPU验证，未追加GPU；不声明完整V1交付。

在既有 WF-MVP-01 会话级预览中，将视频源时长上限从10秒调整到60秒，保持256MiB、8fps、最长边640和固定9B模型，分析副本最多480帧。覆盖声明的完整源区间，不静默截取前10秒；传递副本实测fps，保留采样遗漏和近似时间声明。该采样仍不能保证识别所有短促动作。

这是同一Comfy适配器的有界扩容，不恢复旧R1持久化主干，不修改Ollama路径，不下载/替换模型，不承诺完整M1/V1、精准PTS或任意长片。旧10秒验收与失败记录原样保留，不能用它们证明60秒质量。

480帧意味着图像展开内存最多随帧数增至原来的六倍，运行时间也可能增加。沿用已有900秒任务超时和取消/人工稿/共享Comfy清理边界，不增加自动重试，不执行全局interrupt/free。实际资源或时间不足必须明确失败，不能缩短视频后当整片成功。

验证顺序：CPU exact60/one-over时长及exact480/481副本、端到端受控FFmpeg完整区间/帧率/尺寸/源hash、前端文案/构建；封存候选后按现有母授权派生有限子收据做最多一次60秒非私有样本真实路径验证，再集中独审。真实验证和资源可用性未证前只报告已实现；新增重试不自动获得。原累计预算、首次429停止、人工签署不变。

实现包：plans/packets/wf-preview-60s.md。当前Stage仍R1，原主干暂停。

实施期技术纠偏：首个真实60秒任务的模型已成功，但产品解析器对正常长JSON误拒；原失败保留。门禁负责人依据现有母授权批准一次绑定修复候选的影响复验，见reports/workflow-preview-60s/affected-recheck-decision.json。初始一次估计不自动循环，已消耗和保留预算均不清零；此项不是新增用户预算签署。

---

<!-- source: docs/adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md -->

# ADR-25｜V1/V2以ComfyUI为默认图视频后端，Ollama兼容移至V3

日期：2026-11-30。状态：用户已批准产品路线变更；实现、合同映射及验收分别记录，不代表阶段通过。

## 决定与覆盖关系

用户明确同意图片与视频共用ComfyUI基准路线，要求Ollama适配在V3实施、前端不可选择、旧技术路线固化暂停。变更ID：CHANGE-COMFY-PRIMARY-01。

本决定覆盖ADR-22、docs40及旧PRD中要求当前用户可任选Ollama/Comfy获得自动反推的范围；ADR-23/24的固定工作流和60秒profile保留。LVW仍为React/TS/Vite、FastAPI、SQLite模块化单体，Comfy通过受控API执行，不嵌入节点画布。人工编辑/导出不依赖模型。

## V1交付与用户体验

- 图片、视频默认Comfy；首屏、元数据读取失败、后端推荐Ollama、旧选择恢复都不得静默启用Ollama。Comfy缺服务、节点或模型时显示具体缺项，保留人工路径。
- Ollama选项不可选择，显示“V3兼容规划，当前暂停”；不删除旧provider、历史证据、配置或模型，不启动/探测/卸载Ollama来验证Comfy。
- 图片和视频共享模型身份/环境诊断、事实/未知项原则及人工稿保护；图片不走伪视频流程，不编造连续动作。保留两种固定图的合理差异。
- 注册地址只证明连接；必须校验节点/输入能力、兼容模型和工作流版本。不承诺任意Comfy安装填地址即具备所需依赖。依赖清单及安装引导进入V1运行包设计，不在本变更中下载或修改用户永久环境。

## 路线与合同边界

V1：当前工作流MVP三项集中纠偏→必要保存重开/修订→正式M1镜头证据/可编辑结果→R2运行包/累计回归/独审→整体人工验收。复用已闭合资源组件及有效图片证据，不将Ollama功能等价作为前置。不能将会话预览冒充持久化、近似时间冒充正式PTS。

V2：素材库、描述、命名归档与恢复撤销继续沿已批准R3/R4，默认使用同一Comfy观察来源，人工路径保留。

V3：单列Ollama兼容增量，复用固定流程可分离的切镜/采样/结果协议；重新核实模型格式、能力与同素材质量，不复制Comfy运行时或承诺文字一致。其他集成义务保留。

原V1用例/门禁中provider专属义务需逐项标明保留、Comfy等价替代、V3延期；映射未冻结前不得修改当前固定manifest、删除用例或声称旧189/29已经覆盖新路线。历史PASS/失败及签署不改写。

## 授权与停止

本次授权路线/文档修订及前端禁选的必要CPU实现；不自动增加模型/GPU/服务运行次数或解除WF-MVP-A-01的WAIT_BUDGET。旧18单位/3668秒保守占用保留。整体V1需满足适用合同与独审，人工体验和发布签署仍由用户完成，不承诺尚无依据的日期。

---

<!-- source: docs/adr/ADR-26-SCENE-TOPOLOGY-CAS.md -->

# ADR-26：M1连续边界与拆分合并的兼容增量

状态：架构负责人冻结用于同Stage纠偏实现；不是产品PASS、用户体验签署或新增真实运行授权。2026-12-01。需求依据为现有MS02，独审ctx_19e0fc437ee3已确认M1-A-M5；非新增产品范围，不降低任何门限。

现有canonical Scene PUT只承载一段边界，原实现可产生间隙；缺少拆分和合并入口。保留canonical Scene/Job/body及Scene强ETag，使用contracts/candidates/m1-scene-topology的独立前缀Schema与additive overlay增加GET current-set、POST split和POST merge。新写接口使用集合If-Match和Idempotency-Key；旧PUT继续校验Scene If-Match，并原子追加所有受影响邻段修订。

当前集合须为已核验源范围上的1–12段连续半开区间，首尾不隐式裁剪，内部边界来自真实解码PTS。拆分前段保留原逻辑ID、后段新ID；合并保留首段ID，退出成员仍能按旧ID/修订历史读取。全部旧raw、人工稿及绑定保留，过时绑定不得采纳为当前结果。多head与集合指针均在同一短写事务CAS，失败全部回滚。

集合视图显式提供set_id、media_ref_id、有序SceneRevisionInfo及强ETag，不能与Scene ETag混用。复用不可变scene_detection_set/item及current_set，job_id表示原检测来源；私有增量表记录集合编辑、父集合及冻结幂等响应。实际v2上新增私有结构必须严格准入、先一致性备份、事务安装，不改写旧迁移脚本或凭DDL声称已迁移。

该决策只修复既有义务和兼容接口缺口。Codex负责实现；原隔离审查者集中复验；M1-B/C、完整R1/R2、MS01–08、189/29、原质量Major及必要人签仍待。所有真实动作仍须原母授权范围内的候选/工具/输入/预算/清理有限收据。

---

<!-- source: docs/adr/ADR-27-USER-MANAGED-LOCAL-DEPENDENCIES.md -->

# ADR-27：用户环境管理本地依赖

- 状态：已采纳（用户指示，2026-12-03）
- 范围：R0/V1 本地开发与个人使用的依赖准备、安装说明和启动诊断

## 决定

LVW 不再以随包携带 Python/FFmpeg 或穷举 FFmpeg 所有传递 DLL、重建来源和逐项许可闭包作为 R0 的出门前置。仓库维护包级依赖清单和一个可供用户本机 Agent 遵循的安装/诊断 Skill。用户明确要求配置本机环境时，Agent 根据清单检查已有环境、只补缺项，并报告实际安装版本及命令。

本决定将当前依赖策略定为“源码仓库 + 包级依赖清单 + 用户本机运行时/包管理器”。它不是任意干净机器、便携包或跨平台兼容承诺，也不意味着 LVW 启动时自动联网安装。

## 依赖边界

- LVW Python 直接依赖以 `lvw/pyproject.toml` 为准；具体解析版本由用户环境的 Python 包管理器记录。
- 前端构建依赖以 `lvw/frontend/package.json` 和 `package-lock.json` 为准；Node/npm 仅用于构建。
- 当前视频服务需要可从 LVW WSL 进程 PATH 调用的 `ffmpeg` 与 `ffprobe`。Linux/WSL 用户可使用其发行版包管理器安装 `ffmpeg` 包；不把不同发行版的二进制和 ABI 说成同一构建。
- ComfyUI、工作流节点、Python 环境和模型是用户本机的外部运行时；不复制、不自动下载模型，也不在本阶段将 ComfyUI 整体打包。
- Manifest 记录直接包/外部组件、来源权威、版本策略、检查方式和安装责任，不枚举每个 OS 的传递 DLL。解析后的环境快照仅用于该台机器的复现。

## 保留与覆盖

2026-12-02 用户曾选择路线 C（本地候选 LGPL FFmpeg/ffprobe 随包），相关选择、候选和独审证据原样保留为历史事件。本 ADR 仅覆盖其当前计划效力：不再以候选 01 的二进制来源、完整 PE 导入解析或完整再分发许可闭包作为 R0 必做事项。它不改写 closure-15/16、closure-29/30 的结果，不将其转成成功或失败的相反结论。

V1 的固定产品验收分母、阈值、19,047 MiB 门槛、ComfyUI 主路线、模型质量要求和 Stage 数量均不变。R0 仍为 1/2，直到包级依赖清单、用户本机 Agent 安装指引以及已有真实生产路径证据经一次定向核对，且 R0 出门条件全部成立。无需第二台机器兼容性验收；支持范围只陈述经过本机证据核实的环境。

## 安装和安全

Agent 仅在用户当前明确委派本机依赖补足时执行安装。优先使用项目隔离环境和系统包管理器；不写入应用之外的永久 LVW 配置、不下载模型、不访问云服务。安装前列出将安装的包和命令，安装后记录版本/退出码并做一次入口冒烟检查。产品运行时不执行 `pip install`、`npm install` 或系统包更新。

## 后果

本路线缩短个人环境准备和发布前验证，不承诺免安装便携体验。首次使用者需要安装 Python/WSL、ComfyUI、节点和模型；本机 Agent 可减少手工命令操作。若未来需要公开分发含原生二进制的安装包，须另立发行决策并补做来源、许可证、NOTICE、ABI 和干净机验证；这不阻塞当前个人 V1 路线。

---

<!-- source: docs/adr/ADR-28-PORTABILITY-TO-V3.md -->

# ADR-28：把可移植发行与跨环境恢复统一延后到 V3

- 日期：2026-12-03
- 状态：用户明确批准的计划重基线；产品合同细节仍需在相关 Stage Gate 0 冻结
- 变更记录：`reports/plan-change-portability-v3-2026-12-03/decision-record.json`
- 机器覆盖：`plans/portability-deferral-v3.json`

## 决定

V0–V2 的交付以用户已准备好的当前本机为运行目标。把可移植发行生命周期统一归入 V3/R5c/R31：应用/运行时打包、依赖来源和分发许可闭包、安装/启动/诊断/回滚入口、跨目录或跨用户配置恢复、干净部署配置核验。V3 Gate 0 冻结精确支持矩阵、打包方式、依赖/许可证据、预算和可复现的隔离验收；不承诺任意操作系统兼容，也不要求用户提供第二台物理机器，可在同机隔离目录/用户配置中验证。

用户本机依赖清单和 Agent 安装指引保留为开发/本机准备资料。用户委派的 Agent 可按清单安装缺失依赖；LVW 产品运行时不自动联网安装或下载模型。依赖清单/安装指引不是跨机器兼容性、发行许可完整或 R0/V0/V1 通过的证据。

## 不延期的义务

- V0-S3 仍保留六个工作子项、V0-A01–A12 共 12 项固定产品分母、10 图+6 视频共 16 项质量集、50 个预览引用、既有质量阈值和 19,047 MiB 最低可用显存门槛。V0-A06 继续验证当前主机离线/loopback 安全和既有工作流可用，不再要求中文/空格路径安装。
- S3 的候选/模型/工具/进程身份、有限预算、进程级离线执行、清理、集中验收、独审和必要人工签署不变。把安装包延期不能消除安全隔离阻塞。
- R0 的 Comfy provider-smoke 与 Q01（12 图+6 视频）仍是功能性义务；当前本机依赖清单和用户 Agent 指引作为辅助资料，不要求第二台主机。R0 仍未通过。
- V1/R2 保留本机 Comfy 主路线、数据修订、SQLite、CLI、项目导入/导出 X02/X03、离线/文件安全与完整功能；仅 A11 的跨目录/用户迁移与便携运行包退出 V1。V1 本机累计门禁为 28 项。
- V2/R3–R4 的素材库、命名、文件操作、备份/恢复和 MCP 仍按候选设计在当前主机实现；仅发行/跨环境迁移从 V2 门禁移至 V3。V2 本机候选累计 37 项。
- V3 保留原有对端 E2E/恢复项，新增 PORT01 与 R31，并纳入 A11；正式累计 48 项。既有 V2 候选 overlay 重新派生为 55/66，不激活 V2 业务 Stage。

## 分母映射

| 范围 | 原计划 | 新计划 | 说明 |
|---|---:|---:|---|
| V0 | 12 | 12 | A06 收窄到当前主机离线/安全；不删除用例或质量义务 |
| V1 | 29 | 28 | A11 迁至 V3；X02/X03 保留 |
| V2 | 38 | 37 | 累计移除 A11；资产/批次/备份功能保留 |
| V3 | 47 | 48 | 纳入 A11 与新增 PORT01 |
| V2 产品增量候选 | 56 | 55 | RN01–RN18 保留，A11 移至后续 V3 |
| V3 产品增量候选 | 65 | 66 | RN01–RN18、A11、PORT01 均在 V3 累计范围 |

以上为计划分母重映射，不是实际通过数。历史收据、失败、批准、Stage Packet、S2 7/8 快照不改写；当前 Stage 状态仍由 `plans/execution-control.json` 唯一决定。

## 影响与退出条件

V0/V1/V2 更快聚焦现有机器上的可用功能，减少安装器、原生运行时许可分析和没有第二台机器可验证的兼容工程；代价是这些版本不宣称开箱即用、随包可迁移或任意 Windows/WSL 组合受支持。V3 将承担集中一次的发行/支持矩阵和恢复工作，估算需在 V3 Gate 0 依据实际依赖与许可重新核定。

本 ADR 不切换当前 Stage，不给予模型/GPU/下载/网络或文件写授权，不改变 V0 当前 0/6、R0 1/2、S3 固定安全/质量门槛，也不等于任何版本 PASS。

## 后续安全范围修订（ADR-30，2026-12-08）

本 ADR 的历史“不延期的义务”中要求 A06 对 Comfy 进程实施当前主机离线/进程级隔离的表述，已由用户批准的 [ADR-30](docs/adr/ADR-30-SHARED-USER-MANAGED-COMFY.md) 精确覆盖。当前产品连接用户管理且可能共享的 loopback ComfyUI；A06 只验证 LVW 自身 connector、请求身份绑定、共享队列不干预及 LVW-owned 清理，不宣称 Comfy/custom nodes 进程树级断网或整机离线。此后续决策不回写本 ADR 的历史批准文本、原 Stage Packet 或既有验证结果；当前执行解释以 ADR-30 与 `CHANGE-A06-SHARED-COMFY-01` overlay 为准。

同日另有用户批准的 `resource-policy-change-01` 删除预运行 19,047 MiB free-VRAM 数值门槛；运行中遇到 OOM/资源错误仍须 fail-stop。这里的历史数值不再是当前运行准入条件，详见 `reports/v0-s3/coordinate-reconciliation-2026-12-08/resource-policy-change-01.json`。

---

<!-- source: docs/adr/ADR-29-PERSONAL-VIDEO-MVP-PLAN.md -->

# ADR-29｜先完成可用的视频提示词反推 MVP，收缩 Harness 前置

日期：2026-12-04。状态：用户批准并生效。批准来自用户对“停止扩建 Harness、清理后续计划并按产品闭环重排”的明确指示。

## 背景

本项目的核心产品目标是让用户在本地导入图片/视频，取得可用的视觉描述与提示词，查看并编辑结果，再复制或导出。当前路线在 V0-S3 Gate 0 准备上累积了 Q01 来源审计、外部硬 watchdog、父级封存/证明和进程级离线执行器等要求。它们服务于更完整的质量/发行证明，却已成为个人 MVP 的前置；当前产品进度仍是 R0 1/2、V0-S3 0/6，尚未形成相称的用户可见增量。

## 决策

1. 当前交付优先级切换为 **PERSONAL-VIDEO-MVP**：先闭合现有 ComfyUI 主路线的图片/短视频真实反推、镜头结果展示、人工编辑与导出。复用现有 React/FastAPI、已集成 Comfy 工作流、已有启动器和现成检查；不另建 UI、通用 Harness、执行器、watchdog 或证据平台。
2. 个人 MVP 的最小验收以一条真实图片路径和一条真实短视频路径为代表，均须从本项目公开入口触发，确认真实 Comfy 任务/结果身份，结果非空且可理解，用户可编辑并复制/导出。可复用当前候选中仍有效的真实证据；不得把旧失败或不同候选的结果拼成通过。该代表性验收只证明个人 MVP 路径，不声称总体模型质量达标。
3. 只保留直接保护用户与本机的必要检查：支持范围与不静默截断、loopback/无云、原媒体不改写、人工稿不丢失、取消/失败不伪成功、临时文件可清理、GPU运行沿用现有资源门槛和授权。用既有定向测试/类型检查/构建及一轮集中真实路径检查；对受影响代码做一次聚焦独立审查。不要按测试数量、收据层数或 Agent 数量衡量完成度。
4. Q01 12图+6视频、S3 Q16/50项预览、S3六项形式出门与多层执行 Harness **不再是个人 MVP 的前置**。它们作为正式质量/完整版本路线的未完成义务保留；未完成时不能宣称正式 V0.2、完整 V1 或发行通过。除用户重新要求正式质量/发行出门外，不继续扩建这些 Harness，也不为其生成微包/重复准备循环。
5. 当前正式 V0–V3 完成计数、旧候选/失败/授权/人工签署和固定分母不改写。当前 S3 Gate 0 准备状态标注为“正式版本路线暂停；个人 MVP 不受其阻塞”，不是 S3 PASS，也不改变任何历史状态。
6. 完成个人 MVP 后，由用户体验签署决定是否继续正式版本路线；计划顺序为补齐正式 V0/R0 义务，再 R1→M1→R2，随后 V2 R3/R4，再 V3 R5a/R5b/R5c。正式路线的合同、固定分母、必要安全要求和发行边界继续适用。

## MVP 出门条件

- 现有启动入口可以打开 LVW 页面，并能看见 Comfy 服务/模型环境是否可用；不得把“可人工编辑”伪装成模型已就绪。
- 图片与短视频均通过 LVW→Comfy 真实路径完成至少一条代表性闭环；核对输入、workflow/prompt 身份与本次结果来源。
- 视频结果呈现工作流实际提供的镜头/时间信息；不得将工作流采样误称为精确 PTS 或完整动作覆盖。
- 结果能在页面修改，并复制或导出；失败不会覆盖人工稿或产生成功假象。
- 本机运行与临时产物按现有边界隔离、清理；一次聚焦独立审查无未关闭阻断问题；随后交给用户人工体验。

此处不新设总体质量分数、性能阈值、样本分母或模型推理次数额度。真实运行仍受现行母授权、子运行收据和资源门槛约束；MVP计划不扩张这些授权。

## 不在本次改变

- ComfyUI仍是V1/V2主路线；Ollama页面禁选并延期V3，不恢复旧路线。
- 不改媒体处理、持久化、镜头证据、取消、安全或公共API合同。
- 不宣布当前候选已通过；现有产品完成数仍由`plans/execution-control.json`决定。
- V2本地素材库、命名/原件写入，以及V3可移植发行/外部集成仍在各自阶段，不进入个人MVP。

## 后续计划治理

本决策覆盖当前个人 MVP 的工作顺序及个人 MVP 准入，不删除正式发布计划。新发现只有直接阻断 MVP 出门条件时才进入当前实现包；其余作为后续义务记录，不追加到当前包。只有新产品目标、用户体验反馈或真实阻断证据才能重新打开已冻结的 MVP 范围。

## 2026-12-04 计划收敛补充

用户要求暂停计划扩建并清理后续开发计划。本补充将“计划细化”改为按需推进：

1. **当前只维护 PERSONAL-VIDEO-MVP 的可执行细节。** 当前交付范围仍是本机 ComfyUI 图片/短视频反推、镜头结果查看、人工编辑与复制/导出；先完成 MVP-P1 产品闭环，再做一次受影响检查和代表性图/视频闭环，最后聚焦独立审查并交用户体验。
2. **MVP 结束前不准备后续正式 Stage 的实现包、子包、Harness 或未来候选合同。** 可做不干扰当前工作的只读调查；除真实阻断当前 MVP 的问题外，不开启其他版本的设计或实现线。
3. **后续路线只保留粗粒度顺序，不提前展开细节：**正式 V0/R0 未完成义务 → R1 → V1-M1 → R2 → V2（R3/R4）→ V3（R5a/R5b/R5c）。到某个后续阶段临近准入时，再基于届时真实代码和用户体验反馈编写该阶段的最小实施与验收方案。
4. 本补充是计划治理和当前交付排序，不删除或改写既有合同、Stage Packet、运行/失败证据、固定分母、批准记录或 `development_outline` 完成数。正式 V0.2、完整 V1/V2/V3 仍未因此通过；是否在 MVP 后恢复正式路线，由后续实际体验和用户目标决定。
5. 估算仅记录已发生工作和剩余工作量区间，不设置 Agent 小时硬停止，不给未经验证的日历完成承诺；既有模型、GPU、运行时长、授权、资源门槛及人工签署边界继续有效。

---

<!-- source: docs/adr/ADR-30-SHARED-USER-MANAGED-COMFY.md -->

# ADR-30：连接用户管理且可共享的本机 ComfyUI

- 日期：2026-12-08
- 状态：用户批准，产品安全边界变更；不代表实现、A06、R0、S3 或 V0 通过
- 批准依据：用户明确表示“本机存在 ComfyUI 即可供 LVW 使用，不要求 LVW 独占或抢占”，并批准修改该安全范围
- 变更记录：`reports/plan-change-a06-shared-comfy-2026-12-08/decision-record.json`

## 决定

V0–V2 的本机 ComfyUI 按用户管理的本地依赖处理。LVW 可以登记并连接用户已运行的 loopback ComfyUI，即使该服务正被其他工作流共享。LVW 不要求独占 ComfyUI、GPU 或队列，不因服务忙碌而清队列、插队、取消其他任务、全局 interrupt/free、卸载模型、停止或重启既有服务。

LVW 的安全保证限定为 LVW 自身：目标地址必须由用户配置且为 loopback；LVW 的产品调用路径不得调用云端/远程 provider、下载模型或把用户媒体发到非 loopback 地址。每个请求以 LVW 自己提交的 `prompt_id` 关联状态/history/结果。用户管理的 ComfyUI、custom nodes、启动器和它们创建的子进程属于受信任外部依赖；LVW 不声称监控或阻断这些进程的网络访问，也不声称能够证明整台主机或 Comfy 运行时离线。

对 LVW 自己启动的辅助进程，仍须按进程身份管理和清理。默认连接既有 ComfyUI 时，LVW 只清理自己创建且能证明归属的临时文件和任务；不清理、不终止共享服务或他人任务。

## 对既有要求的精确覆盖

本 ADR 通过版本化 overlay 覆盖 V0-A06/V0-R06 及 S3 Gate0 中“必须对 ComfyUI 全进程做 OS 级非 loopback 阻断并观测其全部外联尝试”的范围。A06 仍要求真实验证 LVW loopback endpoint 校验、实际生产调用路径、请求身份绑定、共享队列行为、失败状态披露、无云/无下载的 LVW 路径以及本轮清理。

本 ADR 不改变：

- V0 十二个产品用例、Q01 的 12 图+6 视频及 10/12、5/6、关键幻觉 0 门槛；
- S3-Q16 独立的 10 图+6 视频集合及冻结阈值；
- A12 历史 NO-GO、既有失败、收据、Stage Packet 与 S2 历史快照；
- 有限预算、候选/模型/样本/运行绑定、运行时 OOM fail-stop、清理和集中独审要求；
- 任何真实模型运行所需的现行授权与子收据。

改变的是安全保证范围和 A06 验收 Oracle，不是验收分母。旧的进程级隔离设计与结果保留为历史证据，不被追认为符合新范围，也不被改写。

## Gate0 最小验证

Gate0 只需建立以下 LVW 自身边界的可复核证据：

1. 配置拒绝非 loopback/云端 Comfy endpoint，且失败发生在媒体发送前；
2. 生产入口只向绑定 endpoint 提交，记录本次 `prompt_id` 并据此读状态/history/结果；
3. Comfy 共享忙碌时显示等待/忙碌，不清空共享队列、不取消无关任务；
4. 未调用下载、Ollama 回退或远程服务；
5. 终止后只清理本轮 LVW-owned 工件；既有 ComfyUI 仍由用户管理。

这不是整机断网测试。ComfyUI 或插件自行外联的风险由使用者的本机信任边界承担；若未来要提供 Comfy 进程级隔离保证，须另立范围与平台能力决策，不得在当前 A06 中暗示已满足。

## 后果

该路线匹配个人用户已有 ComfyUI 的实际部署，避免 LVW 抢占共享 GPU/队列，并移除构建和验证 OS 级 Comfy 进程隔离器的当前 Gate0 前置。代价是 LVW 不再宣称 Comfy 插件级或整机级“完全离线”；对不信任的 custom nodes，应由用户自行在可信运行环境中管理。实现、定向验证和独立审查完成前，A06 与 S3 仍未通过。

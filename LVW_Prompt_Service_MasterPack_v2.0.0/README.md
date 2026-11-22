# LVW Prompt Service｜V0–V3 全阶段统一开发基线

**文档包 v2.0.0 · 执行计划修订 2026-11-20 · V0-Min 与 R1a 单图切片已签署；完整 V1 尚未完成。**

[验收报告、原视频与11段留样](验收报告与盲测视频.html) · [人工验收与体验指南](人工验收指南.html) · [打开 HTML 总览](START_HERE.html) · [交互原型](prototype/index.html) · [完整规范](FULL_SPEC.md) · [Codex 启动](CODEX_START.md) · [需求追踪](plans/requirements.json)。

## 当前执行坐标与多 Agent 治理

前端“本地后端服务”控制面板增加了“资源清理”：通过原生原句柄关闭本轮 LVW 启动的模型服务，核对退出及 GPU/运行环境可用内存；下次分析前须重新点击“启动模型服务”。人工稿、媒体和模型文件保持不变。升级后须关闭旧启动窗口，再双击原启动图标打开；清理结果与真实验证边界见 [资源清理记录](reports/resource-cleanup/README.md)。该按钮不会结束其他软件，也不保证释放整机全部显存。

产品规格仍由本README、`docs/`、`contracts/`和`plans/`定义；[Agent Governance](.agent-governance/README.md)在其上增加角色隔离、Stage Packet、Workpack、候选/证据绑定、预算等待和反假绿门禁。唯一当前坐标为[execution-control.json](plans/execution-control.json)。

当前 Stage、门限、暂停原因和子阶段完成度只读取 [execution-control.json](plans/execution-control.json)，不在 README 保存第二份坐标。完整开发大纲、V0 十二项覆盖与下一个人工门限见 [执行总纲](docs/24_EXECUTION_MASTER_PLAN.md)；已批准效率改进见 [流程spec](docs/37_DELIVERY_EFFICIENCY_SPEC.md)；[docs25](docs/25_PLAN_OPTIMIZATION_PROPOSAL.md)保留历史提案，本轮没有降低产品门限。

历史签署：V0-Min 候选 `1d48142…` 与 R1a 单图切片 `df4943ce…` 已获人工验收。它们不批准 V0.1、V0.2、完整 V1 或生产发布；S0 和后续失败记录不因此改写。

项目负责人已批准[目标收缩决策](docs/22_V0_MIN_REBASELINE.md)：当前只交付单图反推、独立人工稿、四输出和复制/JSON/TXT 的 V0-Min；视频移至 V0.1，安装回滚与完整质量移至 V0.2。原十二项 V0 门槛作为 V0.2 兼容别名保留。

项目负责人随后批准[简易前端提前实施决策](docs/23_V1_EARLY_FRONTEND_SEQUENCE.md)：不新增 V0-Min.1，先执行 `R0 → R1a`，以最终 React/FastAPI 架构交付单图简易前端，再补 V0.1/V0.2，最后完成 R1/R2。该调整不改变任何版本固定分母，R1a 也不等于 V1 PASS。

项目负责人已批准[图文与视频统一前端切片](docs/27_UNIFIED_MEDIA_FRONTEND_PROPOSAL.md)：先在同一React/FastAPI页面接通最小图片/短视频输入、建议、人工稿、导出和必要取消，再请求统一人工核签。该切片提前复用R1/R2能力，不补签旧S2、不宣布完整R1/R2或V1通过；当前候选与真实阻塞读取execution-control。双击LVW.exe即可进入统一入口，具体步骤见[指南](docs/26_MANUAL_ACCEPTANCE_GUIDE.md)。

## 一套文档，不再多条互斥路线

| 阶段 | 用户能做什么 | 实现载体 |
|---|---|---|
| **V0 / MVP** | 本地上传图片或短视频，反推、编辑、复制/导出四类 Prompt | 现有 ComfyUI + Prompt Assistant + Ollama；无业务数据库 |
| **V1 / 独立服务** | 六类创作模式、四类目标编译、人工版本、独立运行 | React + TypeScript + Vite / FastAPI / SQLite / Ollama |
| **V2 / 素材理解与整理** | 保留镜头/配方/检索/MCP，新增来源描述、命名预览、不覆盖归档与恢复撤销（候选） | 复用现有后端，增加 PySceneDetect、FTS5、官方 MCP SDK |
| **V3 / 项目群适配** | Navia证据 → LVW提示词 → Narralens建议；受控Comfy生成交接 | 薄适配、版本合同、GPU协调、迁移回滚及真实E2E |

**完整包含V3本身，不只写“未来再做”。** 当前批准的实施优先级为 `V0-Min(PASS) → R0 → R1a → V0.1 → V0.2 → R1/R2 → V2 → V3`；发布与验收顺序并未改变。Codex依据机器可读计划和冻结 Stage Packet 推进，不一次性混建全部功能。

## 不变的原则

人工编辑/保存/内部导出不以模型成功或内容审批为条件；不新增NSFW审核器或审批状态；不承诺模型永不拒答。文件、网络、凭据、资源和供应链安全保留。**全阶段不使用Gradio/NiceGUI**。V0原生Comfy界面不会取代V1长期React方向。

LVW管理视觉观察、创作意图和提示词版本，不接管Narralens的导演/剪辑/生产审核，不替代Navia的知识采集，不重建视频生成引擎。“重资产”指结构化数据、来源、版本和关系，不是复制所有原片。

## 包内包含

PRD、目标体验及门限、全阶段架构与实现方案、分期开发计划、详细验收、HTTP/MCP/数据合同、SQLite起始DDL、六类模板、V0工作流**设计规格**、版本迁移、离线部署、风险、逐项旧包映射、可点击原型、Codex指令及校验工具。

`workflow_specs/`不是已可导入Comfy的工作流。真实节点和插件版本必须由目标机读取后生成。HTML是设计演示，不运行Gemma4、不代表产品实现。

## 完整性与证据边界

本轮实际读取v1.0.0/v1.1.0原ZIP，并在legacy原样保存；更早包原件本轮不可读，使用对话和后继包继承的决策并明确标识。详见`sources/baselines.json`和`docs/12_CHANGELOG_AND_COVERAGE.md`。旧R01–R20、A01–A22、F01–F07均有映射，新增V0独立编号。

所有产品测试初始NOT_RUN；文档/Schema/HTML校验不等于GPU、业务质量或对端集成PASS。声明完成需执行当前版本门禁和累计回归。第三方接口未就绪标BLOCKED，不用Mock冒充E2E。

## 本地阅读与校验

在 Windows 资源管理器中双击项目根目录的 **`启动LVW.lnk`**（或直接双击 `LVW.exe`），在启动窗口选择图片、视频或人工验收指南，无需输入命令。图片入口复用 `START_LVW.cmd`；视频入口自动准备隔离环境并打开本机页面。详细说明见 [启动器说明](launcher/README.md)，图片旧入口说明见 `lvw/README.md`。

解压后打开START_HERE.html；无CDN/外部字体。文档结构检查：`python3 tools/verify_pack.py`。完整Schema验证：`python3 tools/verify_pack.py --schema`（构建/验收环境需预装jsonschema）。治理与反假绿负例：`python3 tools/verify_governance.py --self-test`。产品证据检查：`python3 tools/check_release.py reports/product-results.template.json --target V0`，模板未执行，预期拒绝发布。

## 2026-11-12｜V2产品目标已调整，业务尚未激活

LVW定位为**本地优先的视觉素材理解与整理工作台**：共享有来源的观察，服务提示词反推、描述/标签、可审核的本地命名与同卷归档/撤销。V1目标及签署范围保持；V2以R3/R4扩展，原PTS/配方/FTS/MCP/批量恢复/备份义务保留。

入口：[产品目标](docs/33_V2_PRODUCT_REBASELINE.md) · [详细架构/文件协议](docs/34_V2_LIBRARY_ARCHITECTURE.md) · [执行/验收](docs/35_V2_LIBRARY_EXECUTION_AND_ACCEPTANCE.md) · [ADR-15](docs/adr/ADR-15-V2-LIBRARY-NAMING.md) · [候选激活条件](plans/candidates/v2-library/activation.json)。候选R23–R30/RN01–RN18追加后V2/V3为56/65项，未激活canonical旧38/47；V1保持29。旧30/39只是历史基线。设计不是已实现或原件写授权，指标与预算待pilot及正式冻结。

完整规范从docs生成：`python3 -B tools/build_full_spec.py`，一致性只读检查加`--check`；本轮候选校验：`python3 -B tools/verify_v2_library_design.py`。

V2-D0文档调整已完成，设计独审及聚焦复审F0/M0/m0，Codex已作[文档就绪裁决](reports/v2-library-design-2026-11-12/decision.md)。这仅冻结可实施设计快照，原生能力/pilot/样本/预算及正式Stage准入仍待；未激活V2或恢复当前V1。

## 2026-11-15｜交付流程调整已批准

[新流程与逐步实施](docs/36_DELIVERY_WORKFLOW_REBASELINE.md) · [ADR-16](docs/adr/ADR-16-DELIVERY-FLOW.md) · [机器政策](plans/v1-delivery-workflow.json) · [开发准入映射](plans/v1-workpack-development-map.json)。定向反馈前置、辅助诊断分层和证据差异复用生效；最小职责提取与垂直切片仍逐包冻结，正式Stage依赖/最终分母/安全门槛/人工签署保留。docs25的旧P项按其历史状态，不等于整体获批；本次批准范围以ADR-16为准。

## 当前开发流程与接续

[文档导航](docs/INDEX.md) · [已批准流程spec](docs/37_DELIVERY_EFFICIENCY_SPEC.md) · [最新实施计划](docs/38_EXECUTION_PLAN_REFRESH.md) · [机器路线](plans/v1-execution-roadmap.json) · [下一goal](plans/packets/rc-review07/next-goal.md)。ClaudeCode负责实现，Codex负责设计与门禁，隔离实例独审；当前未关闭纠偏项从execution-control读取，已有真实成功不能代替正式接受。历史过程产物的整理说明见[归档索引](archives/README.md)。

## 视觉理解收束设计（2026-11-22）

[docs39：单图、人体艺术与多镜头](docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md)与[ADR-18](docs/adr/ADR-18-VISUAL-UNDERSTANDING-CONVERGENCE.md)记录最小迭代、保留技术栈与模型对照方案。设计已落盘，尚未实施/实测；当前Stage、已签范围及最终门禁保持，不能由“成人内容”选项推断模型质量已达标。

2026-11-22范围澄清：连续人物动作/动作顺序纳入V1多镜头目标，不优先于其他开发工作。原RC→R1→M1→R2顺序保持，动作试验在M1相关包内安排；见[docs39修订3](docs/39_VISUAL_UNDERSTANDING_CONVERGENCE.md)。

2026-11-22个人MVP流程：[ADR-19](docs/adr/ADR-19-PERSONAL-MVP-DELIVERY.md)明确先交付保存重开、多镜头页面及编辑导出，后续包默认有界实现者自检，保留正式V1义务。当前暂停不因文档批准解除；8–13有效开发日只是满足T0条件后的粗估。

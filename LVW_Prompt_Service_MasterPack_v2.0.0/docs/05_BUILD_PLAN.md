# 05｜完整开发计划与实现交付

## 当前个人视频反推MVP（ADR-29）

当前优先目标是通过现有统一页面和Comfy工作流闭合图/短视频反推、镜头结果、人工编辑、复制/导出。具体三包路线见[personal-video-mvp-roadmap.json](../plans/personal-video-mvp-roadmap.json)。MVP只做直接阻断该路径的修复；复用既有实现、启动入口和检查，不再扩建通用Harness、执行器、watchdog或证据平台。

R0 provider-smoke、Q01（12图+6视频）、S3 Q16/50预览与S3正式六项仍在完整V0/V1正式路线，但本轮不作为个人MVP前置。它们没有通过，未来正式阶段也不能略过。完成个人MVP只产生“可供用户体验”的候选，不自动完成V0.2或V1。

权威清单`plans/tasks.json`给每项依赖、产物、关联需求/用例、实现步骤与阶段出门。下表是阶段范围目录；实际执行拆分、完成度、V0全覆盖、进入/退出与失败恢复见 [24｜执行总纲](24_EXECUTION_MASTER_PLAN.md)。未冻结的后续 Stage 不称为可直接执行；准确命令、候选与授权需在其 Gate0 补齐。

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

V1-D0设计/工具→原前置→R1四包→M1三包→R2四包；每Stage集中验收、一个实现owner。 权威执行索引见[新版V1计划](30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。

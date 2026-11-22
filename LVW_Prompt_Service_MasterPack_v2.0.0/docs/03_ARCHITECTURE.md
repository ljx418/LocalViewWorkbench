# 03｜架构设计：连续演进，不重复建系统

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
                       CPU预处理→Ollama VisionProvider
                       V2分镜 / V3 Comfy执行适配
```

浏览器不直连Ollama，不拿绝对路径/凭据；MCP薄代理到同一服务，不因多客户端启动多份GPU Worker。V1关闭Comfy仍可运行；V3只有生成任务才依赖Comfy。

## 代码边界

`domain/{PromptSpec,compiler,revision_policy}`不依赖HTTP/Comfy；`services/{media,analysis,assets,jobs}`持有业务；`adapters/{ollama,comfy,navia,narralens}`隔离协议；`repositories/sqlite`唯一写权限；`api/cli/mcp`入口共享服务。前端只管理展示和草稿状态，不复制后端事务规则。

V0提取的模板/预处理/结果合同可迁移；Comfy节点ID、插件路由、session graph不是正式业务对象。输入output schema版本需转换，不把V0 run_id当revision_id。

## 控制面与执行面

CPU编译/保存与GPU队列独立。V1 SQLite记录job/attempt，进程崩溃标interrupted、显式重试；V2才提供批量续跑策略/lease/恢复。写入时CAS检查attempt_id和cancel_epoch；结果原子发布，人工修订append-only。

V3 GPU协调只约束所有接入协作租约的生产者；不控制未接入的外部Comfy/Ollama。发现未知占用返回RESOURCE_BUSY，不能kill其他进程。对端队列和本地job要有分别的id，不制造分布式“恰好一次”承诺。

## 数据权威与缓存

媒体本体引用默认归来源系统；hash标识内容，asset_id标识业务引用。模板版本、模型digest、采样、输入hash形成analysis_key；结果缓存只供显式复用、不得覆盖人工稿。更新模板产生新key，不能命中旧结果伪称已用新模板。

## 部署单元

V0增量工作流/薄扩展；V1一个Python服务（含静态前端）+已有Ollama；V2增加同应用模块而非新数据库服务；V3按需启用外部适配。无Redis/MongoDB/独立向量库/大Agent运行时。Node仅构建，所有浏览器资源本地。


## 2026-11-11批准的V1范围与角色修订

V1新增SceneRevisionOwner、FrameEvidenceOwner与有界持久化父子任务，单体/SQLite/单GPU不变。 权威执行索引见[新版V1计划](30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。

## 2026-11-12｜V2共享视觉事实与安全文件操作

同一FastAPI/SQLite增加SourceRegistry、AssetDescriptor、NamingCompiler、RenamePlanner、FileOperationService/Journal。最后一项是唯一原件写owner；Repository仍是唯一数据库写边界。浏览器/MCP只用ID与相对展示位置，无新桌面/数据库/微服务。最终V1持久任务与修订须以真实交付核验后复用；现有内存字典不当作库。

analysis_key的template版本指**分析模板**；命名模板仅参与plan_hash，改命名模板不重推理。创作输出不升级事实；源文件业务ID、物理身份与内容hash分离。native no-replace、短事务intent/文件动作/event、恢复及反向计划完整规范在[34](34_V2_LIBRARY_ARCHITECTURE.md)。候选设计未激活，原件写权限不从V1继承。

## 2026-11-15 最小职责分离

ADR-16/docs36将native平台原语、run生命周期、证据记录、测试夹具清理分清唯一owner。保持同一FastAPI/SQLite/Ollama单体；先逻辑隔离及最小夹具helper提取，允许文件范围由新packet冻结。不得把本设计当成生产broker重写或提前引入V2/V3平台的授权。

## 视觉链路收束设计

[docs39](39_VISUAL_UNDERSTANDING_CONVERGENCE.md)沿用本架构与docs31 owner，区分观察证据、内部诊断、正式机器建议与CPU编排。候选采用现有FFmpeg真实PTS及PySceneDetect帧评分适配，不引入第二解码/推理服务；模型对照与兼容DTO未冻结，当前生产接口不变。

动作范围增量（优先级不变）：appearance与action候选profile分离；VideoKernel提供短窗真实PTS，VisionProvider保持图序，FrameEvidenceOwner管理动作/对象/区间/来源，Compiler只编排事实。4/8帧对照、重叠窗口及输入预算均先试验再冻结，当前旧视频合同不变，见docs39修订3。

# 03｜架构设计：连续演进，不重复建系统

> **2026-11-30 路线变更已批准**：按[ADR-25](adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。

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

V1新增SceneRevisionOwner、FrameEvidenceOwner与有界持久化父子任务，单体/SQLite/单GPU不变。 权威执行索引见[新版V1计划](30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。

## 2026-11-12｜V2共享视觉事实与安全文件操作

同一FastAPI/SQLite增加SourceRegistry、AssetDescriptor、NamingCompiler、RenamePlanner、FileOperationService/Journal。最后一项是唯一原件写owner；Repository仍是唯一数据库写边界。浏览器/MCP只用ID与相对展示位置，无新桌面/数据库/微服务。最终V1持久任务与修订须以真实交付核验后复用；现有内存字典不当作库。

analysis_key的template版本指**分析模板**；命名模板仅参与plan_hash，改命名模板不重推理。创作输出不升级事实；源文件业务ID、物理身份与内容hash分离。native no-replace、短事务intent/文件动作/event、恢复及反向计划完整规范在[34](34_V2_LIBRARY_ARCHITECTURE.md)。候选设计未激活，原件写权限不从V1继承。

## 2026-11-15 最小职责分离

ADR-16/docs36将native平台原语、run生命周期、证据记录、测试夹具清理分清唯一owner。保持同一FastAPI/SQLite/Ollama单体；先逻辑隔离及最小夹具helper提取，允许文件范围由新packet冻结。不得把本设计当成生产broker重写或提前引入V2/V3平台的授权。

## 视觉链路收束设计

[docs39](39_VISUAL_UNDERSTANDING_CONVERGENCE.md)沿用本架构与docs31 owner，区分观察证据、内部诊断、正式机器建议与CPU编排。候选采用现有FFmpeg真实PTS及PySceneDetect帧评分适配，不引入第二解码/推理服务；模型对照与兼容DTO未冻结，当前生产接口不变。

动作范围增量（优先级不变）：appearance与action候选profile分离；VideoKernel提供短窗真实PTS，VisionProvider保持图序，FrameEvidenceOwner管理动作/对象/区间/来源，Compiler只编排事实。4/8帧对照、重叠窗口及输入预算均先试验再冻结，当前旧视频合同不变，见docs39修订3。

## 可插拔反推引擎

[docs40](40_LOCAL_ENGINE_ARCHITECTURE.md)与ADR-22保留早期多引擎候选；其V1 Ollama/Comfy任选路线已由ADR-25覆盖。V1/V2使用本机Comfy固定图，Ollama和其他HTTP兼容后移V3；不改变strict Job/ModelRun/PromptSpec，不建立通用推理平台。

**ADR-23本阶段优先级覆盖**：先做现有FastAPI→固定Comfy API图→native完整9B→本次JSON/text→现有React预览的薄桥接；工作流可暂时持有内部切镜，必须标注采样时间/来源且不写正式SceneRevision。共享CPU切镜提取与Ollama适配器重构保留为后续收敛，不作为迁入前置。用户指定模型是`Qwen3.5-9B-abliterated_int8_convrot`，不是H3裁剪编码器；运行兼容未验证。详见[ADR-23](adr/ADR-23-ONE-DAY-WORKFLOW-MVP.md)。

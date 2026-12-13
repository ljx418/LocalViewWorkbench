# R1 Comfy 来源与保存重开接线

状态：同一 R1 源码编码准入。来源为完整 V1 goal、Codex V1 接手授权、既有 R1/workbench 源码准入及 ADR-25。CPU/浏览器/真实运行分别封存；本文件不增加模型运行次数，不通过 WF 质量门禁或 S3 依赖，不改正式 189/29。

基线：6ab51afe95fe84cfba31c22bafe3cc168c09c117，已复用持久化 owner，49 项 CPU 检查通过。旧 frozen overlay/manifest 不改写。

## 兼容合同与唯一 owner

新增候选 overlay `contracts/candidates/r1-comfy-source/overlay.json`。原 SaveRequest/strict Job/ModelRun 不变。服务端 `GET /api/v1/engine-previews/{id}/source-capture` 返回版本化 `lvw.comfy-source/1` 来源、Job/ModelRun 只读投影及六字段原机器稿。仅成功、非取消、identified submission、terminal execution、request cleanup released、raw/parsed shots/输入及图身份齐备的实际记录可投影。

ModelRun.id = 实际 preview.id；Job.id = 同一个实际 preview.id（同一工作任务的两个只读视图，不增加任务）；两者 attempt_id = 实际 Comfy prompt_id；Job.result_ref = 该 ModelRun.id。服务端 lookup 不从客户端接收 Job/ModelRun/raw。旧 AnalysisService resolver 继续支持原 run。不存在的 preview 不伪造 succeeded 任务。

ModelRun.input_sha256 保持旧合同的原媒体身份语义；额外来源元数据记录分析副本 hash、原 workflow hash、实际提交图 hash、剔除路径后的生成配置、profile、raw shots/reports 和近似时间声明。model_digest 未核实为 null；frames 无真实 hash/PTS 时为空，不伪造。Job.resource_state 仅代表本次推理已终态及工件清理，不声明共享模型卸载。模型观察为未验证的模型陈述，不成为用户事实；正向生成提示归创作域，不凭静态位移编造物理运镜。

SourceCapture 增加可选 `engine_execution`，版本 `lvw.comfy-source/1`；无该字段的旧响应逐字段保持（序列化省略新空字段）。只由服务器 resolver/不可变历史生成，客户端 SaveSource 仍只有 kind/run_id/origin_id。新来源快照使用 source/2 指纹，含元数据；旧 source/1 指纹不改。SQLite 既有 JSON snapshot 容纳此兼容字段，不新建迁移或第二个存储 owner。机器基稿六字段来自服务端原始 cards，人工编辑产生 human 后代；保存/重启/历史恢复不重新调用模型。

## 单包实施和允许范围

backend/app：新增 comfy_source.py，局部修改 engine_preview.py（提交前记录图/配置身份）、main.py（只读来源入口与 resolver）、workbench_models.py/workbench.py（兼容来源及基稿六字段）。禁止改 strict Job/ModelRun/旧 frozen contracts。frontend/src：复用 domain/workbench-state/types/api 中既有持久化辅助，增加薄保存/列表/历史控制；App 和 EnginePreview 局部接线，保留最新环境/取消/dirty/人工稿保护。新增有意义的 CPU/前端生产行为测试；不得整文件覆盖 App 或资源控制。候选合同和本包 reports 可写。

## 自检与集中复核

来源合法/缺失/运行中/取消/清理未知、媒体错配、客户端伪造 raw 拒绝；原六字段基稿与人工后代及原 raw 不变；保存重启后来源/旧历史可读；旧人工及 legacy source 49 项回归；UI dirty/迟到保存/历史/来源不串稿；实际统一页面保存退出重开。CPU 先现有受控 guard、候选/精确节点/新 scratch/root ACK，模型/GPU/网络预算 0；前端构建与浏览器另用既有有界执行器，不新造 Harness。完整来源 UI 路径完成后一次集中独审。真实模型来源若缺新鲜证据如实列 NOT_RUN，不借旧运行拼接关闭。

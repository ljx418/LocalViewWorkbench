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

按[docs40](../40_LOCAL_ENGINE_ARCHITECTURE.md)E0→E1→E2→E3逐包推进。冻结packet时补充具体改动范围、后端能力、对照输入、运行预算、失败码/取消清理及正式分母增量。Ollama-only/Comfy-only安装、无模型人工、同输入真实分析、能力不足、切换晚到/人工稿保护和共享服务不误停必须验证。

## Approval and current status

批准依据是用户本轮明确要求的“本地有Ollama或者ComfyUI或者其他兼容引擎工具即可运行”产品方向；不是用户批准尚未讨论的模型、预算、质量阈值或任意插件执行。仅文档制度更新，不切换当前execution-control、不恢复首次429停止的Claude、不自动允许Codex接手，也不签署人验或发布。

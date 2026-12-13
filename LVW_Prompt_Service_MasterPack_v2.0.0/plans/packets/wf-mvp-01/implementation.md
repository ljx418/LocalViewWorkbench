# WF-MVP-01｜冻结实现范围 / source + bounded CPU selfcheck

2026-11-27；用户已明确启动本goal。现有Stage R1内的可选会话预览增量，不恢复旧持久化goal，不签完整R1/M1/V1。基准b40ef07d5160d9a8d82b4aa303d2a5de0d41028b；新Orca子工作区lvw-wf-mvp-01，原lvw-v1-d0-implement及WIP不可写。

## Owner、文件、现成输入

唯一实现owner：Orca可见ClaudeCode。Codex负责本包接口/门禁、真实运行绑定和独审协调。允许修改本工作区的`lvw/backend/app/main.py`及新增`engine_preview.py`；必要时`config.py`只加可选本机后端配置；`lvw/frontend/src/{App.tsx,api.ts,types.ts,styles.css}`及新增`EnginePreview.tsx`/`enginePreview.ts`；`lvw/tests/test_engine_preview.py`、现有受影响测试、新增前端`enginePreview.test.ts`；固定图可放`lvw/backend/app/workflows/{image,video}.json`。实施报告仅`reports/workflow-mvp-01/implementation/`。不要改contracts、旧Job/ModelRun/PromptSpec、SQL、旧Stage包、service/provider/runtime owner、其它报告、根执行坐标或治理。确有额外必要文件先汇总一次，不整文件覆盖。

只读复用`/home/administrator/.codex/skills/comfy-media-prompt-reverse/{scripts/reverse.py,assets/image_api.json,assets/video_api.json}`，以及其references/workflow.md。本包设计优于旧分支AGENTS中的Comfy绝对限制。最新AGENTS/ADR23/docs40第10节只读主工作区绝对路径。允许复制固定图至本产品包，核对MIT/来源并记录；不要在运行时依赖个人技能绝对路径。

## 产品/API合同（本增量）

默认固定profile `comfy-qwen35-9b-v1`，模型`Qwen3.5-9B-abliterated_int8_convrot.safetensors`。endpoint由服务端配置，默认127.0.0.1:8188；仅literal loopback，禁止redirect、环境proxy、任意客户端URL/图/模型路径。选择Ollama仍走旧入口；选择Comfy不调用Ollama readiness/load/start。

`GET /api/v1/engine-previews/status`只GET服务/节点元数据，不加载模型，返回available/reason/model/required_nodes，不将服务可达等同视觉质量。

`POST /api/v1/engine-previews`请求只允许`media_id`、`profile_id`（固定值）；202返回统一envelope内preview对象。`GET /api/v1/engine-previews/{id}`读取同一实例；`POST /api/v1/engine-previews/{id}/cancel`撤销发布/后续工作。所有入口沿用现有Host/Origin/body安全及request_id envelope。

预览对象至少包含id、media_id/hash、profile/model、phase（queued/running/succeeded/failed/cancelled）、execution_state（not_started/running/terminal/unknown）、prompt_id（可空）、shots、raw、warnings、error、cleanup_state。取消发布不代表物理推理终止；未确认终态不能写released。不要扩旧Job枚举。清理完成前不得成功发布。输出identity、index/时间由可信程序检查，description/video_prompt只白名单读取；拒绝空/乱码重复标点、_raw/_error和不完整结构，将原回答作为失败诊断保存。

图片：LoadImage→TextGenerateV2→本次ShowText history；normalize成一张镜头卡（description/positive_prompt及来源，不虚构动作时长）。视频：LoadVideo→GetVideoComponents→ReaVideoBreakdown；正确连接分析副本fps，JSON/text采集。CLI本身不是安全边界：其未验证的`api/jobs/{id}/cancel`不要盲用，禁用全局interrupt/free。

## 输入/并发/清理

通过既有MediaStore.get获取上传副本；不接受前端绝对路径。视频源≤10s/256MiB，CPU FFmpeg到≤640长边/8fps/80帧，probe实际副本帧数与fps，超限拒绝，不静默截短。图片用现有受控PNG。副本hash和原上传hash分开。仅受支持短片，无音频识别；近似分镜/采样披露，不写SceneRevision。

单预览串行，拒绝与旧分析/资源清理/服务控制同时执行（只main入口薄互斥接线，不重构旧runtime）。提交前读Comfy queue，忙则明确RESOURCE_BUSY，不干预外部任务。不静默自动重发提交；传输结果未知则execution unknown并保留cleanup待协调，不能重复POST。

本次上传和SaveImage使用独立不可猜UUID子目录，只清理已验证本次返回的路径；共享Comfy根由服务端明确本机配置，WSL/Windows各自正确解析。拒绝路径逃逸/链接/返回错误归属，不删共享目录、不改原片/模型。history成功或失败终态后清理本轮已知临时文件；未终态不删可能仍在使用的输入，不发全局stop/free。shutdown不能假称GPU已释放。

## UI及人工稿

原页面增加可选引擎选择及独立预览组件，状态/错误、镜头卡、可编辑文字、复制/TXT/JSON下载。保持原Ollama和人工编辑。上传/运行/轮询绑定epoch，取消/换媒体/晚到不能覆盖用户编辑；修改已有稿必须显式采纳/确认。预览会话级、刷新保存限制明示；不要实现新持久化。已有资源按钮在预览执行期间禁用，后端也拒绝并发，不能只靠UI锁。

## CPU自检准入/命令

本包允许只在新工作区运行已有Python/Node工具、隔离tmp/pytest根，不调用模型/服务/外部网络，不安装依赖。可用已装主工作区node_modules的只读依赖链接；不要修改共享依赖。

工作目录`<pack>/lvw`：`PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py`。
工作目录`<pack>/lvw/frontend`：`npm test`、`npm run typecheck`、`npm run build`。临时根在本工作区`reports/workflow-mvp-01/implementation/scratch`，每个命令≤240s，整批≤900s，停止/清理自有子进程。不得重跑RC完整模型链。允许定向修源码后在同scope重跑受影响CPU测试，保留第一次失败。

测试必须驱动新增公共入口、实际parser/时序/并发/安全分支，不用测试常量存在证明功能。CPU传输模拟只能证明负例和接线，不作为真实VLM通过证据。模型/浏览器真实运行尚未获本包ACK，由root在候选封存后派生；先交付commit、完整变更、命令退出码和原日志，READY_FOR_REVIEW，不自签PASS。

## 预算/停止

总8累计Agent小时含设计已计提0.75h；本实现目标≤4h（桥接2.5+UI1.5），验证和独审另在原8h内。一次集中审查/最多一次影响纠偏。首次429/审批拒绝立即停止，不能换供应商或自动root接手。工作区env仅CLAUDE_CODE_MAX_RETRIES=0，无模型/权限配置变更。旧global ledger仍38模型动作/8有效完整/2614秒（本轮只读快照，不清零）；真实前再核对并登记。缺节点/文件/权限按明确原因汇总，不下载/修改Comfy安装。

## WF01–05最终义务

WF01：本次页面→真实模型→本次prompt_id结果；WF02：指定完整9B/有界视频/近似时间；WF03：编辑复制下载/旧路径/人工稿保护；WF04：缺服务模型、垃圾、取消晚到及本轮清理、共享不误停；WF05：真实图短片原始输出、CPU结果、独审及HTML体验说明。全部实际证据齐备才由Codex裁决自动化门槛。

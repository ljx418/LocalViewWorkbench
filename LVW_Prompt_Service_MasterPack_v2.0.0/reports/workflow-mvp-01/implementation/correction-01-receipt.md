# WF-MVP-01｜集中纠偏01 映射收据

基准：`786356cf2cd4e4bed7d504942a83f386de06f8c0`；依据：隔离独审 `reports/workflow-mvp-01/independent-review/source-cpu-review.md`（Fatal 0 / Major 8）。
范围：`plans/packets/wf-mvp-01/correction-01.md`。仅源码 + 原限定 CPU 自检；无模型、服务、浏览器、GPU、网络运行，未下载，未改 Comfy 安装，未动旧合同/SQL/Stage 包/原 WIP。

新增允许文件仅：`lvw/backend/app/build_info.py`、`START_LVW.cmd`（改）、`START_LVW_COMFY.cmd`（新）。

## 八组 finding 逐条映射

| # | finding | 本次修正 | 位置 | 证据 |
| --- | --- | --- | --- | --- |
| 1 | UI 生命周期：终态不复位、换素材导致 parent 永久 busy、单次 GET 失败静默停摆、重跑清空已编辑卡片 | 每轮运行有独立 epoch 与被接受的 id；终态即复位 `running`，同一文件可再跑；运行期间换文件/拖入/素材类型在 UI 与后端同时被拒；读状态失败有界重试（5 次）后显示错误并提供「继续读取状态」；重跑**不再清空**已编辑卡片，新结果进入 `pending`，需显式「用新结果替换」 | `lvw/frontend/src/EnginePreview.tsx`、`lvw/frontend/src/App.tsx`（`choose`、文件 input、拖入、素材类型按钮） | `enginePreview.test.ts`（终态/settled/迟到/替换）；`test_engine_preview.py::test_overlapping_preview_submissions_admit_only_one` 仍确定性通过 |
| 2 | 取消竞态仍可能发布卡片；cancelled 过早解除 parent 锁 | 点击取消**同步**置本地取消意图，晚到 success 不再填卡；取消 POST 与 GET 都绑定被接受的 id；轮询直到 execution 终态且 cleanup released 或明确 unknown 才算 settled；admission 锁跨引擎禁用重负载（Ollama 分析与资源按钮同时禁用）；文案不谎称 GPU 已停止 | `EnginePreview.tsx`（`cancelIntent`、`isSettledRun`、`holdsAdmission`）、`App.tsx`（`previewLocked`） | `enginePreview.test.ts`（cancelled 未 settled 时 `holdsAdmission` 为真；文案断言「未谎称已停止」） |
| 3 | 输出清理信任 token 目录、不校验回执归属、误删推测 output 目录 | 记录**本轮确实创建**的文件与目录；删除前校验父根、token 与文件边界，拒绝符号链接/逃逸；校验 SaveImage 回执的 `subfolder`/`type`/`filename` 与真实路径；只删已验证文件、只移除空目录（不再 rmtree）；无回执但目录有内容时判为 `unconfirmed`，不删任何文件也不声称已清理；图片路径 `output_state=not_applicable`，从不触碰视频 output 目录 | `lvw/backend/app/engine_preview.py`（`_collect_outputs`、`_remove_owned_file`、`_remove_empty_dir`、`_cleanup`） | `test_a_receipt_outside_the_run_directory_is_refused_and_never_deleted`、`test_the_photo_path_never_touches_the_video_output_directory`、`test_preview_cleans_only_its_own_run_directory` |
| 4 | 准入漏外部 Comfy 占用与遗留 lease；清理守卫在读 body 之前 | 队列结构必须含 `queue_running`/`queue_pending` 列表，缺字段一律判忙（`QUEUE_UNVERIFIED`）；副本准备之后、唯一 POST 之前再读一次队列并复核取消；`preview_conflict` 复用旧 `service.ensure_resource_admission()` 的无副作用 lease 检查；资源清理的预览守卫移到 body 校验之后、控制交接之前 | `engine_preview.py`（`queue_is_busy`、`_run`）、`main.py`（`preview_conflict`、`runtime_cleanup`） | `test_a_malformed_queue_is_never_read_as_idle`、`test_queue_is_busy_reads_a_missing_field_as_busy`、`test_the_queue_is_read_again_before_the_single_submission`、`test_unknown_execution_keeps_every_heavy_path_blocked` |
| 5 | 提交与 history 在可恢复情形丢失跟踪 | 发送前置 `submission_state=identity_unconfirmed`（执行身份未确认），传输未知保留文件与锁；只接受合法标识符形态的 `prompt_id`；已知 id 的短暂 history 错误在总 deadline 内有界恢复且**绝不重发 POST**；非终态 history 不当终态；无法证明仍 unknown 并保持封锁；保留既有 partial-node-error 跟踪 | `engine_preview.py`（`_run`、`_await_history`、`valid_prompt_id`） | `test_a_transient_history_failure_is_recovered_without_a_second_submission`、`test_a_prompt_id_that_is_not_an_identifier_is_not_accepted`、`test_a_history_without_a_terminal_status_is_not_a_terminal_state`、`test_partial_graph_validation_is_tracked_to_its_terminal_and_refuses_the_result` |
| 6 | 固定模型可被覆盖；哈希宣称过强；图身份缺失 | 删除 `LVW_COMFY_MODEL` 覆盖入口，该 profile 只能选择固定完整 9B 文件；常量改名为 `expected_model_sha256`，status 同时给出 `actual_model_sha256: null`（由真实运行绑定）；新增 `workflow_sha256`（固定图摘要）进入预览对象、导出与既有 `build_id`（`build_info.py` 纳入 workflows/*.json） | `lvw/backend/app/{config.py,engine_preview.py,build_info.py}`、`frontend/src/types.ts` | `test_the_model_of_the_profile_cannot_be_overridden`、`test_the_capabilities_expose_the_local_comfy_configuration`；`build_info` 变化经 `print_build_id` 生效 |
| 7 | 解析器发布不完整镜头；视频边界 fail open | 顶层与单镜头 `_raw`/`_error`、空描述、空提示词、空/占位结构一律拒绝（raw 保留为诊断）；允许真实的 unknown 文本；时间只发布「有限合法成对区间」或**同时** unknown，单端越界值不发布，区间以已核验分析副本时长为界（不再多放 1 秒）；用既有上传元数据早拒绝 >10 秒源；分析副本必须证明正的有限 duration/fps/宽/高/frame_count，未知不按 0 放行；未新增数值质量门槛（沿用 80 帧/640/8fps） | `engine_preview.py`（`_is_structurally_empty`、`parse_image_answer`、`parse_video_answer`、`_require_proven_copy`、`_probe_video`） | `test_the_parser_refuses_incomplete_and_placeholder_content`、`test_the_analysis_copy_must_prove_its_own_bounds`、`test_video_longer_than_the_bound_is_refused_without_truncation` |
| 8 | Windows 启动器不把 Comfy 配置转给 WSL | `START_LVW.cmd` 用 `wslpath -a -u` 规范化 `LVW_COMFY_ROOT`，把 `LVW_COMFY_ROOT`/`LVW_COMFY_ENDPOINT` 转发进 WSL 进程；复用旧实例前比较本地 Comfy 配置签名（`/api/v1/capabilities` 的 `comfy_config`），不一致时**跳过该端口**另选空闲端口，不复用也不终止旧实例；新增 ASCII+CRLF 的 `START_LVW_COMFY.cmd`，只设置本机已明确的 `C:\ComfyUI-aki-v2\ComfyUI` 与 `http://127.0.0.1:8188` 后委托既有入口；不写永久配置、不重启 Comfy、不做浏览器自动化；未改 `launcher/Launcher.cs`、未重编可信 exe | `START_LVW.cmd`、`START_LVW_COMFY.cmd`、`lvw/backend/app/main.py`（capabilities 增 `comfy_config`） | `test_the_capabilities_expose_the_local_comfy_configuration`；脚本为 ASCII/CRLF（`file` 校验），未在本机执行 Windows 侧 |

## 相关 Minor（低成本项）

- 图片编辑写 `positive_prompt`、视频卡写 `video_prompt`，清空后不回退旧字：`shotPromptField`/`shotPromptText`（`enginePreview.ts`、`EnginePreview.tsx`）。
- 采纳混合来源时清除旧 `adoptedRun` 归属：`App.tsx` 的 `adoptPreview`。
- 活跃 profile 提示 10 秒 / 8fps 限制：`App.tsx` 引擎提示与预览组件说明。
- 兼容错误 envelope：新增 `RequestValidationError` 处理器，422 也走 `{error:{code,message,retryable,details},request_id}`（`main.py`）。
- 按媒体类型判定节点可用性：`status.available_by_kind`，缺视频节点不再禁用图片预览。
- Comfy 模式下视频空状态不再写 Ollama 的 60 秒/四帧限制（`App.tsx`）。
- 图摘要进入 preview / export / `build_id`（finding 6 同批）。

## CPU 自检（原始输出见同目录日志）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 70 passed（`correction-01-backend-tests.log`） |
| `npm test` | 0 | 25 pass / 0 fail（`correction-01-frontend-tests.log`） |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built（dist 随源码提交） |

首轮交付的日志（`backend-tests.log` / `frontend-tests.log`）保留未改。

## 未做与遗留

- 真实模型、DOM、浏览器、GPU、网络运行**未做也未获本包授权**：视觉质量、真实 prompt_id 回包、真实 keyframe 产出、真实 DOM 生命周期仍为 PENDING_EVIDENCE，由 root 统一绑定。
- `START_LVW.cmd` / `START_LVW_COMFY.cmd` 的 Windows 侧行为未在本机执行（WSL 环境无 cmd.exe）；规范化与端口跳过逻辑已按 cmd 语法编写并逐行复核，真实 Windows 侧证据留给 root。
- Comfy 队列在 preflight 时有一个外部运行任务：本包不提交、不打断、不停外部任务；真实运行需在队列空闲时进行。
- 未知终态或无法证明归属时保持封锁（不谎称释放），需重启 LVW 或人工确认后清理；UI 与 status 都会显示原因。
- 前端仍无 DOM 级组件测试（仓库无组件测试工具链）；组件装配由类型检查与构建覆盖，DOM 证据由 root 取得。

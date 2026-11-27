# WF-MVP-01｜集中纠偏02 映射收据

基准：`6a87c9a103a9253783adc2cba76e1ea99a17ce46`；依据：同一次独审的
`reports/workflow-mvp-01/independent-review/correction01-source-review.md` 与 `remaining-blockers.md`（门禁 NO-GO 的五组未关闭项）。
用户已批准「不用 GPU 则直接批准此类请求」，根控已核实本包不需要 GPU；本包 **GPU/model/API/server/browser/network/download 均为 0**：
未访问 Comfy/Ollama 端点、未读队列、未加载权重、未启动本地服务或浏览器、未下载、未修改 Comfy 安装。
CPU 传输 double 只证明负例与接线，不据此宣布真实验收 PASS。

允许文件沿 `implementation.md` + `correction-01.md`；本轮实际触及：
`lvw/backend/app/{engine_preview.py,config.py}`、`lvw/frontend/src/{EnginePreview.tsx,enginePreview.ts,enginePreview.test.ts}`、
`START_LVW.cmd`、`lvw/tests/test_engine_preview.py`、本报告目录。未改根控测试脚本或审查结论，未动旧 R1 持久化/SQL/合同/资源 owner。

## 五组未关闭问题逐条映射

| 组 | 独审结论 | 本次修正 | 位置 | 证据 |
| --- | --- | --- | --- | --- |
| 1 UI：跟踪请求与展示结果混用 | `failed/cancelled + not_started + released` 仍 busy；旧编辑卡片被新 preview 署名；换素材后旧卡跟随新类型 | 组件拆成**跟踪态**（`tracked`：phase/execution/cleanup/prompt_id/error/warnings，**不含任何结果**）与**展示态**（`displayed`：记录身份 + 卡片 + raw + 导出来源）。`isSettledRun` 判据改为：终态且 execution≠running 且 cleanup≠pending → `not_started + released` 的失败/取消即结束 busy；未确认（unknown）仍 `holdsAdmission` 锁定。新结果在已有展示时只进 `pending`，由 `decidePublication` 决定，需显式「用新结果替换」；导出与 raw 始终取 `displayed` 记录。卡片字段按 `displayed.workflow` 决定，旧图片卡不会变成视频卡；换素材保留展示来源，并提供「清空这次展示」（需确认），新素材不会自动覆盖旧编辑 | `lvw/frontend/src/enginePreview.ts`（`RunState`/`TrackedRun`/`isSettledRun`/`holdsAdmission`/`decidePublication`）、`EnginePreview.tsx`（`trackedOf`/`applyPreview`/`clearDisplayed`） | `enginePreview.test.ts`：撤回请求不发布任何内容；新结果不夺取既有展示的身份；首次结果成为展示；`failed/not_started/released` 与 `cancelled/not_started/released` 均结束 busy 且不锁 |
| 2 取消与跨引擎 admission | 晚到 raw/success 仍进 DOM；子层解锁不清父层旧锁 | 取消时同步置 `cancelIntent`：**该请求的结果一律不发布**——不写 `displayed`、不写卡片、不写 raw、不写成功态（物理执行仍在 `tracked` 中跟踪）。取消 POST 与轮询均按被接受的 id/epoch 归属，异常分支同样校验 epoch。父层 `busy/locked` 由 `report()` 从**最新** `tracked` 与**最新** status 统一重算，状态定时器返回 `admission_blocked=false` 会清掉旧的 true | `EnginePreview.tsx`（`applyPreview` 的撤回分支、`cancel`、`report`）、`enginePreview.ts`（`decidePublication` 的 `cancelled` 参数） | `enginePreview.test.ts::a withdrawn request publishes nothing at all`；撤回文案仍为「未谎称已停止」 |
| 3 文件边界与清理 | 父路径链接未验证；转码残留未登记；删空目录失败被忽略 | 删除前校验**整条路径链**：配置根、本轮 token 目录与文件都不得是符号链接，解析后的文件必须直接位于解析后的本轮目录内（`_owned_file`）。SaveImage 名字必须匹配本轮 keyframes 输出（`keyframes_<n>_*.png`），且**文件必须真实存在**才记为 verified，缺文件不伪称已验证产出。转码目标文件在写入**之前**登记责任，失败残留照常清理；删除空目录失败会进入 `retained` 并把 `cleanup_state` 置为 unknown，直接影响终态。仍只删本轮记录且已验证的文件，禁止递归删共享树 | `lvw/backend/app/engine_preview.py`（`_owned_file`、`_collect_outputs`、`_cleanup`、`_remove_owned_file`、`_remove_empty_dir`、`_prepare_video` 登记顺序） | `test_a_receipt_without_a_file_behind_it_is_not_a_verified_output`、`test_a_receipt_name_outside_the_keyframe_output_is_refused`、`test_a_linked_output_root_is_never_deleted_through`；视频正例断言本轮 keyframe 真实写入后被删除 |
| 4 图片字段与有界输入 | camera/negative/uncertainties 错误类型被归一化为空后算成功；fps 放宽到 8.05；时间容差 50ms 无依据 | 图片解析按工作流规范校验类型：`camera` 为文本或「文本值映射」（值非文本/空即拒），`negative_prompt` 为非空文本，`uncertainties` 为文本列表，`observations` 每项为非空文本；真实 unknown 文本仍允许。fps 上限不再放宽：`fps > 8 + 1e-6` 即拒（浮点噪声容差，不是放宽）。时间容差改为有依据的 `TIME_EPSILON = 2 × 1e-4`，即镜头时间与分析副本时长各自四次舍入之和（不再多放 50ms）；80 帧/640/10 秒义务不变。`prompt_id` 收紧为非点路径段（`.`、`..`、含空点段的串一律拒绝）。单次 history HTTP 等待被剩余 deadline 约束（不再固定 90s） | `lvw/backend/app/engine_preview.py`（`_camera_text`、`_uncertainty_list`、`parse_image_answer`、`_require_proven_copy`、`TIME_EPSILON`、`valid_prompt_id`、`ComfyClient.history`、`_await_history`） | `test_the_image_parser_refuses_a_wrong_field_type`、`test_the_analysis_copy_bound_is_not_widened`、`test_the_time_range_uses_the_documented_rounding_only`、`test_a_prompt_id_of_a_dot_path_segment_is_refused` |
| 5 启动实例复用 | `findstr` 子串把不同配置当相同配置 | 复用判定改为**完整值比较**：用 PowerShell 读取运行实例 `/api/v1/capabilities` 的 `comfy_config` 字段，与本机期望值做整串相等比较（`if "%RUNNING_COMFY_CONFIG%"=="%EXPECTED_COMFY_CONFIG%"`），不再用子串命中；不一致时跳过该端口另选空闲端口，既不复用也不终止别人的进程。根路径经 `wslpath -a -u` 归一后与实例侧归一值比较；配置以原始字符串保存（`Settings.comfy_root` 不再先构造成 `Path`），Windows 原生与 WSL 两种写法都归一到同一目录。脚本保持 ASCII+CRLF | `START_LVW.cmd`（`:probe_config`、`EXPECTED_COMFY_CONFIG`）、`lvw/backend/app/config.py`（`comfy_root: str`）、`engine_preview.py`（`resolve_host_path`） | `file START_LWV.cmd` → ASCII + CRLF；Windows 侧行为本包未执行（见下） |

顺带清理：本轮移除已无调用者的 `_render_text`/`_render_mapping` 与前端 `mergePreviewShots`，避免留下两套并行语义。

## CPU 自检（原始输出见同目录日志）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 77 passed（`correction-02-backend-tests.log`） |
| `npm test` | 0 | 27 pass / 0 fail（`correction-02-frontend-tests.log`） |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built（dist 随源码提交） |

首轮与纠偏01 的日志（`backend-tests.log`、`frontend-tests.log`、`correction-01-*.log`）保留未改。
本包每条命令均 ≤240s，累计自检远低于 900s；pytest 使用隔离 tmp 根；前端 `node_modules` 为指向主工作区的只读符号链接，构建后已移除，未进入提交。

## 未关闭问题（交 root）

1. **真实证据仍缺**：真实模型输出、真实 prompt_id 回包、真实 DOM 生命周期（含合成取消负例的 canary 不泄露）、Windows 入口实际启动与配置正确性、共享 Comfy 输入/输出路径从出现到清除的真实前后证据，全部 **PENDING_EVIDENCE**，由 root 统一绑定真实图/短片计划与同一独审上下文。
2. **Windows 侧启动脚本未执行**：本包无 cmd.exe，未运行 `START_LVW.cmd` / `START_LVW_COMFY.cmd`。`:probe_config` 的 PowerShell 取值与整串比较、端口跳过逻辑按 cmd 语法编写并逐行复核，但真实 Windows 行为需 root 验证。
3. **前端仍无 DOM 级组件测试**：仓库无组件测试工具链；组件装配由类型检查与构建覆盖，撤回不发布、pending 替换、父层锁重算的 DOM 行为需 root 的浏览器证据。
4. **未知终态或归属无法证明时保持封锁**：这是设计选择，不谎称释放；需重启 LVW 或人工确认后清理，UI 与 status 都会给出原因。
5. **Comfy 队列仍有外部运行任务**（根控只读观察）：本包不提交、不打断、不停外部任务；真实运行仍需队列空闲并绑定有限子收据。

## 实际活跃时长

本包自派发起至本收据的墙钟约 **45–50 分钟**（收据写入时 `2026-11-27T08:46Z` 附近），活跃 Agent 时间以其为**上界**：本环境没有更精确的计时器，故只给上下界，不谎报精确值。距本包 60 活跃 Agent 分钟上限仍有余量，未拆微包、未启动第二轮纠偏。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS；候选封存、真实出门门槛与独审关闭由 root 处置）。

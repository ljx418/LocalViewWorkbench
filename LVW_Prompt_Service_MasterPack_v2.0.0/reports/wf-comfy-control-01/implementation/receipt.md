# WF-COMFY-CONTROL-01 · 统一页面真正启动/停止 ComfyUI（实现收据）

基准候选：`bdccdcf393bc651644b60a4bd527ad857452ac41`（WF-PROMPT-01 correction-01 余项后的候选），
工作区 `lvw-wf-mvp-01`，分支 `ljx418/lvw-wf-mvp-01`。
用户 2026-11-29 反馈「页面不能手动启停 Comfy」，root 核实这是**缺失功能**（`App.tsx` 高级管理只给
Ollama 启停，`main.py` 没有 Comfy 生命周期 API）。本包实现这个缺失功能，**没有**改固定图、
**没有**改已安装插件/模型、**没有**改 SQL/Job/batch/治理/计划/既有冻结证据。

本派发**没有**启动真实服务、浏览器、模型、GPU、外部网络，**没有**下载。
所有历史预算、失败、签署与正式完成数保持原样。

## 1. 交付

### 1.1 后端：窄的 Comfy 生命周期 owner（新增 `lvw/backend/app/comfy_runtime.py`）

- **配置只来自服务器已登记/已应用的连接**：`previews.connection()` → 已登记 root_id →
  `previews.location()` → 根目录；端点取已应用的连接；配套 python 取
  `settings.comfy_python`（默认 `C:\ComfyUI-aki-v2\python\python.exe`）。
  **请求体、查询串、浏览器都不参与**。
- **固定 argv**（`ComfyRuntime.command`）：
  `"<root>\main.py" --listen 127.0.0.1 --port <已应用端口> --disable-auto-launch --offline
  --disable-all-custom-nodes --whitelist-custom-nodes ComfyUI-ReaVideoBreakdown ComfyUI-Custom-Scripts
  --user-directory "<私有根>\user" --temp-directory "<私有根>\temp"`
  —— 直接 Python/main.py，**不**启动整合包启动器/浏览器/安装器；**没有** shell、命令串或任意 exe；
  `--offline` 只限制前端与 partner nodes，**不**宣称是进程级网络沙箱；
  白名单管理模式只服务本项目的反推图，**不**改变外部用户的服务。
  input/output **不**改指向：默认就是根目录下的 `input`/`output`，
  与每轮 token 目录一致（不会出现「服务指一处、上传写另一处」）。
- **所有权复用既有原语**：`native_runtime.prepare_command()`（新增的受限显式命令入口）
  复用同一套 Windows Job、出生时间、原控制管道/EOF 与终态证明；
  `native_job.py` 的 `Start` 只增加了一个**兼容重载**（带 args 与工作目录），
  旧 `Start(exe,...)` 的 `serve` 默认与 Ollama 路径**逐字保持**。
  停止只经**原控制管道**的一条有界 nonce，**不**按进程名 kill、**不**按端口/API 200 认领。
- **状态机**：`stopped / starting / ready / stopping / external / failed / unknown`。
  `pid` 只在**已证明自有**时给出；可达但非自有就是 `external`；
  异常/超时**不写**已停止，保留 `unknown` 与所有权，禁止重复启动。
- **队列与预览准入**：Comfy 队列有任务或**读不出来**时，停止/重启被拒绝
  （`COMFY_RUNTIME_BUSY`）；有图预览/旧分析/清理进行中时同样拒绝。
- **单一 DTO**：`{protocol:'lvw.comfy-runtime/1', service:{state,reachable,managed,pid,root_id,
  endpoint,reason,last_error}, actions:{can_start,can_stop,can_reset,reason}}`。
  **没有**改旧 `/api/v1/runtime/status`、Ollama DTO、strictJob/batch。
- **配置编辑不丢 owner**：持有自有 generation 时，连接切换被拒绝（`COMFY_RUNTIME_OWNED`）。

### 1.2 API（`main.py` 最小接线）

- `GET /api/v1/runtime/comfy/status`
- `POST /api/v1/runtime/comfy/start|stop|reset`
  —— 沿用 envelope、同源/Host/loopback 与 `X-LVW-Control: local-ui`；
  **拒绝 body 与 query**（不接受路径、PID、argv）；与既有 `service.runtime_control` /
  `previews.assert_idle` 串行，控制期间新分析与清理被挡住。
- `create_app(..., comfy_runtime=None)` 只为测试提供一个注入点。

### 1.3 前端（`src/types.ts`、`src/api.ts`、`src/enginePreview.ts`、`src/App.tsx`）

- 同一个**可收起的本地环境面板**：选择 Comfy 后，高级管理里出现
  **启动服务 / 重启服务 / 停止服务** 三个按钮，显示真实状态
  （运行中/启动中/停止中/外部服务/失败/状态未知）与**按钮禁用原因**。
- 保留了检查、应用连接、断开连接、模型就绪等既有信息；**断开不是停止**。
- 外部 Comfy 依然可连接/分析，但**不冒充 LVW 拥有**：停止/重启禁用并解释。
- 运行时可达、视觉模型已注册、提示词输入已加载**分开呈现**：调用既有
  `EnginePreviewStatus`，不伪造模型就绪。

## 2. 验收 Oracle C01–C06 的当前状态

| Oracle | 状态 | 证据 / 缺口 |
| --- | --- | --- |
| C01 | 源码层达成，真实进程未跑 | `tests/test_comfy_runtime.py` 覆盖公开 start→status→stop 的状态转移、同源路径、禁用原因；**真实**本机启动→页面→停止留给 root 的有限子授权 |
| C02 | 源码层达成 | 配置只来自已应用连接（`test_the_configuration_is_the_applied_connection_and_nothing_else` 逐项断言 argv）；缺文件/无效配置在 spawn 前失败（`test_a_missing_file_fails_before_any_process`）；body/query 被拒（422）；无 shell/下载/浏览器 |
| C03 | 源码层达成 | 外部服务不接管（`test_an_external_service_is_never_taken_over`）；停止只经原控制管道且要求终态证明，终态缺失时**不写**已停止（`test_a_stop_without_a_terminal_proof_is_never_a_settled_stop`） |
| C04 | 源码层达成 | 预览忙/队列忙/队列未知时停止与重启被拒（`test_a_busy_or_unknown_queue_holds_the_stop_and_the_restart`、`test_an_unknown_queue_also_holds_the_stop`）；持有 generation 时配置切换被拒 |
| C05 | 源码层达成 | 固定图与两个插件白名单未改；模型/提示词/采样未动；旧 runtime/Ollama/图片/清理路径由定向回归覆盖 |
| C06 | **部分** | 见下节：后端定向 134 passed；前端 60 passed / 1 条**既有**失败；**typecheck 与 build 无法运行**（见缺口） |

## 3. CPU 自检（原始输出在同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_comfy_runtime.py lvw/tests/test_engine_preview.py lvw/tests/test_api.py lvw/tests/test_runtime.py lvw/tests/test_contract.py lvw/tests/test_video_prompt_inputs.py --tb=line` | **0** | 134 passed（`backend-tests.log`） |
| `tsx --test src/*.test.ts`（前端，全局 tsx） | 1 | 60 passed / 1 failed（`frontend-tests.log`）——唯一失败是 `appOrdering.test.ts`，它 import `App.tsx`→`react`，而 `node_modules` 不存在；**改动前同样是这条失败** |
| `npm ci --offline` | 1 | `ENOTCACHED`：本地 npm 缓存里**没有** vite 的包（`npm-offline-install.log`）→ 无法安装依赖、无法 typecheck/build |
| `sha256sum <已安装插件>/nodes.py <已安装插件>/rea_clip/vlm.py` | 0 | `cd0b010e…` / `8f551895…`，**正是本仓库工具重算出的打补丁后哈希** → root 安装的补丁与本仓库的补丁包**逐字节一致** |

没有跑全量后端套件、没有跑真实服务、没有下载、没有安装、没有 GPU/模型/浏览器。

## 4. 已知缺口（必须由 root 处理）

1. **前端 `dist` 产物没有重建**：本机没有 `node_modules`，本地 npm 缓存缺少 vite，
   且本包禁止下载 → **typecheck 与 build 都跑不了**，因此
   **源码里的按钮与状态展示尚未进入打包产物**。页面上的 Comfy 启停按钮
   要在 root 重建 `lvw/frontend/dist` 之后才会出现。
   本包**不**声称前端已通过类型检查或构建。
2. **真实本机生命周期未跑**：Windows Job 的真实创建、原控制管道的真实帧、Job-empty 的真实终态证明，
   在本派发里只有假件（fake transport / fake native generation）覆盖。
   按包的口径，这**不算**真实进程验收；root 需要在封存候选与 root ACK 之后派生一次有限子授权执行。
3. **端口探测与提示词输入的语义效果仍是 UNKNOWN/NOT_RUN**：本包没有改变 WF-PROMPT-01 的任何结论。
4. **WF-PROMPT-01 的补丁工具用例现在红**：root 安装补丁后，已安装插件变成**打过补丁**的版本，
   而 `lvw/tests/test_prompt_patch_tool.py` 的夹具断言已安装插件仍是**打补丁前**的上游，
   因此该文件出现 1 failed + 30 errors（setup 阶段）。修法很小（夹具改为接受「已应用」的上游，
   或由工具从已打补丁的内容反推原始内容），但该文件**不在本包的文件范围内**，
   本包**没有**改动它，也没有改写该包的既有证据。**需要 root 决定由哪个包修。**
5. `--offline` 只限制 Comfy 前端与 partner nodes，**不是**进程级网络沙箱；
   白名单模式只服务本项目的反推图，**不**改变外部用户的服务语义。
6. 停止服务不删除草稿、媒体或模型文件；取消、停止进程、释放模型/显存是**三个不同的状态**，
   本包没有合并它们。

## 5. 变更文件

- 新增：`lvw/backend/app/comfy_runtime.py`、`lvw/tests/test_comfy_runtime.py`
- 兼容原语增量：`lvw/backend/app/native_job.py`（`Start` 增加带 args/工作目录的重载，
  旧 `Start(exe,...)` 与 Ollama 路径不变）、`lvw/backend/app/native_runtime.py`
  （新增 `prepare_command()` 受限显式命令入口；`prepare()` 的 Ollama 默认逐字不变）
- 最小接线：`lvw/backend/app/main.py`（三个 POST + 一个 GET、拒绝 body/query、串行准入、
  持有 generation 时拒绝切换连接）、`lvw/backend/app/config.py`（`comfy_python`）、
  `lvw/backend/app/engine_preview.py`（`connection()`、`reachable()`、`queue_busy()` 三个小方法）
- 前端：`lvw/frontend/src/{types.ts,api.ts,enginePreview.ts,App.tsx}` 与
  `src/enginePreview.test.ts`（3 条新用例）
- 收据与日志：`reports/wf-comfy-control-01/implementation/`
- **未改**：固定 workflow/image/video JSON、已安装插件与模型、SQL/Job/batch/治理/计划、
  既有冻结证据、`lvw/frontend/dist`。

## 6. 实际工具时钟与偏差

- 派发后首个工具读数约 `2026-11-29T02:12Z`，收尾约 `02:52Z` → 实测活跃窗口约 **40 分钟**，
  加上最后一次回归与收据约 **45 分钟**，**略超**本包「≤45 活跃分钟」的目标，
  偏差不大但如实记录：实现 + 自检 + 收据一次做完，**没有**中途逐文件问。
  前一轮 WF-PROMPT-01 的 50 + 18 + 7 分钟原样保留，累计预算**未清零**。
- **没有**第一次 429，**没有**审批拒绝，**没有**新的模型运行额度。

状态：**READY_FOR_REVIEW**。实现者**不签** Stage PASS、**不签**人工验收、
**不签**「真实启停已验收」或任何提示词质量结论；真实本机闭环与前端重建由 root 决定。

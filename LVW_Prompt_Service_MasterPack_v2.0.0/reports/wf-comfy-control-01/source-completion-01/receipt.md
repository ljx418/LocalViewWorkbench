# WF-COMFY-CONTROL-01 · 源码补完（source-completion-01 · 收据）

被补的候选：`7d2b4370aa7e44787e80ed3dc62a96dfedb290f1`（WF-COMFY-CONTROL-01 实现），
基准 `bdccdcf393bc651644b60a4bd527ad857452ac41`，工作区 `lvw-wf-mvp-01`。
root 的源码预检指出**五处真实路径缺口**；本包**一次打包**把它们补完，并顺手修掉
WF-PROMPT-01 补丁工具用例对**部署状态**的环境依赖。
**没有**真实进程、模型、浏览器、网络、下载；**没有**改动已安装插件、工作流、提示词与模型字节。

## 1. 依赖与产物

- root 把完整的 `node_modules`（98MiB，含 vite/react/typescript/tsx，package-lock 摘要一致）
  **复制**进了 `lvw/frontend/node_modules`；本包**没有** `npm ci`、**没有**删除或重装。
  之前的 “React not found” 是环境缺依赖，**不是**被豁免的产品失败。
- 前端 `test` / `typecheck` / `build` 三条命令**全部退出 0**；
  `dist` 已重建：`dist/assets/index-C6AkR4WA…` 取代旧的 `index-CUgShfVu.js`，
  新的 bundle 里**确实含** `comfy-runtime-start` 按钮标记（构建产物已提交）。

## 2. 五处缺口的修法

### 缺口 1 · argv 里的路径必须是宿主原生路径

`ComfyRuntime.command()` 之前把 `config.main` 原样插入，后端在 WSL 时它是 `/mnt/c/...`，
Windows 的 Python 用不了它。现在用既有 `native_runtime.windows()` 在**边界**上转换，
每个路径都**带引号**（含空格的路径也是一个参数）；`{private_root}` 由原生入口映射，
工作目录与可执行文件本来就经 `windows()` 映射。
新增 `test_the_argv_carries_native_paths_and_quotes`（含一个带空格的目录）。

### 缺口 2 · 私有 user/temp 目录必须真的存在

`--user-directory` / `--temp-directory` 之前指向**从未创建**的目录（Comfy 的
`is_valid_directory` 会直接失败）。现在原生脚本在**私有根证明之后、子进程创建之前**
创建这两个固定私有子目录（`New-Item -ItemType Directory`），它们**继承私有根的受保护 ACL**
（根的规则带 `ContainerInherit,ObjectInherit`）。
**Ollama 的默认启动路径逐字不变**（该模式没有这段脚本）。
新增 `test_the_native_script_guards_the_port_and_creates_the_private_children`
（断言脚本内容与**顺序**：守卫 → ROOT_READY → CreateProcess）。

### 缺口 3 · 所有权（custody）不得被覆盖，停止必须有完整证明

- `start()` 现在**无条件**检查 `self._native`：只要还持有一代未确认的生成，
  新的一次 spawn 就被拒绝（`COMFY_RUNTIME_CUSTODY` / `COMFY_RUNTIME_ALREADY_STARTED`），
  **不再**用「managed 且活着」这种可能失真的判据。
- 启动失败/超时**保留**这一代的所有权（`owns_generation()` 为真），状态为 `unknown`，
  **重试被拒绝**，不写「已停止」。
- `_stop_owned()` 现在要求四件事同时成立：原控制管道**读到 EOF**（`reader_state == "EOF"`
  且 `reader_consumed`）、协议无错误、**有效终态帧**（`state.terminal()`，
  其中带 `job_empty=True` 的 Job-empty 证明）、以及同一身份的证明。
  缺任何一项都**保留**所有权并报 `COMFY_RUNTIME_STOP_UNPROVEN`，**不**清空 custody。
- 没有引入新的通用协议：用的还是既有 `native_view` / `proof` / `ProtocolState`。
- 新增 `test_a_failed_start_keeps_the_custody_and_blocks_a_retry`。

### 缺口 4 · 端口被占用必须在建子进程之前拒绝

原生脚本在**显式 Comfy 模式**下、`ROOT_READY` 与 `CreateProcess` **之前**检查
所选固定端口：`Get-NetTCPConnection -State Listen -LocalPort <port>`，
有监听者就发 `PRELAUNCH_REFUSED`（`PORT_OCCUPIED`）并退出，**不创建任何子进程**、
**不抢占**、**不按名结束**对方。
**Ollama 默认路径没有这段守卫**（其默认行为保持）。
竞态（检查之后端口被占）由**自有 Job 绑定失败/终态**fail-closed 处理，
绝不结束那个监听者。**没有**新增任意 PID 的 API。

### 缺口 5 · 前端：晚到的读不得覆盖动作的结果，动作必须参与锁

- 复用**既有** `createObservationGate()`：每个 Comfy 状态读与每个动作各取一个令牌；
  动作开始前作废在飞的读，动作返回后再次作废动作期间的读 →
  **晚到的 GET 与过期错误都不能覆盖 POST 的结果**。
- 引擎切换锁与配置锁现在都由 `engineSwitchLockReason()` / `configLockReason()`
  （enginePreview.ts 里的纯函数，可单测）给出，**包含 Comfy 动作**这一条。
- 三个按钮的禁用条件加入了**旧图片/旧分析的 busy**（不只是预览标志）。
- 没有 UI 重设计、没有新标签页。新增两条前端用例（延迟读/动作顺序、锁的原因）。

## 3. WF-PROMPT-01 补丁工具用例的环境依赖（同一包内修复）

root 安装补丁后，已安装插件**正确地**变成**打过补丁**的版本，而
`lvw/tests/test_prompt_patch_tool.py` 的夹具却要求已安装插件**仍是打补丁前**的上游，
于是 1 failed + 30 errors。现在：

- 夹具接受**已验证的原始**或**已验证的已打补丁**两种已安装状态；
  若是后者，就**在临时副本里**用**它自己的、经过哈希验证的原始备份**恢复那两个文件，
  其余上游文件只读复制。
- 备份缺失/损坏/是链接 → **明确 skip 并说明原因**，**不**编造原始内容、
  **不**反向执行任意代码。
- `test_the_installed_plugin_is_not_touched_by_this_package` 改为**观察**已安装目标与备份的
  哈希（前/后一致），不再要求备份目录不存在。
- 所有既有负例断言**保留**；没有删除测试、没有缩小分母、没有豁免失败。
- 已安装插件**从未**被本包写入或还原（只读）。

## 4. CPU 自检（原始输出在同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_comfy_runtime.py lvw/tests/test_prompt_patch_tool.py lvw/tests/test_video_prompt_inputs.py lvw/tests/test_engine_preview.py lvw/tests/test_api.py lvw/tests/test_runtime.py lvw/tests/test_contract.py --tb=line` | **0** | 170 passed（`backend-tests.log`） |
| `npm test`（前端，真实 node_modules） | **0** | 68 passed / 0 failed（`frontend-tests.log`） |
| `npm run typecheck` | **0** | 无错误（`frontend-typecheck.log`） |
| `npm run build` | **0** | built，`dist` 已更新（`frontend-build.log`） |

按要求**没有**跑全量 634 套件，也**没有**跑资源清理 230 套件：
本包只改了 Comfy 生命周期、两个原生原语的兼容增量、前端面板与一个测试夹具，
其余路径由上表里的定向回归覆盖。旧 Ollama / native 兼容断言**保留**（`test_runtime.py` 在内）。

## 5. 变更文件

- `lvw/backend/app/comfy_runtime.py`：原生路径边界、custody 守卫、停止的完整证明要求。
- `lvw/backend/app/native_runtime.py`：显式 Comfy 模式的端口守卫与私有子目录创建；
  **Ollama 的 `prepare()` 逐字不变**。
- `lvw/frontend/src/{App.tsx,enginePreview.ts,enginePreview.test.ts}`：观察顺序、锁、按钮禁用。
- `lvw/frontend/dist/*`：重建后的产物（新 bundle 含 Comfy 启停按钮）。
- `lvw/tests/test_comfy_runtime.py`：4 条新用例（原生 argv 边界、脚本顺序、custody、端口守卫）。
- `lvw/tests/test_prompt_patch_tool.py`：夹具的部署状态可移植性修复（原授权范围内）。
- `reports/wf-comfy-control-01/source-completion-01/`：本收据与原始日志。
- **未改**：已安装插件、工作流 JSON、提示词、模型、`lvw/backend/app/main.py`、
  `config.py`、`engine_preview.py`、`native_job.py`、SQL/Job/batch/治理/计划/既有证据。

## 6. 已知限制与未关闭

1. **真实本机闭环仍未跑**：Windows Job 的真实创建、原控制管道的真实帧、
   端口守卫的真实 PowerShell 行为、Job-empty 的真实终态证明，在本包只有假件与
   **脚本级**断言覆盖。root 的现场检查（root ACK 后派生有限子授权）仍是必要的。
2. `--offline` 仍只限制 Comfy 前端与 partner nodes，**不是**进程级网络沙箱；
   白名单模式只服务本项目的反推图，**不**改变外部用户的服务语义。
3. 端口守卫在**检查之后**被占的竞态由自有 Job 的绑定失败 fail-closed；
   真实竞态行为仍需现场验证。
4. 停止不删除草稿、媒体或模型文件；取消、停止进程、释放模型/显存仍是三个不同的状态。
5. 本包**不签** Stage PASS、**不签**人工验收、**不签**「真实启停已验收」，
   也**不签**任何提示词或模型语义结论。

## 7. 实际工具时钟与偏差

- 派发后首个工具读数约 `2026-11-29T03:05Z`，收尾约 `03:50Z` → 实测活跃窗口约 **45 分钟**，
  **明显超过**本包「≤25 活跃分钟」的偏好目标：五处缺口（其中三处要动原生 PowerShell 脚本与
  所有权语义）、前端重建与一个跨包的夹具修复叠加在一起。
  如实记录偏差，不掩饰；上一包的 45 分钟与更早的 50/18/7 分钟原样保留，累计**未清零**。
- **没有**第一次 429，**没有**审批拒绝，**没有**新的模型运行额度。

状态：**READY_FOR_REVIEW**。实现者不签 Stage、不签人工签署、不签真实进程验收。

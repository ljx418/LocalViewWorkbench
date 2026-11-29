# WF-COMFY-CONTROL-01 · 集中源码纠错（correction-01 · 收据）

被纠的候选：`62821c2b3e8b8ebc67dff76ee0983c5bb559bcee`（source-completion-01），
基准 `bdccdcf393bc651644b60a4bd527ad857452ac41`，工作区 `lvw-wf-mvp-01`。
独审结论：Fatal 0、**Major 3**（M1 所有权与就绪、M2 启动准入与端口证明、M3 精确端口）、
**Minor 1**（配置前置条件）；root 接受这些可复现的结论。
**没有**真实服务/模型/GPU/浏览器/网络/下载；**没有**改固定工作流、提示词、已安装插件与模型字节；
旧的 NO-GO、live-01 / live-02 失败记录与 45 + 45 分钟**原样保留**。

## 0. 真实失败的根因（诊断已完成，本包只把它修进源码）

live-02 的真实启动：原生 Job 起来了（PID 25504，出生 639315178981491997），
子进程在 LISTENING 之前退出；原管道 EOF 且 `JOB_EXITED job_empty=true`，自有清理已核实，0 次模型调用。
子进程 stderr 显示**用户站点的 pydantic 遮蔽了同一安装里的 pydantic**：

```
File "C:\Users\Administrator\AppData\Roaming\Python\Python312\site-packages\pydantic\__init__.py" ...
ImportError: cannot import name 'validate_core_schema' from 'pydantic_core'
  (C:\ComfyUI-aki-v2\python\Lib\site-packages\pydantic_core\__init__.py)
```

root 的纯 CPU 诊断（`python.exe -s -B -c 'from pydantic import BaseModel'`）退出 0、
pydantic 2.14.0 / core 2.50.0、**没有**用户站点。
→ 受管命令现在在 `main.py` **之前**加 `-s`（忽略用户站点），
其余 argv、路径、端口、白名单**原样保留**。没有 pip、没有下载、没有升级、没有改永久配置。

同时修掉了**错误的诊断口径**：包装进程的退出码**不是** Comfy 子进程的退出码，
失败时不再把两者混为一谈；本代**自己的** stderr 尾部作为可执行诊断随错误返回
（有界、纯文本、不倾倒未信任的 HTML，也**不**声称已就绪）。

## 1. M1 · 所有权 / 就绪 / 已证拒绝的恢复

- 新增**纯判定** `ComfyRuntime._verdict()`：读原管道的帧、reader 状态与 job 帧绑定的身份，
  **不写不清**。`status()`、`start()`、`stop()` 都在同一把既有锁下用它，
  没有引入新的平台或框架。
- **就绪**现在要求：有效身份 + `LISTENING` + **可用的 reader/协议**（未 EOF/未丢失、无协议错误）
  + **当前服务健康**（可达）。之前只看帧记录，现在不再有「cached ready」。
- **reader EOF/丢失而包装进程还活着**、且没有确切终态 → `unknown`：
  不显示 ready、不显示 managed、**保留** custody、**禁止**再次启动。
- **磁盘状态 `exited` 单独不算settled**：没有管道 EOF + reader consumed + 一致的 Job-empty 终态，
  就不释放 custody。
- **已证的启动前拒绝**（`PRELAUNCH_REFUSED` 且在 `JOB_STARTED` 之前 + reader EOF + 包装进程已退出）
  → **只释放这一代**，允许重试与配置变更；**不要求** `JOB_EXITED`（那时根本没有子进程）。
  一致的 `JOB_EXITED`/Job-empty 终态同样安全释放。
- 停止/关闭遇到启动前拒绝时**不会**把 nonce 写进已经死掉的管道。
- 启动失败/超时/调用方取消 → 通过**自有通道**做有界清理，或核对已证拒绝；
  证明不了就保留 custody + 明确原因 + 禁止重试，**不会**永远停在「启动中」。
- stderr 在释放 custody **之前**被取走，供用户定位；失败的诊断**不**被删除。

## 2. M2 · 启动准入与「端口空闲」的积极证明

- `start()` 在**任何 wrapper/spawn 之前**读队列：**明确的 busy**（`queue_running`/`queue_pending` 有条目）
  → 拒绝（`COMFY_RUNTIME_BUSY`），**即使 object_info 读失败也一样**。
- 区分「没有服务」与「存在但读不出来的服务」：队列未知且服务**可达** → 拒绝；
  队列未知且服务**不可达**（没有服务）→ 允许，但**必须**由原生的端口空闲证明放行。
  明确的 busy **永远**不被忽略。
- 原生端口守卫从「隐藏错误的 `Get-NetTCPConnection -ErrorAction SilentlyContinue`」
  换成**积极枚举**： `[System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()`
  （在 `ROOT_READY` 与 `CreateProcess` **之前**）。
  探针抛错 → `PRELAUNCH_REFUSED(PORT_PROBE_FAILED)`，**不创建子进程**；
  **已验证的空数组**才算空闲；读不出来的枚举**永远不是**空闲。
  Ollama 的默认路径**没有**这段守卫（其行为不变）；**没有**按端口结束任何进程。

## 3. M3 · 精确的应用端口 + Minor · 配置前置条件

- `parts.port or 8188` 这个把 **0 变成 8188** 的写法删除：端口必须**显式存在**且在 1..65535，
  否则拒绝（`COMFY_RUNTIME_NOT_CONFIGURED`）。
- **公开连接校验器**同样在应用前拒绝端口 0（422）——`http://127.0.0.1:0` 不再能被应用。
- 受管 argv 的端口**精确等于**已应用端口。
- Minor：状态**咨询配置前置条件**：连接缺失/被禁用、根目录/main.py/python/input 不可用
  → `can_start=false` 且给出**该配置原因**，而不是一个无关的 `COMFY_QUEUE_UNKNOWN`。
- 外部进程**永远不被收编**；既有图片/Comfy 连接用例保持兼容。

## 4. 自检（原始输出在同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_comfy_runtime.py lvw/tests/test_prompt_patch_tool.py lvw/tests/test_video_prompt_inputs.py lvw/tests/test_engine_preview.py lvw/tests/test_api.py lvw/tests/test_runtime.py lvw/tests/test_contract.py --tb=line` | **0** | 177 passed（`backend-tests.log`） |

新增/改写的用例（`lvw/tests/test_comfy_runtime.py`，24 条全过）覆盖：
已证启动前拒绝释放该代并允许重试、reader 丢失保持 custody 且不显示 ready、
busy 队列（object_info 失败）在建 wrapper 前拒绝且无写入、
缺 main.py / 连接被禁用 → `can_start=false` 且原因是配置本身、
公开连接拒绝端口 0（422）且不 spawn、`-s` 在 argv 里的**位置**（在脚本之前）、
原生脚本顺序（端口守卫 → ROOT_READY → CreateProcess）与私有子目录、
混合状态的 custody 守卫。

**前端未改动**：状态里的原因本来就由 UI 原样显示（`comfyRuntimeLabel`），
不需要新的原因映射；因此**复用**上一包已记录的 68 passed / typecheck / build 证据，
**没有**重建未受影响的 bundle。
按要求**没有**跑全量 634 套件，也**没有**跑资源清理 230 套件；
旧 Ollama / native 兼容断言保留（`test_runtime.py` 在内）。

## 5. 变更文件

- `lvw/backend/app/comfy_runtime.py`：`-s` 旗标、纯判定与释放规则、就绪与可达的要求、
  队列准入、失败/超时/取消的有界清理、stderr 诊断、精确端口、配置前置条件。
- `lvw/backend/app/native_runtime.py`：显式 Comfy 模式的**积极**监听枚举与探针失败拒绝
  （Ollama 默认逐字不变）。
- `lvw/backend/app/engine_preview.py`：公开连接校验器拒绝端口 0。
- `lvw/tests/test_comfy_runtime.py`：新的判定夹具（渐进帧、闸门、EOF 即包装进程结束）
  与 7 条新的复现用例。
- `reports/wf-comfy-control-01/correction-01/`：本收据与原始日志。
- **未改**：已安装插件、固定工作流 JSON、提示词、模型、`main.py`、`config.py`、`native_job.py`、
  前端源码与 dist、SQL/Job/batch/治理/计划/既有证据。

## 6. 已知限制与未关闭

1. **真实本机闭环仍未跑**：真实的 Windows Job、原管道真实帧、`-s` 之后的真实 Comfy 启动、
   端口枚举的真实行为、Job-empty 的真实证明，在本包只有假件与**脚本级**断言覆盖。
   root 在封存候选与 root ACK 之后的**一次**真实 start/reset/stop 是必要的。
2. 端口守卫与检查之间的**竞态**仍由自有 Job 的绑定失败 fail-closed；真实竞态行为待现场验证。
3. `--offline` 仍只限制 Comfy 前端与 partner nodes，**不是**进程级网络沙箱。
4. 停止不删除草稿、媒体或模型文件；取消、停止进程、释放模型/显存仍是三个不同的状态。
5. 本包**不签** Stage PASS、**不签**人工验收、**不签**「真实启停已验收」，也**不签**任何提示词或模型语义结论。

## 7. 实际工具时钟与偏差

- 派发后首个工具读数约 `2026-11-29T03:15Z`，收尾约 `04:05Z` → 实测活跃窗口约 **50 分钟**，
  **超过**本包「≤25 活跃分钟」的偏好目标：M1 的所有权语义（纯判定 + 释放规则 + 有界清理）
  与 M2 的原生 PowerShell 改动叠加在一起，加上新的判定夹具。
  如实记录偏差；之前的 45 + 45 分钟原样保留，累计**未清零**。
- **没有**第一次 429，**没有**审批拒绝，**没有**新的模型运行额度。

状态：**READY_FOR_REVIEW**。实现者不签 Stage、不签人工签署、不签真实生命周期 PASS。

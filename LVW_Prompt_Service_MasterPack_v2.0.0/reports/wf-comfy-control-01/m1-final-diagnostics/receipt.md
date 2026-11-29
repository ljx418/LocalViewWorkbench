# WF-COMFY-CONTROL-01 · M1 最后两处分支（m1-final-diagnostics · 收据）

被补的候选：`c2966aecff6d2066f6987e5812f5205718895b1d`（correction-02）。
独审 closure-02 已闭合 M2 与全部原有所有权竞态；M3 与 m1 早已闭合。
**只剩** M1 的两处分支：失败动作的状态投影与子进程诊断。
本包**不**重写状态机、**不**引入新框架、**不**新增功能；
已闭合的不变量、帧与阈值**全部保留**；`-s`、运行时命令、UI 与 dist、工作流、模型、
native 字节**未动**；**没有**真实服务/浏览器/模型/GPU/网络/下载。

## 1. 失败动作的状态投影（不再显示「启动中」的转圈）

`status()` 在把一个 owned / pre-identity 的原生代投影成 `STARTING` / `READY` **之前**：
若**当前代存在**、**未结算**（不可释放），且 `last_error` 表示一次**已结束**的
失败/取消/超时的启动（`COMFY_WRAPPER_ENDED`、`COMFY_CHILD_ENDED`、`COMFY_START_TIMEOUT`、
`START_CANCELLED`、`CUSTODY_UNPROVEN`、`TERMINAL_UNPROVED`）→ 投影为 **UNKNOWN**，
**保留**所有权。

- `start()` 在**新的**动作开始时把 `last_error` 清成 `None`，
  所以**正在进行**的合法启动仍然是 `STARTING`。
- GET 仍然是**观察**：不释放、不写 nonce、不新建代。
- **未证明的身份永远不允许重试**：`can_start` 为 false，所有权保留。

## 2. 启动的结算分支按**事实**分开（不是先清再猜）

`start()` 里那条共享的 `if verdict["releasable"]` 现在**先分事实、再清所有权**：

| 事实 | 结论 |
| --- | --- |
| `verdict.prelaunch`（拒绝帧在 `JOB_STARTED` **之前**） | 真正的启动前拒绝：原因取拒绝帧自己的 reason，`last_error` 就是它 |
| 身份绑定的终态（`JOB_EXITED` + job_empty）但**没有** LISTENING | `COMFY_CHILD_ENDED`：子进程在就绪之前结束 |

- 该代**自己**的有界 stderr 在 `_settle(native, process)` **之前**读取，
  并作为 `AppError.details["stderr"]` **局部**带回；**释放之后不再读 `self._native`**。
- `last_error` 记**真实原因**（`COMFY_CHILD_ENDED` 或拒绝帧的 reason），
  **不**把包装进程的退出码 0 说成成功。
- 身份/EOF/包装进程退出/Job-empty 的**释放判据一字未改**；
  真正的启动前拒绝**保留**它自己的原因与「释放后可显式重试」的行为。

## 3. 自检

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_comfy_runtime.py --tb=line` | **0** | 33 passed（`backend-tests.log`） |

新增两条**公开 owner** 复现用例：

- `test_a_failed_action_without_an_identity_is_unknown_and_not_a_spinner`：
  夹具让包装进程**保持存活**、reader **保持 READING**，公开 POST start 超时 →
  公开 GET status 得到 `state=unknown`、`managed=false`、`can_start=false`，
  **控制管道上一个 nonce 都没写**，所有权保留。
- `test_a_child_that_ended_before_it_was_ready_is_not_a_refusal`：
  匹配的 `JOB_STARTED` + `JOB_EXITED(job_empty)` + EOF + 包装进程退出 +
  一个**临时自有 stderr 金丝雀** → 公开 POST start 返回 **503**，
  `details.reason == "COMFY_CHILD_ENDED"`，诊断里**含**该金丝雀，
  错误里**不含** `PRELAUNCH_REFUSED`；该代结算后**允许再一次显式重试**。

前端**未改动**，**没有**重建 bundle；按要求**没有**重跑 177 / 230 / 634，
先前 31 条的日志与全部历史**原样保留**。

## 4. 变更文件

- `lvw/backend/app/comfy_runtime.py`：失败动作的 UNKNOWN 投影、
  结算分支按事实分开、该代自有 stderr 的读取时机。
- `lvw/tests/test_comfy_runtime.py`：两条新的公开 owner 用例。
- `reports/wf-comfy-control-01/m1-final-diagnostics/`：本收据与上面的日志。
- **未改**：`App.tsx`、dist、API 路由与协议、守卫、工作流、模型、提示词、`-s` 旗标、
  `native_runtime.py`、已安装插件、旧 Ollama 路径。

## 5. 未关闭

1. **真实本机闭环仍 NOT_RUN**：真实的 `-s` 之后的 Comfy 启动、原生端口枚举、
   Job-empty 的真实证明仍只有脚本级与假件证据；root 之后的**一次**真实
   cold start / reset / stop 仍是必要的，假件绿灯**不**关闭用户的真实路径。
2. 端口守卫与检查之间的竞态仍由自有 Job 的绑定失败 fail-closed；真实竞态待现场验证。
3. `--offline` 仍只限制 Comfy 前端与 partner nodes，不是进程级网络沙箱。
4. 本包**不签** Stage PASS、**不签**人工验收、**不签**「真实启停已验收」。

## 6. 时钟

本包活跃约 **12 分钟**，超过「≤5 分钟」的偏好目标（如实记录：读 closure-02 的两处分支、
两处修正、两条公开用例与收据）；此前 45 + 45 + 50 + 12 + 25 分钟原样保留，累计**未清零**；
**没有** 429、**没有**审批拒绝、**没有**新增模型额度。

状态：**READY_FOR_REVIEW**。

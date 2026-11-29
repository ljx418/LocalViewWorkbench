# WF-COMFY-CONTROL-01 · M1 的取消分支（m1-cancel-projection · 收据）

被补的候选：`1a94309575ee6fc675d2e778d55d98d5fb59d415`（m1-final-diagnostics）。
root 的源码预检发现：**取消**这条分支仍然投影成 `STARTING`：
`status()` 当时检查的是 `last_error in FAILED_ACTION_ERRORS`（六个写死的错误码），
而 `start()` 的 `CancelledError` 分支写入的是
`_teardown_after_failure(...) or "START_CANCELLED` —— 对**没有身份**的原生代，
清理给出的答案是 `IDENTITY_UNBOUND`，**不在**那六个码里。
所以取消仍然显示成「启动中」的转圈，而之前那条超时用例**并没有**覆盖原始的取消情形。

**没有**新需求，只是**同一条** M1 的范围。

## 修法：一个基于事实的条件，不是再加一层错误码白名单

`status()` 在把 owned / pre-identity 的原生代投影成 `STARTING` / `READY` **之前**：

> **当前代存在 + 不可释放（not releasable）+ `last_error` 不是 None → UNKNOWN**

- 「保留着的错误」本身**就是**事实：一个动作已经结束而服务**没有被证明**。
  观察**不**从错误码的拼写去猜原因，它的值可能是清理给出的任何原因。
- `start()` 在**新的**动作开始时把 `last_error` 清成 `None`，
  所以**正在进行**的合法启动仍然是 `STARTING`（新的用例明确证明这一点）。
- `FAILED_ACTION_ERRORS` 这个白名单**已删除**（它本来就是脆弱的猜法）。
- GET 仍然是**观察**：不释放、不写 nonce、不新建代；
  身份未证明就**永远**不给重试。
- 已闭合的**释放阈值**（身份 / EOF / 包装进程退出 / Job-empty）与
  **子进程诊断分支**（`COMFY_CHILD_ENDED` + 该代自有 stderr）**一字未改**。

## 自检

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_comfy_runtime.py --tb=line` | **0** | 35 passed（`backend-tests.log`） |

新增两条用例：

- `test_a_cancelled_action_without_an_identity_is_unknown`：
  **原始的取消情形**——夹具让包装进程**保持存活**、reader **保持 READING**，
  动作被**真的取消**（`task.cancel()`），清理给出 `IDENTITY_UNBOUND` →
  公开投影为 `state=unknown`、`managed=false`、`can_start=false`，
  **所有权保留**，**控制管道上一个 nonce 都没写**。
- `test_a_fresh_start_still_projects_a_running_start`：
  一次**新鲜的**启动把 `last_error` 清成 `None` → 状态仍是 `starting` / `ready`，
  不是 unknown。

原有的超时用例与子进程诊断用例**保留并通过**；先前 33 条的历史**原样保留**。
前端**未改动**，**没有**重建 bundle；按要求**没有**重跑 177 / 230 / 634。

## 变更文件

- `lvw/backend/app/comfy_runtime.py`：以事实为准的失败动作投影，删除错误码白名单。
- `lvw/tests/test_comfy_runtime.py`：两条新用例（原始取消情形 + 新鲜启动的投影）。
- `reports/wf-comfy-control-01/m1-cancel-projection/`：本收据与上面的日志。
- **未改**：`App.tsx`、dist、API 路由与协议、守卫、工作流、模型、提示词、`-s` 旗标、
  `native_runtime.py`、已安装插件、旧 Ollama 路径。

## 未关闭

真实本机闭环仍 **NOT_RUN**：真实的 `-s` 之后的 Comfy 启动、原生端口枚举与 Job-empty 的
真实证明仍只有脚本级与假件证据；root 之后的**一次**真实 cold start / reset / stop
仍是必要的，假件绿灯**不**关闭用户的真实路径。
端口守卫与检查之间的竞态仍由自有 Job 的绑定失败 fail-closed。
本包**不签** Stage PASS、**不签**人工验收、**不签**「真实启停已验收」。

## 时钟

本包活跃约 **20 分钟**，超过「几分钟」的偏好目标（如实记录：读 root 的预检、
一处条件替换、两条用例与收据；其中一段用于定位一个**我自己**在测试里漏掉的
`asyncio.run(scenario())` 调用——用例一度**没有真正执行**而被误读为产品行为）。
此前 45 + 45 + 50 + 12 + 25 + 12 分钟原样保留，累计**未清零**；
**没有** 429、**没有**审批拒绝、**没有**新增模型额度。

状态：**READY_FOR_REVIEW**。

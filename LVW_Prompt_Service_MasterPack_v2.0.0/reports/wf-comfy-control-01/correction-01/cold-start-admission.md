# WF-COMFY-CONTROL-01 · 正常冷启动的准入（correction-01 补记）

被补的候选：`7a291deea85514bd430464a59292f2b8a313b4cc`（correction-01），
工作区 `lvw-wf-mvp-01`。root 的真实 live-03 在**任何 Comfy spawn 之前**就失败了：
公开的 `GET /runtime/comfy/status` 返回 `stopped`、`reachable=false`、root 已配置，
但 `actions.can_start=false`、原因 `COMFY_QUEUE_UNKNOWN`，于是**页面 20 秒点不动 Start**。
浏览器错误为空，没有原生代、没有模型调用，自有的 API/浏览器已关闭、账本已结算。
**这是正常的冷启动**，不是极端边界，也不是新范围。

## 根因与修法（一个共享不变量）

`status.actions.can_start` 用了 `not queue_holds`（`queue_holds = queue is not False`），
把**为停止/重启准备的 fail-closed 判据**搬到了**启动**上；而 `start()` 早已把
「队列未知」与「没有服务」区分开。于是**页面上的旗标与实际的 POST 策略互相矛盾**：
策略允许（服务不存在、队列读不到、由原生端口空闲证明放行），旗标却拒绝。

修法：**一条共享不变量** `ComfyRuntime._start_admission(queue, reachable)`，
`status()` 与 `start()` 用**同一个**判据：

| 队列观察 | 服务可达 | 启动准入 |
| --- | --- | --- |
| 明确 busy | 任意 | **拒绝**（`COMFY_QUEUE_BUSY`），即使 object_info 读失败 |
| 未知 | 存在且可达（读不出来） | **拒绝**（`COMFY_QUEUE_UNKNOWN`） |
| 未知 | 不存在/不可达 | **允许**，但仍须原生的**积极端口空闲证明**在创建子进程之前放行 |
| 明确空闲 | 任意 | 允许（其余前提照旧） |

- **停止与重启不变**：仍要求队列**明确空闲**（`queue is False`）与**已证自有**的代。
- 缺配置、custody、旧分析、预览锁、外部服务、非 Comfy 占用端口：**继续拒绝**。
- 状态里的原因：普通冷启动且允许 Start 时，**不再**声称队列忙/队列未知是阻塞原因；
  队列原因只在它**确实**阻塞时出现（阻塞启动，或阻塞自己那一代的停止/重启）。

## 自检

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_comfy_runtime.py --tb=line` | **0** | 27 passed（`cold-start-backend-tests.log`） |

新增三条用例（走**真实公开路由**与**真实 POST 策略**，不是只查常量）：

- `test_the_cold_status_offers_the_start_and_the_start_agrees`：
  已配置、服务不存在、队列读不到 → `state=stopped`、`reachable=false`、
  `can_start=true`、`can_stop/can_reset=false`，原因**不**是队列忙/未知；实际 start 不被队列拒绝。
- `test_the_public_status_and_the_public_start_agree_on_a_cold_service`：
  公开 `GET` 给出 `can_start=true` 且公开 `POST /runtime/comfy/start` 返回 200 并成为 managed。
- `test_a_busy_queue_keeps_the_start_refused_and_creates_no_child`：
  并行的 busy 情形 → `can_start=false`、原因 `COMFY_QUEUE_BUSY`、
  公开 POST 返回 409 `COMFY_RUNTIME_BUSY`，**没有**创建任何 wrapper 或子进程。

前端**未改动**（旗标与原因本来就由 UI 原样显示），
因此**复用**已有的 68 passed / typecheck / build 证据，**没有**重建 bundle；
按要求**没有**重跑 177 / 230 / 634。

## 变更文件与未关闭

- `lvw/backend/app/comfy_runtime.py`：共享的启动准入判据 + 状态与启动的一致使用 + 原因口径。
- `lvw/tests/test_comfy_runtime.py`：三条新的冷启动/忙碌用例。
- `reports/wf-comfy-control-01/correction-01/cold-start-admission.md` 与上面的日志。
- **未改**：`App.tsx`、dist、API 路由与协议、守卫、工作流、模型、提示词、`-s` 旗标、
  早先的 M1/M3 语义、已安装插件。

未关闭：真实本机闭环仍 NOT_RUN——真实 `-s` 之后的 Comfy 启动、原生端口枚举与
Job-empty 的真实证明只有假件与脚本级断言覆盖；root 之后的**一次**真实 start/reset/stop
仍是必要的。假件绿灯**不**关闭用户的真实路径。

时钟：本包活跃约 **12 分钟**，超过「≤5 分钟」的偏好目标（如实记录：读 live-03 证据、
一条判据的抽取、三条用例与收据）；此前 45 + 45 + 50 分钟原样保留，累计未清零；
**没有** 429、**没有**审批拒绝、**没有**新增模型额度。

状态：**READY_FOR_REVIEW**。实现者不签 Stage、不签人工签署、不签真实生命周期 PASS。

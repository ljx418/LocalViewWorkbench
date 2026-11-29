# WF-COMFY-CONTROL-01 · 两条不变量（correction-02 · 收据）

被补的候选：`7a291deea85514bd430464a59292f2b8a313b4cc`（独审 closure-01：M3 与 m1 已闭合，
**M1 与 M2 仍开**）。本包与随后的冷启动准入修正（`649db88e`）是**同一条纠错线**上的延续；
`649db88e` 已经带进来的冷启动准入（共享的启动资格判据）在这里**保留**，
不重写、不回退、不扩展成新的框架。
**没有**新 Workpack、**没有**产品范围变化、**没有**权限或预算重置；
**没有**新增真实启动，直到源码闭合为止。
`-s` 旗标、运行时命令、UI 与 dist、工作流、模型、旧 Ollama 全部**未改**。

根因（root 的复核）：最初的坏判据被**抄到了多条路径上**；
更多的假件**没有证明用户的正常路径**；而夹具把「管道 EOF」**自动等同于**「包装进程退出」，
于是把剩下的真不变量**藏起来**了。本包因此**不再加假件**，而是把两条不变量写清楚并证明。

## 不变量 A · GET 是观察；每一次释放都要同一份完整证明

**事实分开读，互不推断**：协议有效、身份精确、reader 状态、EOF 已消费、
包装进程退出、带 Job-empty 的终态、当前 HTTP 健康。

| 事实 | 状态与所有权 |
| --- | --- |
| 没有原生代 | stopped；只有配置与准入都成立时才可启动 |
| 包装进程正在生成 / 没有 JOB_STARTED | starting，**保留**所有权，**不**宣称 managed PID |
| 有效 JOB_STARTED + 包装进程活着 + reader READING | starting / managed 身份 |
| 有效 LISTENING + 包装进程活着 + reader READING + 协议有效 + 可达 | ready |
| 管道干净 EOF 但包装进程仍活着 / 没有有效终态 | **unknown**，保留所有权，**即使 HTTP 健康也不是 ready** |
| 只有 PRELAUNCH_REFUSED 帧（还没 EOF / 包装进程未退出） | 保留所有权，**不**解锁、不给重试 |
| 有效 PRELAUNCH_REFUSED（在 JOB_STARTED 之前）+ reader EOF 已消费 + 包装进程已退出 | **可释放**（没有子进程存在过）；**只有变更型命令**可以释放，GET 只投影 stopped/failed |
| 身份绑定的 JOB_EXITED(job_empty=true) + 协议有效 + reader EOF 已消费 + 包装进程已退出 | **可释放**；**只在控制器锁下**由变更型命令释放 |
| 只有磁盘 exited、reader 错误/取消、终态未证明 | unknown，保留所有权 |

实现要点：

- `status()` 与 `owns_generation()` **不再**清空或替换 `_native` / `process`：
  GET 只**投影**（一个已结算的代被投影成 stopped/failed，真正的释放由命令做）。
- 变更只在既有的命令锁下发生。
- `start()` 把**这一代的原生代与进程**捕获为局部变量，跨 await 期间动作**绑定在这一对**上；
  中途的 status GET **拿不走**它的引用，也**不会**让 POST 变成 500。
- **唯一的释放阈值** `ComfyRuntime._settle()`：只有「已证的启动前拒绝」与
  「已证的 Job-empty 终态」两者都满足（各自还要 EOF 已消费 + 包装进程已退出）才释放。
  失败清理、停止、关闭**全部**走这一个阈值，**没有**例外、没有 GET 的捷径。
- `start()` 里那条「无条件 `_release()` on `verdict.prelaunch`」**已删除**：
  一个未证明的拒绝保持 unknown 与所有权，直到有界结算或完整证明。
- 已闭合的「已证拒绝释放并允许重试」行为**保留**（用例仍然通过）。
- 没有新的线路协议。

## 不变量 B · 授权看事实，不看给人看的 reason 文本

- 启动资格仍由**一条共享判据** `_start_admission(queue, reachable)` 给出，
  GET 的 actions 与 POST 用的是**同一个**：
  明确的 busy 一律拒绝（在任何 wrapper 之前）、队列未知仅在「存在且可达的既有服务」时拒绝、
  不存在/不可达的服务允许启动但仍须原生的**积极端口空闲证明**放行；
  配置无效、custody、旧分析、预览锁、外部服务、非 Comfy 占用端口**继续拒绝**。
- **停止与重启现在读真实的队列判定**：要求 `queue is False`（明确空闲），
  **不再**用 `current.actions.reason in {QUEUE_BUSY, QUEUE_UNKNOWN}` 这种
  「显示原因」当授权。**显示原因没有安全含义。**
  删掉 main.py、连接被禁用这些**启动**前置条件**不会**把 busy 队列掩盖成「可以发 nonce」：
  启动前置条件只约束启动；**已有**所有权在没有启动文件时依然可以被安全地解决。
- 用户看到的原因仍然照旧显示，但**不再参与**任何授权判断。

## 自检

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_comfy_runtime.py --tb=line` | **0** | 31 passed（`backend-tests.log`） |

夹具已改成**分别**控制 EOF 与包装进程退出（`end_on_eof` / `end_wrapper()`），
不再自动把两者绑在一起——这正是之前把真不变量藏起来的做法。
新增四条**互相独立**的公开复现用例：

- `test_a_held_refusal_before_the_end_of_the_pipe_keeps_the_custody`：
  只有拒绝帧、没有 EOF / 包装进程未退出 → 所有权保留、无重试（`COMFY_RUNTIME_CUSTODY`）。
- `test_a_clean_end_of_the_pipe_with_a_live_wrapper_is_unknown`：
  管道干净 EOF + 包装进程仍活 + **HTTP 健康** → unknown、不是 ready、不宣称 managed、所有权保留。
- `test_a_status_read_during_the_startup_does_not_take_the_action_away`：
  启动进行中的 GET 不会夺走动作的进程引用，动作照常完成。
- `test_a_busy_queue_blocks_the_stop_even_when_the_configuration_is_missing`：
  自己的一代 + busy 队列 + 删掉 main.py（配置原因会掩盖队列原因）→
  公开 stop 与 reset 都是 **409 `COMFY_RUNTIME_BUSY`**，**控制管道上一个 nonce 都没写**。

冷启动的旗标与 POST 一致性的两条用例保留并通过。
前端**未改动**（状态原因照旧由 UI 显示），因此**复用**已有的 68 passed / typecheck / build 证据，
**没有**重建 bundle；按要求**没有**重跑 177 / 230 / 634。

## 变更文件

- `lvw/backend/app/comfy_runtime.py`：纯判定的事实表、唯一的释放阈值、观察型 GET、
  动作与它那一代原生代/进程的绑定、停止与重启的真实队列准入。
- `lvw/tests/test_comfy_runtime.py`：夹具把 EOF 与包装进程退出分开控制；四条新的独立复现用例。
- `reports/wf-comfy-control-01/correction-02/`：本收据与上面的日志。
- **未改**：`App.tsx`、dist、API 路由与协议、守卫、工作流、模型、提示词、`-s` 旗标、
  早先的 M3/m1 语义、已安装插件、旧 Ollama 路径。

## 未关闭

1. **真实本机闭环仍未跑**：真实的 `-s` 之后的 Comfy 启动、原生端口枚举、Job-empty 的真实证明
   仍只有脚本级与假件证据；root 之后的**一次**真实 start/reset/stop 仍是必要的。
   **假件绿灯不关闭用户的真实路径**——这条路径（已配置、已停止 → 可见可点的 Start →
   真实启动 → 真实停止）必须先走通。
2. 端口守卫与检查之间的竞态仍由自有 Job 的绑定失败 fail-closed；真实竞态行为待现场验证。
3. `--offline` 仍只限制 Comfy 前端与 partner nodes，不是进程级网络沙箱。
4. 本包**不签** Stage PASS、**不签**人工验收、**不签**「真实启停已验收」。

## 时钟

本包活跃约 **25 分钟**，超过「≤15 分钟」的偏好目标（如实记录：读独审 closure-01、
重写判定与释放阈值、把夹具的 EOF 与退出解耦、四条独立复现用例与收据）；
此前 45 + 45 + 50 + 12 分钟原样保留，累计**未清零**；
**没有** 429、**没有**审批拒绝、**没有**新增模型额度。

状态：**READY_FOR_REVIEW**。

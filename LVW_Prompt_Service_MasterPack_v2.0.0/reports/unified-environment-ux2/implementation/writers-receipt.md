# UX2｜跨所有相邻状态写入者的收尾（收据）

基准：`d93c28fbdc729ce112623fb33e4ff0ef7ed8ab90`（UX2 观测归属候选）。
依据：主树 `reports/unified-environment-ux2/independent-review-02/{review.md,review.json}`
（共通路径、旧版本竞态、合并读取与正常提供方切换已修正；**原 M1/M2/m1 仍通过相邻路径 OPEN**）。
**NO-GO 与全部历史证据保留**；本包没有版式改动，没有后端改动。

根控不是再做一次孤立的回调补丁，而是**审计了 App 里所有写入者**。下表是这次**源码检索**得到的完整清单
（`getRuntimeStatus` / `controlOllama` / `cleanupResources` / `getReadiness` 与
`setRuntime` / `setReadiness` 及其相关写入者），**没有遗漏项**。

## 写入者清单

| 写入者（`App.tsx`） | 归属 | 发送前身份 | 接受与结算 | 只更新受保护的独立结果 |
| --- | --- | --- | --- | --- |
| `getEngineLocations`（119） | 选择写入者 | 无（元数据，不是状态读取） | 保留已选/手选提供方（`resolveEngine` + `engineChosen`）；失败时**只在仍未解析时**回退 Ollama | 初始化的失败反馈走**暂态元数据通道**，不冒充某提供方的连接失败，也不注入别人的动作反馈 |
| `getEnginePreviewStatus`（159，自动 Comfy 轮询） | Comfy 观测 | `comfyGate.issue()`，且该提供方在途时**跳过该 tick** | `accepts(token)` + `acceptsObservation(版本)` 才清失败标记；`finally settle(token)` | — |
| `getRuntimeStatus`（194，自动 Ollama 轮询） | Ollama 观测 | `ollamaGate.issue()`，在途时跳过 | `accepts(token)`；`finally settle(token)` | — |
| `getRuntimeStatus`（381，手动检查 `refreshRuntime`） | Ollama 观测 | 发送前 `issue()` | `accepts(token)`；`finally settle(token)`；返回**刚读到的那次观测** | — |
| `getEnginePreviewStatus`（410，手动 Comfy 检查） | Comfy 观测 | 发送前 `issue()` | `accepts(token)` + 版本接受；`finally settle(token)`；被顶掉时说明「结果已被更新的状态取代」 | — |
| `controlOllama`（550，高级管理的启停） | **原先绕过围栏** → 现为 Ollama 观测 | 发送前 `issue()` | 经 `applyRuntimeObservation` 走同一围栏；`finally settle(token)` | 动作归属标记与资源权限不变 |
| `cleanupResources`（570） | 清理结果 + 状态快照 | **恰好一个** `issue()`，**在 POST 之前** | 快照用**同一个**令牌接受（`accepts(token)`），**在 finally 里结算这个令牌**（无快照或出错时同样结算）；**回包时不再新发令牌** | **清理结论（verdict）是独立结果**，即使其状态快照陈旧或被拒绝也**照常保留** |
| `getRuntimeStatus`（595，`recheckCleanupStatus`） | Ollama 观测 | **GET 之前** `issue()` | `accepts(token)`；`finally settle(token)`；**最新的一次失败**还会走**规范的失败观测更新**（摘要与分析一并 fail closed）；**陈旧的失败**不覆盖较新已接受响应的错误与新鲜度 | 清理结论独立 |
| `getReadiness`（644，分析前置检查） | 分析前置 | 取消令牌 + epoch | **一处刻意独立的写入**：把这次前置检查的 readiness 写进显示状态，**由当前的「新的分析资格」`analysisAllowed` 守卫**（最新元数据读取失败 / 本页断开即禁用）——它**不是** runtime 观测的所有者，因此**不声称**唯一；它**不能**让分析重新启用 | 已被接受的作业**不会**因元数据失败被取消 |
| `applyRuntimeObservation`（366–374） | 唯一的 runtime/readiness 写入者 | 由调用者传入令牌 | 令牌不是最新即**完全不写** | — |
| `applyRuntime`（原 559–561） | **已删除** | — | 不再有绕过围栏的直接 runtime/readiness 写入 | — |
| `chooseEngine` / 延后推荐（298/440） | 选择写入者 | — | 保留**明确手选**的保护；切换时清掉上一个提供方的动作反馈 | 草稿、展示结果与组件挂载不变 |

## M1 · 状态承载的高级操作与清理复查走同一围栏

- `controlOllama`、`cleanupResources` 的状态快照、`recheckCleanupStatus` 现在都在**发送前**取观测身份，
  走**同一套** issue/accept/finally-settle，并且**不再**有直接写 runtime/readiness 的旁路。
- 清理的**结论**是受保护的独立结果：其状态快照陈旧或被拒绝时，结论照常保留。
- 动作归属标记与资源权限不变；没有后端改动，进程控制、清理含义与权限都没有变。
- **纵深防御**：分析按钮与处理函数用**同一个** `analysisAllowed`（最新元数据读取失败或本页断开即禁用），
  而不是只看可能陈旧的 `readiness.ready`；已接受的作业**不会**因元数据失败被取消。

## M2 · 初始 locations 被拒时保留已有选择

- 初始失败时**保留任何已选/手选的提供方**（含动作进行中）；**只在仍未解析时**回退 Ollama。
  判断用的是**当前 ref/函数式状态**（`engineRef` / `selectEngine`），不是捕获到的 null。
- 初始化的失败反馈走**暂态元数据通道**（带 provider 标签），**不冒充** Ollama 的连接失败，
  也不注入另一个提供方的动作反馈。
- 人工编辑与可恢复的选择保持可用；草稿与挂载的预览不变；成功的推荐/延后路径同样尊重明确手选。

## m1 · 检查读取失败属于暂态通道

- 检查读取失败**只**进入暂态元数据告警，**不再**被复制进持久的动作反馈 `error`；
  一次新的被接受读取会清掉这个暂态告警，而**一次失败的应用**仍然独立可见。
- 已断开的配置不会被报成「服务未响应」。

## 回归（现有工具链，共 50 项通过）

- 「a new analysis needs a fresh observation」：读取失败 / 本页断开 / 未就绪 / 未知都禁用新的分析。
- 「an old success after a newer failure keeps the analysis disabled」：
  启用的清理保留其结论，被挂起的复查被顶掉，旧的成功**不能**恢复较新的失败 → 分析保持禁用，结论独立存活。
- 既有的观测归属、版本围栏、本地断开、中文状态与动作反馈隔离全部继续通过。

## 本轮（收尾）更正的源码事实

上一版收据的两处表述与代码不符，这里按**实际代码**更正（root 在启动新的验证之前发现的）：

1. `cleanResources` 原先在 `await cleanupResources()` **之后**才为状态快照发令牌，这与「发送前身份」的说法矛盾。
   现在**恰好一个**令牌在 **POST 之前**发出，状态快照用**同一个**令牌接受，并在**外层 finally** 里结算
   （无快照或出错时同样结算），回包时**不再新发令牌**。
2. `recheckCleanupStatus` 的 catch 原先只设置 `cleanupStatusError`。现在**最新的一次失败**还会走
   **规范的失败观测更新**（摘要与分析一并 fail closed）；**陈旧的失败**不覆盖较新已接受响应的错误与新鲜度。

分析前置检查的 readiness 写入是**一处刻意独立的写入**（见上表），由当前的分析资格守卫，
因此本收据**不称**任何写入者是唯一的。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `npm test` | 0 | 50 pass / 0 fail（`writers-frontend-tests.log`） |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built，dist 随源码提交（`writers-frontend-tests.log`） |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。

## 限制与交给 root 的部分

1. **剩余的已启用路径复现由 root 执行**（模拟元数据与清理响应，**绝不真的释放资源**），
   随后由同一审查者给出最终结论；本包未跑浏览器、未跑服务。
2. **组件级时序仍无 DOM 测试**：仓库无组件测试工具链；顺序由**生产所用的闸门**在现有工具链内驱动。
3. 没有重跑核心 15 项、版式或模型矩阵；版式未改动。
4. 本包**不签**人工验收，也不代表完整 V1。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T03:15:02Z` 之后；本包首个工具时钟读数 `2026-11-28T03:22:43Z`，
  收尾读数 `2026-11-28T03:24:32Z` → 实测活跃窗口约 **1 分 49 秒**。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS）。

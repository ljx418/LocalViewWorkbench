# UX2｜元数据新鲜度义务的收尾（收据）

基准：`64105904047e9158e56f56852e82c3b4144d6d28`（UX2 集中 UI 纠偏候选）。
依据：主树 `reports/unified-environment-ux2/live-02/{result.json,browser-network.json,server.log}`
（实际元数据/DOM 运行：**13 PASS、2 FAIL**、48 秒、零模型/provider、自有进程/端口/数据已清理）。
旧三项失败已 PASS；延迟的常用操作锁住下拉与配置、Comfy 失败读取阻止 Run、390px 与草稿全部 PASS。
**本次 live-02 的两项 FAIL 被保留**，不重写。那些 Ollama 响应明确是 **SYNTHETIC 浏览器元数据**，
不是真实服务/模型结果；root 的 `verify_panel02.py` 是绑定执行器。
root 已批准的 `EnginePreview.statusFailed` 可选 prop（scope-amendment-01.json）在本包内使用，
**没有公共后端合同改动**。

## 根因与修正

### 自动轮询没有更新观测状态（两条 FAIL 的同一个根因）

- root 的源码追踪：`App` 的 Ollama `useEffect` 轮询在成功时更新 `runtime`/`readiness`，
  **从不** `setOllamaReadFailed(false)`，失败时也**从不** `setOllamaReadFailed(true)`；
  只有 `refreshRuntime` 会写这两个标记。因此上一轮只修好了**手动**检查，
  **自动**轮询仍然不更新观测状态：
  - 手动失败读取后（摘要「正在检查」），换成成功响应等 3.4 秒 → 自动轮询成功但摘要仍是「正在检查」；
  - 手动检查恢复后换成 503 等 3.4 秒 → 自动轮询失败但摘要仍是「可以分析」。
- 修正：**一条共享的观测更新** `applyRuntimeObservation(next, failed, message?)`，
  自动轮询、`refreshRuntime` 与常用操作**全部走它**：
  - 成功读取 → 清失败标记、更新 runtime/readiness、清运行时错误；
  - 失败读取 → 置失败标记、readiness 置不可用、保留**上一次已知的 runtime 供细节展示**。
- 保留：最后已知的运行时诊断、**本地断开状态**（自动读取**永不**重新连上一个本地已断开的页面）、
  活跃准入、连接版本与来源安全。自动读取不改变本地断开。

### 动作反馈读到了缓存的旧 runtime

- `checkEnvironment` 之前 `await refreshRuntime()` 之后又去读**捕获的旧** `runtime`/`ollamaReason`
  来描述「可达」还是「缺模型」，因此失败读取之后仍可能按缓存说「服务可达」。
- 修正：`refreshRuntime()` 现在返回**刚刚读到的那次观测**（`RuntimeObservation`：
  `failed / ready / reachable / reason / reasonText`），检查与应用都按**这次**观测描述：
  - 读取失败 → 「本机 Ollama 状态读取失败，正在重新检查；上一次已知的值不代表当前状态。」；
  - 不可达 → 「本机 Ollama 服务不可达：…」；
  - 可达但缺模型 → 「本机 Ollama 服务可达，但没有可用的视觉模型：…」。
  可达性来自 DTO（`reason !== OLLAMA_UNAVAILABLE`），**没有编造端点状态**，也没有新增 API。

### EnginePreview 的运行处理函数也要守同一个门

- 已批准的 `statusFailed` prop 现在**同时**约束按钮与 `run()` 处理函数：
  读取失败时直接拒绝运行并说明「正在重新检查」，与已禁用的按钮一致。

## 定向回归（现有工具链，共 43 项通过）

- 新增「a runtime read is an observation only when it succeeded」：
  成功读取区分**可达**与**模型就绪**（可达但缺模型 → 中文说明，不是原始枚举）；
  **失败读取没有观测**（`reachable`/`ready` 为 null），但保留上次已知的 runtime 供细节；
  不可达的服务按不可达报告。
- 既有冻结行为全部继续通过：revision 单调已确认元组与竞态、本地断开不被刷新撤销、
  分析闸门、已应用参数提示、中文状态集合、失败读取不冒充就绪。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `npm test` | 0 | 43 pass / 0 fail（`freshness-frontend-tests.log`） |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built，dist 随源码提交（`freshness-frontend-tests.log`） |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。
本包无失败；`live-02` 的 13 PASS / 2 FAIL 记录原样保留。

## 限制与交给 root 的部分

1. **真实 DOM 仍需 root 复跑**：本包不启动浏览器/服务；自动轮询的成功/失败切换、
   延迟动作守卫与 390px 版式需要 root 用同一组受限用例复验。
2. **组件级时序仍无 DOM 测试**：仓库无组件测试工具链；覆盖落在纯函数与既有套件。
3. **Ollama 的地址与路径仍不可读**：现有公开 API 不暴露，页面按约定写明「使用服务启动配置（本页只读）」。
4. 本包**不签**人工验收，也不代表完整 V1。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T02:47:45Z` 之后；本包首个工具时钟读数 `2026-11-28T02:49:33Z`，
  收尾读数 `2026-11-28T02:50:26Z` → 实测活跃窗口约 **53 秒**。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS；root 负责封存候选、复跑同一组受限元数据 DOM 用例与一次独立差异复核）。

# UX2｜实际 DOM 之后的集中 UI 纠偏（收据）

基准：`de66299230315b53e10e437636b0f88ef2d59075`（统一环境面板候选）。
依据：主树 `reports/unified-environment-ux2/live-01/{result.json,server.log,browser-network.json,desktop.png,mobile-390.png}`
（实际构建页面/API 与实际共享 Comfy 元数据；**八项通过、三项失败**，44 秒、零模型/provider 调用，
自有进程/端口/数据已清理；合成 Ollama 响应标注为 SYNTHETIC，不作模型证据）。
**该 FAIL 被保留**，不重写。本包是 source/CPU 纠偏：只改前端（`App.tsx`、`EnginePreview.tsx`、
`enginePreview.ts`、`enginePreview.test.ts`、样式与构建产物）；**没有后端、runtime、provider、SQL、
工作流或模型改动**，没有真实服务/浏览器/端点/GPU/下载，也没有新增测试工具链。
UX1 的 `acceptConnection` 与挂载的预览、路径所有者 API **未改动**。

## 四处一并关闭

### 1 · Comfy 操作反馈丢失

- 面板的新 JSX 之前**根本没有渲染** `connectionNote` / `comfyError`；实际 DOM 中 Apply 返回 422 时页面只剩
  未应用的表单，没有任何错误或确认。
- 现在 Comfy 的检查/应用/断开**统一写入环境作用域的反馈**（`environmentNote` / `environmentError`，
  `data-testid="env-note"` / `env-error`）：成功是可见的说明，失败是 `role="alert"` 的错误。
  旧的 `connectionNote` / `comfyError` 状态被移除，**旧 Comfy 提示不会漏进 Ollama 面板**
  （每次操作先清空另一侧）。
- **失败的应用保留已确认元组与脏表单**（元组只在成功时前进），**成功会清掉过期错误**。
- **不在断开/离线时谎称成功**：应用成功的文案区分
  「配置已应用，本机 Comfy 已连接（连接不代表模型已加载或可以推理）」与
  「配置已应用，但本机 Comfy 当前未连接」——配置变更成功不等于服务已连接。

### 2 · Ollama 可达但缺模型被误判

- `environmentView` 现在**分开**使用「可达 / 模型就绪 / 原因」：可达但没有模型 →
  **模型不可用** + 中文可行动说明（「本机 Ollama 没有安装该视觉模型，请在高级管理中启动服务或安装模型」）。
- 默认表面**不出现原始枚举**（`ollamaReasonLabel` 把 `MODEL_NOT_INSTALLED`、`OLLAMA_UNAVAILABLE`、
  `MODEL_IDENTITY_AMBIGUOUS`、`RESOURCE_RELEASE_PENDING` 翻成中文），细节区保留原始值供诊断。
- `checkEnvironment` 不再把 `model_ready=false` 一律说成「服务不可达」：可达但缺模型与确实不可达分别说明。
- 没有编造地址，也没有新增 API。

### 3 · 元数据失败后仍显示旧的「就绪」

- 新增**最新观测状态** `comfyReadFailed` / `ollamaReadFailed`：读取失败**不是**一次新鲜观测。
  - 摘要因此回到 **正在检查**（Comfy 附「上次读取失败，正在重新检查」），不再显示 可以分析；
  - Ollama 侧同样把失败的观测当作未知（可达性与就绪都置空）；
  - **Comfy 的 Run 闸门**同时接收 `statusFailed`：失败后 Run 保持禁用，**处理函数与按钮一致**；
  - 失败**不清除**已持有的准入、未知状态、已确认元组、连接版本或锁；只有一次**新的成功读取**才清除失败标记。
  - 细节区保留上次已知的值，并明确标注「下面是上次已知的值，不代表当前状态」，不把旧数据说成实时。
  - 没有 GPU 预热。

### 4 · 共享操作与环境选择没有串行

- 新增轻量 `actionPending` 守卫：三个常用操作在执行期间**环境选择与改配置按钮被禁用**，
  并显示「环境操作仍在进行，请稍候」；**处理函数内部同样拒绝**（不只是 JSX）。
- `chooseEngine` 在操作进行中拒绝切换环境并说明原因，
  因此**一个在途的检查/应用不会在环境已切换后把反馈写进另一个面板**，
  **在途的连接也不会撤销后来的断开**。
- 没有新的任务框架；**轮询本身不改变本地断开状态**。

## 定向回归（现有工具链，共 42 项通过）

- 「a reachable Ollama without the model is a missing model, not a missing service」：
  可达但缺模型 → 模型不可用 + 中文说明，**默认表面不含原始枚举**；确实不可达 → 环境未连接；
  本地断开 → 环境未连接且说明不停止本机服务。
- 「a failed metadata read is not a fresh observation」：读取失败后摘要不再是 可以分析。
- 既有冻结行为全部继续通过：revision 单调已确认元组与竞态、竞态下不静默回退、
  本地断开不被刷新撤销、分析闸门、已应用的参数提示、中文状态集合。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `npm test` | 0 | 42 pass / 0 fail（`correction-frontend-tests.log`） |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built，dist 随源码提交（`correction-frontend-tests.log`） |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。
本包无失败；`live-01` 的八项通过与三项失败记录原样保留。

## 限制与交给 root 的部分

1. **真实 DOM 仍需 root 复跑**：本包不启动浏览器/服务；实际 DOM 反馈、延迟的常用操作守卫、
   明确的元数据失败与 390px 版式需要 root 用同一组受限用例复验。
2. **组件级时序仍无 DOM 测试**：仓库无组件测试工具链；覆盖落在纯函数与既有套件。
3. **Ollama 的地址与路径仍不可读**：现有公开 API 不暴露，页面按约定写明「使用服务启动配置（本页只读）」。
4. 本包**不签**人工验收，也不代表完整 V1。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T02:40:50Z` 之后；本包首个工具时钟读数 `2026-11-28T02:42:57Z`，
  收尾读数 `2026-11-28T02:45:04Z` → 实测活跃窗口约 **2 分 7 秒**。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS；root 负责封存候选、复跑受限 DOM 用例与一次独立差异复核）。

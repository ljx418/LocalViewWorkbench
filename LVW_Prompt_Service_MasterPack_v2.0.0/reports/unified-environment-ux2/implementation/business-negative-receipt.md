# UX2｜HTTP 200 的负面业务数据也算失效（收据）

基准：`7ed9faa2eb55492573ae4bf37e56a91cfbe7c637`（UX2 准入前候选）。
依据：主树 `reports/unified-environment-ux2/independent-review-04/{review.md,review.json}`：
**原 M2/m1 已关闭**，被接受的跟踪与 HTTP 失败的前置准入用例都通过；
**唯一剩下的 M1** 是**被接受的负面业务数据（HTTP 200）没有算作失效**。
既有关闭项与阈值未改动。

## 根因

`applyRuntimeObservation` 只在**传输失败**分支递增 `environmentInvalidation`；
**被接受的 HTTP 200** 分支只更新 `ollamaReadyRef`，即使这份 DTO 明说
`ollama.reachable=false` / `model_ready=false` / `reason=OLLAMA_UNAVAILABLE`。
于是：挂起上传 → 接受一份「不可用」的 DTO → 再接受一次就绪恢复 → 放回旧上传 →
**通过了代次检查并创建了新作业**。
原先的义务明确包含**任何权威的负面模型就绪**，不只是 HTTP 失败。

## 修正（就在实际的被接受观测写入者里）

- 新增一个小的生产判据 `observationIsNegative(runtime)`：**按生产 DTO 的定义**，
  服务不可达（`reason === "OLLAMA_UNAVAILABLE"`）**或**模型未就绪（`model_ready` 为假）即为负面。
- 在**被接受的最新观测**分支里：在更新当前就绪**之前**，负面观测会递增 `environmentInvalidation`
  并把 `ollamaReadyRef` 置为否。
  - **只对被接受的最新观测生效**：陈旧被拒绝的回答**不会**使当前工作失效
    （写入者本身先检查 `accepts(token)`）；
  - **正面轮询不失效**：慢但合法的上传照常工作；
  - 随后的恢复**只**允许一次**新的、明确的**分析，不会复活旧的准备工作。
- 既有 ref/epoch/取消守卫与已接受作业的跟踪**保持不变**；`startAnalysis` 真正发出后仍不被放弃。
- 拒绝原因的文案改由 `analysisRefusalText(readFailed, reason)` 统一给出，
  因此「模型缺失」与「服务不可达」不再被说成同一件事。
- 没有其它 UI/版式/后端改动。

## 回归（**实际 App**，扩展既有的延迟驱动）

在 `lvw/frontend/src/appOrdering.test.ts` 中新增三项（复用原审查者的实际 App 驱动）：

- 「an accepted negative observation invalidates the pending preparation」：
  挂起上传 → 接受一份 HTTP200 的**不可用** DTO → 接受一次就绪恢复 → 放回上传 → **0 个新作业**。
- 「an accepted answer without a ready model invalidates the pending preparation」：
  同样的序列，但负面数据是**可达却缺模型** → **0 个新作业**。
- 「repeated positive observations keep a slow preparation alive」：
  连续的正面轮询**不**使准备工作失效 → 上传放回后**正常创建**（对照组）。

**红绿验证**：把 `App.tsx` 还原到修正前的版本后，前两条**失败**（58 项中 2 项失败），
修正后**全部通过**。既有的 HTTP 失败用例与已接受作业跟踪用例**继续通过**。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `npm test` | 0 | 58 pass / 0 fail（`business-negative-frontend-tests.log`） |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built，dist 随源码提交（`business-negative-frontend-tests.log`） |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。

## 限制与交给 root 的部分

1. **业务负面/恢复与正面对照由 root 执行**：作业路由被全部拦截，随后由同一审查者给出原 M1 的最终结论。
   本包未跑浏览器、未跑服务、未碰任何端点，也没有真实推理。
2. 全部为**假运输**（CPU）。
3. 本包**不签**人工验收，也不代表完整 V1。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T03:41:24Z` 之后；本包首个工具时钟读数 `2026-11-28T03:47:52Z`，
  收尾读数 `2026-11-28T03:48:49Z` 之后 → 实测活跃窗口约 **6 分钟**（含红绿验证）。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS；本包不因 HTTP 200 或退出码 0 就宣称已修复）。

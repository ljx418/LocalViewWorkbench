# UX2｜分析前准入的最后一条 M1（收据）

基准：`31eb53a81234849a82278db2a92edbbdac9e1550`（UX2 写入者事实更正候选）。
依据：主树 `reports/unified-environment-ux2/independent-review-03/{review.md,review.json}`：
**M2 与 m1 已关闭**，清理/高级/常用写入者已通过；**唯一剩下的 M1** 是普通分析（Analyze）的异步闭合。
root 也独立确认了源码。**所有历史失败与既有结论保留**；本包没有其它 UI/版式/后端改动。

## 根因

`analyze` 在**渲染时**捕获 `analysisAllowed` / `ollamaReadFailed`，随后 `await getReadiness(...)`
并用**同一个捕获值**判断，再 `await uploadMedia(...)` 并 `startAnalysis(...)`——中途**没有任何基于当前状态的检查**。
复现路径：把 readiness 挂起 → 让正常的 3s 轮询失败 → 放回旧的 ready 与上传 →
**在没有既有被接受作业的情况下创建了新作业**。

## 修正（当前 ref + 观测归属，不是捕获的渲染值）

- 新增**当前状态 ref**（`ollamaReadFailedRef` / `ollamaDisabledRef` / `ollamaReadyRef`）与
  **失效代次** `environmentInvalidation`，它们在**真实的生产写入者**处更新：
  规范的观测更新（`applyRuntimeObservation`）、本地连接/断开、提供方切换。
- `currentAnalysisAllowed()` 读**当前**状态：提供方、本地断开、最新读失败、最新模型就绪。
- 分析流程：
  1. 开始时捕获 `invalidation` 代次；
  2. **readiness await 之后**：先看代次与当前资格，**再**写 readiness 显示、**再**上传；
  3. **上传 await 之后**再看一次当前状态；
  4. **紧邻 `startAnalysis` 之前**再看一次；
  5. 保留既有的 epoch/取消守卫。
- **较新的权威负面观测**（失败的读取）、**本地断开**、**提供方切换**都会使待决的**准入前**工作失效；
  旧的 ready 回答既不能重新启用分析，也不能提交作业。
- **仅因为又来了一次正面轮询不会失效**：慢但合法的上传不会被反复拒绝。
- **`startAnalysis` 真正发出/被接受之后不做任何放弃**：它的 id、轮询与取消跟踪保持原样，
  **不会仅因元数据失败而自动取消**；检查全部放在创建之前。已有的作业不会静默丢失。
- 分析按钮与处理函数用**同一个**当前资格值。

## 回归（**实际 App**，不是助手镜像）

新增 `lvw/frontend/src/appOrdering.test.ts`：复用**原审查者的实际 App 延迟 Promise 驱动**
（真实 App 源码经 esbuild 变换后由一个 hook 驱动渲染，API 与 EnginePreview 被替换为可控的延迟回包），
在本仓库现有工具链（node:test + tsx）内运行，没有新测试框架：

- 「the pre-admission of an analysis follows the current state」：
  启用分析 → 挂起 readiness → 较新的正常运行时读取失败 → 放回旧 readiness → **无上传、无作业**。
- 「an upload that is held by a newer failure creates no job」：
  启用分析 → 就绪前置 → 挂起上传 → 较新的元数据失败 → 放回上传 → **无作业**。
- 「a healthy preflight reaches the creation and an accepted job survives a later failure」：
  健康的前置与上传**到达创建**；随后的元数据失败**不**取消已接受的作业
  （`cancelJob` 在替身里直接抛错，被取消即失败）。

**这些回归是有意义的**：把 `App.tsx` 临时还原到修正前的版本后，前两条**失败**（55 项中 2 项失败），
还原修正后**全部通过**。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `npm test` | 0 | 55 pass / 0 fail（`pre-admission-frontend-tests.log`） |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built，dist 随源码提交（`pre-admission-frontend-tests.log`） |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。

## 限制与交给 root 的部分

1. **剩余的准入前实际页面用例由 root 执行**：浏览器路由**绝不转发** Analyze/作业/模型请求；
   随后由同一审查者给出 M1 的最终结论。本包未跑浏览器、未跑服务、未碰任何端点。
2. 全部为**假运输**（CPU），没有真实推理、没有真实模型。
3. 本包**不签**人工验收，也不代表完整 V1。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T03:30:11Z` 之后；本包首个工具时钟读数 `2026-11-28T03:36:18Z`，
  收尾读数 `2026-11-28T03:55Z` 前后 → 实测活跃窗口约 **19 分钟**（含实际 App 驱动回归的编写与红绿验证）。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS）。

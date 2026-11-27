# WF-MVP-01｜CPU 纠偏03 收据（按真实 DOM 失败闭环）

基准：`fb0389b148f3e06f80334851e731c0bf953bd8aa`；依据：主树 `reports/workflow-mvp-01/cpu-dom-01/result.json`
（根控用**真实构建 JS**在 headless Chromium 中驱动的四项合成 DOM 负例，全部 FAIL）与
`independent-review/correction02-source-review.md` 的四项回归。
本包 **GPU/model/API/server/browser/端点/下载均为 0**：未运行根控的 headless 脚本（它需要一次性子收据，旧 child 不可重放），
未访问 Comfy/Ollama 端点、未读队列、未启动任何服务或浏览器、未下载、未安装 DOM 依赖。

## 四条真实 DOM 失败各自的修正调用路径

| DOM 失败 | 根因 | 本次修正的调用路径 | 位置 |
| --- | --- | --- | --- |
| `upload-refused` | 上传 422 后本地阶段停在 queued，Run 永远 disabled | 上传失败进入 `run()` 的 catch：**服务明确回包**（`ApiError`）→ `setLocalPhaseBoth("idle")` → `report()` → `computeBusy("idle", null, …)` 为 false → Run 重新可用，错误仍由 `error` 状态展示。服务明确拒绝与传输未知分开：`ApiError` 视为明确回包，其他（fetch 抛错）视为传输未知 | `EnginePreview.tsx` 的 `run()` catch 分支；`enginePreview.ts` 的 `computeBusy` |
| `create-refused` | 创建 409 后同一个本地阶段锁死 | 同上路径：`startEnginePreview` 抛 `ApiError` → 本地阶段归 idle → busy 释放、错误展示。后端仍拒绝重复并发（`_reserve`） | 同上 |
| `cancel-before-id` | 上传挂起期间点取消，上传回包后仍发 POST | `cancel()` 在本地阶段为 `uploading` 时：只中止本地上传（`AbortController.abort()`），并置 `cancelRequestedRef`。上传回包后先经 `mayCreateRequest(cancelRequestedRef.current)` 判定 → 为 false 时**不创建请求**，直接归 idle 并提示「上传已取消，本次没有创建工作流预览」。不中断任何远端工作 | `EnginePreview.tsx` 的 `cancel()` / `run()`；`enginePreview.ts` 的 `mayCreateRequest` |
| `cancel-unknown-then-terminal` | 只 GET 一次 cancelled/unknown/not_started 就停读 | 后端：取消命令**不再**把 phase 写成 cancelled，`cancel()` 只置 `cancel_requested` 并说明「远端推理仍在跟踪」；执行期间 `cleanup_state="pending"`，只有 `_execute` 的 finally 完成跟踪后才发布 released 或明确 unknown。前端：轮询结束条件改为 `isPollingFinished`——**只有 phase 终态且 cleanup 为 released 或明确 unknown 才停读**，暂态 unknown（cleanup 仍 pending/not_started）继续读，故后续真正 terminal/released 会被取到 | `engine_preview.py` 的 `cancel()` / `_execute()`；`enginePreview.ts` 的 `isPollingFinished` |

## 七项最小协议的实现

1. **本地阶段**：`uploading / submitting / accepted / submitting_unknown / idle`（ref，不建平台）。上传或创建的**明确失败**立即终结本地阶段、释放 busy 并保留错误展示；**创建传输未知**不假称远端没工作——本地阶段停在 `submitting_unknown`，busy 跟随服务端 `admission_blocked`，后端继续用准入状态保护。
2. **取消**：上传未提交时取消只终止本地上传，**原上传返回也不得触发 POST**；创建 POST 已发出而 id 未返回时取消，**保留接收身份**，不盲目中止并丢 id——id 返回后立刻对该 id 撤销发布并继续跟踪；全程不做全局 interrupt。
3. **取消意图与物理进度分离**：取消意图是 React state（`cancelRequested`），会触发渲染；被取消请求的晚到 success **不显示「本次请求已完成」**、不发布 raw、不产生新卡片；旧展示保留自己的来源。取消 POST 只作为**命令回执**记录（不再写 tracked 状态），状态由 GET 单源驱动，旧回执不会覆盖更新的终态；捕获的是发起时的 epoch（`const current = epoch.current`），不再拿 `epoch.current` 与自身比较。
4. **后端仍有工作时必须标记**：取消/提交中的状态保持 phase 为进行中、`cleanup_state="pending"`，不再以 cancelled/unknown/not_started 伪作终局；前端只在可证明 released 或明确最终 unknown 时停轮询，暂态 unknown 不停读也不永久锁；未知终局仍锁重负载且不假装 GPU 释放。
5. **配置信任边界**：`trusted_base()` 检查**配置 base 本身及其祖先**；`is_link()` 同时识别符号链接与平台 junction/reparse 替身；`link_free_chain()` 按配置名逐段检查，**不先 resolve 把链接身份抹去**。写入、收集、删除三处都用同一可信边界；删除空目录使用同一边界；**无 receipt 时先证明边界可信可读**才写 `absent`，否则 fail closed 为 `unconfirmed`。
6. **启动器**：`START_LVW.cmd` 从真实 envelope 的 **`data.comfy_config`** 提取（此前取顶层字段恒为空），整串比较，不同则跳过该端口且不杀旧实例；后端补了真实 capabilities 形状的定向断言（`data`/`request_id`/`schema_version` + `data.comfy_config`）。
7. **成功结果的 warnings**：展示记录旁的 `displayed.warnings` 现在与结果同时显示（此前只在失败路径显示）；失败诊断仍可读，被取消请求的 raw 不发布；采样近似/遗漏披露保留；未新增任何硬质量门槛。

## CPU 自检（原始输出见同目录日志）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 77 passed（`correction-03-backend-tests.log`） |
| `npm test` | 0 | 30 pass / 0 fail（`correction-03-frontend-tests.log`） |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built（dist 随源码提交） |

每命令 ≤240s，累计自检远低于 900s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。首轮与纠偏01/02 的日志保留未改。

## 未关闭与残余风险

1. **真实 DOM 证据仍缺**：本包只做源码与纯 CPU 自检，**没有重跑根控的 headless 场景**（需要一次性子收据，旧 child 不可重放）。四条 DOM 失败各自的**调用路径**已在上表逐条给出并由纯函数断言覆盖（`computeBusy`/`mayCreateRequest`/`isPollingFinished`/`decidePublication`），但页面在真实浏览器中的行为仍需 root 用同一场景复跑确认。
2. **前端仍无 DOM 级组件测试**：仓库无组件测试工具链，本包也未安装 DOM 依赖（明确禁止）；组件装配由类型检查与构建覆盖。
3. **Windows 启动器未执行**：本机无 cmd.exe，`:probe_config` 的 `data.comfy_config` 取值与整串比较按 cmd/PowerShell 语法编写并逐行复核，真实 Windows 行为仍待 root 验证。
4. **未知终局或归属无法证明时保持封锁**：不谎称释放，需重启 LVW 或人工确认后清理；UI 与 status 都会给出原因。
5. **Comfy 队列仍有外部运行任务**（根控只读观察）：本包不提交、不打断、不停外部任务；真实模型运行仍需队列空闲并绑定有限 child，不作为本包 CPU 依赖。

## 实际活跃时长（工具时钟，更正）

**更正**：本节原先写的「约 45–50 分钟」是没有工具时钟支撑的估计，与同一台机器上的工具时钟读数不符，现就地更正。
纠偏04 用同一时钟复核了本包窗口：纠偏03 的 worker_done 收据时刻为 `2026-11-27T09:10:31Z`，纠偏04 的首个工具读数为 `09:15:45Z`；
本包自身的读数区间为 `09:15:45Z → 09:17:08Z`（**83 秒**）。
因此本包的活跃窗口远小于先前的估计；后续时长一律以 `date -u` 读数为准，不再使用无依据的估计。
未拆微包、未启动新的纠偏轮次；本包以真实 DOM 失败为输入产出了新的调用路径证据。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS）。建议 root **先**封存本候选并复用同一 DOM 场景自动验证（低成本、0 模型动作），通过后再做同一独审上下文的差异复核。

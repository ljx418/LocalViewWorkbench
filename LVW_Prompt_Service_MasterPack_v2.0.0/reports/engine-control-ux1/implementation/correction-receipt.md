# Engine panel UX1｜集中 CPU 纠偏收据

基准：`628084cc801034bfd897e60f5d0e5d8b99ec9327`（引擎控制 UX1 候选）；依据：root 的源码复核意见（6 条）。
这是**同一包的一次集中源码纠偏**，不是新 Stage、预算重置或 GPU 授权；旧的 WF PASS 与失败历史未改写。
本包 **没有服务、浏览器、真实端点、GPU、推理、下载或安装**：未启动任何 API/Comfy/Ollama/浏览器，
未读真实端点，未加载权重，未安装任何东西。会话级变更与共享服务安全性保持不变。

## 六条已确认问题的修正

| # | 问题 | 修正 | 位置 | 证据 |
| --- | --- | --- | --- | --- |
| 1 | `applyConnection` 只更新 `comfyStatus`、不更新 `locations.current`；`reconnect` 读初始 `locations.current`，会静默回退新应用的根/endpoint；断开也不该套用未保存的表单改动 | 页面新增**已确认连接** `confirmed`：locations 载入、每次成功响应都同步 `locations.current` 与 `confirmed`。三个动作分工明确：**只有「应用路径与连接」套用表单值**；「重新连接」用**最新已确认连接**；「断开本项目连接」用**已确认连接**去停用（不是未保存的表单改动） | `App.tsx` 的 `confirmed` / `rememberCurrent` / `applyConnection(enabled, useConfirmed)` / `reconnect` | 前端「a delayed answer of an older connection never overwrites a newer one」；后端 `test_a_connection_change_is_applied_for_this_session_only` |
| 2 | 轮询/检查/动作的回调无条件 `setComfyStatus` | 所有状态写入统一走 `applyStatus` → 纯函数 `acceptStatus(current, next, latestRevision)`：**连接 revision 单调递增，旧 revision 的回答一律丢弃**，晚到的旧回答不能覆盖更新的已应用连接 | `enginePreview.ts` 的 `acceptStatus`；`App.tsx` 的 `applyStatus` + `comfyStatusRef` | 前端「a delayed answer of an older connection never overwrites a newer one」（真实状态转移覆盖，不是常量存在性断言） |
| 3 | 后端 status 在 await 之后又调用 `self._client_instance()`，可能把旧 endpoint 的 object_info 与新 endpoint 的 queue 混在一份回答里，revision 也可能错位 | status 在**第一个 await 之前**一次性快照：连接（含 revision）、根目录、client。后续 object_info 与 queue **用同一个快照 client**；回答携带快照的 revision 与 endpoint，因此晚到的旧回答保留旧 revision 供前端丢弃 | `engine_preview.py` 的 `status()`（`connection`/`base`/`client` 快照） | 后端 `test_a_delayed_status_carries_the_revision_of_its_snapshot`（真实并发：状态在途时应用新连接，旧回答仍是 revision 1 / 旧 endpoint，新状态是 revision 2 / 新 endpoint） |
| 4 | 断开时 `load_state=not_loaded`，暗示共享 Comfy 的权重被卸载 | 断开改为 `load_state="unknown"`，说明「本项目已断开连接；共享的 Comfy 服务没有被停止，权重是否仍在显存中未知」；服务状态与连接状态继续分开（`service_state=disabled` + `connection_state=disabled`） | `engine_preview.py` 的 `status()` 断开分支 | 后端 `test_a_disconnected_connection_reports_an_unknown_residency` |
| 5 | `model_relative_paths` 漏掉固定 9B 实际所在的 `models/text_encoders/<file>` | 路径列表改为真实的三处候选：`models/text_encoders/<file>`、`models/clip/<file>`、`models/<file>`；存在性检查按同一列表做，**不扫描、不下载、不换模型** | `engine_preview.py` 的 `model_relative_paths` | 后端 `test_the_model_paths_name_the_known_location_of_the_fixed_file` |
| 6 | `comfyEngineStatusText` 把 `queue_busy=null`（不可确认）与 `admission_blocked` 也说成可分析 | 顶栏文案新增两条精确说法：队列**不可确认** → 「Comfy 队列状态未知，暂不提交」；**准入未确认/仍占用** → 「上一轮执行或清理未确认，重负载保持禁用」；两者都在「可分析」之前判定 | `enginePreview.ts` 的 `comfyEngineStatusText` | 前端「the top bar does not call an unread queue or a blocked machine ready」 |

## 覆盖要点（保持上一包的要求）

- 默认 Comfy 与明确手选不被抢回：`resolveEngine` 的用例保留。
- 状态不串引擎：顶栏与面板读同一份 `comfyStatus`；Ollama 轮询只在 Ollama 引擎下进行。
- 不同路径 / 断开 / 重新连接有准确结果：后端三个连接用例 + 页面四个按钮。
- 错误 root_id 与非法 URL 拒绝：6 个拒绝用例保留。
- 配置切换 busy/unknown fail closed：变更前两次冲突检查，mutation 与检查之间无 await。
- 模型登记 ≠ 驻留：`load_state="on_demand"` + 说明保留；断开时改为 `unknown`。
- 手工稿保护：人工稿与导出不随引擎或配置改动。
- 旧 Ollama 入口与受控按钮逻辑：保持不变，禁用原因可见。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'delayed_status or disconnected_connection or model_paths or locations or connection or status_separates'` | 0 | 定向用例通过 |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py` | 0 | 77 passed |
| `npm test` | 0 | 35 pass / 0 fail |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built（dist 已随源码更新） |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。
本包无失败；既有失败记录保留在旧日志中。CPU 传输 double 只证明接线与负例，**不自签体验 PASS**。

## 残余风险

1. **没有真实 DOM/服务证据**：页面上的实际观感、按钮的真实作用与「Comfy 已启动但仍显示未就绪」这一症状是否消除，
   仍需 root 在 0 模型成本下做真实 API/DOM 元数据闭环；本包只提供源码与纯函数/后端并发覆盖。
2. **组件级时序仍无 DOM 测试**：仓库无组件测试工具链，本包也未安装；revision 竞态以纯函数状态转移
   （`acceptStatus`）与后端真实并发用例覆盖，组件装配由类型检查与构建覆盖。
3. **目录登记仍是固定范围**：Settings 已配置根 + 用户明确给出的 `C:\ComfyUI-aki-v2\ComfyUI`；不递归扫描。
4. **权重驻留仍未知**：Comfy 无按模型查询驻留的接口；断开不卸载共享服务，所以断开后也只显示「未知」。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-27T13:05:11Z` 之后。
- 本包首个工具时钟读数：`2026-11-27T13:08:53Z`；收尾读数：`2026-11-27T13:15:58Z`。
- 实测活跃窗口约 **7 分钟**（首个读数 → 收尾读数）。

状态：**READY_FOR_REVIEW**（实现者不自签体验 PASS；root 随后做真实 API/DOM 元数据验证与同上下文差异复核）。

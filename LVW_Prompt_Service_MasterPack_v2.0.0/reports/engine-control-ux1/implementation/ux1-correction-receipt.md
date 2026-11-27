# UX1｜独立复核缺陷的集中 CPU 纠偏收据（UX1-M1..M4 + 端口 Minor）

基准：`d54860ac4ad7792a240baf4c6d33688229460f45`；依据：主树
`reports/engine-control-ux1/independent-review-01/{review.md,review.json}`（Fatal 0 / Major 4 / Minor 1，NO-GO）。
root 已独立核对 submit 与组件导航，接受这些缺陷为有效。
这是**同一包的一次集中源码纠偏**：未新建 Stage、未重置预算，原 `live-01` 对其已测空闲范围的 PASS 与本次独立 NO-GO 都被保留。
本包 **没有服务、浏览器、真实端点、GPU、推理、下载或安装**：未启动 API/Comfy/Ollama/浏览器，未读真实端点，
未加载权重，未安装任何东西；会话级变更与共享服务安全性不变。

## 五处修正

### UX1-M1 · 断开连接后仍可创建预览

- 后端 `EnginePreviewService.submit()` 在**任何** Comfy 请求、预留、输入准备或提交之前检查连接是否启用：
  断开时抛 `CONNECTION_DISABLED`（409）。`_preflight()` 再做一次同样的守卫（纵深防御）。
- 前端不再依赖 status 来表达禁用：`POST /api/v1/engine-previews` 自身 fail closed。
- 证据：`test_a_disconnected_connection_refuses_the_preview_creation_before_any_request`
  ——用**任何调用都会抛错的传输 double**：断开后的公开创建返回 409 `CONNECTION_DISABLED`，
  **零次调用**离开进程（`comfy.calls == []`）；随后重新启用**不留预留泄漏**
  （`busy() is False` 且 `_admission is None`）。无真实推理。

### UX1-M2 · 切换引擎丢弃活跃预览与其取消/读取状态

- `EnginePreview` 现在**始终挂载**，切换引擎时只是**隐藏**（`.engine-preview-host.hidden`），
  因此未采纳的展示结果、编辑与被接受的 id 都被保留，GET 循环与取消控制不中断。
- 切换被**守卫**：任一引擎有进行中的工作、未知保留准入或服务操作时，切换被拒绝并给出**可见原因**
  （`engine-switch-note`）；**点击处理函数与按钮都遵守同一守卫**（按钮 `disabled` + `title`）。
  守卫来源：`previewBusy`/`previewLocked`（Comfy 侧）、`busy`（Ollama 分析侧）、`runtimeAction`（服务操作）。
- 被接受的请求继续被跟踪直到结算或取消；父层 `previewBusy` 由组件持续上报，不会残留旧值。
- 人工稿路径不变。

### UX1-M3 · 重新连接/断开可套用从未确认的根

- 页面保存**已确认的连接元组** `confirmed`，并且它**只前进**：`rememberCurrent` 用 revision 拒绝更旧的回答，
  即使展示状态已被围栏，已确认元组也不会被回退。
- **只有「应用路径与连接」套用表单输入**。重新连接与断开使用**已确认元组**；
  若**没有已确认的根**，两者**拒绝执行**并提示「请先用『应用路径与连接』确认一次」，
  **绝不**回退到未保存的 `rootId`。
- locations 初始 `current.root_id` 为 null 的情形因此不会产生任何配置变更。

### UX1-M4 · 登记就绪与实际可用性不一致

- 后端：`path_state="configured"` 现在要求**选定的根与其 input 目录真实存在且不是链接**，
  仅有目录记录不算；根已选但 input 缺失 → `path_state="missing"`、`available=false`、
  reason `COMFY_ROOT_UNAVAILABLE`，公开创建同样 503（fail closed）。
- 后端新增 `effective_readiness[kind]`：**该类型的节点齐备 + 模型已登记 + 路径可用 + 队列可确认空闲 + 无未知准入**。
- 前端新增纯函数 `comfyRunReadiness(status, kind)`：**Run 按钮与顶栏文案使用同一套有效判据**，
  不再只按节点判断；缺路径/缺模型/队列未知/禁用/该类型节点不齐 → 不可运行并给出原因。
  按**当前选择的媒体类型**判定，不因另一种类型不可用而阻塞（不引入对第二个未用媒体类型的依赖）。
- 服务在线与路径有效继续分开显示。

### UX1-m1 · 畸形/越界端口绕过拒绝信封

- `validate_loopback_endpoint` 捕获 `urlsplit(...).port` 的 `ValueError` → 稳定 `INVALID_REQUEST` / 422，
  不再是 500。继承的 origin/loopback 安全规则不变。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'disconnected_connection or missing_directory or malformed_port or selected_root'` | 0 | 定向用例通过 |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py` | 0 | 81 passed |
| `npm test` | 0 | 36 pass / 0 fail |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built（dist 随源码更新） |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。
本包无失败；旧失败与旧 PASS 记录保留在旧日志与旧报告中。CPU 传输 double 只证明接线与负例，**不自签体验 PASS**。

## 残余风险

1. **没有真实 DOM/服务证据**：组件级时序（隐藏式挂载、切换守卫、可见原因）仍无 DOM 测试——
   仓库无组件测试工具链，本包也未安装；因此覆盖落在后端公开入口的真实并发/负例与前端纯函数
   （`comfyRunReadiness`、`acceptStatus`），页面的实际观感需 root 的一次有界零模型 DOM 验证。
2. **已确认元组仍是单页面的**：多标签页各自持有一份；跨标签的一致性需要服务端确认的 revision 来对齐，
   本包用单调 revision 规则防止**本页面内**的回退，跨标签仍以服务端为准。
3. **目录登记范围不变**：Settings 已配置根 + 用户明确给出的 `C:\ComfyUI-aki-v2\ComfyUI`；不递归扫描。
4. **权重驻留仍未知**：Comfy 无按模型查询驻留的接口；断开不卸载共享服务。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-27T13:18:25Z` 之后；本包首个工具时钟读数 `2026-11-27T14:49:59Z`，
  收尾读数 `2026-11-27T14:53:26Z` → 实测活跃窗口约 **3 分 27 秒**。

状态：**READY_FOR_REVIEW**（实现者不自签体验 PASS；root 随后做一次有界零模型 DOM 验证与同上下文复核）。

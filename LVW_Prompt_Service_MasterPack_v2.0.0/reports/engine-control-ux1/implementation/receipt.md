# WP-WF-ENGINE-CONTROL-UX1｜引擎/路径选择与真实状态（实现收据）

基准：`f0b60f627e36288c1c14fff0916636ad6c9829a1`（WF-MVP-01 纠偏07 候选）。
范围：本包是用户追加的**控制面板体验修正**，不恢复旧 R1 主干，不重置旧 8 小时或母运行账本，
不改旧 runtime/native_runtime/provider 核心、SQL、strict Job、Stage 门禁、旧报告、Comfy 安装或个人技能。
**GPU/模型/API/服务/浏览器/下载全部 0**：未启动 API/Comfy/Ollama/浏览器，未读真实端点，未加载权重，未下载。

## 根因

`App.tsx` 的 `engine` 初始永远是 `ollama`，顶栏文案与控制面板永远读 Ollama 状态；选择 Comfy 后
`resourceLocked` 整体禁用旧按钮并停止状态探测。于是用户看到的是**错误引擎**的状态
（“模型未就绪，可人工编辑”），与真实已启动的 Comfy 脱节。

## 交付行为

1. **右上角唯一的引擎选择**（`data-testid="engine-comfy"` / `engine-ollama`）：同一个 App 选择状态驱动顶栏、
   控制面板与左侧分析入口；原左侧引擎按钮已删除，不再有两份选择。初始读取服务端建议
   （`GET /api/v1/engine-previews/locations` 的 `recommended_engine`：已配置根或已知安装目录存在则推荐 Comfy，
   否则 Ollama）。**用户手动选择后，任何异步探测都夺不回选择**（`resolveEngine(current, chosen, recommended)` +
   `engineChosen` 引用）。
2. **Comfy 面板**：本机目录选择（来自服务端的 `locations`，按 `root_id` 提交）、loopback 连接地址输入、
   固定完整 9B 权重文件名与其相对位置（`models/…`，并显示该文件是否真的在选定根下）。
   登记范围**只有** Settings 已配置的根与用户明确给出的 `C:\ComfyUI-aki-v2\ComfyUI`
   （Windows/WSL 规范化后去重），**不递归扫描、不猜测其他用户目录**，浏览器也不能提交任意绝对路径/模型/工作流。
   面板明确写着：目录与连接设置**仅在本次 LVW 服务会话内有效**，重启不保留、不写永久配置。
3. **四个有实际作用的 Comfy 按钮**：`检查连接`（重新读一次状态并说明结果）、`应用路径与连接`（提交当前表单值）、
   `重新连接`（按服务端当前配置重新连上）、`断开本项目连接`（只断开本项目，**不停止共享的 Comfy**）。
   不显示无效的 Ollama 启停按钮；不调用全局 interrupt/free/terminate。
   Ollama 面板保留原有受控的启动/重置/关闭/清理，并给出**可见的禁用原因**
   （`data-testid="ollama-blocked-reason"`：检查中、分析中、被预览占用、或服务非 LVW 启动所以启停不适用）。
   无论服务如何，人工稿编辑与导出始终可用。
4. **状态分离**：`service_state`（online/offline/disabled/unknown）、`nodes_state`、`model_state`、
   `queue_busy`、`load_state` 与 `execution/cleanup` 各自独立。顶栏文案按当前引擎给出准确说法
   （`comfyEngineStatusText`）：可分析时为「Comfy可分析（按需加载）」，队列忙、目录缺失、节点缺失、
   模型未登记各自说明；**不会因为 Ollama 离线就显示全局「模型未就绪」**。
   Comfy 没有按指定模型查询显存驻留的接口，因此显示 `load_state="on_demand"` 与说明「驻留未知／按需加载」，
   不把显存占用或旧成功记录当成当前已加载；Ollama 仍沿用 `/api/ps` 的真实 loaded 状态，读取失败不当已卸载。
   正常轮询 Comfy 状态不加载模型、不启动 Ollama。**App 集中拥有 Comfy 状态**并把它作为 prop 传给预览组件，
   顶栏与组件不再各自轮询；父级 busy/锁随最新状态更新。
5. **兼容 overlay**（旧合同与旧入口不变）：
   - `GET /api/v1/engine-previews/locations` → envelope 内 `locations:[{id,label,root,available}]`、
     `current:{root_id,endpoint,enabled,revision}`、`recommended_engine`。
   - `POST /api/v1/engine-previews/connection` → strict body `{root_id, endpoint, enabled}`，
     沿 `require_runtime_control` 与既有 Host/Origin，返回 `current` + 即时 `status`。
   - endpoint 只接受**无凭据/查询/fragment/basepath 的 literal HTTP loopback**（与既有 `ComfyClient` 同一规则，
     并额外拒绝 password）；不跟 redirect、不读环境 proxy。
   - 变更只改**本次会话内** `EnginePreviewService` 的有效配置与 client，**不改** Ollama provider、全局 Settings
     或永久配置；有 active 预览、未知保留准入、旧分析/controller/lease 时拒绝（409 RESOURCE_BUSY），
     且**最终 mutation 前再检查一次**；切换没有 await，revision 单调递增，晚到的旧配置状态不会覆盖新配置结果。
   - status 新增兼容字段（service/nodes/model/load/path state 与来源），旧字段与旧入口保留；
     断开时 `CONNECTION_DISABLED`；**目录缺失仍能单独反映服务是否在线**（缺路径不再被误报成服务没启动）。

## 变更文件

- 后端：`lvw/backend/app/engine_preview.py`（连接对象、locations/推荐引擎、会话内配置切换、分离状态、loopback 规则）、
  `lvw/backend/app/main.py`（两个新入口）、`lvw/backend/app/config.py`（根目录以字符串保存，Windows/WSL 归一在解析处做）。
- 前端：`lvw/frontend/src/App.tsx`（右上角引擎选择、集中状态、引擎专属面板、Ollama 可见禁用原因）、
  `EnginePreview.tsx`（改为接收页面持有的状态，不再自行轮询）、`enginePreview.ts`（`resolveEngine`、
  `comfyEngineStatusText`）、`api.ts`（locations/connection）、`types.ts`、`styles.css`、dist 产物。
- 测试：`lvw/tests/test_engine_preview.py`、`lvw/frontend/src/enginePreview.test.ts`。
- 本收据与原始日志：`reports/engine-control-ux1/implementation/`。

## CPU 自检（原始输出见同目录日志）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'locations or connection or status_separates'` | 0 | 定向用例通过 |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py` | 0 | 74 passed |
| `npm test` | 0 | 33 pass / 0 fail |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built（dist 随源码提交） |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。
CPU 传输 double 只证明接线与负例，**不自签体验 PASS**。

## 必须覆盖项的落点

| 义务 | 落点 |
| --- | --- |
| 默认 Comfy 与明确手选不被抢回 | `resolveEngine`（前端测试「a manual engine choice is never taken back」） |
| 状态不串引擎 | `comfyEngineStatusText` 的逐状态用例；顶栏与面板都读同一份 `comfyStatus`；Ollama 轮询只在 Ollama 引擎下进行 |
| 不同路径/断开/重新连接有准确结果 | 后端 `test_a_connection_change_is_applied_for_this_session_only`、`test_a_disconnected_connection_is_reported_as_disabled`；前端 `检查连接`/`应用路径与连接`/`重新连接`/`断开本项目连接` 四个按钮 |
| 错误 root_id 与非法 URL 拒绝 | `test_the_connection_refuses_an_unknown_root_and_an_illegal_endpoint`（6 个拒绝用例） |
| 配置切换 busy/unknown fail closed | `test_a_connection_change_is_refused_while_a_preview_is_outstanding`；变更前两次冲突检查，mutation 与检查之间无 await |
| 模型登记 ≠ 驻留 | `test_the_status_separates_the_service_the_model_and_the_residency`（`load_state="on_demand"` + 说明） |
| 手工稿保护 | 人工稿区域与导出从未被引擎或配置改动；预览组件仍按 epoch/来源分离展示记录 |
| 旧 Ollama 入口与受控按钮逻辑 | Ollama 面板的启动/重置/关闭/清理与其原有 ownership 条件保持不变，并新增可见禁用原因 |

## 残余风险

1. **没有真实 DOM/服务证据**：本包不启动任何服务或浏览器，页面的实际观感、按钮的真实作用与
   「Comfy 已启动但仍显示未就绪」这一用户症状是否消除，**尚未在真实页面验证**，需 root 在 0 模型成本下做
   实际 DOM/元数据闭环。
2. **目录登记是固定范围**：只有 Settings 已配置根与 `C:\ComfyUI-aki-v2\ComfyUI`；其它本机目录当前不在登记范围，
   需要用户确认后再扩（不递归扫描、不猜测）。
3. **「连接」不等于「模型驻留」**：Comfy 无按模型查询驻留的接口，页面只能显示「驻留未知／按需加载」；
   这不通过安装插件、改 Comfy 源码或发起无输入的假装载推理来「解决」。
4. **会话级配置**：断开/应用只影响本次 LVW 服务进程，重启后回到 Settings 配置；面板已如实说明。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-27T09:45:12Z` 之后，本包首个工具时钟读数 `2026-11-27T12:58:52Z`，
  收尾读数 `2026-11-27T13:02:42Z` → 实测活跃窗口约 **3 分 50 秒**（首个读数 → 收尾读数）。

状态：**READY_FOR_REVIEW**（实现者不自签体验 PASS；既有 WF-MVP-01 的通过/失败记录未改写）。

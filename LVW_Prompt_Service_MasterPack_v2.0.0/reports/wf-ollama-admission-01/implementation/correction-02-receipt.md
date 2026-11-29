# WF-OLLAMA-ADMISSION-01 · 公开恢复死路修复（correction-02 · 收据）

被纠的候选：`8605b171dbee5051815e7a1733125ee3c85c605c`（correction-01，未合入）。
现场 GET-only 证据不变（未启动模型或服务）。
本包是**一次**集中实现：把「公开的恢复死路」修掉，**不**把文案候选当作恢复。

## 1. 事实更正（不回写旧失败、不伪造增量口径）

1. 上一份 correction-01 收据写「按要求**没有**重跑 190 与 72 的全矩阵证据」，
   而**实际执行的命令就是那一组定向用例**（`backend-tests.log` 记的是 **191 passed** 的真实套件执行，
   不是 190）。原始日志**保留**，此处补充事实更正：本轮跑的是**同一组选择**加新增用例
   （本轮 **195 passed**），**没有**跑完整的 634 套件。
2. 上一份收据写「读取失败时详情显示未知」——**不成立**：读取失败时
   `applyRuntimeObservation` 保留上次成功的 runtime，而详情直接用了那个 runtime，
   可能显示旧的 `true` 与旧的「未阻断」。本包已修（见 3.4）。

## 2. 修复：公开的协调入口（复用既有 stop，不新增 API、不新造协议）

### 2.1 后端 `runtime.py`

- `OllamaRuntime.stop()` → `_stop_owned()` → `_stop_native()` 是**既有**的受控入口，
  本包**没有**新增 API、**没有**新增 Harness、**没有**改 `resource_cleanup` 的 GPU 阈值或公式。
- `_stop_native()` 现在区分两种情形：
  - **原包装进程仍活着** → 停止请求仍**只**经原控制管道的那一条 nonce（行为不变）；
  - **原包装进程已经退出** → **不向死管道写任何东西**（旧代码会写，真实环境里写死管道会失败，
    假件却会接受——那正是「假件绿灯」的陷阱）。此时所有者只**等待自己已拥有的那个进程**
    （已退出则立即返回），终态仍由**原有**的证据判定：协议无错 + reader 排空 +
    同身份的 Job-empty 终态帧 + 磁盘记录一致 + 原包装进程已退出。
- `status()` 的动作：自有原生代被保留但包装进程已退出时，**`can_stop` 为真**——
  这不是新分析、不是释放，只是让 UI 能到达**既有**的协调入口；
  lease / 清理 pending 的保护**不变**（`_control_blocked()` 时仍拒绝）。
- **外部 Ollama（没有本产品的原生代）仍然没有 stop 入口**（`RUNTIME_NOT_OWNED`）✓。
- GET **仍然只是观察**：不清 `_native`、不清 lease、不清 pending ✓。

### 2.2 前端

- 停止按钮在该状态下显示「**核对并停止服务**」，普通情形仍是「关闭」；
  阻断原因里写明「本轮服务仍被本工作台持有但终态未核对，可用『核对并停止服务』让原所有者核对并结清」。
- **没有**新增按钮、**没有**一键跳过保护的入口。

## 3. 其余合同项

1. **控制仍只经原对象/原管道/原 nonce 与 PID/birth 身份** ✓；不按端口接管、不 kill 外部或未知进程、
   不因 API 不可达而假释放 ✓。
2. **证据不齐继续保留拒绝**：未知 EOF、协议错误、身份不匹配、缺 Job-empty → 同一入口**明确失败**
   （`RESOURCE_RELEASE_PENDING`），原代与 lease 不清，新分析仍被阻止 ✓。
3. **资源清理按钮仍诚实报告自己的结果**，不宣称 GPU 释放已被测量 ✓（未改它）。
4. **读取失败时详情不再声称「已登记/未阻断」**：新增 `failed` 参数，
   显示「未知（上次成功状态）」；旧响应缺字段仍是「未知」✓。
5. 人工稿保留 ✓；旧 Comfy/Ollama 公开接口未破坏 ✓；「最多四帧逐帧外观」的分析合同未改 ✓。

## 4. 定向验证（只跑受影响的）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_runtime.py lvw/tests/test_api.py lvw/tests/test_provider.py lvw/tests/test_contract.py lvw/tests/test_unified_video.py lvw/tests/test_engine_preview.py lvw/tests/test_comfy_runtime.py --tb=line` | **0** | 195 passed（`backend-tests.log`，真实套件执行） |
| `npm test` | **0** | 77 passed / 0 failed（`frontend-tests.log`） |
| `npm run typecheck` | **0** | 无错误（`frontend-typecheck.log`） |
| `npm run build` | **0** | built，`dist` 已更新（`frontend-build.log`） |

新增/改动的定向用例（`lvw/tests/test_runtime.py`、`src/enginePreview.test.ts`）：

- **已退出且完整终态可证** → 公开状态有受控协调动作（`can_stop=true`）→
  公开控制入口（`POST /api/v1/runtime/ollama/stop`）由**原所有者**协调 → 原代结清 →
  **新分析准入可恢复**（`native_admission()["admitted"]` 为真）；并且证明 **GET 没有清状态**
  （读完之后 `runtime._native` 仍是原来那一代），死管道上**没有**任何写入。
- **未知 EOF / 缺 Job-empty** → 同一入口**明确失败** `RESOURCE_RELEASE_PENDING`，
  原代与 custody 不清，新分析仍被阻止 ✓。
- **外部服务**没有 stop 接管（`RUNTIME_NOT_OWNED`）✓。
- 读取失败时真实 App 详情**不能**称新鲜已开放 ✓（前端用例）。

零真实服务、浏览器、模型、GPU、下载、外部请求。

## 5. 未解决的分支与限制（如实列出，不静默假清理）

1. **lease / 清理 pending 确实缺恢复证据的分支**：`_control_blocked()` 为真时，
   停止入口仍拒绝（`RESOURCE_RELEASE_PENDING`），协调**没有**绕过它。
   这些分支的恢复依赖 `resource_cleanup` 的既有流程；本包**没有**为其新增旁路，
   **也没有**证明它们在现场一定可解。
2. **现场真实原因仍未知**：GET-only 证据不含新字段；页面的具体原因需要现场一次「检查环境」。
3. **真实恢复与视频解析尚须后续有界验证**：本包只有假件与脚本级证据，**不签**现场恢复。
4. 完整协议、EOF/reader 排空、同身份 Job-empty 与原包装进程退出**缺任一项**继续拒绝 ✓。

## 6. 变更文件

- `lvw/backend/app/runtime.py`：`_stop_native()` 不再向死管道写；`status()` 的 `can_stop`
  在「保留的代 + 包装进程已退出」时为真。
- `lvw/frontend/src/enginePreview.ts`：详情在读取失败时显示「未知（上次成功状态）」。
- `lvw/frontend/src/App.tsx`：「核对并停止服务」的名称与阻断原因。
- `lvw/tests/test_runtime.py`、`lvw/frontend/src/enginePreview.test.ts`：定向用例。
- `lvw/frontend/dist/*`：重建产物。
- `reports/wf-ollama-admission-01/implementation/`：本收据、事实更正与原始日志。

## 7. 累计活跃分钟

本故障累计：45（原包估计）+ 30（第一次实现）+ 25（correction-01）= **100 分钟**，
加上本包约 **28 分钟** → 累计约 **128 分钟**，**超过** Codex 一次性修订后的 90 分钟累计上限。
按指示：达到修订上限后**只交集中缺口**，**不再追加修复包**。
本包即该上限内的最后一个实现；剩余缺口见第 5 节。
预算**未重置**，**没有** 429，**没有**审批拒绝，**没有**新的模型运行额度。

状态：**READY_FOR_REVIEW**。不签 Stage、不签人工验收、**不签**现场已恢复。

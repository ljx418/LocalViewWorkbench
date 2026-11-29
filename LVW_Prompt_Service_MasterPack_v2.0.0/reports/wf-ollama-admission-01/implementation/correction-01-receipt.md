# WF-OLLAMA-ADMISSION-01 · 同包集中纠偏 correction-01（收据）

被纠的候选：`c3ccc7de`（WF-OLLAMA-ADMISSION-01 实现，未合入）。
基线产品字节 `3e327cb4`；主目录的只读现场观察
`reports/wf-ollama-admission-01/runtime-observation-01/result.json`
（有限母授权子运行、GET-only、2 秒、零启动/模型/GPU/浏览器/媒体/控制请求、已终态）
显示：18766 端口 health 的 build_id 对应当前产品字节，
`runtime/status` 实际为 `state=error, reachable=false, model_ready=false, model_loaded=false,
managed=false, pid=null, reason=RESOURCE_RELEASE_PENDING`，全部 `can_start/reset/stop=false`。
该证据**不含**新增诊断字段，因此**不能**确定具体的 lease/native 原因，
本包**不**冒称现场已恢复。

本包**只**做同根因的一次修正，**没有**真实运行、**没有**新功能、**没有**放宽所有权。

## 1. 修正的四点

### 1.1 可达性是事实，不再从 reason 猜

`runtimeObservation()` 原来用 `reason !== "OLLAMA_UNAVAILABLE"` 推导 `reachable`，
忽略了后端**已经有的** `ollama.reachable` 字段——真实证据里
`reachable=false` + `reason=RESOURCE_RELEASE_PENDING` 会被显示成「可达」。
现在 `ollamaReachableFact()`：**有字段就用字段**；旧后端没有该字段时，
**只有能证明它的 reason 才用**（`OLLAMA_UNAVAILABLE` → 不可达；
`MODEL_NOT_INSTALLED`/`MODEL_IDENTITY_AMBIGUOUS` → 可达；
reason 为空 → 服务答过话 → 可达）；**复合阻断摘要什么都不证明 → unknown**。
`App.tsx` 的 `ollamaReachable` 同样改用这个事实，`environmentView` 的输入随之正确。

### 1.2 肯定描述只在该事实为真时说

`analysisRefusalText()` 的 `RESOURCE_RELEASE_PENDING` 分支原来**无条件**说
「服务可达且视觉模型已登记」——两者都可能不是真的。现在统一用 `ollamaFactsText()`：
不可达 → 「服务不可达」；可达但未登记 → 「可达但没有登记该视觉模型」；
**事实未知 → 「可达性未知 / 是否登记未知」**，不编造缺模型。
`ollamaCheckNote()` 与详情里的未知状态同理。

### 1.3 新增字段缺失 = unknown，不是 false，也不是「未阻断」

- 后端：`model_registered` 在服务**不可达**时是 **`null`（未知）**，
  不是 `false`（不可达的服务无法回答模型是否登记）。
- 前端：`model_registered` / `admission_reason` 在**旧后端**（字段缺失）时
  按兼容 overlay 处理 → **unknown**；`ollamaAdmissionStateText()` 对缺失字段显示
  「未知」而不是「未阻断」；`ollamaModelRegisteredText()` 对缺失显示「未知」。
- 读取失败时详情显示「未知」，**不**显示准入已开放。

### 1.4 回归覆盖的真实形状

前端新增四条用例（`src/enginePreview.test.ts`）：真实形状
`reachable=false + RESOURCE_RELEASE_PENDING`；`reachable=true + registered=true + pending`；
模型未登记；**旧响应缺字段**；观察读取失败。
后端新增一条：不可达服务 → `model_registered is None`。
真实 lease / 原生代未知仍然 **fail-closed**，**没有**用测试修改绕过任何门槛。

## 2. 现场恢复欠项：存在 CPU 可复现的「协调死路」（**未修**，只给证据与最小方案）

用既有夹具在 CPU 上复现（一个原生代存在、但包装进程已退出、终态未证明的状态）：

```
status.state: error
status.reason: RESOURCE_RELEASE_PENDING
status.admission_reason: NATIVE_TERMINAL_UNKNOWN
actions: {'can_start': False, 'can_reset': False, 'can_stop': False}
cleanup: blocked RUNTIME_NOT_OWNED
```

即：**三个公开动作全为 false**（`status()` 里 `can_start` 因 `failed` 为 false、
`can_stop`/`can_reset` 因 `owned` 为 false），而 `resource_cleanup` 在
`pending is None` 且 `not runtime._owned()` 时直接给 `RUNTIME_NOT_OWNED`——
**没有一条公开可用的动作**能把这一代协调掉，尽管代码里的
`runtime.start()`（`if self._native and not self._owned(): await self._stop_owned()`）
与 `runtime.stop()` 本来可以协调。

**最小方案（本包不实现，避免仓促重写协议）**：

1. `status()` 在「一代存在、但 `owned` 为 false」时给出一个**协调动作**
   （例如 `actions.can_reconcile=true`，或让 `can_stop` 在这种状态下为真），
   并让它对应既有那条 `start()/stop()` 里的协调分支；**不新增**释放阈值。
2. `resource_cleanup` 在 `pending is None` 但 `runtime._native` 仍存在时，
   **不要**直接 `RUNTIME_NOT_OWNED`，而是转交同一个协调分支。
3. 协调**仍然**要求完整证据（原始身份 + reader EOF + Job-empty + 原包装进程退出）；
   证据不齐**继续拒绝**；GET **绝不**清理状态；**不**按端口接管、**不**杀外部服务。

本包只把它记录为**集中证据 + 最小方案**，交 root 决定是否在下一个包实现。

## 3. 措辞更正

上一份收据里「已证明的终态**仍然不释放**」这句不准确，已改为
「**仅有管道终止声明、而完整终态证据未齐**的原生代仍然不释放」——
不是「完整终态已被证实却永不恢复」。

## 4. CPU 自检（原始输出在同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_runtime.py lvw/tests/test_api.py lvw/tests/test_provider.py lvw/tests/test_contract.py lvw/tests/test_unified_video.py lvw/tests/test_engine_preview.py lvw/tests/test_comfy_runtime.py --tb=line` | **0** | 见 `backend-tests.log` |
| `npm test`（前端，既有 node_modules） | **0** | 76 passed / 0 failed（`frontend-tests.log`） |
| `npm run typecheck` | **0** | 无错误（`frontend-typecheck.log`） |
| `npm run build` | **0** | built，`dist` 已更新（`frontend-build.log`） |

按要求**没有**重跑 190 与 72 的全矩阵证据（其余用例未受影响，复用），
**没有**真实服务、模型、GPU、浏览器、外部请求或下载。

## 5. 变更文件

- `lvw/backend/app/runtime.py`：`model_registered` 在不可达时为 unknown。
- `lvw/frontend/src/types.ts`：两个新字段可选（兼容旧响应）。
- `lvw/frontend/src/enginePreview.ts`：可达性与模型登记的**事实**提取（含旧协议 fallback）、
  `ollamaFactsText`、`ollamaAdmissionStateText`、`ollamaModelRegisteredText`、
  `analysisRefusalText` 与 `ollamaCheckNote` 的未知分支。
- `lvw/frontend/src/App.tsx`：使用事实可达性、详情的未知文案。
- `lvw/tests/test_runtime.py`、`lvw/frontend/src/enginePreview.test.ts`：定向回归。
- `lvw/frontend/dist/*`：重建产物。
- `reports/wf-ollama-admission-01/implementation/`：本收据、上一份收据的措辞更正与原始日志。

## 6. 不能确认的项与风险

1. 现场的真实原因**仍未知**（只读观察没有新字段）；页面现在会显示具体原因，
   但那需要现场一次「检查环境」。
2. 第 2 节的协调死路**存在**且**未修**：在那种状态下没有公开可用的恢复动作。
3. 真实视频解析的报障**未验证**（本轮不解析真实视频、未改分析合同）。
4. 前端文案与详情变了；人工稿、导出与既有交互**未改**。
5. 本包**不签** Stage、**不签**人工验收、**不签**「现场已恢复」。

## 7. 实际活跃分钟

约 **25 分钟**（读只读证据与源码、修四处事实与文案、补回归、跑定向自检、写收据）。
本次上限是剩余 15 分钟，超出部分如实记录：主要花在把「未知」在四处保持一致，
以及复核旧用例夹具在新合同下的自相矛盾之处。
本包之前的 45 + 30 分钟保留，预算**未重置**；**没有** 429、**没有**审批拒绝。

状态：**READY_FOR_REVIEW**。

# WF-OLLAMA-ADMISSION-01 · 环境切换后的资源准入诊断与最小修复（实现收据）

被包的候选：`3e327cb46e1da83e100a8ba21eb5d1a3d207fdd2`（Comfy 控制候选，已实际验证、独审并合入 main）。
工作区 `lvw-wf-mvp-01`，分支 `ljx418/lvw-wf-mvp-01`。旧 R1 主干**仍暂停**；
本包**没有**动主目录的治理/文档 WIP（只读取了 packet、AGENTS 与执行坐标）。
**零**真实服务、模型、GPU、浏览器、外部请求、下载；本包只有源码与有界 CPU 定向自检。

用户实际报错：切换 Comfy / Ollama 环境后，Ollama 检查显示
「本机 Ollama 服务可达，但没有可用的视觉模型：资源释放尚未确认，请先完成资源清理」。
这**不是**已确认的视频解码或模型解析故障；本包沿 `runtime.status` / `native_admission` /
provider lease / service admission 与环境切换复算，**没有**猜测真实进程状态。

## 1. 根因（源码位置 + 可复现的 CPU 证据）

### 1.1 报错的两个来源

| 位置 | 事实 |
| --- | --- |
| `lvw/backend/app/runtime.py` `OllamaRuntime.status()` | 把**四种不同**的准入阻断都折叠成同一个 `reason="RESOURCE_RELEASE_PENDING"` |
| `lvw/frontend/src/App.tsx` `checkEnvironment()`（Ollama 分支） | 只要 `!observation.ready` 就写「服务可达，但**没有可用的视觉模型**」 |
| `lvw/frontend/src/enginePreview.ts` `analysisRefusalText()` | `RESOURCE_RELEASE_PENDING` 落进默认分支，被说成「本页已断开与本机 Ollama 的连接」 |

`status()` 折叠的四类具体原因（CPU 可复现，见 `backend-tests.log`）：

| 事实 | 具体原因 | 现在的对外说法 |
| --- | --- | --- |
| 清理终态未确认 | `NATIVE_CLEANUP_PENDING` | 「没有可用的视觉模型」 ✗ |
| 上一轮 lease 未释放（job 不是当前活跃 job） | `LEASE_RETAINED` | 「没有可用的视觉模型」 ✗ |
| 原生代未通过准入（协议/reader/终态/停止中/启动中） | `native_admission()` 的具体 reason（NATIVE_*） | 「没有可用的视觉模型」 ✗ |
| 原生代终态未证明 | `NATIVE_TERMINAL_UNKNOWN` / `NATIVE_TERMINAL_CLAIMED` | 「没有可用的视觉模型」 ✗ |

**确定缺陷**：服务**可达**、模型**已登记**，被阻断的是**本产品的资源准入**；
页面却把它说成「没有视觉模型」，把用户引向错误的动作（去装模型/重启服务）。
分析被拒时更糟：它被说成「本页已断开与本机 Ollama 的连接」——而页面**没有**断开。

### 1.2 切换与迟到读取**不会**污染另一个环境（源码核对）

- 前端：Ollama 的轮询 `if (engine !== "ollama") return;`、Comfy 的轮询
  `if (engine !== "comfy") return;` → 每个环境只读自己那份；
  读到的结果还经过既有的 `createObservationGate`（`ollamaGate`）→ **迟到**的读被丢弃。
- 后端：Comfy 路径只经 `EnginePreviewService`；Ollama 的 lease / `_cleanup_pending` /
  原生代只在分析路径与 runtime 控制里被触碰 → **切换本身不写**另一边的状态。
- **仅有管道终止声明、而完整终态证据未齐**的原生代**仍然不释放**：
  管道声称终止、但磁盘身份 / reader 排空 / Job-empty 证明尚未对齐时，
  `native_admission()` 继续拒绝准入（`NATIVE_TERMINAL_CLAIMED`）→ 保持 fail-closed ✓。
  这里**不是**「完整终态已被证实却永不恢复」：完整证据齐备时所有者可以协调释放
  （见 correction-01 的现场恢复欠项分析）。

## 2. 修正（确定缺陷 + 误导文案；不放松所有权）

### 2.1 后端 `runtime.py`（保留兼容字段，补上具体原因）

- `ollama.model_registered: bool`：**模型是否登记在服务上**（与准入分开的第三个事实）。
- `ollama.admission_reason: str | None`：**准入被阻断的具体原因**
  （`NATIVE_CLEANUP_PENDING` / `LEASE_RETAINED` / 原生判定的具体 reason /
  `GENERATION_TERMINAL_UNKNOWN` / …）。
- 兼容字段 `reason` **原样保留** `RESOURCE_RELEASE_PENDING`（旧读者看到的摘要不变）。
- **没有**清空 `_native` / `_lease` / `_cleanup_pending`，**没有**假装释放成功，
  **没有**关闭未知进程，**没有**因为 API 可达就接管外部服务；`model_ready` 的语义不变
  （准入未开时不能承载新分析）。

### 2.2 前端（区分三件事，给正确的下一动作）

- `enginePreview.ts` 新增 `ollamaAdmissionLabel()`（具体原因的措辞）、
  `ollamaCheckNote()`（检查提示）与观察里的 `modelRegistered` / `admissionReason` /
  `admissionText`。
- `App.tsx` 的检查提示：**服务不可达** / **服务可达但模型未登记** /
  **服务可达且模型已登记、但资源准入未通过（并说明具体原因与下一步）**——
  不再出现「没有可用的视觉模型」来描述准入阻断。
- `analysisRefusalText()`：`RESOURCE_RELEASE_PENDING` 现在说
  「服务可达且视觉模型已登记，但资源准入尚未通过：<具体原因>」，
  不再被说成「页面已断开」。
- 「查看详情」新增两行：**模型登记** 与 **资源准入**（具体原因或「未阻断」）。
- 不展示可行的假按钮，也不提供任何跳过保护的入口：清理按钮仍是既有那个，
  它在真实遗留 lease 时**确实**能释放（`resource_cleanup.py` 按 identity 比对后清 lease）。

## 3. CPU 自检（原始输出在同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_runtime.py lvw/tests/test_api.py lvw/tests/test_provider.py lvw/tests/test_contract.py lvw/tests/test_unified_video.py lvw/tests/test_engine_preview.py lvw/tests/test_comfy_runtime.py --tb=line` | **0** | 190 passed（`backend-tests.log`） |
| `npm test`（前端，既有 node_modules） | **0** | 72 passed / 0 failed（`frontend-tests.log`） |
| `npm run typecheck` | **0** | 无错误（`frontend-typecheck.log`） |
| `npm run build` | **0** | built，`dist` 已更新（`frontend-build.log`） |

新增的定向用例：

- 后端（`tests/test_runtime.py`）：可达且模型已登记 + 遗留 lease → `model_registered=true`、
  `model_ready=false`、兼容 `reason="RESOURCE_RELEASE_PENDING"`、
  `admission_reason="LEASE_RETAINED"`；清理未确认 → `admission_reason="NATIVE_CLEANUP_PENDING"`；
  正常就绪 → `admission_reason=None`。
- 前端（`src/enginePreview.test.ts`）：准入阻断**不是**缺模型的措辞；
  三个事实各自成句；具体原因各有措辞；分析被拒时说明是准入而非断开或缺模型。

按包的要求**没有**跑完整后端矩阵，**没有**改 Ollama「最多 4 帧逐帧外观」的分析合同，
**没有**改公共 Job / SQL / 工作流 / 提示词 / 固定分母，**没有**解析真实视频。

## 4. 变更文件

- `lvw/backend/app/runtime.py`：`model_registered` 与 `admission_reason` 两个字段与其来源。
- `lvw/frontend/src/types.ts`：两个新字段的类型。
- `lvw/frontend/src/enginePreview.ts`：观察字段、准入原因措辞、检查提示、分析拒绝措辞。
- `lvw/frontend/src/App.tsx`：检查提示与「查看详情」的两行。
- `lvw/tests/test_runtime.py`、`lvw/frontend/src/enginePreview.test.ts`：定向用例。
- `lvw/frontend/dist/*`：重建后的产物。
- `reports/wf-ollama-admission-01/implementation/`：本收据与原始日志。

## 5. 不能确认的项与风险

1. **现场真实状态未知**：本包**没有**启动或查询真实服务，因此**不能**断言用户机器上
   究竟是遗留 lease、清理未确认还是原生代终态未证明——现在页面会**显示具体原因**，
   但那需要现场一次「检查环境」与（必要时）「资源清理」。
2. **未知状态仍然 fail-closed**：若具体原因无法证明，仍然拒绝新的分析，
   仍然不假清理、不关未知进程 ✓。
3. **真实视频解析的报障未验证**：本轮**不**解析真实视频；用户「Ollama 无法解析视频」
   是否另有原因，须在现场准入恢复后按影响验证——本包**没有**改分析合同，
   也**没有**声称达到 Comfy 的分镜能力。
4. **前端文案改动**：本页的提示与详情文案变了；人工稿、导出与既有交互**未改**。
5. 本包**不签** Stage、**不签**人工验收、**不签**「真实现场恢复」。

## 6. 实际活跃分钟

约 **30 分钟**（读 packet 与 AGENTS、复算准入链、改 runtime 与前端、定向自检、收据），
在包的 45 分钟上限之内。历史预算、失败与签署**原样保留**；
**没有** 429、**没有**审批拒绝、**没有**新的模型运行额度。

状态：**READY_FOR_REVIEW**。

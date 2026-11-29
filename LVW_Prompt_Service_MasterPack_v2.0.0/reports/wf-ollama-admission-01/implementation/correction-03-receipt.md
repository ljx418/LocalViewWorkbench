# WF-OLLAMA-ADMISSION-01 · correction-03（三项收尾）

被纠候选 `c5ed88f4`（独审 NO-GO_SOURCE）。本包只修 M1/M2/M3 三项，零真实服务/GPU/模型/浏览器/网络/下载。
协议研究与 CPU 矩阵**复用**独审证据，未重做。

| 项 | 修正 | 证据 |
| --- | --- | --- |
| **M1** | `App.tsx` 的 `ollamaBlockedReason`：**先**判 `reconcileStop`（保留的原生代 + 包装进程已退出 → 可协调），**再**判真正的外部服务；按钮的禁用保护不变 | `frontend/src/App.tsx`；typecheck/build 退出 0 |
| **M2** | `runtime.stop()` 在没有原生代/包装进程时按**实际可达性**拒绝外部服务（`reason != OLLAMA_UNAVAILABLE` → `RUNTIME_NOT_OWNED`），**不再**按模型是否 ready 判断归属；真正不存在的服务仍保留幂等停止；对外部服务**不发送任何控制请求** | `tests/test_runtime.py::test_an_external_service_that_answers_is_never_stopped_by_this_owner` |
| **M3** | 只有**明确的** `MODEL_NOT_INSTALLED` 才把模型登记记为 false；`OLLAMA_INVALID_RESPONSE` 与 `MODEL_IDENTITY_AMBIGUOUS` 保持 **unknown** 并保留具体原因；前端 fallback 同步；新增「模型登记信息读取失败」的明确文案 | `tests/test_runtime.py::test_an_ambiguous_identity_leaves_the_model_fact_unknown`、`::test_a_failed_registry_read_leaves_the_model_fact_unknown` |

**没有**改 provider 行为、没有下载/推理、没有放宽身份或资源准入；治理、SQL、工作流、提示词与私有安装**未碰**。

## 自检（原始命令/退出码/日志见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_runtime.py --tb=line` | **0** | 16 passed（`correction-03-backend.log`） |
| `npm test` | **0** | 77 passed / 0 failed（`correction-03-frontend.log`） |
| `npm run typecheck` | **0** | 无错误（`correction-03-typecheck.log`） |
| `npm run build` | **0** | built，dist 已更新（`correction-03-build.log`） |

按指示**没有**重跑 195 / 77 的整套；只跑了能覆盖三项的定向节点与当前前端文件。

## 剩余（未在本包解决）

lease 与清理 pending 缺恢复证据的分支仍无协调旁路；现场真实原因仍未知；
真实恢复与视频解析尚须后续有界验证。本包**不签**现场恢复、Stage 或人工验收。

累计实际实现 **83 分钟**（30+25+28），本包约 **7 分钟**（修订上限内用尽）。
128 分钟的原报告与 root 的审计更正**保留**；预算未重置，无 429、无审批拒绝。

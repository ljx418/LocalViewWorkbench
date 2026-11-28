# WF-QUALITY-01｜集中预检纠偏收据（同一冻结范围）

基准：`9af44b7520f7f6ee7cf3ca4aaba5f9306cf08f92`（WF-QUALITY-01 候选，在 root 验证前为 **NOT_ACCEPTED**）。
root 已完成差异审查与**实际生产助手探针**，发现三处违反既有 F02/F03/F05 的具体问题。
本包是**一次纠偏合集**，没有新范围、新模型、新动作；旧 4 小时累计上限不重置（设计预留 1800 秒 + 实现约 9 分钟已计入，等待不计入）。

只改了既有冻结文件：`lvw/backend/app/engine_preview.py`、`lvw/frontend/src/enginePreview.ts`、
直接测试、构建产物（前端助手有改动）、本收据与原始日志。
**没有**改 App.tsx/runtime/provider/graph/SQL/contracts，**没有**写主树，
**没有**启动服务/浏览器/端点/GPU/模型/网络/下载/安装。

## 三处修正

### 1 · `fieldProvenance`：未知机器基线下的用户文本必须是人工修改

- **原行为**：`fieldProvenance('style','manually supplied style',undefined)` 返回 `unknown` ——
  一个**非空的用户文本**被说成未知，机器基线虽为 `unknown`，但 `original_value` 必须仍是 `null`。
- **修正后的判定**（`enginePreview.ts`）：
  - 当前值**非空**、机器基线未知/缺失 → `human_edit`，`original_value: null`；
  - 当前值**为空**（清空）、机器基线**已知** → `human_edit`（用户清空的是模型值），显示为「未知」，
    **不得暗示模型供出了空文本**；
  - 当前值**为空**、机器基线也未知 → `unknown`；
  - 当前值与基线**相同且非空** → `model_output_unverified`（`camera_move` 为 `model_estimate`）；
  - 当前值与基线**不同** → `human_edit`，并保留 `original_value`。
  空白只在**比较与显示**时归一，**有效文本不被改写**（逐字内容仍在导出里）。
  已知的编辑/还原标签保持不变。

### 2 · `collect_workflow_reports` 不再把非文本列表强转成字符串

- **原行为**：报告取自通用的 `node_text`，它会把 `outputs[5].text=[{'not':'text'}]` 变成 `"{'not': 'text'}"`、
  把 `[False]` 变成 `'False'`。
- **修正**：新增**只用于报告**的严格提取 `_report_text` + `_node_raw_text`：
  只接受**字符串**或**字符串列表**（列表按 Comfy 文本线协议用换行连接）；
  畸形/混合列表 → 该报告为 `null`（不可用），空/纯空白 → `null`；有效文本的内容与间距**逐字保留**。
  **没有**改动通用的 `node_text`、核心答案解析，也**没有**合成任何替代内容；
  「同一记录 / 成功且清理完成 / 取消不发布」的保护与回归保持。

### 3 · `_optional_number` 不再因无法转成有限浮点而崩溃

- **原行为**：`_optional_number(10**1000)` 抛 `OverflowError`，会毁掉本来有效的视觉结果。
- **修正**：转换的 `OverflowError`/`TypeError`/`ValueError` **窄捕获** → 该值为未知（`null`）；
  bool、NaN、Inf 仍是未知；负值与零仍是有效值；其余视觉字段不受影响。**没有**宽改数值或质量分类器。

## 夹具与证据

- `lvw/tests/fixtures/nasa-60s-archived-raw.json`：扩展为同时携带**归档的真实原工作流报告**
  （主树 `reports/workflow-preview-60s/live-03/history-fb9fd0cc-…json` 的输出节点 5/7/8，只读）、
  归档 prompt id 与 raw 的 sha256；**不是**新的推理，也**不是**生产回退。
- `lvw/tests/fixtures/generated-preview-field-map.json`（由测试**生成**）：现在使用**归档的真实报告**，
  并**区分** `archived_source_prompt_id`（归档来源）与 `transport_run_prompt_id`（本次假运输运行）。
  产品**没有**任何回退到旧 history 或夹具的路径。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'number_that_cannot or malformed_report or several_text_chunks or generated_field_map or public_preview_dto'` | 0 | 定向用例通过 |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 117 passed |
| `npm test` | 0 | 63 pass / 0 fail |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built，dist 随源码更新 |

每命令 ≤240s，累计自检 < 120s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除。
未受影响的既有用例照常复用并全部通过。

## 未关闭与交给 root 的部分

1. **真实页面证据**：root 用**明确离线**的真实 raw 与公开所有者 DTO 夹具做**一次**有界的实际构建页面核对
   （零新推理），再做**一次**集中的隔离只读复核。
2. **不宣称语义精度**：本包修的是保真与判定，不改进内容准确性；准确率仍需同输入 A/B 或时序 pilot。
3. **不签** Stage PASS，也不签人工验收。

## 变更文件

- `lvw/backend/app/engine_preview.py`
- `lvw/frontend/src/enginePreview.ts`
- `lvw/tests/test_engine_preview.py`、`lvw/frontend/src/enginePreview.test.ts`
- `lvw/tests/fixtures/{nasa-60s-archived-raw.json,generated-preview-field-map.json}`
- `lvw/frontend/dist/*`（构建产物）
- 本收据与 `correction-{backend,frontend}-tests.log`

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T12:51:47Z` 之后；本包首个工具时钟读数 `2026-11-28T12:53:11Z`，
  收尾读数约 `2026-11-28T12:56Z` → 实测活跃窗口约 **3 分钟**。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS；该候选在 root 验证前仍为 NOT_ACCEPTED）。

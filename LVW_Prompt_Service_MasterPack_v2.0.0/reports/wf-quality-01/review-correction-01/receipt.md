# WF-QUALITY-01｜集中复核纠偏收据（WFQ-M1 / WFQ-M2，一次纠偏）

基准：`b83155956484e3dab171910498a0b90912c47306`（WF-QUALITY-01 候选，root 隔离复核为 **NO-GO**，
Fatal 0 / Major 2 / Minor 0）。复核原文：
`lvw-wf-mvp-review/…/reports/wf-quality-01/independent-review/review.md`（root 归档，未改动）。

任务：`task_b1ceecaade0d` / 派发 `ctx_fd773dd53501`。范围限定为复核命名的两条 Major，
**一次纠偏**，不引入新的语义阈值；旧 4 小时累计上限/计数器/预算不变。
只改了既有冻结文件（`lvw/backend/app/engine_preview.py`、前端组件/助手/测试）、直接测试、
构建产物、本收据与原始日志。**没有**改 App.tsx/runtime/provider/graph/SQL/contracts，
**没有**写主树，**没有**启动服务/浏览器/端点/GPU/模型/网络/下载/安装，
**没有**新增或放宽任何内容/成人分类器。

## WFQ-M1 · 可发布性在**发布边界**判定（可选值与报告）

**原症状**：可选 `style` 里的转义孤立 U+D800 在解码后成为不可编码的 Python 标量，
raw 仍是带转义的 ASCII，但发布该可选值后结果 GET 直接 500；`outputs[5].text=[孤立代理]`
同理（报告侧）。

**修正（后端，发布前判定）**：

- 新增 `_utf8_representable(value)`：以 `str.encode("utf-8")` 判定文本能否作为 UTF-8 发布；
  孤立代理无法编码，故**不可发布**。
- `_optional_text()`：有效非空文本**逐字保留**；非字符串/纯空白/**不可编码**一律为未知（`null`）。
  该函数同时覆盖五个可选视觉字段与 `workflow_measurements.camera_label`。
- `_report_text()`：报告字符串列表中只要有一个块不可编码，**整份报告不可用**（`null`），
  不做 `str` 强转、不丢坏块、不部分发布；有效报告的内容与间距逐字保留。

**明确没有做的事**：没有 `errors="replace"`/`ignore`；没有改写或规范化任何有效非空字符串；
没有 Unicode 归一化；**通用的 `node_text`、必需答案解析（`_required_text`/`_checked_text`）与
核心 JSON 响应序列化器保持不变**；raw 保持原样的 ASCII 转义形式。
畸形可选值按既有**诚实的未知说明**呈现（`视觉风格（style）未知：原回答没有给出可用文本。`），
`camera_label` 为 `null` 时前端显示「未知」。这不是语义质量判断，只是序列化边界上的有效性判定。

**回归（真实公开所有者流程：上传 → 创建 → 结果 GET，进程内 TestClient + 假运输）**：
`tests/test_engine_preview.py::test_a_malformed_optional_value_does_not_break_the_answer`

- 创建返回 202，终态 `phase=succeeded`，结果 GET **200**（此前为 500）；
- `style=null`、`workflow_measurements.camera_label=null`，且保留既有未知说明；
- `outputs[5]` 的孤立代理 ⇒ `workflow_reports.video_md=null`；
  `outputs[7]` = `["第一段", 孤立代理]` ⇒ `workflow_reports.prompts=null`（整份不可用）；
  `outputs[8]` 的有效报告 ⇒ `summary="summary"` 保留；
- 必需字段未被改写：`description="画面"`、`video_prompt="提示词"`；
- 有效值逐字保留：`shot_size="近景  特写"`（双空格）、`lighting="自然光 ☀ 🌙"`（真实 emoji）；
- raw 仍是 ASCII 且保留转义：`"\\ud800" in raw` 且 `raw.isascii()`；
- 遍历整个 GET 响应 JSON，确认**没有任何不可编码的字符串**被发布。

离线证据（供 root 绑定一次畸形 Unicode 反例复核）：
`reports/wf-quality-01/review-correction-01/malformed-optional-result.json`
（`http_status: 200` 的完整结果 DTO）。

## WFQ-M2 · 去掉 CPU 生产者归因

**原症状**：镜头卡片可见文案写「来自工作流的 CPU/全局图像运动估计」，而上游节点先算
`camera_motion` 再 `rec.update(VLM)`，逐键生产者无法证明。

**修正（前端文案，2 处）**：

- 卡片面板：`工作流报告的全局图像运动估计（只读；确切来源未经验证，不是独立测量，也不是真实摄影机运动）`；
- 文本导出（TXT）：`工作流报告的全局图像运动估计（只读、未经验证、不是独立测量或真实摄影机运动）`；
  相应更新前端用例的正则。

**保持不变**：DTO 的 `source="workflow_reported_global_motion_estimate"` 与 `verified=false`；
仍然**只读**；仍然与 `camera_move`（人工可改字段）分开、与人工编辑分开；
**没有**改上游插件/模型，**没有**假装做过独立的 CPU 重算，后端仍只是把工作流报告的值原样带出。

## 冻结行为与既有回归

F01–F07 的实现行为未改：既有 88 条 engine-preview 用例、api/contract/unified-video 全部通过，
新增 1 条定向用例（118 passed）。

## 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest tests/test_engine_preview.py -k 'malformed_optional'` | 0 | 定向用例通过（1 passed） |
| `PYTHONPATH=backend python3 -B -m pytest tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 118 passed |
| `npm test`（lvw/frontend） | 0 | 63 pass / 0 fail |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built，dist 随源码更新 |

原始日志：`backend-tests.log`、`frontend-tests.log`、`frontend-build.log`。
构建产物 `frontend/dist/assets/index-CUgShfVu.js` 内已核：新文案在位，`grep -c CPU` = **0**。
前端 `node_modules` 为指向主树依赖的只读符号链接，仅为跑构建临时建立，构建后已移除（未入库）。

## 未关闭与交给 root 的部分

1. **一次有界的实际构建页面复核**（含畸形 Unicode 反例）由 root 绑定并执行；
   root 此前 10 项实际构建页面核对是**有效的部分证据，但不等同整门 PASS**。
2. 复核方仍为**同一隔离复核者**，只关闭原始 M1/M2。
3. **不签** Stage PASS，不签人工验收；**不宣称**准确率改进（本次只修可发布性与归因表述，
   域/动作/时序准确性仍需同输入 A/B 或时序 pilot）。
4. 一旦出现 429 或审批拒绝即停止。

## 变更文件

- `lvw/backend/app/engine_preview.py`
- `lvw/frontend/src/EnginePreview.tsx`、`lvw/frontend/src/enginePreview.ts`、
  `lvw/frontend/src/enginePreview.test.ts`
- `lvw/tests/test_engine_preview.py`
- `lvw/frontend/dist/*`（构建产物）
- 本收据与 `backend-tests.log`、`frontend-tests.log`、`frontend-build.log`、
  `malformed-optional-result.json`

## 实际工具时钟

派发 `ctx_fd773dd53501` 首次出现在本机会话记录的时间为 **2026-11-28T13:14:06Z**；
本包最后一个工具读数约 **2026-11-28T13:21Z** → 实测活跃窗口约 **7 分钟**（≤10 分钟）。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS；该候选在 root 验证前仍为 NOT_ACCEPTED）。

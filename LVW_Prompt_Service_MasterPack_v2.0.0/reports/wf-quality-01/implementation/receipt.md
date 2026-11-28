# WF-QUALITY-01｜原工作流输出保真（实现收据）

基准：`eaa19bd8d05938b31c90a2eae1113faeaa330880`；冻结 overlay：`contracts/overlays/wf-quality-01.json`
（`lvw.preview.workflow-fidelity/1`，状态 FROZEN_COMPONENT_OVERLAY_NOT_STAGE_PASS）。
用户目标 WF-QUALITY-01；同一 R1 增量预览 owner，旧 R1 持久化/主线仍暂停；
**没有**新 Stage、**没有**完整 V1、**没有**语义质量 PASS，**没有**改动模型/图/采样/温度/种子。

本包只做「原输出 → 产品展示/导出」的**保真**恢复。**没有**启动服务/浏览器/真实端点/模型/GPU/网络/下载/安装，
没有写主树，`.claude` 与其它 WIP 未动。

## 根因（来自主树 `reports/quality-gap-2026-11-28.md`）

生产 `parse_video_answer` 只发布 index/起止时间/description/video_prompt，`camera` 直接置空；
原 Rea 输出的 `shot_size`/`camera_move`/`subject_motion`/`lighting`/`style` 与
`video_md`/`prompts`/`summary` 在迁入过程中丢失。原始回答仍留在折叠 raw 里，信息没有全部消失，
但没有进入页面卡片与常规导出。

## 交付（兼容 overlay，公共 envelope 与必填字段不变）

### 后端 `lvw/backend/app/engine_preview.py`

- **五个可选视觉字段**（仅视频镜头）：`shot_size` / `camera_move` / `subject_motion` / `lighting` / `style`，
  `string|null`。**有效非空文本逐字保留**（不裁剪、不改写）；缺失/空/类型错误 → `null`，
  并在既有的 `uncertainties` 里加一条诚实的未知说明（「原回答没有给出可用文本」）。
  **不编造默认值，raw 不动**；`camera_move` 明确是模型估计。
- **只读运动估计** `workflow_measurements`：`camera_label` / `pan_px_per_s` / `zoom_pct_per_s`，
  `source="workflow_reported_global_motion_estimate"`、`verified=false`。
  只读既有 raw 的 `camera`/`pan_px_per_s`/`zoom_pct_per_s`；**bool、非有限值与畸形值一律当未知**。
  不与模型 `camera_move` 或人工覆盖混合；**没有**新增 CPU 运动引擎。
- **`workflow_reports`**（视频 DTO 可选字段）：`video_md`/`prompts`/`summary` + `source{prompt_id, output_nodes{5,7,8}}`。
  **只**从本条记录成功终态的同一份 history（按既有 keyed history 查找与固定图）采集；
  缺失/类型错误 → `null`；**没有**任何报告合成；**没有** widget、没有别的 history、没有本地旧报告。
  **只在成功且清理完成的终态发布**（取消/失败不发布，回归已覆盖）。
- 必填 description/video_prompt、结构校验、垃圾/拒答/回退键保护**未改**；重复启发式**未再触碰**；
  旧图片路径与 camera 行为**未改**；`strictJob`/旧 batch/schema/迁移**未改**。

### 前端

- `types.ts`：新增可选字段与 `EngineWorkflowMeasurements` / `EngineWorkflowReports`。
- `enginePreview.ts`：`VISUAL_FIELDS`、`PROVENANCE_LABELS`、`fieldProvenance()`
  （当前值与不可变的已解析基线比较 → `model_output_unverified` / `model_estimate`（camera_move）/
  `human_edit` / `unknown`）；`buildPreviewJson()` **图片仍是 `lvw.engine.preview/1`**，
  **视频显式切到 `lvw.engine.preview/2`**（保留原有 source/镜头必填键 + 五个字段 + 只读测量 + 逐字段 provenance +
  不可变 `machine_original`（原始 raw、原始已解析镜头值、同轮 workflow_reports））；
  `buildPreviewText()` 增加五个带标签的字段、provenance、独立的测量段与来源标识；
  `buildWorkflowReportText()` 输出**原文**报告（纯文本、带 prompt_id 标识）。
- `EnginePreview.tsx`：镜头卡内增加五个可编辑字段，各自带来源标记与复制；只读运动估计**单独**显示并注明
  「工作流报告的全局运动估计，只读，不是独立测量，也不是真实摄影机运动」；
  新增「原工作流报告」区（`<pre>` 纯文本、复制与下载，标注「原工作流报告，未包含人工编辑」）。
  **编辑不改 `displayed.raw`/`displayed.shots`/人工稿**；显式采纳仍是唯一改人工稿的途径。

## 字段映射（raw → DTO → UI → 编辑/导出 → 来源）

由**生产所有者**生成的产物 `lvw/tests/fixtures/generated-preview-field-map.json`
（`tests/test_engine_preview.py::test_the_generated_field_map_and_export_fixture_are_produced_by_the_owner`
用假 Comfy 运输与归档 raw 真实跑出，**不是手写的 PASS**）：

| raw 路径 | DTO | UI | 导出 | 来源 |
| --- | --- | --- | --- | --- |
| `shots[].shot_size` | `shots[].shot_size` | 镜头卡「景别」 | `shots[].shot_size` + `provenance` | 模型输出（未经验证） |
| `shots[].camera_move` | 同上 | 「运镜」 | 同上 | 模型估计（未经验证） |
| `shots[].subject_motion` | 同上 | 「主体动作」 | 同上 | 模型输出（未经验证） |
| `shots[].lighting` | 同上 | 「光线」 | 同上 | 模型输出（未经验证） |
| `shots[].style` | 同上 | 「视觉风格」 | 同上 | 模型输出（未经验证） |
| `shots[].camera` / `pan_px_per_s` / `zoom_pct_per_s` | `shots[].workflow_measurements` | 只读测量段 | `shots[].workflow_measurements` | 工作流报告的全局运动估计（未验证） |
| 输出节点 5 / 7 / 8 | `workflow_reports` | 原工作流报告区 | `machine_original.workflow_reports` | 本条 prompt 的 history |

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'archived or public_preview_dto or visual_field or workflow_reports or image_path_has_no or generated_field_map'` | 0 | 定向用例通过 |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 114 passed |
| `npm test` | 0 | 63 pass / 0 fail |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built，dist 随源码更新 |

每命令 ≤240s，累计自检 < 120s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除。

## 夹具

- `lvw/tests/fixtures/nasa-60s-archived-raw.json`：**离线归档**的真实 60 秒运行回答（节点 6），
  带 prompt_id、来源 history 路径与 raw 的 sha256；**不是**新的推理，也**不是**生产回退。
- `lvw/tests/fixtures/generated-preview-field-map.json`：由上面的测试**生成**的字段映射与只读测量、报告来源。

## 风险与未关闭

1. **本包不宣称内容精度提升**：这是**保真**恢复，不是语义质量改进。真实内容精度仍需同输入 A/B 或时序 pilot
   才能判断；本包**没有**改模型、图、采样、温度、种子，也没有扩展到露骨内容（docs39 的非露骨可见分析边界不变）。
2. **模型输出未经核验**：五个字段是模型输出/估计，来源标记在 UI 与导出中可见，但不构成事实认证。
3. **旧的 DTO 仍可渲染**：没有这些字段的旧预览 DTO 继续可用，缺失即诚实未知，**不伪造**图片/视频字段。
4. **真实 DOM 与复核未做**：root 之后在有限 CPU child 下跑受影响页面、独立只读复核，再决定是否合入；
   本实现**不签** Stage PASS，也不签人工验收。

## 变更文件

- 后端：`lvw/backend/app/engine_preview.py`
- 前端：`lvw/frontend/src/{types.ts,enginePreview.ts,EnginePreview.tsx,styles.css}`、构建产物 `lvw/frontend/dist/*`
- 测试与夹具：`lvw/tests/test_engine_preview.py`、`lvw/frontend/src/enginePreview.test.ts`、
  `lvw/tests/fixtures/{nasa-60s-archived-raw.json,generated-preview-field-map.json}`
- 本收据与原始日志：`reports/wf-quality-01/implementation/`

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T09:23:12Z` 之后；本包首个工具时钟读数 `2026-11-28T12:39:52Z`，
  收尾读数约 `2026-11-28T12:49Z` → 实测活跃窗口约 **9 分钟**（实现 + 自检）。

状态：**READY_FOR_REVIEW**（实现者不自签 Stage PASS、不签人工验收）。

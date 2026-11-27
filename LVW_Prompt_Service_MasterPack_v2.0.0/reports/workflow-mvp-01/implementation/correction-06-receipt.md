# WF-MVP-01｜CPU 纠偏06 收据（真实完整 9B 的 observations 映射兼容）

基准：`df15ca123667f8c582dca727068abce9df0da863`；依据：根控真实图片运行 `live-01`
（`prompt_id=2835f46b-c3bc-4cc6-9ca0-c27340477642`，指定完整 9B / 固定图 / 输入均已绑定，已到 known terminal，
2 意图单位已扣；视频尚未开始）。该运行的 raw 是**有效中文 JSON**，不是拒答、也不是结构垃圾：
`observations` 是一个**分类映射**（`{"主体":"…","服饰":"无","配饰":"无","姿势":"无","环境":"…","光线与质感":"…"}`），
而解析器此前只接收 `observations: list`，于是判为 `PARSE_PARTIAL`。
原始 raw 与 clean terminal 在主树 `reports/workflow-mvp-01/live-01/image-landscape-terminal.json`、
history 与 terminal.json 中；API / 浏览器 / 输入目录已清理。

本包只改 `lvw/backend/app/engine_preview.py` 的图片解析局部、其直接测试与本收据。
**没有**改固定图、模型、采样、负例阈值、prompt、前端、后端其它部分、公共 API 或旧 Schema；
GPU/模型/端点/服务/浏览器/下载全部 0；没有重跑前端构建或后端无关矩阵。

## 兼容决策与实现（架构负责人的明确决策）

`observations` 可以是：

1. **非空文本列表**（原有形式，继续有效）；或
2. **非空分类映射**，且**所有键与值都是非空有效文本**。

映射以**稳定顺序**渲染为「类别：观察」，**只使用原文**，不填充缺失事实。
拒绝：嵌套对象/列表、数字、bool、null、空键/空值、`_raw`/`_error` 回退键、重复标点。

实现（`engine_preview.py` 新增 `_observation_text`，`parse_image_answer` 改为调用它）：

- 列表分支：逐项必须是非空文本，且通过既有的 `garbage_reason`（重复标点长串、控制字符、替换字符、拒答标记）与 `_is_structurally_empty`。
- 映射分支：逐项检查键（非空文本、非回退键、非垃圾）与值（必须是非空文本、非垃圾）；渲染为 `f"{key}：{value}"`，
  以 `；` 连接，顺序取模型自身的 JSON 顺序（对同一 raw 稳定、可复算）。
- 其它类型（数字、bool、null、字符串）→ `PARSE_PARTIAL`。
- 既有负例（空 observations、非字符串项、camera/negative/uncertainties 类型错误、顶层 `_raw`/`_error`）**全部继续有效**。
- 相机字段的既有渲染格式（`key: value`）未改动；只有 observations 按决策使用全角「：」。
- 移除因本次重构而失去最后调用者的 `_render_list`，避免留下两套并行语义。

## 新增 CPU 回归（定向）

- `REAL_IMAGE_RAW`：把 `live-01` 的真实 raw **逐字**作为「明确来源的 fixture」写入测试文件，
  并在注释中写明来源路径与 prompt_id。它**不是**新的模型证据，原失败与原 raw 都未被改写；
  断言该 raw 现在解析出 1 张镜头卡，含「主体：连绵起伏的沙丘」「服饰：无」、正向提示词、相机与不确定项。
- `test_the_observations_list_is_still_accepted`：原有列表形式继续有效，描述文本不变。
- `test_the_observations_mapping_refuses_the_wrong_structures`：11 个负例 —— 嵌套对象、嵌套列表、数字、bool、null、
  空键、空值、纯空白值、重复标点、`_raw` 键、`_error` 键、空映射，全部 `PARSE_PARTIAL`。

## CPU 自检（原始输出见同目录日志）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'observations or real_image or image_parser'` | 0 | 4 passed（新增负例与真实 raw 回归） |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py`（受影响套件） | 0 | 66 passed |

按要求只跑图片解析定向负例与必要预览套件；未跑前端构建与后端无关矩阵；未重跑旧失败（保留在既有日志中）。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-27T09:30:24Z` 之后。
- 本包首个工具时钟读数：`2026-11-27T09:33:23Z`；收尾读数：`2026-11-27T09:34:49Z`。
- 实测活跃窗口 = **86 秒**（首个读数 → 收尾读数）；派发到收尾的墙钟 **≤ 约 4.5 分钟**（09:30:24Z → 09:34:49Z），在 10 分钟硬限内。

## 未关闭与残余风险

1. **真实复验尚未进行**：本包不含任何真实运行。原失败（`PARSE_PARTIAL`）与已消耗的 2 个意图单位**保留**；
   根控封存本候选后，模型真实计划允许图片**唯一一次受影响复验**与视频首次运行，各一次。
2. **兼容范围有界**：只接受「非空文本列表」与「非空、键值均为有效文本的分类映射」两种形式；
   不放宽任何内容有效性判据，未引入新的质量门槛，未改 prompt 以泄露预期答案。
3. **既有相机渲染格式未统一**：observations 用全角「：」，camera 保持既有的 `key: value`；两者都稳定可复算，
   但格式不统一是有意的（camera 的格式属于已关闭行为）。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS，也不代替真实运行的验收）。

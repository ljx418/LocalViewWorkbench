# WF preview 60s｜correction-01 收据（一次窄范围解析修正）

基准：`4a88317a`（WF preview 60s 候选）。
依据：真实 60 秒运行（`reports/workflow-preview-60s/live-02/`，Comfy 用真实 60s/8fps/480 帧负载在 37.379 秒内成功，
并给出 4 个镜头的结构化输出），但 LVW 解析以 `PARSE_PARTIAL / repetitive_text` 失败。
**原始真实失败与已用的模型动作单位保留**；清理（API/浏览器/请求输入/输出/数据）已被证明，没有共享 stop/free。

根控的纯 CPU 诊断：raw 是 outputs 节点 6 的文本，长 4318，**唯一字符比 0.0662**，
`garbage_reason(raw)` 因此判成 `repetitive_text`——因为**全局的 `len(set)/len < 0.08` 对 JSON 与重复键是长度有偏的**；
而**每个镜头的 description/video_prompt 单独判断都返回 None**。
这是**生产解析器的误拒**，不是模型不能理解。

## 修正（只在一个地方）

`lvw/backend/app/engine_preview.py`：

- 新增长度安全的 `repetition_reason(text)`：文本**退化**当且仅当**一个字符或一个词占主导且几乎没有别的内容**
  （字符：不同字符 ≤3 且最高占比 ≥50%；英文词：≥8 个词、不同词 ≤3 且最高占比 ≥50%）。
- `garbage_reason` 用它替换了那条**长度有偏的全局唯一字符比规则**；
  **空值、替换字符、控制字符、重复标点、拒答标记全部保留**，字段检查、必填字段、
  `_raw`/`_error` 拒绝、结构校验全部未动。
- 图片与视频解析**共用同一个 `garbage_reason`**，因此共享助手的改动不会给图片路径留下新的弱点。
- 之前的 60 秒 / 480 帧范围、全部 UI 与既有安全措施**未改动**；没有做质量分类器的整体重写。

## 回归（生产解析器 + 公开所有者）

`lvw/tests/test_engine_preview.py`：

- `REAL_VIDEO_60_RAW`：**真实运行的那份 raw，逐字**取自主包
  `reports/workflow-preview-60s/live-02/history-82cb44e7-64d4-4fc3-a8bf-ede677acca92.json` 的节点 6
  （sha256 `a7668d1d8308c73279bd9b4ca5075b36c29b5feed098594a47c801b9205129c1`，prompt id `82cb44e7-…`）。
  它**只是离线回归夹具**：没有生产路径读它，它也不是产品可能产出的答案。
- `test_the_real_sixty_second_answer_is_parsed_into_its_shots`：
  生产 `parse_video_answer` 把它解析成 **4 张卡片**，时间**跨 0.0–60.0**，
  原字段值保留（首个镜头的 description 含 `smartphone`，video_prompt 非空，来源标记正确）。
- `test_a_long_answer_with_repeated_keys_is_not_a_degeneration`：
  重复结构键的合法长 JSON/长英文**必须通过**。
- `test_a_degenerated_field_is_still_refused`：
  逐字段退化（中文同字重复、英文同词重复）**仍然被拒**。
- `test_the_public_owner_ingests_the_real_sixty_second_answer`：
  走**公开入口**（上传 60 秒夹具 → 创建预览 → 生产准备与公开所有者），
  终态为 **succeeded**、**4 张卡片**、时间 0.0–60.0 —— 不是助手层的通过。
- 既有的负例（坏 JSON、缺字段、拒答、`_raw`/`_error`、逗号跑）**全部继续有效**。

**红绿验证**：把 `engine_preview.py` 还原到修正前的版本后，
「真实 60 秒回答」「重复键的长回答」「公开所有者摄取」三项**失败**，修正后**全部通过**。

## 根控 CPU 反馈的同包修订（correction-01 仍未被接受前的最后修订）

根控用**生产助手**复算指出：上一版把「重复文本」的拒绝放宽了——
`garbage_reason('人物正在走路'*40)` 与 `garbage_reason('a person walking outdoors '*40)` 都变成了 `None`，
而旧的比例规则会拒绝这两者。新的规则只覆盖「≤3 个不同字符/词」或「单一占比 ≥50%」，
**漏掉了周期性的多词/短语退化**，这与「保留真正的重复文本负例」相矛盾。

修订：新增 `periodic_repetition_reason(text)`——**长度安全**地识别
「整段文本实质上是一个重复片段」：对 1..min(32, len//8) 的周期做检查，
若某个周期重复 **≥8 次**且覆盖 **≥90%** 的文本，则判为退化。
真实的 4318 字符四镜头 JSON **不是周期性的** → 仍然接受；
合法的长英文/长中文内容不是周期性的 → 接受；
**只是重复结构键**（键相同但内容不同）→ 不是周期性的 → 接受；
空值/拒答/编码/标点/缺字段/`_raw`/`_error` 与 JSON 解析的检查全部未动。

两个精确的 CPU 反例已作为**生产 `parse_video_answer` 的字段级回归**加入
（`人物正在走路`×40 与 `a person walking outdoors `×40 都必须被拒），
真实夹具的公开所有者用例**仍然成功**（4 张卡片、0.0–60.0）。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'real_sixty or repeated_keys or degenerated_field or public_owner_ingests'` | 0 | 4 passed（定向解析负例） |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 106 passed |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；**前端未改动，因此没有重建 dist**（静态检查不受影响）。
没有启动任何服务/浏览器/GPU/模型/网络/下载/安装。

## 剩余的真实核对（归 root）

- 在父授权剩余预算下做**一次**受影响的真实复验（真实 60 秒路径的解析与结果）；
  **本包不自行运行**，也不宣称完整 V1 通过。
- 随后的集中隔离复核由同一审查者完成。
- 原始真实失败与已消耗的模型动作单位**保留在案**。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T08:26:39Z` 之后；本包首个工具时钟读数 `2026-11-28T08:50:24Z`，
  收尾读数约 `2026-11-28T09:01Z` → 实测活跃窗口约 **10 分钟**。

状态：**READY_FOR_REVIEW**；**correction-01 在 root 复核之前仍为 NOT_ACCEPTED**（实现者不自签 Stage PASS；
真实复验与最终门禁由 root 处置）。

# WF preview 60s｜review-correction-02 收据（两条集中修正）

基准：`65ebd7e9`（correction-01 候选，**在 root 复核前仍为 NOT_ACCEPTED**）。
依据：隔离审查 `WF60-M1 / WF60-M2`（主树将原样归档）。
真实夹具的端到端与自有清理已被独立复核**通过**；本包**没有**重跑 GPU 矩阵或真实模型。
本包只改 `engine_preview.py` 与 `tests/test_engine_preview.py`，加本收据与原始日志；
**没有**前端改动（因此不重建 dist），没有服务/浏览器/GPU/模型/网络/下载/安装，
没有改主树、schema/API/图/模型/锁，也没有改动既有失败记录。

## WF60-M1 · 整段声明可能对已准入的 MP4 不成立

- **根因**：58 秒视觉轨 + 60 秒音频/容器被上传后（`duration_seconds=60.0`），
  生产准备得到 **58.0 秒 / 464 帧** 的副本，却发出「副本覆盖整段时长，没有截短」。
  准备过程本身**没有**静默截短，但**声明**是假的。
- **修正（最小）**：保留「容器 ≤60 秒」的准入与真实的分析边界，**去掉无条件的整段声明**，
  并**同时**陈述两个被测量的事实：
  - `源容器时长 {source['duration']:.2f} 秒，分析副本时长 {analysis['duration']:.2f} 秒；`
    「源与副本是不同且近似的时间轴，音频没有被分析。」
  - 当副本明显短于源容器时**明确披露**未覆盖的范围：
    「分析只代表 {analysis} 秒的视觉副本时间轴，并未覆盖或证明完整的 {source} 秒容器内容。」
    ——**不**断言原始 PTS，**不**断言最后 2 秒一定是音频。
  - 正常的 60/60 **同时给出两个被测量的事实**，但**不**承诺覆盖了所有动作。
- **没有**新的时间轴、探测、公开 DTO 或状态机；既有的 `source['duration']` 与 `analysis['duration']` 足够。
- **没有**用填充分析来假装覆盖；输入准备仍不静默截短，既有 60 秒/480 帧与源文件哈希的断言保留。

**回归**：`test_a_container_with_a_longer_audio_track_discloses_the_mismatch`
用**本机 FFmpeg 生成的 58 秒视觉 + 60 秒音频**夹具走**公开上传与准备所有者**：
上传得到 60 秒容器 → 预览准备得到 58 秒副本 → 终态成功，
warnings 中**没有**「覆盖整段时长」，并且同时出现「源容器时长 60」「分析副本时长 58」
「并未覆盖或证明完整」「音频没有被分析」。

## WF60-M2 · 重复检测器的周期上限是任意的

- **根因**：`periodic_repetition_reason` 把周期硬截在 32，
  因此句子长度的单元（34/48 字符）漏检——
  `'A woman walks through the park holding a phone. '*20` 与
  `'画面里的一位女性手拿白色手机沿着公园的树木旁缓慢行走并低头查看屏幕。'*20` 都被接受。
- **修正**：去掉任意的短周期上限，改用**前缀函数（KMP）求主周期**，**线性时间**：
  `period = n - pi[n-1]`，重复次数 `n // period`，覆盖 `repeats * period / n`；
  **≥8 次且覆盖 ≥90%** 判为退化。
  没有恢复全局 `len(set)/len` 偏置，也没有用灾难性正则或二次复杂度的全周期扫描。
- 保留：真实四镜头 JSON、正常长英文/长中文、只有重复结构键的合法 JSON **仍然接受**；
  单字/单词/重复标点/拒答/非法结构/回退键**仍然被拒**。
  不承诺完整的语义质量分类。

**回归**：上述**两个精确反例**与一个**长度大于 64 的句子单元**都作为
**生产 `parse_video_answer` 的字段级**回归加入；真实夹具的公开所有者用例**仍然成功**（4 张卡片、0.0–60.0）。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'real_sixty or repeated_keys or degenerated_field or public_owner_ingests or audio_track'` | 0 | 5 passed（定向用例） |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 107 passed |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；**前端源码未受影响，因此没有重建 dist**。
没有启动任何服务/浏览器/GPU/模型/网络/下载/安装。

## 剩余（归 root）

- root 做**一次**有界的 CPU/公开 DOM 影响核对（必要时用**明确标注为 SYNTHETIC**的运输）；
  旧的真实证据**只**按逐字节/差异映射复用于**未改动**的图/UI/模型部分，
  **绝不**把旧 history 当成一次新的真实运行，**绝不**宣称新候选已做 GPU 测试。
- 随后由同一隔离审查者**只**就 M1/M2 关闭；原 NO-GO 保留。
- 真实模型仍等空闲 Comfy 与有限 child；本包不涉及。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T08:59:23Z` 之后；本包首个工具时钟读数 `2026-11-28T09:10:31Z`，
  收尾读数约 `2026-11-28T09:19Z` → 实测活跃窗口约 **9 分钟**。

状态：**READY_FOR_REVIEW**（实现者不自签 Stage PASS；correction-01 与本修订在 root 复核前仍为 NOT_ACCEPTED）。

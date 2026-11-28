# WF preview 60s｜final prefix correction 收据（WF60-M2 收尾）

基准：`3317b622`（WF60 review-correction-02 候选）。
依据：隔离复核 `independent-closure-02`：**WF60-M1 已关闭**，**WF60-M2 仍 OPEN**（一条 Major 回归）。
本包只完成 **WF60-M2**；**没有**重做已关闭的时长工作，没有第三次 GPU 尝试，没有新产品范围。
只改 `engine_preview.py`、`tests/test_engine_preview.py` 与本收据/原始日志；
没有前端改动（因此不重建 dist），没有服务/浏览器/GPU/模型/网络/下载/安装；
主树与既有失败记录未改。

## 被错误解释的规则

**冻结的规则**：一个字段中，**重复前缀**若 **≥8 份**且**覆盖 ≥90% 的整段字段**，即为退化。
**代码只判断了最终位置的周期**（`prefix[n-1]`）：
一个短的、无法匹配的后缀会毁掉整段的周期，于是
`('人物正在走路'*40)+'，镜头结束。'`（覆盖 97.56%）、
`('a person walking outdoors '*40)+'Fade to black.'`（覆盖 98.67%）以及
48 字符句子 ×20 + 结尾（覆盖 98.56%）都被生产解析器接受。
这是**对已冻结规则的不完整实现**，不是再加语义阈值的理由。

## 修正（只换掉最终周期的判定）

在**已经算好的前缀表**上，按冻结规则扫描前缀长度
`L ∈ [ceil(0.9*n), n]`：取 `p = L - prefix[L-1]`（该前缀的周期），
整份数 `copies = floor(L/p)`；
若 `copies ≥ 8` 且 `copies*p ≥ 0.9*n` → 判为退化。

- 时间与空间仍是 **O(n)**：前缀表一次线性构造，扫描只走最后 10% 的长度；
- **没有**句子长度上限、**没有**正则、**没有**放宽任何阈值；
- 没有恢复全局 `len(set)/len` 偏置，也没有灾难性正则或二次复杂度的全周期扫描；
- 其它安全检查（空值、拒答、编码、标点、缺字段、`_raw`/`_error`、结构校验）全部未动；
- 不承诺完整的语义质量分类。

## 回归（生产字段解析器）

- **精确的独立反例**（全部必须被拒）：
  `('人物正在走路'*40)+'，镜头结束。'`、`('a person walking outdoors '*40)+'Fade to black.'`、
  48 字符句子 ×20 + 结尾；三者都作为 `parse_video_answer` 的**字段级**负例加入。
- **阈值显式化**（`test_the_frozen_repetition_threshold_is_explicit`）：
  单位足够多样（不触发字符/词/拒答门），**恰好 90% 覆盖 → 拒绝**，
  **略低于 90% → 接受**，**7 份复制 → 接受**（冻结阈值是 8 份）。
- **仍然接受**：真实四镜头 raw、重复结构键的合法 JSON、正常长英文/长中文内容；
  真实夹具的公开所有者用例**仍然成功**（4 张卡片、0.0–60.0）。
- 单字/单词/重复标点/拒答/非法结构/回退键**仍然被拒**。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'degenerated_field or frozen_repetition or real_sixty or repeated_keys or public_owner_ingests'` | 0 | 定向用例通过 |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 108 passed |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；**前端源码未受影响，因此没有重建 dist**。

## 剩余（归 root）

- 由同一隔离审查者**只就 WF60-M2** 关闭；**WF60-M1 保持已关闭**；
  原始 NO-GO 与既有失败记录保留，本候选**未**被宣称做过 GPU 测试。
- 真实模型仍等空闲 Comfy 与有限 child；本包不涉及。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T09:15:05Z` 之后；本包首个工具时钟读数 `2026-11-28T09:18:46Z`，
  收尾读数约 `2026-11-28T09:21Z` → 实测活跃窗口约 **3 分钟**。

状态：**READY_FOR_REVIEW**（实现者不自签 Stage PASS）。

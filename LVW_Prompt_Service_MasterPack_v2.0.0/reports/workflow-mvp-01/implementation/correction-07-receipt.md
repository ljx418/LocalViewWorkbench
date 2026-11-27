# WF-MVP-01｜CPU 纠偏07 收据（图片兼容的单条件补漏）

基准：`8b73842e1fb1fcd8e3970287b553c574d1a91f6d`；依据：只读主树
`reports/workflow-mvp-01/independent-review/compat-native-review.md` 的「有限源码缺口」一条：
`_observation_text` 对映射**键**只检查了非空、回退名与 `garbage_reason(key)`，没有像数组项与映射**值**那样检查
`_is_structurally_empty`，因此一个只含短标点的键（例如 `？！`）配合正常描述会被渲染进卡片。

本包**只**在原条件上补上同一个结构空检查，并增加 1 项直接负例。
没有改 prompt、模型、固定图、API/UI、视频、清理或任何门槛；没有重构，没有扩门槛。
GPU/模型/端点/服务/浏览器/下载全部 0；未重跑前端，未重跑后端全套。

## 差异

`lvw/backend/app/engine_preview.py`（`_observation_text` 的映射分支）：

```diff
             reason = garbage_reason(key)
-            if reason:
+            # The key carries the same conditions as a value: it must be
+            # readable text, not only free of a repeated punctuation run.
+            if reason or _is_structurally_empty(key):
                 raise AppError("PARSE_PARTIAL", "模型回答的画面描述类别不可用", status_code=503)
```

即：映射键现在与映射值、数组项使用**同一组**条件（非空、非常规回退名、非 `garbage_reason`、非结构空）。
`_is_structurally_empty` 拒绝只由标点组成、没有任何可读字符的字符串（`？！`、`---` 等），
也拒绝空串与纯空白串。真实中文类别（`主体`、`服饰`、`配饰`、`姿势`、`环境`、`光线与质感`）不受影响，
列表形式的 `observations` 兼容路径不变，既有全部负例不变。

新增负例 `test_the_observations_mapping_refuses_a_punctuation_only_key`：
`{"？！": "更深"}` 与 `{"---": "更深"}` 均 `PARSE_PARTIAL`。

## CPU 自检（原始定向日志见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'observations or real_image or image_parser'` | 0 | 5 passed, 48 deselected（新增补漏用例已纳入该筛选） |

按要求只跑图片 parser 定向用例；未跑前端、未跑后端全套、未跑任何端点/服务/浏览器/模型/GPU/下载。
本包无失败，首次失败记录保留在既有轮次日志中。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-27T09:37:13Z` 之后。
- 本包首个工具时钟读数：`2026-11-27T09:42:38Z`；收尾读数：`2026-11-27T09:42:54Z`。
- 实测活跃窗口 = **16 秒**（首个读数 → 收尾读数）；派发到收尾的墙钟 ≤ 约 5.7 分钟，在 5 分钟硬限内。

## 未关闭与残余风险

1. **真实证据未动**：图片唯一一次有效复验与视频首次槽位仍未消耗；`live-02` 的资源忙为 0 提交，
   原失败与账本（2 意图单位）**未重写**；本包不含任何真实运行。
2. 本包**不关闭**其它任何义务：Windows/分类映射修复此前已由独审确认，本包只补上上述一个键校验条件；
   根控在最后真实证据审查中复核此条件即可，不再独立开启一轮源码全审。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS）。

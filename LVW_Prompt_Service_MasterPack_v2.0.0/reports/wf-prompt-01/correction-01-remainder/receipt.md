# WF-PROMPT-01 · WFP-M3 余项（correction-01-remainder · 收据）

被纠的候选：`107c0db61b63beb850941fe0052b86ed3f82cdb5`（WF-PROMPT-01 correction-01），
独审 closure-01 结论：**M1 CLOSED、M2 CLOSED、P01/P02/P03/P05 复用**，**只有 WFP-M3 的备份校验余项未关闭**。
本包**不是**新工作包、**不是**新产品目标、**不是**权限重置：范围、预算与历史都在同一条纠错线上。
本包候选：**紧接 `107c0db6` 的那一个提交**（实现、测试与本收据在同一个提交里）。
**没有**部署、**没有**模型/GPU/服务/浏览器/网络/安装/下载；第一次 429 或审批拒绝即刻停止。

graph、提示词、runtime、模型、采样、profile、保全与保护**全部未改**：
固定图 `lvw/backend/app/workflows/video.json` 一个字节未动（sha256 仍是
`9b723717ab7e7b8b735399ebf0b4605d05a0dc2db89138b35d46775d8a4ea66e`），
插件补丁内容（`.patch`）与打补丁后的两个 sha256 也**未变**——
本包只改了**补丁工具自身的写入前校验**与**对应测试**。

## 1. 余项的根因与修法

**根因（root 复核同意）**：`apply()` 的两个循环（备份校验/创建、目标替换）
都 `continue` 掉了 `already_applied` 的条目，于是**备份校验依赖了「谁还要改」**。
在一个「一半已打补丁、一半还是原始」的状态里，**已打的那一半的备份从来没有被校验过**：
它缺失、损坏或是链接都不会被拒绝，工具照样替换另一半，
最后得到一份**没有已验证原始备份**的两文件部署。

**修法（一个不变量，不是补一条分支）**：把备份校验从「要改的文件」里拿出来，
变成**对两个绑定文件的全局只读前置校验**，在任何备份被创建、任何目标被替换**之前**完成：

- `verify_backups(plugin_dir, entries)`：对 `nodes.py` 与 `rea_clip/vlm.py` **两个**备份路径
  逐一检查——备份**存在**时必须是非链接的普通文件，且**逐字节等于**该文件的已知原始 sha256；
  备份**不存在**时，只有「该文件还是待打补丁」才允许稍后创建；
  若该文件**已经打过补丁**，它的原始字节已经不在了，缺失即**拒绝**，
  **不会**用打过补丁的字节伪造原始备份。
- 校验**只读**，在 `validate_boundary()` 之后、任何 `ensure_backup()` 与任何 `_write_atomic()` 之前。
- 之后仍然：先为待打的那一半创建/验证备份，再替换目标；
  已打的那一半**不再被触碰**。
- 两文件状态对称：镜像的两种混合状态走**同一条**校验路径，不是两条分支。

**保持不变的**：两个绑定哈希与来源守卫、独占安全写入、全部已打且备份完好时的幂等、
良好混合状态的打断→恢复、外来路径零改动。没有引入通用日志/路径框架，也没有新 API。

## 2. 关闭证据

新增用例（`lvw/tests/test_prompt_patch_tool.py`，共 7 条）覆盖本轮要求的全部形态：

| 形态 | 用例 | 期望 |
| --- | --- | --- |
| nodes 已打 / vlm 原始 + nodes 备份损坏 | `test_a_mixed_state_with_a_corrupt_backup_on_the_applied_leg_is_refused` | 拒绝，且**待打的那一半未被替换、任何备份未被创建** |
| **镜像**：nodes 原始 / vlm 已打 + vlm 备份损坏 | `test_the_mirror_mixed_state_with_a_corrupt_backup_is_refused` | 同上 |
| 已打的一腿**缺失**备份 | `test_a_missing_backup_on_the_already_applied_leg_is_refused` | 拒绝，不用打过补丁的字节伪造原始备份 |
| 已打的一腿备份是**外来链接** | `test_a_linked_backup_on_the_already_applied_leg_is_refused` | 拒绝，外来文件零改动 |
| 全部已打 + 备份损坏 | `test_an_all_applied_state_with_a_corrupt_backup_is_refused` | 拒绝 |
| 良好混合状态（已打的一腿备份完好） | `test_a_good_mixed_state_still_recovers` | 仍能补齐：另一份备份被创建、那一半被应用 |
| 全部已打 + 备份完好 | `test_an_all_applied_state_with_good_backups_is_still_idempotent` | 仍幂等 |

每条拒绝都断言**状态快照逐字节未变**（两个目标 + 两个备份路径）。

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest lvw/tests/test_prompt_patch_tool.py --tb=line` | **0** | 32 passed（`patch-tool-tests.log`） |
| 独审 closure-01 的定向用例命令（`tests/test_video_prompt_inputs.py tests/test_prompt_patch_tool.py`） | **0** | 43 passed |
| 独审 closure-01 的 **P04 原始文件系统探针**原样重跑 | **0** | 第四段现在打印 `mixed state with corrupt existing backup: refused`；前三段（链接暂存名、链接备份目录、打断恢复）结论不变（`reviewer-p04-probe-rerun.log`） |
| `python3 apply_prompt_patch.py --plugin-dir <已安装插件>` | **0** | 干跑，只打印清单，未写任何文件（`patch-dry-run.log`） |
| `sha256sum <已安装插件>/nodes.py <已安装插件>/rea_clip/vlm.py` | 0 | 仍是**原始** sha256，插件目录下**没有**备份目录 → 已安装插件未被改动 |

按要求**没有**重跑后端 125 / 230 / 全量套件：graph、提示词、runtime 全部未改，
本轮只动了补丁工具的校验逻辑与其直接测试。
上一包的 18 分钟纠错时长与原 NO-GO、closure-01 记录**原样保留**，本包不改写它们。

## 3. 变更文件（仅允许范围）

- `integrations/comfy/rea-video-prompt-v1/apply_prompt_patch.py`：新增 `verify_backups()` 并在
  `apply()` 中把它放到任何写入之前（+33 行，无其它行为改动）。
- `lvw/tests/test_prompt_patch_tool.py`：新增 7 条混合状态/全局备份校验用例（+119 行）。
- `integrations/comfy/rea-video-prompt-v1/README.md`：补一句「备份校验是全局的，不看谁还要改」。
- `reports/wf-prompt-01/correction-01-remainder/`：本收据与原始日志。

**未改**：`.patch`、打补丁后的两个 sha256、固定图、前端、App/runtime/provider、
SQL、治理与计划文件、主包 packet、control、独审与 closure 报告。

## 4. 已知限制与未关闭

1. **已安装插件仍未打补丁，ComfyUI 未重载**：新能力在重载前不可用；
   工作台会在提交前拒绝视频预览（`PROMPT_INPUT_UNSUPPORTED`），图片路径不受影响。
2. **没有**新的推理、**没有** A/B、**没有**准确率对比：
   本包**不主张**提示词优化已被验证，也不主张本轮修的是产品缺陷以外的东西。
3. 本轮只覆盖**补丁工具**的 M3 余项；**插件部署与真实推理效果仍是 NOT_RUN**，
   root 只请原独审就 **P04 同一探针**做一次闭合复核，不重启广审。
4. 实现者**不签** Stage PASS、**不签**人工验收、**不签**语义或体验结论；
   若复核仍发现缺口，如实交回，不自行扩展范围。

## 5. 实际工具时钟

- 派发后首个工具读数 `2026-11-29T02:00Z`（UTC）= `10:00`（UTC+8），
  收尾约 `02:08Z` → 实测活跃窗口约 **7 分钟**（读 closure-01 + 一处校验不变量 + 7 条用例 + 自检 + 收据），
  在本包「≤8 活跃分钟」的目标内；**累计**：原实现 50 分钟 + correction-01 18 分钟 + 本余项约 7 分钟。

状态：**READY_FOR_REVIEW**。不签 Stage、不签人工签署、不签语义 PASS；
root 按绑定范围复验后决定封存候选与部署。

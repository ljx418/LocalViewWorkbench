# WF-PROMPT-01 · 单次集中源码纠错（correction-01 · 收据）

被纠的候选：`6308ff70bedc75e8ba8caca923154559688ffcb7`（WF-PROMPT-01 实现），
基准 `14a9c06496e4e0102345e4a22df5b217dc1895cb`，工作区 `lvw-wf-mvp-01`，分支 `ljx418/lvw-wf-mvp-01`。
独审结论：Fatal 0、**Major 3**（WFP-M1 / WFP-M2 / WFP-M3），root 接受三条并要求一次集中源码纠错。
本包候选提交：`dadfc8f5`（纠错）+ `6f688867`（收据补记），仍在 `ljx418/lvw-wf-mvp-01` 上。
主包保持冻结；**所列 9 个输出键**仍是唯一口径（「10 键」是原文的计数笔误，本包未按它改动键集）。

本包**没有**新功能、**没有**写已安装的插件、**没有**服务/模型/GPU/浏览器/网络/下载。
模型、采样、profile、固定图与提示词、保全与保护约束全部保持原样：
固定图 `lvw/backend/app/workflows/video.json` **一个字节未改**（sha256 仍是 `9b723717ab7e7b8b735399ebf0b4605d05a0dc2db89138b35d46775d8a4ea66e`），
图里的两个提示词逐字保留，图外的默认参数逐项未动。

## 1. 三条纠错与关闭证据

### WFP-M1 · 能力门在三个 owner 上不一致 + 能力丢失可以走到提交

**改了什么**

- `prompt_input_support()` 换成 `prompt_input_state()`：**三态**
  `supported` / `unsupported` / `unknown`。`unknown` 覆盖两种「读不出来」：
  节点条目不是字典、`input` 容器不是字典、`optional` 容器不是字典。
  畸形容器**不再**是 `AttributeError`，也**不再**被当成「不支持」。
- **status（公开 owner）**：`unsupported` 时 `available_by_kind.video=false`、
  `effective_readiness.video=false`、`available=false`，
  `reason=PROMPT_INPUT_UNSUPPORTED`、message 说清「没有提示词输入 → 安装补丁 → 重载 ComfyUI」。
  `unknown` 时 `reason=PROMPT_INPUT_UNREADABLE`（新错误码，只用于「结构异常、读不出来」，
  不冒充「不支持」）。**图片路径完全不变**：`effective_readiness.image` 仍为 true。
- **preflight**：视频路径按同一三态门拒绝（`unsupported` → `PROMPT_INPUT_UNSUPPORTED`；
  `unknown` → `PROMPT_INPUT_UNREADABLE`），都在提交前。
- **worker（`_run` 里第二个 object_info owner）**：在**准备输入副本之前**、提交之前，
  用同一个门再读一次能力。能力在预检之后消失时，本轮**拒绝**：
  不提交图、不准备输入副本、清理状态为 `released`、终态 `failed` + `PROMPT_INPUT_UNSUPPORTED`。
- 连接不可达时 `prompt_input_state` 保持 `unknown`，**不会**留下过期的「不支持」说法。
- 前端未改一个字节：它本来就读 `effective_readiness`，后端说真话即可。

**关闭证据**

- `lvw/tests/test_video_prompt_inputs.py`：11 条通过，含
  `test_the_public_status_does_not_advertise_an_unsupported_video`、
  `test_a_capability_that_is_lost_before_the_worker_stops_the_run`、
  `test_a_malformed_object_info_is_unknown_and_not_a_crash`、
  `test_an_unreachable_service_never_claims_a_stale_capability`、
  `test_the_image_path_is_not_affected_by_the_missing_prompt_inputs`。
- 独审的原始探针重跑（`reviewer-probe-rerun.log`）：现在打印
  `available by kind {'image': True, 'video': False} effective {'image': True, 'video': False} reason PROMPT_INPUT_UNSUPPORTED`，
  独审那条断言「video 仍为 true」的探针**不再成立**（退出 1 = 缺陷不复现）。
- 闭环探针（`closure-probe.log`）：M1 的 7 条检查全过，含
  `worker: a lost capability stops the run :: calls ["object_info","queue","object_info"], phase failed, cleanup released`。

### WFP-M2 · 非空非法模板仍能产出「普通成功」的回答

**改了什么**（上游补丁 `rea_clip/vlm.py`，已重算 `.patch` 与打补丁后的 sha256）

- 模板渲染换成 `string.Formatter().parse` 的**完整括号解析**：
  只认 `duration` / `camera` / `pan` / `zoom` 四个名字；
  未知名字、属性访问 `{camera.__class__}`、下标 `{duration[0]}`、转换 `{duration!r}`、
  嵌套 `{duration:{width}}`、括号不配对 `time {duration` 与 `time }`、空字段 `{}`
  ——**一律抛错**。
- 抛错发生在**送入 tokenize 之前**：`read_shot` 不再退回内置的 `Measured global camera` 模板，
  **不再**产生 `_prompt_note` 这种「看起来成功」的记录（该机制已删除）。
- 节点**已有**的失败路径承接它：`analyze` 捕获异常 → 这一镜记 `_error`、
  `description`/`video_prompt` 为空 → 生产 `parse_video_answer` 以 `PARSE_PARTIAL` 拒绝。
  **没有**新失败 schema，**没有**改返回元组，**没有**返回正面答案。
- 不是字符串的覆盖（int / float / list / dict / bool）**不再**被 `str()` 强转成提示词：
  节点只把 `None` 归一为 `""`，其余交给 `read_shot` 拒绝。
- 空值/默认值仍走**原内置模板**，逐字节不变（`test_the_default_behaviour_without_an_override_is_unchanged`）。
- 固定图里的合法模板（`{duration:.2f}` `{camera}` `{pan:.0f}` `{zoom:+.1f}`）照旧生效。

**关闭证据**

- `lvw/tests/test_prompt_patch_tool.py`：
  `test_an_illegal_template_never_reaches_the_model`（7 种非法模板 × 抛错且
  `tokenize_calls == []`）、`test_an_override_that_is_not_a_string_is_never_coerced`、
  `test_a_valid_template_is_still_accepted`、
  `test_the_node_routes_an_illegal_template_into_the_existing_failure_path`
  （生产解析器 `PARSE_PARTIAL` 拒绝）。
- 闭环探针：M2 的 11 条检查全过。

### WFP-M3 · 部署工具会顺着链接的暂存与备份路径写

**改了什么**（`integrations/comfy/rea-video-prompt-v1/apply_prompt_patch.py`）

- **写边界整体先验证**：插件目录及其**父目录链**、每个目标所在目录、目标文件本身、
  备份目录、已存在的备份文件 —— 只要是符号链接或 Windows reparse point
  （`st_file_attributes & 0x400`）就拒绝；`input`/`optional` 之类不是字典的畸形元数据不再是崩溃。
- **独占临时文件**：目标通过 `tempfile.mkstemp` 在**自己的目录**里以 O_EXCL 方式创建的唯一临时文件
  替换，**不再**打开任何可预测的临时名；失败时只删**本次自己创建**的临时文件，
  **从不**删外来链接。
- **备份先行**：所有待写文件的备份先被创建或被验证，**然后**才替换目标；
  已存在的备份必须**逐字节等于**该文件的已知原始 sha256（不信「存在」这件事），
  备份文件是链接也拒绝。写中断后仍是 `already_applied` + `pending`，重跑可恢复。
- **只在补丁根内写**：备份目录是链接时直接拒绝，不写到根外。
- 没有变成通用文件系统平台或数据库日志；补丁根、目标文件与绑定哈希的边界不变。
- 幂等、未知版本拒绝、已安装插件不动——全部保持。

**关闭证据**

- `lvw/tests/test_prompt_patch_tool.py`：`test_a_linked_temporary_file_is_never_written_through`、
  `test_a_linked_backup_directory_is_refused`、
  `test_an_existing_backup_with_unknown_bytes_is_refused`、
  `test_a_linked_existing_backup_is_refused`、`test_a_linked_target_directory_is_refused`、
  `test_an_interrupted_apply_stays_recoverable`、`test_the_backups_hold_the_known_original_bytes`、
  `test_the_apply_leaves_no_temporary_file_behind`。
- 独审的原始文件系统探针重跑（`reviewer-probe-rerun.log`）：
  `scratch sentinel preserved: True  nodes remains a link: False`
  —— 独审断言的「哨兵被覆盖、目标变成链接」**不复现**。
- 闭环探针：M3 的 4 条检查全过（链接暂存名、链接备份目录、损坏备份、中断恢复）。

## 2. 重算的补丁与哈希

| 文件 | 原始 sha256 | 打补丁后 sha256（本轮重算） |
| --- | --- | --- |
| `nodes.py` | `f63240a920237bcb6a6642a9b2c6a6f65e096717340aa9edb6303a9f09060630` | `cd0b010e01ffc29028914029b3ec3161d403b13d612fc4a8409b067514101640` |
| `rea_clip/vlm.py` | `5d8c08b8e6852b805a2677be4d823ab4a411b8ef190ab44596374885bdabe72c` | `8f5518956283dc56eebb32e2f9f714e24e428df993182db3bb37a9f178f86f68` |

`rea-video-prompt-v1.patch` 已按新代码**重算**（工具 `--verify-patch` 逐字节比较通过）。
上游原文不变，`nodes.py` 的补丁内容只多了一处注释与去掉 `str()` 强转。

## 3. CPU 自检（原始输出在同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_engine_preview.py lvw/tests/test_video_prompt_inputs.py lvw/tests/test_prompt_patch_tool.py --tb=line` | **0** | 125 passed（`affected-tests.log`） |
| `cd lvw && PYTHONPATH=backend:tests:. python3 -B closure_probe.py` | **0** | 21 checks, 0 failed（`closure-probe.log`） |
| 独审原始探针重跑（status/worker + 文件系统两段） | 1 / 1 | 两条断言都**不再成立**＝缺陷不复现（`reviewer-probe-rerun.log`） |
| `python3 apply_prompt_patch.py --plugin-dir <已安装插件>` | **0** | 干跑，只打印清单，未写任何文件（`patch-dry-run.log`） |
| `python3 apply_prompt_patch.py --plugin-dir <已安装插件> --verify-patch rea-video-prompt-v1.patch` | **0** | 存储的补丁 == 重算的补丁（`patch-verify.log`） |
| `sha256sum <已安装插件>/nodes.py <已安装插件>/rea_clip/vlm.py` | 0 | 仍是**原始** sha256，插件目录下**没有**备份目录 → 已安装插件未被改动 |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_cleanup_review07.py --tb=line` | **0** | 230 passed —— 候选成员校验在本候选提交后恢复通过（改动 `engine_preview.py` 在**提交前**会报 `CANDIDATE_WORKTREE_MISMATCH`，这是「必须重新封存候选」的信号，不是产品退化；上一候选的同样观察保持记录） |

按要求**没有**跑全量后端套件；上面这一轮就是「受影响用例一次」。
上一候选记录的全量 634 passed / 1 条历史失败、提交前 29 条候选成员失败、50 分钟实现时长
**原样保留**，本包不改写它们。

## 4. 变更文件

- `lvw/backend/app/engine_preview.py`：三态能力门、status 的就绪/可用/原因、preflight 的拒绝、
  worker 的二次能力复查。
- `integrations/comfy/rea-video-prompt-v1/apply_prompt_patch.py`：写边界验证、独占临时文件、
  备份先行与备份校验、严格模板解析（补丁内容随之重算）。
- `integrations/comfy/rea-video-prompt-v1/rea-video-prompt-v1.patch`：按新代码重算。
- `integrations/comfy/rea-video-prompt-v1/README.md`：新哈希、模板规则与写边界的真实描述。
- `lvw/tests/test_video_prompt_inputs.py`、`lvw/tests/test_prompt_patch_tool.py`：新的公开 owner
  与能力丢失用例、模板严格校验用例、边界负例。
- `reports/wf-prompt-01/correction-01/`：本收据与原始日志。
- **未改**：`lvw/backend/app/workflows/video.json`、前端、App/runtime/provider、图片图、
  SQL、治理与计划文件、主包 packet、control 与独审报告。

## 5. 已知限制与未关闭

1. **已安装插件仍未打补丁，ComfyUI 未重载。** 新能力在重载前**不可用**；
   工作台会在提交前拒绝视频预览（`PROMPT_INPUT_UNSUPPORTED`）并说明原因，
   图片路径不受影响。**不能**声称新提示词已在真实推理中生效。
2. **没有**新的推理、**没有** A/B、**没有**准确率对比：本包**不主张**提示词优化已被验证。
3. 新增了一个错误码 `PROMPT_INPUT_UNREADABLE`，只用于「object_info 结构异常、读不出能力」，
   与「插件不支持」严格分开；既有错误码与状态 DTO 形状未变（status 只多了两个既有键的取值变化）。
4. `_run` 的能力复查在**准备输入副本之前**，因此失败时本轮没有任何临时文件需要清理；
   `cleanup_state` 为 `released`。若将来把复查挪到准备之后，清理语义需要重新证明。
5. 补丁仍绑死上游那一份；上游再变，工具拒绝而不是硬套。
6. 本包**不签** Stage PASS、**不签**人工验收、**不签**任何语义或体验结论。

## 6. 实际工具时钟

- 派发后首个工具读数约 `2026-11-29 09:37`（UTC+8），收尾约 `09:55` → 实测活跃窗口约 **18 分钟**
  （读独审 + 三条纠错 + 自检 + 收据），在本包「≤20 活跃分钟」的目标内。
  上一候选的 50 分钟原样保留；本包是**追加**纠错，不是重置。
  母授权累计额度未被动用，**没有**新的模型运行，没有第一次 429，也没有审批拒绝。

状态：**READY_FOR_REVIEW**。实现者不签 Stage、不签人工签署、不签语义 PASS；
root 按绑定范围复验后决定封存候选与部署。

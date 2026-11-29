# rea-video-prompt-v1 · 给 ComfyUI-ReaVideoBreakdown 加上可选提示词输入

WF-PROMPT-01 的上游补丁包。插件在**仓库之外**
（`C:/ComfyUI-aki-v2/ComfyUI/custom_nodes/ComfyUI-ReaVideoBreakdown`），
本目录只保存**精确、可复算的补丁**与**离线应用工具**。
不整插件复制覆盖，不改共享默认文本，不安装、不启动、不重启任何服务。

## 这个包解决什么

固定视频图（`lvw/backend/app/workflows/video.json` 的 node 4）现在带有两个提示词：
系统提示词（可见主体 / 空镜 / 可见事件的政策）与用户提示词模板（时长、运动估计、
稀疏帧声明）。上游插件原本没有这两个输入，ComfyUI 会**静默忽略**图里的这两个值，
模型仍然按内置提示词回答——于是「换了提示词」这件事不会生效，也没人知道。

补丁给 `ReaVideoBreakdown` 节点加两个**可选 STRING** 输入：

| 输入 | 默认 | 含义 |
| --- | --- | --- |
| `system_prompt` | `""` | 覆盖每个镜头的系统提示词；空 = 内置提示词，逐字节不变 |
| `user_prompt_template` | `""` | 覆盖用户提示词模板；空 = 内置模板，逐字节不变 |

`read_shot` 只在**非空合法字符串**时覆盖；空值时用内置模板，行为与原来完全一致。
**非法**的非空覆盖（未知占位符、属性/下标访问、转换符、嵌套字段、括号不配对、
既不是字符串也不是 None）在送入模型**之前**就抛出错误，走节点已有的失败记录路径，
**不会**退回内置模板，也不会产出一个「看起来成功」的回答。

## 绑定的上游版本

| 文件 | 原始 sha256 | 打补丁后 sha256 |
| --- | --- | --- |
| `nodes.py` | `f63240a920237bcb6a6642a9b2c6a6f65e096717340aa9edb6303a9f09060630` | `cd0b010e01ffc29028914029b3ec3161d403b13d612fc4a8409b067514101640` |
| `rea_clip/vlm.py` | `5d8c08b8e6852b805a2677be4d823ab4a411b8ef190ab44596374885bdabe72c` | `8f5518956283dc56eebb32e2f9f714e24e428df993182db3bb37a9f178f86f68` |

其它文件（`nodes_v3.py`、`rea_clip/shots.py`、`rea_clip/report.py`、`__init__.py`）**不改**。

## 用法

```sh
# 1. 干跑：只打印清单，什么都不写（默认行为）
python3 apply_prompt_patch.py --plugin-dir /mnt/c/ComfyUI-aki-v2/ComfyUI/custom_nodes/ComfyUI-ReaVideoBreakdown

# 2. 明确应用：先备份，再写这两个文件
python3 apply_prompt_patch.py --plugin-dir <插件目录> --apply

# 3. 复算补丁：重新生成 unified diff，并与本目录里的补丁逐字节比较
python3 apply_prompt_patch.py --plugin-dir <插件目录> --verify-patch rea-video-prompt-v1.patch
```

插件目录的取法：`--plugin-dir` > 环境变量 `LVW_REA_VIDEO_PLUGIN_DIR` > 默认的本机路径。
工具**不会**去猜目录，也不会去扫描别的安装。

`rea-video-prompt-v1.patch` 是由工具**重算**出来的 unified diff（不是手写的），
`--verify-patch` 会逐字节比较它与重算结果。上游文件是 CRLF，diff 以换行归一后的内容为准，
工具写回时保留原来的 CRLF。

## 工具的边界

- **默认干跑。** 只有显式 `--apply` 才写文件。
- **先备份。** 备份写在插件目录下的 `.rea-video-prompt-v1-backup/`，
  文件名带原始 sha256 的前 12 位，内容是打补丁前的原始字节。
- **先备份再替换。** 所有待写文件的备份先被创建或被验证，**然后**才替换目标文件；
  中途被打断的 apply 因此始终可恢复（已写的文件是 `already_applied`，没写的仍是 `pending`）。
- **已有的备份不被信任。** 已存在的备份必须**逐字节等于**该文件的已知原始 sha256，
  否则拒绝；备份文件本身是链接也拒绝。
- **幂等。** 已经打过补丁的文件被报告为 `already_applied`，不再写。
- **拒绝未知版本。** sha256 既不是原始值也不是打补丁后的值 → 拒绝，不猜。
- **拒绝链接。** 插件目录、它的父目录、每个目标所在的目录、目标文件本身、
  备份目录、已存在的备份文件，只要是符号链接或 Windows reparse point 就拒绝。
- **独占的临时文件。** 目标文件通过 `tempfile.mkstemp` 在**自己的目录**里以独占方式
  创建的唯一临时文件替换；不会打开任何可预测的临时名，因此预置在那里的链接不会被写穿；
  失败时只删除**本次自己创建**的临时文件。
- **打印清单。** 每个文件的新旧 sha256、备份路径、动作都写出来。

## 模板规则

`user_prompt_template` 只能使用四个占位符：

| 占位符 | 来源 |
| --- | --- |
| `{duration}` | 这个镜头的时长（秒） |
| `{camera}` | 工作流报告的全局运动标签 |
| `{pan}` | 全局平移估计，px/s |
| `{zoom}` | 全局推拉估计，%/s |

渲染用 `string.Formatter` 做**完整**的括号解析：只认这四个名字，
格式说明只交给 Python 标准格式化器，**没有** `eval`、**没有** `exec`、
**没有**导入、**没有**文件路径。
不认识的名字、属性访问（`{camera.__class__}`）、下标访问（`{duration[0]}`）、
转换符（`{duration!r}`）、嵌套字段（`{duration:{width}}`）、括号不配对
（`time {duration`、`time }`）与空字段（`{}`）**一律拒绝并抛错**，
不会退回内置模板，也不会悄悄变成别的东西。

## 部署与生效（本包不做）

补丁应用之后，**已经运行的 ComfyUI 进程不会自动获得新能力**：
节点输入表是加载时登记的。本包**不安装、不启动、不重启**任何服务。

在 ComfyUI 重载之前：

- 工作台在提交前就会拒绝视频预览，错误码 `PROMPT_INPUT_UNSUPPORTED`，
  并说明「插件没有提示词输入，需要先安装补丁并重载 ComfyUI」；
- 图片路径不用这个节点，不受影响；
- **不能**因为图里带了提示词就声称新提示词已经生效。

## 已知限制

1. 本包**没有**新的推理、**没有** A/B、**没有**准确率对比，
   因此**不**主张提示词优化已被验证。
2. 补丁只改这两个文件。插件的其它行为、模型、采样、温度、种子都保持原样。
3. `nodes.py` 与 `rea_clip/vlm.py` 的上游若再变化，工具会拒绝而不是硬套。

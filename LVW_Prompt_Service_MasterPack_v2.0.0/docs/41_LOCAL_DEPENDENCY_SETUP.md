# 本机依赖清单与 Agent 安装指引

状态：R0 的候选执行指引；当前本机路线已按 [ADR-27](adr/ADR-27-USER-MANAGED-LOCAL-DEPENDENCIES.md) 调整。清单是包级说明，不是全平台 SBOM，也不证明依赖已安装或 Stage 已通过。

## 用户要准备的组件

| 类别 | 包/组件 | 版本依据 | 用途与检查 |
|---|---|---|---|
| 系统 | Windows + WSL2 Ubuntu（当前验证目标） | 以当前实际环境记录为准 | 启动器调用 `wsl.exe`/`wslpath`；不宣称已验证其他发行版或第二台机器 |
| 服务端 | Python 3.12+；`fastapi`、`httpx`、`pillow`、`pydantic`、`jsonschema`、`python-multipart`、`uvicorn` | 直接依赖范围见 `lvw/pyproject.toml` | WSL 后端；安装前检查 Python 版本与项目隔离环境 |
| 测试（可选） | `pytest` | 见 `lvw/pyproject.toml` 的 `test` extra | 开发/验证使用，不是用户运行前置 |
| 视频 CLI | `ffmpeg`、`ffprobe` | 用户发行版仓库提供；逐机记录 `-version` 输出 | 视频 probe/抽帧；两项均需从实际后端 PATH 找到 |
| 前端构建（可选） | Node.js、npm、React、React DOM、TypeScript、Vite、tsx | 包版本见 `lvw/frontend/package.json` 与 `package-lock.json` | 仅开发构建/测试；已交付的 `dist` 运行不要求 Node/npm |
| 推理引擎 | 本地 ComfyUI 服务及本项目固定工作流所需节点 | 按 `integrations/comfy/` 与本机 ComfyUI 节点管理器清单核对 | V1/V2 主路线；LVW 不自动安装 ComfyUI 或节点 |
| Comfy 自定义节点 | `ComfyUI-ReaVideoBreakdown`、`ComfyUI-Custom-Scripts` | 版本/commit 由本机 Agent 记录，不由 LVW 自动升级 | 分别提供视频拆镜和 `ShowText|pysssss` 节点；只补工作流实际需要的节点包 |
| ReaVideoBreakdown 直接 Python 依赖 | `numpy`、`opencv-python-headless` | 以该节点仓库 `requirements.txt` 为准；版本由 ComfyUI 环境解析 | 在 ComfyUI 自己的 Python 环境中检查，不装进 LVW WSL venv |
| Comfy 推理运行时 | `torch`、`av`、`comfy_kitchen` | 由本机 ComfyUI 安装管理；登记实测版本，不单独覆盖升级 | 工作流/视频/量化执行依赖；当前 `comfy_kitchen` 版本与模型转换信息有差异，需报告版本，不自动强制改版 |
| 模型 | `Qwen3.5-9B-abliterated_int8_convrot.safetensors` | 以当前已核验本机模型记录/哈希为准 | 外置模型；绝不由启动器或 Skill 下载 |

清单来源：服务端依赖来自项目声明文件；ComfyUI 节点、模型和工作流以仓库集成说明及本机实际注册状态为准。每台机器的安装 Agent 应将“声明要求”“已发现”“本次补装”分开汇报。

## 用户本机 Agent Skill

仓库级 Agent 指引位于 [`skills/lvw-local-dependency-setup/SKILL.md`](../skills/lvw-local-dependency-setup/SKILL.md)。用户在本机终端要求“检查/补齐 LVW 依赖”时，Agent：

1. 读取本文件、`plans/local-dependency-manifest.json` 和 `AGENTS.md`，先只读检测现有环境。
2. 对缺失项给出包名、目标环境、安装命令和预计下载量；依照本机用户委派执行安装，不重复安装已有合格组件。
3. 不下载模型、不更换模型、不安装云服务、不启动可见浏览器；不更新整个系统或 ComfyUI。
4. 对 Python 包优先使用项目隔离环境；FFmpeg/ffprobe 使用用户当前 Linux 发行版包管理器的 `ffmpeg` 包。不得用同名 Python wrapper 冒充 CLI。
5. 安装后记录 `python --version`、直接包版本、`ffmpeg -version`、`ffprobe -version`、实际可执行路径和退出码；然后只做一次后端启动/健康检查及视频 CLI 冒烟检查。
6. 失败时保留原始输出并停止，不循环换源/升级/重装。没有第二台机器时明确注明“未做跨机器兼容验证”。

## 当前已知边界

- 当前 WSL 证据观察到系统 `ffmpeg`/`ffprobe`；它只描述本机，不证明 Windows ComfyUI Python 与 WSL 服务端共用同一套媒体二进制。
- ComfyUI 的节点使用其独立 Python 环境。已有 2026-12-01 本机快照观察到 NumPy 1.26.4、OpenCV Python 4.11.0.86、PyAV 18.0.0、Torch 2.9.0+cu130、imageio-ffmpeg 0.6.0 与 comfy_kitchen 0.2.41；其中 `ComfyUI-ReaVideoBreakdown` 声明 `opencv-python-headless`，而本机分发包名为 `opencv-python`；模型头部转换信息写 comfy_kitchen 0.2.35。它们只是当时的包/元数据观察，不证明兼容或不兼容。Agent 检查直接包即可，不自动升级/降级，也不把 Python 包冒充 LVW 后端 PATH 中的 `ffmpeg`/`ffprobe` CLI。
- 不捆绑 FFmpeg 二进制。本项目历史 LGPL 候选、PE 导入审计及旧路线 C 的来源文件继续留档，不作为本机 Agent 安装依赖的必要步骤。
- 当前依赖清单没有为第三方所有组合做兼容性矩阵；只报告本机实际检查结果。

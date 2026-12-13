---
name: lvw-local-dependency-setup
description: 检查并补齐用户本机 LocalViewWorkbench 的包级运行依赖。
---

# LVW 本机依赖安装 Skill

## 适用范围

只在用户当前终端明确要求为 LVW 检查、补齐或安装本机依赖时使用。权威清单为 `docs/41_LOCAL_DEPENDENCY_SETUP.md` 与 `plans/local-dependency-manifest.json`；用户环境由当前工作区的 `AGENTS.md` 约束。

## 流程

1. 只读检查 OS/WSL、Python 3.12+、项目直接 Python 包、`ffmpeg`/`ffprobe`、ComfyUI URL/节点注册以及固定模型是否已存在。不要打印凭据或绝对私人素材路径。
2. 仅检查清单中的直接依赖和运行时组件；不解析或穷举所有传递 DLL/系统库，不扫描无关目录。
3. 对已满足的项不操作。缺失项按当前用户的本机安装指令补齐：Python 使用项目隔离环境；Ubuntu/WSL 的 FFmpeg CLI 使用 `apt install ffmpeg`；前端 Node 工具仅在用户要求开发构建时安装。
4. 不下载视觉模型，不自动升级 ComfyUI、驱动、CUDA、PyTorch 或系统发行版，不从云端切换推理。
5. 安装前后记录包名、版本、实际可执行路径、命令退出码和环境。安装后只执行一次后端 `/health` 和 FFmpeg/ffprobe CLI 冒烟检查；不擅自启动 GPU 推理。
6. 遇到权限/审批拒绝、包管理器错误或一次安装失败，保留原始错误并停止；不循环重试、换源或静默换版本。

## 结果状态

逐项报告 `PRESENT`、`INSTALLED_THIS_RUN`、`UNAVAILABLE` 或 `NOT_CHECKED`。跨机器兼容性标记 `NOT_TESTED`，不能根据本机通过推断其他机器可用。

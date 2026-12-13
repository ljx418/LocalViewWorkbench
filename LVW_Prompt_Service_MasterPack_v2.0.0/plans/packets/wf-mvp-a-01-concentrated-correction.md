# WF-MVP-A-01：已批准方案A集中纠偏包

依据：concentrated-closeout-a.approval.json、ADR-25及comfy-primary-to-v1-human-goal.md。本包不重做路线规划，单包处理原质量/页面时序/预算三项Major；本次派发先源码与CPU准备，不启动任何服务、浏览器或模型。

## 基线与owner

权威包 /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0，主HEAD3ea46db5；原实现工作区 /home/administrator/orca/workspaces/LocalViewWorkbench/lvw-wf-mvp-01 的a7498111与主HEAD的Git tree均为e25b136d330452d952de54cba0a308b53e6918e4，允许沿该等价树接续，不reset/checkout或覆盖未知WIP。Claude唯一实现；root所有权/合同/有限运行封存；独审只读集中关键增量。

## 文件范围

产品包内允许：lvw/backend/app/workflows/video.json；确有必要时lvw/backend/app/engine_preview.py中该图提示输入/来源的局部兼容校验，不能换接口或改其资源owner；lvw/tests/test_engine_preview.py中受影响测试。现有实际提示词文档副本按需同步，以最终图为准。图片图、provider.py、模型/插件文件、DB/strict Job、全局授权规则、清理owner、原固定manifest全部禁止修改。

工具范围：仅新目录reports/wf-mvp-a-01/concentrated-correction下复用既有root-executor-03的runner/accounting/browser_case副本、其小型CPU测试、准备脚本/日志/收据。旧root-executor各代、run01/02/03、母账本和旧授权只读，禁止新造通用Harness或改审批/权限设置。

## 三项行为与Oracle

Q：视频user_prompt_template不再发送camera/pan/zoom估计及具体速度；原Rea输出估计和unverified来源保留，不改插件或将raw重写。系统/字段提示区分可见画幅变化、主体运动与无法确认的相机机制；没有证据的手指数量/方向/完整动作不补全，unknown放入现有字符串。不要包含测试样本答案或把所有动作统一标未知，不改变8fps/640/3帧每镜头/模型参数。检查生产实际固定图，不只搜提示词常量。

UI：修browser_case的adopt_pending，统一有界截止等待目标结果displayed或pending对应身份；显式替换后等同一prompt_id再检查卡片/五字段/编辑复制/TXT与JSON/人工稿。不要即时count后读取旧身份，不用固定sleep。CPU验证延迟发布、旧结果保留、超时及真实目标身份断言；可用旧真实DTO做CPU夹具，但不得把旧结果注入真实页面充当本次运行。实际新增只跑原视频一类、一次；图片已有证据复用，不提交图片。

Budget：准备阶段给出母账本只读查询和包级占用算法，旧active=2预留仍计6+6/1800+1800，run03为6/68，新增子限4/1200，总保守22/4868，不清零。封存前比对包级预算、母授权、工时、启动计数、样本及候选/工具hash。给一个恰好上限通过和one-over拒绝的CPU负例，不改母authority代码、不增加模型预算；包级拒绝必须发生在服务启动/child reserve/model send之前。

## CPU准备与真实运行边界

原报告实现77分钟、root计提、历次审查/路线UI时间和超限保留；本次Claude源码/CPU准备最多45活跃分钟（目标40），计入批准新增2小时及原包8小时，不能新Task清零。首次429/审批拒绝停。通过后提交一个候选与收据，root一次集中核对并绑定真实运行，不逐项微包。

复用现有实际命令，针对图提示/现有解析负例、页面等待和预算check做定向CPU测试、导入/AST、必要类型/构建。无改动前端不重跑83全量前端，无关资源/模型矩阵不重跑。依赖已装，不能下载。

准备执行器只读复用run03成功的FastAPI router hook、Playwright status、原进程引用及原生EOF/Job-empty校验。sealer从既有seal_affected_recheck.py按新候选/单视频/4单位/1200秒派生，计划run04、隔离新data_root、同端口18965/18189，不能调用sealer/reserve/bind或启动runner，先交root ACK。绑定文件哈希从最终候选生成，不保留旧82候选硬编码或旧图hash；固定模型hash不改。root会在执行前实际重新核对占用和身份。单次运行失败无重试。

实际样本：reports/workflow-mvp-01/samples/v01-first6s.mp4，sha2563ac5182032cac916f81e2b41a521179d50ba77c3e0df82be4fafaf84c770f6fd；原样本仅在权威工作区存在，可只读引用其路径，不复制/提交大媒体。分析副本预期8fps/640/48帧，实际CPU复算镜头数与1+shots动作计数，不匹配4则启动前停止。固定模型Qwen3.5-9B-abliterated_int8_convrot.safetensors hash e7ba909fd9d9e2557eb566e00ffb34226706f3e7425dc3f187246382edc282f6，插件身份不变，禁止下载/替换。

## 交付

单候选commit（精确add，含必要报告/工具，不推送）、修改文件、合同变化none或明确差异、生产路径、真实测试命令/退出码/日志、实际活跃时间、准备sealer命令/依赖/样本与清理、集中风险。只READY_FOR_REVIEW；不签StagePASS，不启动真实测试。worker_done自动关闭窗口。
Placement: this machine (local), the user named it.

# Review18根因裁决：挂载识别一次完整规则

原ctx64任务/Run/预算保持。39CPU通过；review18接受native02真实六项对原实际C盘路径的证据复用。覆盖挂载选择已闭合。剩余Major为startsWith(aname=drvfs)误收drvfs-other，且未传filesystem字段。未执行该特殊挂载/错误结算，不得改写原真实通过为失败。

## 主控完整设计裁决（不是继续逐字段补丁）

既有模块仅识别本机已观察的9p/DrvFs本地驱动配置；不新建泛化mount支持：

1. 从真实有效行同时读取filesystem类型和完整options。类型必须是已观察的9p；设备名、其他文件系统，即使options含相似字符串，也不作为支持证明。
2. options按实际逗号字段与DrvFs分号配置拆分。必须有且仅有一个明确的aname配置，精确首token aname=drvfs；不是startswith，不接受drvfs-other/重复冲突aname。
3. 该配置必须有且仅有一个非空path，按已支持本机Windows本地盘前缀语义验证；未知、歧义、冲突、不可解码或非本地前缀返回None。只保留实际已有本地盘根/明确已有规则，不扩网络/UNC/相对/新平台，也不拿设备名填缺path。
4. 父与leaf有效挂载相同、parent转换严格匹配、字面leaf、nativeprobe_path及全部ACL/identity/refusal义务保持，不改C盘实际合法路径输出。未知规则在Windows collector调用前拒绝。

先按以上完整规则静态审查所有入口/分支与参数调用，给表“输入行→解析结果→collector是否调用”。本地文本夹具覆盖实际正常行、lookalike、错误FS、缺失/歧义aname/path等本规则必要负例，合并到少量参数化节点；不可每字段再起新Workpack。旧22identity/真实six不习惯性重跑。影响执行建议新规则节点+旧11_2/11_3映射+一个正常collector控制，由root确认精确集合；不完整454。

## 流程止损与分工

同一挂载模块连续两次源审发现局部缺口，根因是主控之前只写unknown原则、未冻结完整识别语法，实施再按局部问题修正。此文先完成设计裁决，范围不再扩平台。Claude只实现这张有限规则，Codex一次集中静态审查；随后独审合并一次影响运行并审查证据复用。已关闭义务不回开。任何再次同根因无进展先停下评估最小实现/依赖切分，不自动继续无限补测试或要求更多GPU授权。

允许profile内部parser、相关test和必要导航；生产nativeRuntime/provider/API/Job/189/29/预算不改。SOURCE_ONLY只AST/JSON/hash，不pytest/import/collect/repro/PowerShell/native/GPU/model/API/browser/network/原账。等root有限ACK，首次429/审批拒绝停，不循环/换路线。原Task开放不worker_done，不签Major/StagePASS。

Placement: this machine (local), current visible ClaudeCode follow-up workspace.

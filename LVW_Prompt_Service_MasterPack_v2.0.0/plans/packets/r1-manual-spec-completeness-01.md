# R1 人工规格与锁定：同 Stage 下一实施批次

基线为已独审组件候选 `6c04b260997cb514cebbbf8b8cb3eb739288b4bd`，原实现树继续保留。依据 PRD R03/R06/R07、docs14 人工与编译合同、A01/A04；不是新产品范围，也不是完整 R1 准入/出门结论。Codex 为实现 owner，后续隔离非实现者集中审查。真实运行必须另绑定有限子收据。

## 已证实与缺口

- 已证实：四来源域、technical、locked_fields 在现有 PromptSpec 中；保存/历史/重开保留完整 spec；CPU compiler 分域输出且不改输入；真实零模型双代际页面已验证导入/编辑/编译/保存/重开/导出。
- 尚缺：App 中观察/推断/unknown 主要只读，六输出编辑不能代替四域及技术字段录入；没有完整锁定交互。不得因为完整 spec 可以由 HTTP/CLI 提交便声称 React 人工路径完成。
- 真实 Comfy 采纳保存尚未运行；RUN04-QUALITY-M1 仍 OPEN。此批不补跑耗尽的 WF 质量试验，不宣称动作质量改善。

## 最小实施范围

只修改 `lvw/frontend/src/App.tsx`、`domain.ts`、`types.ts` 如有必要、对应现有测试与 styles，构建产物按最终候选生成。不改 provider、任务/数据库/资源 owner、canonical DTO/DDL、固定分母或原失败收据。

复用同一 ActiveContext，不建立第二份已保存规格。折叠的人工规格表单允许编辑观察、推断、用户依据、创作意图、unknown；用户依据保持现有 Evidence 六字段与 user_supplied/unverified，不提供“已机器核验”选项。技术信息允许构图、光线、风格、画幅、主体动作、镜头意图、节拍、时长/帧率意图；空值不得转成0或虚构事实。数值范围按 canonical schema，不在此自造新阈值。

采用明确列出的字段键提供锁定控件；锁定防止模型建议覆盖，不妨碍用户直接编辑/解锁。保留旧 spec 中未识别锁键，不静默删除；遇到无法解释的旧锁键时拒绝整体模型采纳并给出可读提示，不能假称锁定已保护。实现前在本包补齐字段键到 spec/editor 的明确映射，禁止任意路径赋值、原型键或 eval。整体采纳须先按锁值合并到新人工稿，原机器 raw/capture 不改写；显示哪些字段因锁定被保留，不把人工内容冒充模型观察。

本批键映射：mode；text_zh→naturalZh、text_en→naturalEn、negative→negative、tags→结构化tags及标签原文；domains.observation/inference/user_evidence/creative_intent/unknowns；technical.duration_seconds/aspect_ratio/fps_intent/camera_motion/subject_action/lighting/composition/style_notes/beats。独立编辑输出使用 editor.imagePrompt/editor.videoPrompt/editor.tags，最后一项同时保留 spec.tags，避免原文与规范化数组矛盾。只解释以上显式键，不遍历客户端路径。机器自己的 locked_fields 不自动变成人工锁；沿用当前人工锁列表。锁定保留整个字段，不尝试自动混合两组证据。

工作台 `lvw.unified.export/1` 在传入完整人工base的现有应用导出入口增加可选 prompt_spec，携带当前规范化 PromptSpec（含四域、技术与锁），保留既有六 outputs/source/revision/origin。无base的旧调用字节外形不变；本批不改 canonical Revision/Job、V0Result 或旧不可变JSON。该工作稿导出不是 V0Result 导入格式，也不是V2项目包。

表单变更同步 dirty/edit generation；编译请求使用当前完整规格，旧编译预览失效。延迟保存/编译/来源采纳不能覆盖较新表单编辑；保存与历史恢复沿用现有 ETag/source owner。已有导入来源、六字段独立性和服务控制不回退。模板与机器建议不比人工锁定优先；未来场景/项目配方在对应 owner 落地前不伪造已合并。

## 验证与预算

先完成源码批次，再用现有 guard/有界执行器封存候选、命令、精确节点、依赖及私有根，root ACK 后执行定向 CPU 测试/类型检查/构建。不以本包文档作为任意测试执行许可。自检覆盖真实 App handler 的四域编辑、锁后采纳、解锁、旧未知锁 fail-closed、新编辑与晚到响应、保存请求完整 spec，以及实际 compiler 输出输入不变。不要为新增表单重跑无影响 GPU 链或完整固定矩阵。

实际浏览器保存/重开仅在最终源码审查后按受影响范围派生一个零模型有限运行；已通过且无影响的组件证据按字节/调用链复用，不拼接旧失败来证明新候选。模型动作、GPU、服务启动和浏览器执行此刻均未由本源码包启动。仍保留正式 189/29、R1/M1/R2、独立质量与人工签署义务。

## 首轮集中独审纠偏（同包，旧 NO-GO 保留）

原候选 a46487b3 独立104通过但发现 R1-MS-M1：依据编号清空后可以保存，再被 canonical 编译拒绝；以及 R1-MS-m1：锁反馈只显示数量、切稿残留。一次性修正新页面 save/compile/JSON 三个提交边界，依据ID按Unicode字符1–128精确验证，错误指向条目并保留全部草稿，TXT恢复导出仍可用。去掉浏览器UTF-16 maxlength导致的合法Unicode输入误拒，不改旧服务DTO/历史兼容规则或存储快照。将已有锁标签用于反馈并在打开、新建、历史恢复/复制及新编辑清除旧反馈。定向负例覆盖空、129字符和精确128字符（含非BMP Unicode）、无请求/无JSON下载、修正后可继续，以及新建清除具体字段反馈；不新增模型运行或真实页面次数。

# 编译/窄导入一次集中纠偏

基线bfa38333，依据compiler-import-review-01的四项Major；原65/96独立通过不替代遗漏义务。本包仍是同R1、原Run和预算，Codex实现，非实现者独审；0模型/GPU/服务/浏览器/下载，候选/精确节点/原guard和执行器ACK齐备后才做CPU检查。

- M1：模式变更入口先构造完整spec，再显式修改该副本mode；不全局改specFor的历史“文稿模式优先”语义。已有spec/导入稿正常UI事件验证编译请求和保存均用新mode，旧source不改。
- M2：CompileRequest在Pydantic填默认或类型转换之前，复用冻结OpenAPI中canonical CompileRequest完整递归Schema验证；内部PromptSpec对象按实际已设置字段转回数据后走同一验证。信任的本地Schema，不接受客户Schema/路径，不联网解析。缺schema_version/不完整Evidence/模板长度及错误类型拒绝；不修改旧strict DTO。新共享input_validation.py只提供本地canonical验证及有限数字检查，不建设验证平台。
- M3：前端arrayBuffer→fatal UTF-8解码，保留BOM使其按统一策略明确拒绝，不允许TextDecoder静默去BOM/替换坏字节；有效文件的发送文本UTF-8字节与原文件一致。服务端同样拒绝BOM/非法UTF8、NaN/Infinity以及指数溢出的非有限数，覆盖旧source中嵌套帧，失败不产生shot或快照。CLI沿用严格字节读取/相同解析。无需扩接口或下载。
- M4：当前人工稿JSON导出对带服务器imported_source的稿件保留导入类型、原导入revision/digest和完整原JSON来源，且当前revision作者可为human；不再把有导入祖先的人类后代仅输出manual。旧无导入来源的人工/Comfy导出保持兼容，canonical Revision导出不变。实际App导出handler及纯导出函数均检查来源绑定和编辑文字。

允许compiler_models.py/input_validation.py/v0_import.py、App.tsx/domain.ts及直接相关测试/候选overlay说明、生成dist与收据；如需compiler.py接线只用同一验证owner。后端工作台事务/DDL/provider/旧overlay和分母不改。精确命令在新候选一次绑定；先自检普通缺陷同包修复并保留失败，再集中复核全部四项，不逐项派发。

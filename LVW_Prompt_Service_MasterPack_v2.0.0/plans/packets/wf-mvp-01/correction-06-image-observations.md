# CPU纠偏06：真实完整9B的observations映射兼容

原Claude/原树，基准df15ca123667f8c582dca727068abce9df0da863；用户CPU纠偏条件授权不变，硬限10活跃Agent分钟，只修图片解析兼容，不改固定图/模型/采样/负例阈值。原8小时与原模型累计账本不清零。

根控live-01真实图片已执行并到known terminal：prompt_id=2835f46b-c3bc-4cc6-9ca0-c27340477642，指定完整9B/图/input均绑定，2意图单位已扣；视频尚未开始。模型raw是有效中文JSON，observations为{"主体":"...","服饰":"无","配饰":"无","姿势":"无","环境":"...","光线与质感":"..."}，camera为文本值映射，正负提示词/unknowns均有效。当前parse_image_answer仅接收observations:list，故PARSE_PARTIAL。不是拒答，也不是结构垃圾。真实raw与clean terminal在主树 `reports/workflow-mvp-01/live-01/image-landscape-terminal.json`、history及terminal.json；API/浏览器/输入目录均已清理。

架构负责人对此非canonical预览输入格式作明确兼容决策：observations可为非空文本列表，或**非空且所有键/值均为非空有效文本的分类映射**；映射以稳定顺序渲染为“类别：观察”，只使用原文，不填充缺失事实。拒绝嵌套对象/列表、数字、bool、null、空key/value、_raw/_error回退键、重复标点。原list和所有原负例继续有效。这不修改strict Job/公共旧Schema，不放宽内容有效性，只接受现有工作流prompt本就允许的分类文本对象。

只改engine_preview.py的这一个parser局部、直接test与实施收据。新增CPU回归用真实raw（读取公开fixture或将其作为明确来源fixture），证明结果有描述和提示词；再覆盖上述错误类型。不得修改原raw或把旧输出当新真实模型证据，不改prompt以泄露oracle。仅跑图片parser定向负例和必要预览套件；无端点/服务/浏览器/GPU/模型/下载。提交一个新candidate，`implementation/correction-06-receipt.md`和原始日志，READY_FOR_REVIEW。无需重跑前端构建/后端无关矩阵。

root随后封存该candidate，模型真实计划允许图片**唯一一次受影响复验**和视频首次运行，各一次；不无限重试。原失败和两单位消耗保留，真实GPU权来自既有母授权与新有限child，不在本包里运行。

Placement: this machine (local), the user named it.

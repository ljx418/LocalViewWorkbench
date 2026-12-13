# 原图片兼容纠偏的单条件补漏（CPU）

原Claude/原树，基准8b73842e1fb1fcd8e3970287b553c574d1a91f6d；用户无GPU纠偏授权和原8小时不变。本包硬限5活跃Agent分钟。

原独审已确认Windows/分类映射修复，只剩一个有限键校验缺口：_observation_text对mapping key检查garbage_reason，但未像value一样检查_is_structurally_empty，导致“？！”等纯短标点key被接受。请仅在原条件加入相同结构空检查，并增加1项直接负例；真实中文类别与list兼容不变。不改prompt、模型、API/UI/视频/清理，不重构或扩新门槛。

只运行图片parser定向用例（既有-k 'observations or real_image or image_parser'，补漏测试命名应纳入）；不重跑前端/全套后端，不运行任何端点/服务/浏览器/模型/GPU/下载。一个小commit及implementation/correction-07-receipt.md，记录工具实际时钟、原始定向日志，READY_FOR_REVIEW。root随后只在最后真实证据审查中复核这一条件，不再独立打开一轮源码全审。

依据只读主树 reports/workflow-mvp-01/independent-review/compat-native-review.md（根控归档后可读；原审查树同名报告）。图片唯一一次有效复验、视频首次槽位未消耗；live-02资源忙为0提交，原失败/账本不重写。

Placement: this machine (local), the user named it.

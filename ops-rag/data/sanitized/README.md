# sanitized 目录说明

这个目录用于存放 `已经完成脱敏、可以进入知识库` 的文档。

请按主题放入子目录：

- `linux/`
- `oracle_backup_recovery/`
- `dataguard/`
- `misc/`

推荐流程：

1. 从飞书或本地笔记导出为 `md/txt`
2. 手动检查并脱敏
3. 放入对应主题目录
4. 在 `inventory_template.csv` 中登记

当前已经整理出的第一版可用文档见：

- `inventory_current.csv`

进入本目录的文档应满足：

- 不包含真实敏感信息
- 结构基本清晰
- 与第一版运维 RAG 场景相关

不建议直接放入：

- 原始工单截图
- 未处理的客户资料
- 高敏感的原始排障记录

说明：

- 原始未脱敏版本已移至 `data/raw_private/`
- 当前 `data/sanitized/` 只保留适合第一版知识库的整理后内容

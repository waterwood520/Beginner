# app 目录说明

这个目录用于放最小版运维 RAG 的实现代码。

建议按职责拆分：

- `ingest/`：文档读取、清洗、切片、建库
- `retrieval/`：embedding、向量检索
- `prompts/`：系统 Prompt 和问答模板
- `api/`：知识库导入接口、问答接口

当前阶段先不急着写复杂实现，重点是保证模块边界清楚。

当前已经落地的最小骨架包括：

- `config.py`：项目路径和切片/检索配置
- `models.py`：导入结果、chunk、检索结果等数据结构
- `runtime.py`：默认组件装配入口
- `cli.py`：本地命令行入口
- `ingest/`：扫描、二次敏感信息检查、清洗、切片、导入编排
- `retrieval/`：开发阶段 embedding、JSON 向量库、本地检索
- `prompts/`：问答 Prompt 模板
- `api/`：知识库重建与问答服务层

说明：

- 当前检索层使用的是 `DevelopmentEmbeddingProvider`，只是为了让骨架先跑通，不代表最终的真实 embedding 方案
- 当前问答服务只返回 `references + prompt_preview`，尚未接入真实大模型生成

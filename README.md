# Ops RAG Minimal

一个面向 `Linux / Oracle / Data Guard` 运维知识场景的最小版 RAG 项目。

这个项目的目标不是做一个“花哨的 Agent 展示”，而是先把一条真实、可运行、可验证、可继续扩展的知识库问答链路打扎实：

- 脱敏文档导入
- 标题感知切片
- 真实 embedding
- dense / hybrid 本地检索
- grounded answer 输出
- 第二版评测集回归
- 本地可视化演示页

## 项目亮点

- `隐私优先`
  只使用脱敏后的运维资料进入知识库，原始资料和个人学习材料不进入公开仓库。
- `真实检索链路`
  使用 `FastEmbed + Qdrant`，不是占位 embedding，也不是假向量库。
- `默认 grounded answer`
  默认基于检索证据返回答案，并附带引用来源，方便演示可解释性。
- `自带检索评测`
  内置 `retrieval_eval_v2.jsonl`，覆盖 Linux / Oracle / Data Guard / 越界拒答，可跑回归与模式对比。
- `支持 dense / hybrid 对比`
  可以在同一套评测集上直接比较 dense-only 与 hybrid 检索行为，方便讲优化思路。
- `锁冲突只读回退`
  当本地 Qdrant 被别的进程占用时，CLI 评测可退化为快照只读搜索，不会直接失效。
- `本地可视化`
  提供 Streamlit 单页演示，便于课程展示、面试讲解和项目答辩。

## 当前范围

当前公开版本已经包含：

1. 文档导入、清洗、切片、建索引
2. 真实 embedding 与本地持久化检索
3. dense / hybrid 检索模式
4. grounded answer 输出
5. OpenAI-compatible 真实生成接入
6. retrieval eval 回归与模式对比
7. 本地可视化页面

当前还未纳入默认范围：

- 多轮会话
- 多 Agent 编排
- rerank 深度优化
- answer-level 自动评测
- 真实远程 LLM 的默认启用

## 项目结构

```text
RAG/
|-- README.md
|-- requirements.txt
|-- pyproject.toml
|-- run_demo.ps1
|-- app/
|   |-- api/
|   |-- eval/
|   |-- generation/
|   |-- ingest/
|   |-- prompts/
|   |-- retrieval/
|   `-- ui/
|-- data/
|   |-- eval/
|   `-- sanitized/
`-- docs/
```

## 快速开始

### 1. 创建并激活虚拟环境

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

如果 PowerShell 阻止脚本执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 2. 安装依赖

二选一即可：

```powershell
python -m pip install -U pip
python -m pip install -r requirements.txt
```

或：

```powershell
python -m pip install -U pip
python -m pip install -e .
```

### 3. 构建本地索引

```powershell
python -m app.cli ingest --pretty
```

### 4. 运行问答

```powershell
python -m app.cli ask "如果要开启 ARCHIVELOG 最小步骤是什么" --pretty
python -m app.cli ask "Recovery Catalog 是不是必须" --pretty
python -m app.cli ask "前端首屏加载慢怎么优化" --pretty
```

### 5. 运行检索评测

```powershell
python -m app.cli eval-retrieval --pretty
python -m app.cli eval-retrieval --retrieval-mode dense --pretty
python -m app.cli eval-retrieval --retrieval-mode hybrid --pretty
python -m app.cli compare-retrieval --pretty
```

### 6. 启动本地演示页

```powershell
.\run_demo.ps1
```

或：

```powershell
python -m streamlit run app/ui/streamlit_app.py
```

### 7. 可选：接入真实大模型生成

项目默认还是 `extractive`，如果你想接入自己的 OpenAI-compatible 模型服务，推荐这样做：

1. 复制环境模板

```powershell
Copy-Item .env.example .env
```

2. 在 `.env` 中填你自己的配置

```env
RAG_GENERATION_PROVIDER=openai_compatible
RAG_GENERATION_MODEL=qwen3-max
RAG_GENERATION_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
DASHSCOPE_API_KEY=请填写你自己的密钥
RAG_GENERATION_ENABLE_THINKING=true
```

也可以不用 `DASHSCOPE_API_KEY`，改为：

```env
RAG_GENERATION_API_KEY=请填写你自己的密钥
```

3. 重新运行问答

```powershell
python -m app.cli ask "如果要开启 ARCHIVELOG 最小步骤是什么" --pretty
```

注意：

- 不要把真实密钥写进代码、README 或提交记录
- `.env` 已被 `.gitignore` 忽略
- 如果你曾在聊天、截图或日志里暴露过密钥，建议尽快去平台控制台轮换

## 推荐演示顺序

1. 先重建索引
2. 演示一个操作型问题
3. 演示一个概念型问题
4. 演示一个越界拒答问题
5. 运行评测，证明项目具备最小可验证性

更详细的说明见：

- [快速开始说明](docs/quickstart_cn.md)
- [公开演示手册](docs/demo_cn.md)
- [模型接入说明](docs/generation_setup_cn.md)
- [检索调优说明](docs/retrieval_tuning_v12_cn.md)

## 评测集

当前仓库包含两套 retrieval eval 数据集：

- 路径：
  - `data/eval/retrieval_eval_v1.jsonl`
  - `data/eval/retrieval_eval_v2.jsonl`
- 覆盖：
  - Linux 运维问题
  - Oracle 备份恢复问题
  - Data Guard 问题
  - 越界拒答问题

当前默认使用 `v2`，共 `53` 条样本。

## 公开数据说明

仓库中保留的是可公开展示的脱敏数据与演示样本。

不会进入公开仓库的内容包括：

- 个人学习资料
- 未脱敏原始文档
- 个人简历
- 内部过程文档
- 本地索引、缓存、日志等运行产物

## 文档导航

- [docs/README.md](docs/README.md)
- [docs/quickstart_cn.md](docs/quickstart_cn.md)
- [docs/demo_cn.md](docs/demo_cn.md)
- [docs/open_source_release_cn.md](docs/open_source_release_cn.md)
- [docs/generation_setup_cn.md](docs/generation_setup_cn.md)
- [docs/retrieval_tuning_v12_cn.md](docs/retrieval_tuning_v12_cn.md)

## 已知限制

- Qdrant 本地目录模式仍不适合多个独立进程并发写入
- 当前已经支持“被占用时的只读快照回退”，但写入类操作仍需要独占本地向量目录
- 当前评测集属于高质量小规模回归，不是完整 benchmark
- 真实远程 LLM 生成能力默认关闭，启用后需要你自己提供兼容 OpenAI API 的模型配置与密钥

## 后续可扩展方向

1. 接入真实模型服务，形成完整 retrieval + generation 闭环
2. 扩展评测集并加入 answer-level eval
3. 增加 rerank / hybrid search
4. 继续演进到运维 Agent

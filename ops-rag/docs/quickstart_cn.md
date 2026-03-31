# 快速开始

## 1. 进入项目目录

```powershell
cd C:\Users\HP\Desktop\RAG
```

## 2. 创建并激活虚拟环境

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

如果激活脚本被限制：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 3. 安装依赖

推荐优先使用：

```powershell
python -m pip install -U pip
python -m pip install -r requirements.txt
```

也可以使用：

```powershell
python -m pip install -U pip
python -m pip install -e .
```

## 4. 重建索引

```powershell
python -m app.cli ingest --pretty
```

## 5. 提问验证

```powershell
python -m app.cli ask "如果要开启 ARCHIVELOG 最小步骤是什么" --pretty
python -m app.cli ask "Recovery Catalog 是不是必须" --pretty
python -m app.cli ask "前端首屏加载慢怎么优化" --pretty
```

## 6. 运行评测

```powershell
python -m app.cli eval-retrieval --pretty
python -m app.cli eval-retrieval --retrieval-mode dense --pretty
python -m app.cli eval-retrieval --retrieval-mode hybrid --pretty
python -m app.cli compare-retrieval --pretty
```

## 7. 打开可视化页面

```powershell
.\run_demo.ps1
```

或：

```powershell
python -m streamlit run app/ui/streamlit_app.py
```

## 8. 可选：开启真实大模型回答

项目默认使用 `extractive`，如果你想接入自己的 OpenAI-compatible 模型服务：

1. 复制模板

```powershell
Copy-Item .env.example .env
```

2. 编辑 `.env`

```env
RAG_GENERATION_PROVIDER=openai_compatible
RAG_GENERATION_MODEL=qwen3-max
RAG_GENERATION_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
DASHSCOPE_API_KEY=请填写你自己的密钥
RAG_GENERATION_ENABLE_THINKING=true
```

3. 重新执行问答

```powershell
python -m app.cli ask "Recovery Catalog 是不是必须" --pretty
```

## 9. 推荐检查点

- `eval-retrieval` 默认会跑 `data/eval/retrieval_eval_v2.jsonl`
- 当前 `v2` 题集共 `53` 条样本
- 如果本地 Qdrant 正被别的进程占用，评测会自动退化为快照只读搜索
- 不要把真实密钥提交到仓库；`.env` 默认已忽略

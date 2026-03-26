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
```

## 7. 打开可视化页面

```powershell
.\run_demo.ps1
```

或：

```powershell
python -m streamlit run app/ui/streamlit_app.py
```

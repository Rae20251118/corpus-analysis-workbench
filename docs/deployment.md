# 在线 Demo 部署指南（Streamlit Community Cloud）

本页说明如何把 CorpusPilot 部署成一个可公开访问的在线 Demo。部署后，访问者无需安装任何软件，在浏览器里就能上传语料、跑词频 / KWIC / n-gram / 搭配 / 关键词分析，并与内置研究助手对话。

## 1. 前提

- 你的 GitHub 仓库是 **public**（Streamlit Community Cloud 免费版要求公开仓库）。
- 一个 [Streamlit](https://share.streamlit.io/) 账号（可用 GitHub 直接登录，免费）。
- 本仓库已推送到 GitHub 的 `main` 分支（含本目录的 `requirements.txt` 和 `.streamlit/config.toml`）。

## 2. 部署步骤

1. 打开 <https://share.streamlit.io/>，登录。
2. 点右上角 **New app** → **From existing repo**。
3. Repository 选 `Rae20251118/corpus-analysis-workbench`，Branch 选 `main`，Main file path 填 `app.py`。
4. 点 **Deploy**。首次构建约需几分钟（安装依赖）。
5. 构建完成后会得到一个 `https://<你的应用名>.streamlit.app` 的公开地址，可直接分享。

> Streamlit Cloud 会自动读取仓库根目录的 `requirements.txt`。本仓库已把 OCR 与向量检索等重依赖移到 `requirements-rag.txt`，核心 Demo 用轻量依赖即可在免费实例（1 GB 内存）上稳定运行。

## 3. Demo 里能做什么

- 在「研究工作台」拖入 TXT / DOCX / PDF / Markdown，或直接试用内置新闻示例。
- 词频、KWIC 检索、1–3 元组、单节点搭配（MI / T-score / LogDice）、两组语料关键词（G²）。
- 逐句标注（中英文）、研究方法卡片检索、结果导出 Excel。
- 右侧「研究助手」可用自然语言提问；不接模型时也能走本地方案，接入模型后可完成更复杂的规划与核对。

## 4. 关于模型

Demo **不带任何平台密钥**。访客如需模型能力，在界面「模型」里填入自己的 DeepSeek / 阿里云百炼 / 自定义兼容接口的 API Key（仅保存在当前浏览器会话，不落盘、不上传）。这不影响词频、KWIC 等确定性分析——那些完全在本机计算。

## 5. 免费实例的已知限制

- **OCR（扫描件 / 图片识别）与向量检索未安装**：两者被移到 `requirements-rag.txt`，免费实例默认不装。上传图片或扫描 PDF 会提示需要完整版。
- 免费实例空闲一段时间会休眠，冷启动需几十秒。
- 每次会话的文件与结果不跨会话保留（本产品本就是「本地优先」，云端仅作体验）。

## 6. 本地完整版

需要 OCR / RAG 等完整能力时，仍建议本地运行：

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-rag.txt   # OCR + 向量检索
python -m research.language_data
python -m streamlit run app.py
```

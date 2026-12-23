# 在线 Demo 部署指南（Streamlit Community Cloud）

本页说明如何把 CorpusPilot 部署成一个可公开访问的在线 Demo。部署后，访问者无需安装任何软件，在浏览器里就能上传语料、跑词频 / KWIC / n-gram / 搭配 / 关键词分析，并与内置研究助手对话。

## 1. 前提

- 你的 GitHub 仓库是 **public**（Streamlit Community Cloud 免费版要求公开仓库）。
- 一个 [Streamlit](https://share.streamlit.io/) 账号（可用 GitHub 直接登录，免费）。
- 本仓库已推送到 GitHub 的 `main` 分支（含本目录的 `requirements.txt` 和 `.streamlit/config.toml`）。

## 2. 部署步骤

1. 打开 <https://share.streamlit.io/>，登录。
2. 点右上角 **New app** → **From existing repo**。
3. Repository 选 `RaeLin2121/CorpusPilot`，Branch 选 `main`，Main file path 填 `app.py`。
4. 点 **Deploy**。首次构建约需几分钟（安装依赖）。
5. 构建完成后会得到一个 `https://<你的应用名>.streamlit.app` 的公开地址，可直接分享。

> Streamlit Cloud 会自动读取仓库根目录的 `requirements.txt`。OCR（rapidocr + onnxruntime）与 BGE-M3 向量检索的依赖都已包含其中；预构建的向量索引（passages、Chroma 集合、nltk 标注数据）随仓库发布，只有约 570 MB 的 BGE-M3 权重会在首次启动时从 Hugging Face 下载（约 1 分钟，之后缓存在实例里）。

## 3. Demo 里能做什么

- 在「研究工作台」拖入 TXT / DOCX / PDF / Markdown，或直接试用内置新闻示例。
- 图片与扫描件可走本地 OCR 文字识别（首次识别会自动加载内置的 OCR 模型）。
- 词频、KWIC 检索、1–3 元组、单节点搭配（MI / T-score / LogDice）、两组语料关键词（G²）。
- 方法卡与文献支持关键词 + BGE-M3 语义混合检索（实例首次启动需下载一次模型）。
- 逐句标注（中英文）、研究方法卡片检索、结果导出 Excel。
- 右侧「研究助手」可用自然语言提问；不接模型时也能走本地方案，接入模型后可完成更复杂的规划与核对。

## 4. 关于模型

Demo **不带任何平台密钥**。访客如需模型能力，在界面「模型」里填入自己的 DeepSeek / 阿里云百炼 / 自定义兼容接口的 API Key（仅保存在当前浏览器会话，不落盘、不上传）。这不影响词频、KWIC 等确定性分析——那些完全在本机计算。

## 5. 免费实例的已知限制

- 首次启动 / 重启实例时需要下载约 570 MB 的 BGE-M3 模型，第一次打开会慢一会儿。
- 免费实例资源上限约为 2.7 GB 内存；加载 BGE-M3 后内存占用较高，可能变慢（可在「系统」里关闭语义检索，回退到关键词检索）。
- 免费实例空闲一段时间会休眠，冷启动需几十秒。
- 每次会话的文件与结果不跨会话保留（本产品本就是「本地优先」，云端仅作体验）。

## 6. 本地完整版

本地运行与线上一致：

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

`requirements-rag.txt` 保留为兼容别名（内容就是 `-r requirements.txt`）。需要自行重建向量索引时：

```powershell
python -m research.build --download --vectors --low-memory
```

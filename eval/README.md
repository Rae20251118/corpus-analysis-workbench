# 模型评测（eval/）

这个目录实现 PRD「AI 评测方案」的自动化评测，分两部分：

- **Part A — 模型任务规划评测**：`run_eval.py` 用真实 DeepSeek 模型跑 `eval/testset.json` 里 7 类共 18 条测试用例，评测工具选择准确率、参数提取准确率、结构化输出成功率、任务完成率、追问/越界处理。
- **Part B — 确定性统计验证**：`deterministic.py` 直接调用 `core/` 分析函数，对 `sample_data/` 产出真实统计数字并校验可复现性与数据完整性，无需模型、无需联网。

## 快速开始

```powershell
# 1. 确定性统计（无需 Key）
python eval/deterministic.py

# 2. 模型评测（需要 DeepSeek Key，仅读取环境变量，不落盘）
$env:DEEPSEEK_API_KEY = "sk-..."
python eval/run_eval.py

# 3. 验证评测脚本（无需 Key、不调用模型，输出标记为 DRY-RUN）
python eval/smoke_test.py
```

可选环境变量：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | 无（必填） | DeepSeek 开放平台 API Key |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | 兼容 Chat Completions 的服务地址 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 模型 ID（可改 `deepseek-flash` 等） |

## 输出

- `eval/deterministic.json` — Part B 的真实统计数字。
- `eval/results.json` — Part A 每条用例的原始返回与判定、汇总指标。
- `../MODEL_EVALUATION_REPORT.md` — 合并两部分生成的最终评测报告。

## 测试集设计

`testset.json` 每个用例包含期望的工具集、关键参数和判定标准（`expect` 为 `steps` / `questions` / `unsupported`）。期望值依据 PRD 的工具清单与问题表述手工标注，可直接审计。

判定标准：

- `steps`：模型返回的工具集与期望一致、关键参数无误、方案可执行。
- `questions`：需求不明确或参数缺失时，模型应追问而不直接执行。
- `unsupported`：超出能力范围时，模型应标记不支持而不臆造结果。

## 注意

评测脚本通过 `research.assistant.advise()` 走真实规划链路（含 Pydantic 结构化校验与一次修正重试），不重新实现任何规划逻辑。API Key 只从环境变量读取，绝不写入结果或报告。

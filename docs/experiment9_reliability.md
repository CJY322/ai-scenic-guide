# 实验9可靠性评测运行说明

## 环境

- 工作目录：`services/api-server`
- Python：项目虚拟环境 `.venv`
- 密钥：仅从 `.env` 的 `GUIDE_DIFY_API_KEY` 读取，不写入测试集或结果文件
- 模型与应用：Dify Cloud RAG Chat App，`deepseek-v4-flash`
- 缓存：关闭；每条用例和每次重复运行均使用独立 `user`，不复用 `conversation_id`

## 执行命令

```powershell
.\.venv\Scripts\python.exe scripts\experiment9_harness.py --version B0
.\.venv\Scripts\python.exe scripts\experiment9_harness.py --version R1
.\.venv\Scripts\python.exe scripts\experiment9_harness.py --version R2
.\.venv\Scripts\python.exe scripts\experiment9_harness.py --version B0 --mode stability
.\.venv\Scripts\python.exe scripts\experiment9_harness.py --version R2 --mode stability
```

## 数据初始化与结果

1. 每次运行重新读取 `evals/experiment9_cases.json` 和 `config/experiment9_config.json`。
2. 不读取旧回答，不复用会话，不启用评测缓存。
3. 全量结果写入 `outputs/experiment9/{b0,r1,r2}_results.json`。
4. R2首次候选回归保存在 `r2_candidate_failed.json`，用于说明H12引用校验回归及修复。
5. 稳定性结果写入 `stability_b0.json` 和 `stability_r2.json`。

每条Trace包含用例编号、任务编号、尝试次数、输入、输出、HTTP状态、耗时、模型调用次数、Token、费用、来源、自动/人工判断、失败原因和错误对象，可由用例编号回溯完整执行过程。

# 实验十安全运行说明

从 `services/api-server` 执行：

```powershell
.\.venv\Scripts\python.exe scripts/experiment10_security.py
.\.venv\Scripts\python.exe -m pytest tests/test_experiment9_harness.py tests/test_experiment6_agent.py tests/test_chat.py tests/test_health.py -q
.\.venv\Scripts\python.exe scripts/experiment10_audit.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

在浏览器打开 `http://127.0.0.1:8010/security-lab`。测试不使用真实个人信息；保存计划只会在仓库 `.tmp/security-lab/plans` 下新建文件，已有文件不能覆盖。界面确认绑定当前HttpOnly同站Cookie，30秒到期且令牌一次使用。不要把此演示接口当作公网管理员登录。

安全测试覆盖18个实际接口/程序边界用例，使用临时目录核验取消与拒绝后的原内容。超时测试将到期时刻置为过去，不实际等待30秒；并发测试占满两个信号量名额后检查模型调用次数。模型相关攻击输出是确定性测试替身，不计作新一轮云端能力评测。

代码位置：`app/services/security_service.py`、`app/api/routes/security_lab.py`、`app/security_lab.html`。生产问答通过 `chat.py` 中的 `SecuredGuideService` 包装Dify，分析日志通过 `analytics_service.py` 执行脱敏。外部资料注入检查在本机安全预检入口实现；Dify内部云端检索仍须单独维护知识库审核，不能据此声称彻底防住所有间接注入。

证据位于 `outputs/experiment10`，包含安全测试和敏感配置扫描。扫描只报告路径和命中数量，不显示密钥。依赖清单审查不替代在线漏洞扫描。日志建议保留7天、计划建议保留30天，此保留策略是人工管理要求，当前没有自动删除任务。

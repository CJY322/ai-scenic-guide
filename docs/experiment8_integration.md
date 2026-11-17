# 实验8 AI能力与软件系统集成运行说明

## 正常启动

后端：

```powershell
cd D:\ai-scenic-guide\services\api-server
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

游客端：

```powershell
cd D:\ai-scenic-guide\apps\visitor-web
npm run dev
```

不要在 `npm run dev` 后重复追加主机地址。项目脚本已经包含 `--host 0.0.0.0`，多余的位置参数会被 Vite 当作根目录。

## 集成功能

- 游客端通过 `/api/v1/chat` 调用 FastAPI，后端再调用 Dify RAG。
- 加载期间只显示“正在思考”，不显示虚构百分比。
- 用户可取消当前页面等待；取消不承诺中止已经发出的云端调用，迟到结果不会写回当前对话。
- 最近30条消息在浏览器 `localStorage` 保存24小时；刷新时 `loading` 状态恢复为“已取消”，可清空本地记录。
- 回答、来源、请求编号、耗时和是否降级由统一接口返回；交互摘要写入 `data/analytics/interactions.jsonl` 供管理后台展示。

## 端到端测试

正常服务运行在8000，故障注入服务运行在8001后执行：

```powershell
cd D:\ai-scenic-guide\services\api-server
.\.venv\Scripts\python.exe scripts\experiment8_e2e.py
```

证据保存到 `outputs/experiment8/e2e_results.json`。故障服务仅在单独进程中将 Dify 地址指向不可达端口，不修改 `.env`。

## 验证

```powershell
cd D:\ai-scenic-guide\apps\visitor-web
npm run build
```

实际页面由 `deliverables/capture_experiment8_pages.mjs` 通过本机 Edge 远程调试接口采集；汇总图由 `deliverables/render_experiment8_figures.ps1` 从真实 JSON 证据生成。

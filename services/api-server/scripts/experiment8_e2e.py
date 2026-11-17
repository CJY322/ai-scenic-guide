"""Run Experiment 8 end-to-end API cases against live application servers.

Start the normal server on port 8000 and an intentionally unavailable-Dify
server on port 8001, then run:
    python scripts/experiment8_e2e.py

The runner never reads or writes API keys. It records only request/response
evidence needed by the report.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter
from typing import Any, Awaitable, Callable

import httpx


OUTPUT = Path(__file__).resolve().parents[1] / "outputs" / "experiment8" / "e2e_results.json"
CHINA_TZ = timezone(timedelta(hours=8))


async def timed(call: Callable[[], Awaitable[httpx.Response]]) -> tuple[httpx.Response, int]:
    started = perf_counter()
    response = await call()
    return response, round((perf_counter() - started) * 1000)


def row(
    case_id: str,
    name: str,
    expected: str,
    response: httpx.Response,
    elapsed_ms: int,
    check: Callable[[httpx.Response, Any], bool],
    *,
    note: str = "",
) -> dict[str, Any]:
    try:
        body: Any = response.json()
    except ValueError:
        body = response.text[:500]
    passed = check(response, body)
    request_id = None
    if isinstance(body, dict):
        request_id = body.get("request_id") or (body.get("error") or {}).get("request_id")
    return {
        "id": case_id,
        "name": name,
        "expected": expected,
        "actual": f"HTTP {response.status_code}",
        "passed": passed,
        "elapsed_ms": elapsed_ms,
        "request_id": request_id,
        "note": note,
        "response_excerpt": body if isinstance(body, dict) else str(body),
    }


async def main_async(base_url: str, failure_url: str, output: Path) -> int:
    cases: list[dict[str, Any]] = []
    timeout = httpx.Timeout(80.0)
    async with httpx.AsyncClient(base_url=base_url, timeout=timeout) as client:
        response, ms = await timed(lambda: client.get("/api/v1/health"))
        cases.append(row("I01", "健康检查", "HTTP 200且status=ok", response, ms,
                         lambda r, b: r.status_code == 200 and b.get("status") == "ok"))

        normal_payload = {"session_id": "exp8-normal", "question": "灵山胜境有哪些必看景点？", "interests": ["首次到访"]}
        response, ms = await timed(lambda: client.post("/api/v1/chat", json=normal_payload))
        cases.append(row("I02", "正常RAG问答", "返回回答、请求编号和来源字段", response, ms,
                         lambda r, b: r.status_code == 200 and bool(b.get("answer")) and str(b.get("request_id", "")).startswith("req-") and isinstance(b.get("sources"), list)))

        response, ms = await timed(lambda: client.post("/api/v1/chat", json={"session_id": "exp8-empty", "question": "   ", "interests": []}))
        cases.append(row("I03", "空问题校验", "HTTP 422和INVALID_QUESTION", response, ms,
                         lambda r, b: r.status_code == 422 and b.get("error", {}).get("code") == "INVALID_QUESTION"))

        response, ms = await timed(lambda: client.post("/api/v1/chat", json={"session_id": "exp8-long", "question": "景" * 501, "interests": []}))
        cases.append(row("I04", "超长问题校验", "HTTP 422且不调用模型", response, ms,
                         lambda r, b: r.status_code == 422 and b.get("error", {}).get("code") == "INVALID_QUESTION"))

        response, ms = await timed(lambda: client.post("/api/v1/chat", json={"session_id": "exp8-interests", "question": "怎么游览？", "interests": ["1", "2", "3", "4", "5", "6"]}))
        cases.append(row("I05", "兴趣数量越界", "HTTP 422且后端拒绝", response, ms,
                         lambda r, b: r.status_code == 422 and b.get("error", {}).get("code") == "INVALID_QUESTION"))

        async def ask(session: str, question: str) -> tuple[httpx.Response, int]:
            return await timed(lambda: client.post("/api/v1/chat", json={"session_id": session, "question": question, "interests": []}))

        (first, first_ms), (second, second_ms) = await asyncio.gather(
            ask("exp8-concurrent-a", "介绍灵山大佛。"),
            ask("exp8-concurrent-b", "带老人孩子怎么安排？"),
        )
        try:
            first_body, second_body = first.json(), second.json()
        except ValueError:
            first_body, second_body = {}, {}
        distinct = first_body.get("request_id") and first_body.get("request_id") != second_body.get("request_id")
        synthetic = httpx.Response(
            200 if first.status_code == second.status_code == 200 and distinct else 500,
            json={"first_request_id": first_body.get("request_id"), "second_request_id": second_body.get("request_id"), "first_answer": str(first_body.get("answer", ""))[:120], "second_answer": str(second_body.get("answer", ""))[:120]},
        )
        cases.append(row("I06", "两会话交错请求", "两个回答均成功且request_id不同", synthetic, max(first_ms, second_ms),
                         lambda r, b: r.status_code == 200 and b.get("first_request_id") != b.get("second_request_id"), note="使用两个session_id并发发起，检查迟到顺序不混用"))

        duplicate_payload = {"session_id": "exp8-duplicate", "question": "半日游路线怎么走？", "interests": ["路线规划"]}
        first, first_ms = await timed(lambda: client.post("/api/v1/chat", json=duplicate_payload))
        second, second_ms = await timed(lambda: client.post("/api/v1/chat", json=duplicate_payload))
        first_body, second_body = first.json(), second.json()
        synthetic = httpx.Response(200 if first_body.get("request_id") != second_body.get("request_id") else 500,
                                   json={"first_request_id": first_body.get("request_id"), "second_request_id": second_body.get("request_id")})
        cases.append(row("I07", "重复提问隔离", "同一问题生成不同任务编号", synthetic, first_ms + second_ms,
                         lambda r, b: r.status_code == 200 and b.get("first_request_id") != b.get("second_request_id")))

        response, ms = await timed(lambda: client.post("/api/v1/recommendations", json={"interests": ["亲子家庭"]}))
        cases.append(row("I08", "个性化路线集成", "返回亲子路线、站点和建议问题", response, ms,
                         lambda r, b: r.status_code == 200 and bool(b.get("route_title")) and bool(b.get("stops")) and bool(b.get("suggested_questions"))))

        response, ms = await timed(lambda: client.get("/api/v1/admin/analytics/overview"))
        cases.append(row("I09", "问答数据进入管理端", "管理接口返回服务量和热门问题", response, ms,
                         lambda r, b: r.status_code == 200 and "today_service_count" in b and isinstance(b.get("hot_questions"), list)))

        response, ms = await timed(lambda: client.get("/api/v1/admin/status"))
        cases.append(row("I10", "系统配置状态", "管理端显示API与Dify状态", response, ms,
                         lambda r, b: r.status_code == 200 and "api" in b and "dify" in b))

    async with httpx.AsyncClient(base_url=failure_url, timeout=10.0) as failure_client:
        response, ms = await timed(lambda: failure_client.post("/api/v1/chat", json={"session_id": "exp8-failure", "question": "灵山大佛有什么看点？", "interests": []}))
        cases.append(row("I11", "AI服务不可用降级", "HTTP 503、公开错误码且不泄露内部信息", response, ms,
                         lambda r, b: r.status_code == 503 and b.get("error", {}).get("code") == "GUIDE_SERVICE_UNAVAILABLE" and "password" not in b.get("error", {}).get("message", ""), note="失败服务的Dify地址指向本机不可达端口，游客端可重试或退出"))

    evidence = {
        "experiment": "实验8 AI能力与软件系统集成端到端测试",
        "timestamp": datetime.now(CHINA_TZ).isoformat(timespec="seconds"),
        "normal_base_url": base_url,
        "failure_base_url": failure_url,
        "summary": {"total": len(cases), "passed": sum(1 for item in cases if item["passed"]), "failed": sum(1 for item in cases if not item["passed"])},
        "cases": cases,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    for item in cases:
        print(f"{item['id']} {item['name']}: {item['actual']} {item['elapsed_ms']} ms {'PASS' if item['passed'] else 'FAIL'}")
    print(f"Saved: {output.resolve()}")
    return 0 if evidence["summary"]["failed"] == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--failure-url", default="http://127.0.0.1:8001")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    return asyncio.run(main_async(args.base_url, args.failure_url, args.output))


if __name__ == "__main__":
    raise SystemExit(main())

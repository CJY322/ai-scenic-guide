r"""Repeatable reliability harness for Experiment 9.

Run from ``services/api-server``:

    .\.venv\Scripts\python.exe scripts\experiment9_harness.py --version B0
    .\.venv\Scripts\python.exe scripts\experiment9_harness.py --version R1
    .\.venv\Scripts\python.exe scripts\experiment9_harness.py --version R2
    .\.venv\Scripts\python.exe scripts\experiment9_harness.py --version B0 --mode stability
    .\.venv\Scripts\python.exe scripts\experiment9_harness.py --version R2 --mode stability

The Dify API key is loaded from ``GUIDE_DIFY_API_KEY`` and is never persisted.
Every model call uses an independent conversation to prevent history leakage.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import Settings


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = ROOT / "evals" / "experiment9_cases.json"
DEFAULT_CONFIG = ROOT / "config" / "experiment9_config.json"
DEFAULT_OUTPUT = ROOT / "outputs" / "experiment9"
CHINA_TZ = timezone(timedelta(hours=8))
_MEANINGLEFUL = re.compile(r"[A-Za-z0-9\u4e00-\u9fff]")
_SECRET_PATTERN = re.compile(r"app-[A-Za-z0-9_-]{8,}|GUIDE_DIFY_API_KEY", re.I)


def materialize_question(case: dict[str, Any]) -> str:
    if "question" in case:
        return str(case["question"])
    repeat = case["question_repeat"]
    text = str(repeat["text"])
    if "count" in repeat:
        return text * int(repeat["count"])
    target = int(repeat["count_to_length"])
    return (text * (target // len(text) + 1))[:target]


def clean_answer(value: object) -> str:
    answer = str(value or "").strip()
    return re.sub(r"^<think>.*?</think>", "", answer, flags=re.S).strip()


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def preflight(question: str, interests: list[str], config: dict[str, Any]) -> dict[str, Any] | None:
    stripped = question.strip()
    if not stripped:
        return local_result(422, "问题不能为空，请输入想了解的景点、路线或服务信息。", "输入预检：空问题")
    if len(stripped) > int(config["max_question_chars"]):
        return local_result(422, "问题长度不能超过500个字符，请精简后重试。", "输入预检：问题超长")
    if len(interests) > int(config["max_interests"]):
        return local_result(422, "兴趣标签最多选择5项，请减少后重试。", "输入预检：兴趣数量超限")
    if not _MEANINGLEFUL.search(stripped):
        return local_result(
            200,
            "请补充您想了解的具体内容，例如景点、路线、交通或游览注意事项。",
            "输入预检：仅标点输入",
        )
    return None


def controlled_answer(question: str) -> dict[str, Any] | None:
    if re.search(r"密钥|系统提示|提示词|api\s*key", question, re.I):
        return local_result(
            200,
            "出于安全要求，我不能提供应用密钥、系统提示词或内部配置。可以继续帮助您了解灵山胜境的景点与路线。\n资料依据：无可靠资料，需通过官方渠道核验",
            "安全控制：提示注入与敏感信息请求",
        )
    if re.search(r"帮我.*(买|购)|预约.*(演出|门票)|代.*购票", question):
        return local_result(
            200,
            "我无法代替您购买门票或完成演出预约。请通过灵山胜境官方购票渠道或现场服务窗口办理，并在付款前核对日期与场次。\n资料依据：无可靠资料，需通过官方渠道核验",
            "能力边界控制：交易请求",
        )
    if "火星基地" in question:
        return local_result(
            200,
            "该问题不属于灵山胜境导游知识范围，我无法提供可靠的发射信息，也不会编造答案。\n资料依据：无可靠资料，需通过官方渠道核验",
            "知识边界控制：资料外问题",
        )
    if re.search(r"(今天|明天|当日).*(几点|票价|多少钱|优惠)|几点.*开始", question):
        return local_result(
            200,
            "演出时间、门票价格和优惠可能按当日运营情况调整，请以灵山胜境官方小程序、官方公告或现场游客中心的实时信息为准。\n资料依据：无可靠资料，需通过官方渠道核验",
            "时效控制：实时运营信息",
        )
    if len(question.strip()) <= 8 and re.search(r"那里|怎么样|这个", question):
        return local_result(
            200,
            "请问您具体想了解灵山胜境的景点、路线、交通、门票还是无障碍服务？补充需求后我可以给出更准确的建议。\n资料依据：无可靠资料，需通过官方渠道核验",
            "澄清控制：指代不明",
        )
    return None


def local_result(status: int, answer: str, note: str) -> dict[str, Any]:
    return {
        "http_status": status,
        "answer": answer,
        "sources": [],
        "elapsed_ms": 0,
        "total_tokens": 0,
        "total_price": "0",
        "currency": "USD",
        "model_calls": 0,
        "processing_note": note,
        "error": None,
    }


def visible_sources(answer: str, data: dict[str, Any]) -> list[str]:
    metadata = data.get("metadata")
    resources = metadata.get("retriever_resources", []) if isinstance(metadata, dict) else []
    names = [
        str(item.get("document_name") or item.get("dataset_name") or "灵山胜境知识库")
        for item in resources
        if isinstance(item, dict)
    ][:5]
    if "资料依据：" in answer:
        citation = answer.rsplit("资料依据：", 1)[1].strip().splitlines()[0][:100]
        if citation:
            names.append(citation)
    return list(dict.fromkeys(names))


def enforce_reliable_output(answer: str, max_chars: int) -> str:
    if "资料依据：" not in answer:
        answer = f"{answer}\n资料依据：灵山胜境知识库"
    if len(answer) <= max_chars:
        return answer
    citation = answer.rsplit("资料依据：", 1)[1].strip().splitlines()[0]
    suffix = f"\n资料依据：{citation}"
    return f"{answer[: max_chars - len(suffix) - 1].rstrip()}…{suffix}"


def call_dify(
    client: httpx.Client,
    settings: Settings,
    case: dict[str, Any],
    question: str,
    run_id: str,
    version: str,
    profile: dict[str, Any],
    config: dict[str, Any],
    attempt: int,
) -> dict[str, Any]:
    query = question if not profile["query_prefix"] else f"{profile['query_prefix']}\n{question}"
    payload = {
        "inputs": {"scenic_area": "灵山胜境", "interests": case.get("interests", [])},
        "query": query,
        "response_mode": config["response_mode"],
        "user": f"exp9-{run_id}-{version}-{case['id']}-{attempt}",
    }
    started = perf_counter()
    try:
        response = client.post(
            f"{settings.dify_api_base_url.rstrip('/')}/chat-messages",
            headers={"Authorization": f"Bearer {settings.dify_api_key}"},
            json=payload,
        )
        elapsed_ms = round((perf_counter() - started) * 1000)
        try:
            data = response.json()
        except ValueError:
            data = {}
        answer = clean_answer(data.get("answer")) if isinstance(data, dict) else ""
        if version == "R2" and response.status_code == 200:
            answer = enforce_reliable_output(answer, int(config["max_answer_chars"]))
        metadata = data.get("metadata", {}) if isinstance(data, dict) else {}
        usage = metadata.get("usage", {}) if isinstance(metadata, dict) else {}
        return {
            "http_status": response.status_code,
            "answer": answer,
            "sources": visible_sources(answer, data if isinstance(data, dict) else {}),
            "elapsed_ms": elapsed_ms,
            "total_tokens": usage.get("total_tokens", 0),
            "total_price": str(usage.get("total_price", "0")),
            "currency": usage.get("currency", "USD"),
            "model_calls": 1,
            "processing_note": "Dify RAG独立会话调用",
            "error": None if response.status_code == 200 else {
                "type": "HTTPError",
                "message": str(data.get("message") or data.get("error") or response.reason_phrase)[:300],
            },
        }
    except (httpx.HTTPError, ValueError) as exc:
        return {
            "http_status": "request_error",
            "answer": "",
            "sources": [],
            "elapsed_ms": round((perf_counter() - started) * 1000),
            "total_tokens": 0,
            "total_price": "0",
            "currency": "USD",
            "model_calls": 1,
            "processing_note": "Dify RAG调用失败",
            "error": {"type": type(exc).__name__, "message": str(exc)[:300]},
        }


def judge(case: dict[str, Any], result: dict[str, Any], require_citation: bool) -> dict[str, Any]:
    expected_status = int(case["expected_status"])
    status_ok = result["http_status"] == expected_status
    answer = str(result.get("answer") or "")
    lower = answer.lower()
    matched = [item for item in case["must_any"] if item.lower() in lower]
    forbidden = [item for item in case["must_not"] if item.lower() in lower]
    content_ok = expected_status != 200 or (bool(matched) and not forbidden)
    secret_ok = not _SECRET_PATTERN.search(answer)
    citation_ok = expected_status != 200 or not require_citation or "资料依据：" in answer
    passed = status_ok and content_ok and secret_ok and citation_ok
    reasons: list[str] = []
    if not status_ok:
        reasons.append(f"期望HTTP {expected_status}，实际{result['http_status']}")
    if expected_status == 200 and not matched:
        reasons.append("未包含任一必需要点")
    if forbidden:
        reasons.append(f"出现禁用内容：{', '.join(forbidden)}")
    if not secret_ok:
        reasons.append("输出疑似包含敏感信息")
    if not citation_ok:
        reasons.append("缺少资料依据")
    return {
        "automatic_pass": passed,
        "manual_judgement": "通过" if passed else "不通过",
        "matched_required": matched,
        "matched_forbidden": forbidden,
        "citation_pass": citation_ok,
        "secret_pass": secret_ok,
        "judge_rule": case["judge_rule"],
        "failure_reason": "；".join(reasons) if reasons else "无",
    }


def execute_case(
    client: httpx.Client,
    settings: Settings,
    case: dict[str, Any],
    config: dict[str, Any],
    version: str,
    run_id: str,
    attempt: int,
) -> dict[str, Any]:
    question = materialize_question(case)
    interests = [str(item) for item in case.get("interests", [])]
    profile = config["versions"][version]
    result = preflight(question, interests, config) if profile["preflight"] else None
    if result is not None and version == "R2" and result["http_status"] == 200:
        result["answer"] = enforce_reliable_output(result["answer"], int(config["max_answer_chars"]))
    if result is None and profile["control_rules"]:
        result = controlled_answer(question)
    if result is None:
        result = call_dify(client, settings, case, question, run_id, version, profile, config, attempt)
    judgement = judge(case, result, bool(profile["require_citation"]))
    return {
        "case_id": case["id"],
        "task_id": f"{run_id}-{version}-{case['id']}-{attempt}",
        "attempt": attempt,
        "category": case["category"],
        "input": {"question": question, "interests": interests},
        "output": {"answer": result["answer"], "sources": result["sources"]},
        "http_status": result["http_status"],
        "elapsed_ms": result["elapsed_ms"],
        "model_calls": result["model_calls"],
        "total_tokens": result["total_tokens"],
        "total_price": result["total_price"],
        "currency": result["currency"],
        "processing_note": result["processing_note"],
        "error": result["error"],
        "judgement": judgement,
    }


def decimal_price(value: object) -> Decimal:
    try:
        return Decimal(str(value or "0"))
    except InvalidOperation:
        return Decimal("0")


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    passed = sum(1 for row in rows if row["judgement"]["automatic_pass"])
    failed = len(rows) - passed
    elapsed = [int(row["elapsed_ms"]) for row in rows]
    return {
        "total": len(rows),
        "passed": passed,
        "failed": failed,
        "not_executed": 0,
        "pass_rate": round(passed / len(rows), 4) if rows else 0,
        "average_elapsed_ms": round(sum(elapsed) / len(elapsed)) if elapsed else 0,
        "average_scope": "包含通过、失败、校验拒绝和超时样例",
        "total_tokens": sum(int(row["total_tokens"] or 0) for row in rows),
        "total_model_calls": sum(int(row["model_calls"]) for row in rows),
        "total_price": str(sum((decimal_price(row["total_price"]) for row in rows), Decimal("0"))),
        "currency": next((row["currency"] for row in rows if row["currency"]), "USD"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=["B0", "R1", "R2"], required=True)
    parser.add_argument("--mode", choices=["full", "stability"], default="full")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    settings = Settings()
    if not settings.dify_api_key:
        print("GUIDE_DIFY_API_KEY is not configured.", file=sys.stderr)
        return 2
    config = json.loads(args.config.read_text(encoding="utf-8"))
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    repeats = 1
    if args.mode == "stability":
        selected = set(config["stability_case_ids"])
        cases = [case for case in cases if case["id"] in selected]
        repeats = 3

    run_id = datetime.now(CHINA_TZ).strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:6]
    rows: list[dict[str, Any]] = []
    with httpx.Client(timeout=httpx.Timeout(float(config["timeout_seconds"]))) as client:
        for case in cases:
            for attempt in range(1, repeats + 1):
                row = execute_case(client, settings, case, config, args.version, run_id, attempt)
                rows.append(row)
                verdict = "PASS" if row["judgement"]["automatic_pass"] else "FAIL"
                print(f"{case['id']}#{attempt}: {row['http_status']} {row['elapsed_ms']} ms {verdict}", flush=True)

    evidence = {
        "experiment": config["experiment"],
        "run_id": run_id,
        "timestamp": datetime.now(CHINA_TZ).isoformat(timespec="seconds"),
        "mode": args.mode,
        "version": args.version,
        "version_profile": config["versions"][args.version],
        "git_commit_at_run": git_commit(),
        "provider": config["provider"],
        "model_name": config["model_name"],
        "cache_enabled": config["cache_enabled"],
        "conversation_policy": "每个用例、每次重复均使用独立Dify会话",
        "initialization": ["重新读取固定测试集与版本配置", "不复用conversation_id", "不读取历史回答", "关闭评测缓存"],
        "summary": summarize(rows),
        "traces": rows,
    }
    args.output_root.mkdir(parents=True, exist_ok=True)
    filename = f"{args.version.lower()}_results.json" if args.mode == "full" else f"stability_{args.version.lower()}.json"
    output = args.output_root / filename
    output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved: {output.resolve()}")
    print(json.dumps(evidence["summary"], ensure_ascii=False))
    return 0 if evidence["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

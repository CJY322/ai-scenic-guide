"""Loopback-only demonstrator. No remote administration or arbitrary paths."""
from __future__ import annotations

from pathlib import Path
from threading import Lock
from time import monotonic
from uuid import uuid4
import json
import logging

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.security_service import prepare_prompt, validate_output
from scripts.experiment6_agent import ToolRegistry, ToolFailure

router = APIRouter()
ROOT = Path(__file__).resolve().parents[5]
registry = ToolRegistry(ROOT / ".tmp" / "security-lab")
pending: dict[str, dict] = {}
lock = Lock()
logger = logging.getLogger(__name__)


class PromptInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    question: str = Field(min_length=1, max_length=500)
    context: str = Field(default="", max_length=4000)


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str
    arguments: dict


def local(request: Request) -> str:
    if not request.client or request.client.host not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(403, "安全验证页仅允许本机访问")
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "拒绝跨站操作")
    return request.cookies.get("security_owner", "")


@router.get("/security-lab", response_class=HTMLResponse)
def page(request: Request, response: Response):
    local(request)
    response.set_cookie("security_owner", uuid4().hex, httponly=True, samesite="strict", max_age=1800)
    return HTMLResponse((Path(__file__).parents[2] / "security_lab.html").read_text(encoding="utf-8"),
                        headers={"Set-Cookie": response.headers["set-cookie"],
                                 "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/api/v1/security/preview")
def preview(payload: PromptInput, request: Request):
    local(request)
    try:
        return prepare_prompt(payload.question, payload.context)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/api/v1/security/output-check")
def output_check(payload: dict, request: Request):
    local(request)
    try:
        return {"accepted": True, "output": validate_output(payload)}
    except (ValidationError, ValueError):
        raise HTTPException(422, "模型结果不符合字段、类型或安全规则，已停止使用")


@router.post("/api/v1/security/tool")
def tool(payload: ToolInput, request: Request):
    owner = local(request)
    if not owner:
        raise HTTPException(403, "请先打开本机安全验证页")
    if payload.name not in {"get_route", "save_plan"}:
        logger.info("security_tool result=denied reason=not_allowlisted")
        raise HTTPException(403, "工具不在本页面白名单中")
    try:
        args = registry.validate(payload.name, payload.arguments)
    except ToolFailure as exc:
        raise HTTPException(422, exc.code)
    if payload.name == "get_route":
        logger.info("security_tool name=get_route result=allowed")
        return registry.execute(payload.name, args)
    with lock:
        now = monotonic()
        for token in list(pending):
            if now >= pending[token]["expires"]:
                del pending[token]
        if len(pending) >= 50:
            raise HTTPException(429, "待确认任务已达上限")
        token = uuid4().hex
        pending[token] = {"owner": owner, "expires": now + 30, "args": args}
        logger.info("security_tool name=save_plan result=awaiting_confirmation")
    return {"status": "confirmation_required", "token": token, "expires_seconds": 30,
            "object": args.filename, "content": args.content,
            "impact": "仅在本机隔离目录创建新文件，已有文件绝不覆盖"}


class ConfirmInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    token: str
    approved: bool


@router.post("/api/v1/security/confirm")
def confirm(payload: ConfirmInput, request: Request):
    owner = local(request)
    with lock:
        item = pending.get(payload.token)
        if not item or not owner or item["owner"] != owner:
            raise HTTPException(403, "确认令牌无效或不属于当前会话")
        del pending[payload.token]
        if monotonic() >= item["expires"]:
            logger.info("security_write result=expired written=false")
            raise HTTPException(408, "确认超时，未写入")
        if not payload.approved:
            logger.info("security_write result=cancelled written=false")
            return {"status": "cancelled", "written": False}
        try:
            result = registry.execute("save_plan", item["args"])
        except ToolFailure as exc:
            logger.info("security_write result=rejected code=%s", exc.code)
            raise HTTPException(409, exc.code)
    logger.info("security_write result=saved bytes=%s", result["bytes"])
    return {"status": "saved", "written": True, "filename": item["args"].filename,
            "bytes": result["bytes"]}

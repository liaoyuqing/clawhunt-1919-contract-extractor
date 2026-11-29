"""FastAPI 适配层（可选的薄壳）。

核心规则抽取器 ``extractor`` 与 ``integration.stub_router`` 都不 import 任何 Web 框架，
因此它们可以脱离 Web 服务单独跑测试；本模块只负责把 ``build_response()`` 挂成一个路由，
满足本项目「后端 FastAPI」的技术约定。

只在装了 fastapi 的环境里可用（见 requirements-api.txt），核心测试不依赖它。
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException

from integration.stub_router import ROUTE_CONTRACT, build_response

router = APIRouter()


@router.post(ROUTE_CONTRACT["path"], summary="合同字段规则抽取（contract_no / sign_date / service_start / service_end）")
def extract_basic(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """入参即合同结构化文本（pages / blocks），出参为四个字段的候选列表。

    空文档（没有可用文本）属于调用方错误，返回 400 而不是 500 或空对象，
    免得下游把「没抽到」和「没东西可抽」混为一谈。
    """
    try:
        return build_response(payload)
    except ValueError as exc:  # normalize() 对空文本抛 ValueError
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def create_app():
    """返回一个最小 FastAPI 应用，便于本地起服务或写接口测试。"""
    from fastapi import FastAPI

    app = FastAPI(title="contract-field-extractor", version="1.0.0")
    app.include_router(router)
    return app


app = None
try:  # 允许只 import 模块拿 router，不起应用
    app = create_app()
except Exception:  # pragma: no cover - 仅防御性
    app = None

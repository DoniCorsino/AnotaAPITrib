"""HTTP para as calculadoras da Receita: um pool só, com timeout e limite de conexões.

Camada: Comum. Responde: como o app fala com as calculadoras da Receita (HTTP).
"""

from __future__ import annotations

import json
from decimal import Decimal

import httpx

from app import config

_http: httpx.AsyncClient | None = None


def abrir() -> None:
    global _http
    _http = httpx.AsyncClient(
        timeout=config.TIMEOUT_SEGUNDOS,
        limits=httpx.Limits(
            max_connections=config.MAX_CONEXOES,
            max_keepalive_connections=config.MAX_CONEXOES,
        ),
    )


async def fechar() -> None:
    if _http is not None:
        await _http.aclose()


def _corpo(payload: dict) -> bytes:
    # Decimal vai como número JSON, que é o que as calculadoras esperam
    return json.dumps(
        payload, default=lambda d: float(d) if isinstance(d, Decimal) else str(d)
    ).encode()


async def post_xml(url: str, corpo: bytes, params: dict | None = None) -> httpx.Response:
    assert _http is not None, "cliente HTTP não aberto"
    return await _http.post(
        url, content=corpo, params=params, headers={"Content-Type": "application/xml"}
    )


async def get(url: str, params: dict | None = None) -> httpx.Response:
    assert _http is not None, "cliente HTTP não aberto"
    return await _http.get(url, params=params)


async def post(url: str, payload: dict) -> httpx.Response:
    assert _http is not None, "cliente HTTP não aberto"
    return await _http.post(
        url, content=_corpo(payload), headers={"Content-Type": "application/json"}
    )

"""Rota GET /_interno/validar-chave. Só o nginx a chama (auth_request); não é publicada.

Camada: API. Responde: a chave desta chamada é válida? 204 aceita; 401 chave inválida; 403 IP bloqueado
(com X-Motivo: limite e Retry-After, para o nginx responder 429 ao cliente).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import Response

from app.acesso.dependencia import verificar_chave
from app.acesso.erros import ChaveInvalida, LimiteExcedido

router = APIRouter()


@router.get("/_interno/validar-chave", include_in_schema=False)
def validar_chave(request: Request):
    try:
        verificar_chave(request)
    except LimiteExcedido as erro:
        return Response(status_code=403, headers={"X-Motivo": "limite", "Retry-After": str(erro.retry_after)})
    except ChaveInvalida:
        return Response(status_code=401, headers={"X-Motivo": "chave"})
    return Response(status_code=204)

"""Rota POST /v1/auditar. Recebe o XML da NF-e e devolve o relatório de divergências."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.auditoria import servico as auditoria
from app.controllers.xml import CORPO_XML, acima_do_limite

router = APIRouter()


@router.post("/v1/auditar", openapi_extra=CORPO_XML)
async def auditar(request: Request, regime: str | None = None):
    """Audita o XML de uma NF-e: confere as contas, recalcula os tributos e compara com o que veio na nota.

    `regime` (`real` ou `presumido`) só vale quando o CRT da nota é 3 e o PIS não denuncia o regime.
    """
    xml = await request.body()
    if recusa := acima_do_limite(xml):
        return recusa
    return await auditoria.auditar(xml, regime)

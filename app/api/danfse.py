"""Rota POST /v1/danfse. Recebe o XML da NFS-e e devolve o PDF do DANFSe."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from app.api.xml import CORPO_XML, acima_do_limite
from app.danfse import servico as danfse

router = APIRouter()


@router.post(
    "/v1/danfse",
    openapi_extra=CORPO_XML,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def gerar_danfse(request: Request, stc: str | None = None, canhoto: str | None = None):
    """Gera o DANFSe em PDF a partir do XML da NFS-e nacional, pelo gerador-danfse.

    `stc`: situação da nota (0=válida, 1=substituída, 2=cancelada). `canhoto`: `true` ou `false`.
    """
    xml = await request.body()
    if recusa := acima_do_limite(xml):
        return recusa
    try:
        resposta = await danfse.gerar(xml, stc, canhoto)
    except httpx.HTTPError as erro:
        return JSONResponse(
            {
                "erro": f"gerador-danfse indisponível: {type(erro).__name__}",
                "code": "SVC-005",
                "pointer": None,
            },
            status_code=503,
        )
    headers = {}
    if "content-disposition" in resposta.headers:
        headers["Content-Disposition"] = resposta.headers["content-disposition"]
    return Response(
        resposta.content,
        status_code=resposta.status_code,
        media_type=resposta.headers.get("content-type"),
        headers=headers,
    )

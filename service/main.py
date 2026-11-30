"""Servidor: POST /v1/calcular recebe a operação e devolve tributos legados + IBS/CBS num JSON só."""

from __future__ import annotations

import re
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

import httpx
from fastapi import Body, FastAPI, Request
from fastapi.responses import JSONResponse, Response

from . import calculo, clientes, config
from . import ncm as consulta_ncm
from .payloads import EntradaInvalida


@asynccontextmanager
async def ciclo_de_vida(_):
    clientes.abrir()
    yield
    await clientes.fechar()


EXEMPLOS = {
    "regime_regular": {
        "summary": "Lucro real, SP para RJ, consumidor final",
        "value": {
            "emitente": {"uf": "SP", "regime": "real"},
            "destinatario": {"uf": "RJ", "contribuinte_icms": False},
            "data": "2026-10-23",
            "municipio": 3304557,
            "itens": [
                {
                    "ncm": "84713012",
                    "quantidade": "2",
                    "valor": "1000",
                    "frete": "50",
                    "desconto": "20",
                    "ibs_cbs": {"cst": "000", "cclass_trib": "000001"},
                }
            ],
        },
    },
    "simples": {
        "summary": "Simples Nacional (IBS/CBS a partir de 2027)",
        "value": {
            "emitente": {"uf": "SP", "regime": "simples"},
            "destinatario": {"uf": "SP"},
            "data": "2027-03-15",
            "itens": [
                {
                    "ncm": "84713012",
                    "valor": "1000",
                    "ibs_cbs": {
                        "cclass_trib": "000001",
                        "c_ativ_sn": "01",
                        "p_ibs_sn": "0.10",
                        "p_cbs_sn": "0.90",
                    },
                }
            ],
        },
    },
    "imposto_seletivo": {
        "summary": "Imposto Seletivo (cigarros, 2027)",
        "value": {
            "emitente": {"uf": "SP", "regime": "real"},
            "destinatario": {"uf": "SP", "contribuinte_icms": False},
            "data": "2027-03-15",
            "municipio": 3550308,
            "itens": [
                {
                    "ncm": "24022000",
                    "valor": "1000",
                    "ibs_cbs": {
                        "cst": "000",
                        "cclass_trib": "000001",
                        "aliquotas_nominais": {
                            "cbs": "8.8",
                            "ibs_estadual": "0.1",
                            "ibs_municipal": "0",
                            "imposto_seletivo": {"ad_valorem": "10", "ad_rem": "0"},
                        },
                        "imposto_seletivo": {
                            "cst": "000",
                            "cclass_trib": "000001",
                            "quantidade": "1",
                            "unidade": "UN",
                        },
                    },
                }
            ],
        },
    },
    "simples_crt3_opcao_simples": {
        "summary": "CRT 3 que optou pelo Simples (tp_regime_ibs_cbs = 2)",
        "value": {
            "emitente": {
                "uf": "SP",
                "regime": "simples",
                "crt": "3",
                "tp_regime_ibs_cbs": 2,
            },
            "destinatario": {"uf": "SP"},
            "data": "2027-03-15",
            "itens": [
                {
                    "ncm": "84713012",
                    "valor": "1000",
                    "ibs_cbs": {
                        "cclass_trib": "000001",
                        "c_ativ_sn": "01",
                        "p_ibs_sn": "1.25",
                        "p_cbs_sn": "2.75",
                    },
                }
            ],
        },
    },
}

app = FastAPI(title="service", version="0.4.0", lifespan=ciclo_de_vida)


@app.exception_handler(EntradaInvalida)
async def entrada_invalida_com_codigo(_, erro: EntradaInvalida):
    return JSONResponse(
        {"erro": str(erro), "code": erro.codigo, "pointer": erro.pointer},
        status_code=422,
    )


@app.exception_handler(ValueError)
async def entrada_invalida(_, erro: Exception):
    return JSONResponse({"erro": str(erro)}, status_code=422)


@app.exception_handler(calculo.LegadoRecusou)
async def legado_recusou(_, erro: calculo.LegadoRecusou):
    return JSONResponse(erro.corpo, status_code=erro.status)


@app.exception_handler(httpx.HTTPError)
async def legado_fora(_, erro: httpx.HTTPError):
    return JSONResponse(
        {
            "erro": f"tributos-br indisponível: {type(erro).__name__}",
            "code": "SVC-004",
            "pointer": None,
        },
        status_code=503,
    )


@app.get("/saude")
async def saude():
    return {"status": "ok"}


@app.post("/v1/calcular")
async def calcular(
    nota: Annotated[dict, Body(openapi_examples=EXEMPLOS)],
):
    return await calculo.calcular(nota)


_MODELO = re.compile(rb"<(?:\w+:)?mod>\s*(\d+)\s*</")


@app.post(
    "/v1/auditar",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/xml": {"schema": {"type": "string"}}},
        }
    },
)
async def auditar(request: Request, regime: str | None = None):
    """Audita o XML de uma NF-e: confere as contas, recalcula os tributos e compara com o que veio na nota.

    `regime` (`real` ou `presumido`) só vale quando o CRT da nota é 3 e o PIS não denuncia o regime.
    """
    xml = await request.body()
    if len(xml) > config.MAX_XML_BYTES:
        return JSONResponse(
            {
                "erro": f"XML maior que {config.MAX_XML_BYTES} bytes",
                "code": "SVC-115",
                "pointer": None,
            },
            status_code=413,
        )
    modelo = _MODELO.search(xml)
    if modelo and modelo.group(1) != b"55":
        raise EntradaInvalida(
            f"a auditoria cobre só NF-e (mod 55); o XML é do modelo {modelo.group(1).decode()}",
            "SVC-114",
            "#/ide/mod",
        )
    resposta = await clientes.post_xml(
        f"{config.TRIBUTOS_BR_URL}/auditar", xml, {"regime": regime} if regime else None
    )
    return JSONResponse(resposta.json(), status_code=resposta.status_code)


@app.post(
    "/v1/danfse",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/xml": {"schema": {"type": "string"}}},
        }
    },
    responses={200: {"content": {"application/pdf": {}}}},
)
async def gerar_danfse(request: Request, stc: str | None = None, canhoto: str | None = None):
    """Gera o DANFSe em PDF a partir do XML da NFS-e nacional, pelo gerador-danfse.

    `stc`: situação da nota (0=válida, 1=substituída, 2=cancelada). `canhoto`: `true` ou `false`.
    """
    xml = await request.body()
    if len(xml) > config.MAX_XML_BYTES:
        return JSONResponse(
            {
                "erro": f"XML maior que {config.MAX_XML_BYTES} bytes",
                "code": "SVC-115",
                "pointer": None,
            },
            status_code=413,
        )
    params = {k: v for k, v in (("stc", stc), ("canhoto", canhoto)) if v is not None}
    try:
        resposta = await clientes.post_xml(
            f"{config.GERADOR_DANFSE_URL}/api/danfse", xml, params or None
        )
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


@app.get("/v1/ncm/{ncm}")
async def consultar_ncm(ncm: str, data: date | None = None):
    """NCM na tabela vigente do Siscomex, cClassTrib sugeridos para a LC 214 e se o NCM é do Imposto Seletivo."""
    ncm = ncm.replace(".", "").strip()
    if len(ncm) != 8 or not ncm.isdigit():
        raise EntradaInvalida("NCM deve ter 8 dígitos", "SVC-116", "#/ncm")
    return await consulta_ncm.consultar(ncm, data or date.today())

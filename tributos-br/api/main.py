"""API HTTP do tributos-br: JSON da nota -> cálculo; XML da NF-e -> auditoria."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from tributos_br import __version__
from tributos_br.__main__ import nota_de_dict
from tributos_br.auditoria import auditar
from tributos_br.calculo import calcular

app = FastAPI(title="tributos-br", version=__version__)


@app.exception_handler(LookupError)
@app.exception_handler(TypeError)
@app.exception_handler(ValueError)
@app.exception_handler(ET.ParseError)
async def entrada_invalida(_, erro: Exception):
    return JSONResponse({"erro": str(erro)}, status_code=422)


@app.get("/saude")
def saude():
    return {"status": "ok", "versao": __version__}


@app.post("/calcular")
def calcular_nota(nota: dict):
    """IPI, ICMS, FCP, DIFAL, ST e PIS/COFINS de uma nota (mesmo JSON do CLI)."""
    return calcular(nota_de_dict(nota)).como_dict()


@app.post("/auditar")
async def auditar_xml(request: Request, regime: str | None = None):
    """Audita o XML da NF-e enviado no corpo. `regime` (real|presumido) só vale com CRT 3."""
    xml = await request.body()
    relatorio = await run_in_threadpool(auditar, xml, regime=regime)
    return relatorio.como_dict()

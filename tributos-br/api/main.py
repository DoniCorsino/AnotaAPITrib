"""API HTTP do tributos-br: JSON da nota -> cálculo; XML da NF-e -> auditoria."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date
from functools import lru_cache

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from tributos_br import __version__
from tributos_br.__main__ import nota_de_dict
from tributos_br.auditoria import auditar
from tributos_br.calculo import calcular
from tributos_br.tabelas import sugerir_cclass_trib


class EntradaInvalida(ValueError):
    """Entrada rejeitada com código e ponteiro JSON, no formato que o service repassa."""

    def __init__(self, mensagem: str, codigo: str, campo: str, pointer: str) -> None:
        super().__init__(mensagem)
        self.codigo, self.campo, self.pointer = codigo, campo, pointer


@lru_cache(maxsize=8192)
def _sugeridos(ncm: str, data: date) -> tuple[str, ...]:
    return tuple(codigo for codigo, _ in sugerir_cclass_trib(ncm, data))


app = FastAPI(title="tributos-br", version=__version__)


@app.exception_handler(EntradaInvalida)
async def entrada_com_codigo(_, erro: EntradaInvalida):
    return JSONResponse({"erro": str(erro), "code": erro.codigo, "pointer": erro.pointer}, status_code=422)


@app.exception_handler(LookupError)
@app.exception_handler(TypeError)
@app.exception_handler(ValueError)
@app.exception_handler(ET.ParseError)
async def entrada_invalida(_, erro: Exception):
    return JSONResponse({"erro": str(erro)}, status_code=422)


@app.get("/saude")
def saude():
    return {"status": "ok", "versao": __version__}


@app.get("/ncm/{ncm}")
def consultar_ncm(ncm: str, data: date | None = None):
    """Quais cClassTrib da LC 214 listam o NCM em anexo. A tabela do Siscomex não existe mais aqui: `existe` e `descricao` vão nulos."""
    ncm = ncm.replace(".", "").strip()
    if len(ncm) != 8 or not ncm.isdigit():
        raise EntradaInvalida(f"NCM deve ter 8 dígitos: {ncm!r}", "ENT-004", "ncm", "#/ncm")
    data = data or date.today()
    return {
        "ncm": ncm,
        "data": data.isoformat(),
        "existe": None,
        "descricao": None,
        "cclass_trib_sugeridos": [{"codigo": c, "nome": n} for c, n in sugerir_cclass_trib(ncm, data)],
    }


@app.post("/calcular")
def calcular_nota(nota: dict):
    """IPI, ICMS, FCP, DIFAL, ST e PIS/COFINS de uma nota (mesmo JSON do CLI).

    Cada item traz `cclass_trib_sugeridos`: os cClassTrib dos anexos da LC 214 que listam o NCM.
    """
    n = nota_de_dict(nota)
    resultado = calcular(n).como_dict()
    for item, saida in zip(n.itens, resultado["itens"], strict=True):
        saida["cclass_trib_sugeridos"] = list(_sugeridos(item.ncm, n.data))
    return resultado


@app.post("/auditar")
async def auditar_xml(request: Request, regime: str | None = None):
    """Audita o XML da NF-e enviado no corpo. `regime` (real|presumido) só vale com CRT 3."""
    xml = await request.body()
    relatorio = await run_in_threadpool(auditar, xml, regime=regime)
    return relatorio.como_dict()

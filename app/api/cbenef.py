"""Rota GET /v1/cbenef. Lista os códigos de benefício fiscal (cBenef) da tabela oficial da UF.

Camada: API. Responde: qual cBenef o emitente pode informar para um CST.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.tributos.icms import tabelas

router = APIRouter()


@router.get("/v1/cbenef")
async def cbenef(uf: str, cst: str | None = None, simples: bool | None = None, busca: str | None = None):
    """Códigos da tabela da UF, filtrados por `cst`, `simples` (Simples Nacional) e `busca` (texto do código, do dispositivo ou da descrição).

    A tabela é por dispositivo legal e não por NCM: escolha o código do benefício que a operação usa.
    """
    codigos = tabelas.candidatos_cbenef(uf, cst, simples, busca)
    return {"uf": uf.upper(), "total": len(codigos), "codigos": codigos}

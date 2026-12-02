"""Calcula os tributos locais (ICMS, DIFAL, ST, IPI, PIS/COFINS, sem IBS/CBS) chamando as regras de tributos/ no mesmo processo.

Camada: Cálculo. Responde: como os tributos locais (ICMS, DIFAL, ST, IPI, PIS/COFINS) são chamados.
"""

from __future__ import annotations

import copy
import xml.etree.ElementTree as ET
from datetime import date
from functools import lru_cache

from fastapi.concurrency import run_in_threadpool

from app.comum.entrada import nota_de_dict
from app.comum.erros import CalculoLocalRecusou, EntradaInvalida
from app.tributos.calculo import calcular
from app.tributos.ibs_cbs.tabelas import sugerir_cclass_trib


@lru_cache(maxsize=8192)
def _sugeridos(ncm: str, data: date) -> tuple[str, ...]:
    return tuple(codigo for codigo, _ in sugerir_cclass_trib(ncm, data))

def para_locais(nota: dict) -> dict:
    """As regras locais não conhecem os campos de IBS/CBS."""
    locais = copy.deepcopy(nota)
    locais.pop("municipio", None)
    locais.pop("_cclass_assumido", None)
    if (nota.get("compra_governamental") or {}).get("tp_oper_gov") == 4:
        locais["icms_previsto"] = True  # tpOperGov=4: a NT pede o ICMS previsto do fornecimento
    locais.pop("compra_governamental", None)
    locais["emitente"].pop("crt", None)
    locais["emitente"].pop("tp_regime_ibs_cbs", None)
    for item in locais["itens"]:
        item.pop("ibs_cbs", None)
    return locais


def _calcular(dados: dict) -> dict:
    nota = nota_de_dict(dados)
    resultado = calcular(nota).como_dict()
    for item, saida in zip(nota.itens, resultado["itens"], strict=True):
        saida["cclass_trib_sugeridos"] = list(_sugeridos(item.ncm, nota.data))
    return resultado


async def calcular_locais(nota: dict) -> dict:
    """IPI, ICMS, FCP, DIFAL, ST e PIS/COFINS, calculados aqui mesmo. Cada item traz os cClassTrib sugeridos pelo NCM."""
    try:
        return await run_in_threadpool(_calcular, para_locais(nota))
    except EntradaInvalida:
        raise  # 422 com code e pointer (ENT-xxx)
    except (LookupError, TypeError, ValueError, ET.ParseError) as erro:
        raise CalculoLocalRecusou(422, {"erro": str(erro)}) from erro

"""Consulta de NCM: a tabela do Siscomex e os cClassTrib sugeridos (tributos-br) com o Imposto Seletivo (Receita)."""

from __future__ import annotations

import asyncio
from datetime import date

import httpx

from . import clientes, config

_HIERARQUIA = ("capitulo", "posicao", "subposicao", "item", "subitem")


def montar_ncm(ncm: str, data: str, legado: dict | None, receita: dict | None) -> dict:
    """Junta as duas fontes. Uma que falhe vira aviso: a outra continua valendo."""
    avisos = []
    if legado is None:
        avisos.append("tributos-br indisponível: sem a tabela de NCM e os cClassTrib sugeridos")
    if receita is None:
        avisos.append("a calculadora da Receita não conhece este NCM ou está indisponível: sem Imposto Seletivo")
    return {
        "ncm": ncm,
        "data": data,
        "existe": (legado or {}).get("existe"),
        "descricao": (legado or {}).get("descricao"),
        "classificacao": {c: receita[c] for c in _HIERARQUIA if receita.get(c)} if receita else None,
        "imposto_seletivo": {
            "sujeito": bool(receita.get("tributadoPeloImpostoSeletivo")),
            "ad_valorem": bool(receita.get("temAliquotaAdValorem")),
            "ad_rem": bool(receita.get("temAliquotaAdRem")),
            "unidade": receita.get("unidade"),
        }
        if receita
        else None,
        "cclass_trib_sugeridos": (legado or {}).get("cclass_trib_sugeridos", []),
        "avisos": avisos,
    }


async def _json(url: str, params: dict) -> dict | None:
    try:
        resposta = await clientes.get(url, params)
    except httpx.HTTPError:
        return None
    return resposta.json() if resposta.status_code == 200 else None


async def consultar(ncm: str, data: date) -> dict:
    iso = data.isoformat()
    legado, receita = await asyncio.gather(
        _json(f"{config.TRIBUTOS_BR_URL}/ncm/{ncm}", {"data": iso}),
        _json(f"{config.REGIME_REGULAR_URL}/calculadora/dados-abertos/ncm", {"ncm": ncm, "data": iso}),
    )
    return montar_ncm(ncm, iso, legado, receita)

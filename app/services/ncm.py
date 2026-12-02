"""Consulta de NCM: junta os cClassTrib sugeridos (tabelas locais) com o Imposto Seletivo (Receita)."""

from __future__ import annotations

import asyncio
from datetime import date

import httpx

from app import config
from app.comum import http as clientes
from app.tributos.ibs_cbs.tabelas import sugerir_cclass_trib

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


def _sugeridos_locais(ncm: str, data: date) -> dict:
    """cClassTrib da LC 214 que listam o NCM. A tabela do Siscomex não existe aqui: `existe` e `descricao` vão nulos."""
    return {
        "existe": None,
        "descricao": None,
        "cclass_trib_sugeridos": [{"codigo": c, "nome": nome} for c, nome in sugerir_cclass_trib(ncm, data)],
    }


async def consultar(ncm: str, data: date) -> dict:
    iso = data.isoformat()
    receita = await _json(f"{config.REGIME_REGULAR_URL}/calculadora/dados-abertos/ncm", {"ncm": ncm, "data": iso})
    return montar_ncm(ncm, iso, _sugeridos_locais(ncm, data), receita)


def _ncm_valido(ncm) -> bool:
    return isinstance(ncm, str) and len(ncm.replace(".", "").strip()) == 8 and ncm.replace(".", "").strip().isdigit()


async def consultar_ncms_da_nota(nota: dict) -> dict:
    """Consulta cada NCM distinto da nota. Falha de uma consulta não derruba o cálculo: vira só ausência de aviso."""
    unicos = sorted({i["ncm"].replace(".", "").strip() for i in nota["itens"] if _ncm_valido(i.get("ncm"))})
    if not unicos:
        return {}
    data = date.fromisoformat(nota["data"])
    resultados = await asyncio.gather(
        *(consultar(ncm, data) for ncm in unicos), return_exceptions=True
    )
    return {ncm: r for ncm, r in zip(unicos, resultados, strict=True) if not isinstance(r, BaseException)}

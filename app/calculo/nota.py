"""Prepara a nota de entrada: confere a estrutura, põe a data de hoje se faltar, trata exportação e valida o município.

Camada: Cálculo. Responde: como a nota de entrada é conferida e preparada.
"""

from __future__ import annotations

import copy
from datetime import date

from app.comum.erros import EntradaInvalida
from app.comum.municipio import validar_municipio
from app.tributos.ibs_cbs.regime import RegimeCalculadora


def conferir_estrutura(nota: dict) -> None:
    """emitente e destinatario são objetos, e itens é uma lista de objetos: sem isso o resto do cálculo quebra em 500."""
    for campo in ("emitente", "destinatario"):
        if not isinstance(nota.get(campo), dict):
            raise EntradaInvalida(f"{campo} é obrigatório e deve ser um objeto", "SVC-117", f"#/{campo}")
    if not isinstance(nota["emitente"].get("icms_inclui_ibs_cbs", True), bool):
        raise EntradaInvalida(
            "emitente.icms_inclui_ibs_cbs deve ser true ou false", "SVC-117", "#/emitente/icms_inclui_ibs_cbs"
        )
    itens = nota.get("itens")
    if itens is not None and not isinstance(itens, list):
        raise EntradaInvalida("itens deve ser uma lista", "SVC-117", "#/itens")
    for n, item in enumerate(itens or []):
        if not isinstance(item, dict):
            raise EntradaInvalida("cada item deve ser um objeto", "SVC-117", f"#/itens/{n}")


def normalizar(nota: dict) -> dict:
    conferir_estrutura(nota)
    nota = copy.deepcopy(nota)
    nota.setdefault(
        "data", date.today().isoformat()
    )  # as duas pontas precisam da mesma data
    if not nota.get("itens"):
        raise EntradaInvalida(
            "a nota precisa de ao menos um item", "SVC-100", "#/itens"
        )
    if str((nota.get("destinatario") or {}).get("uf", "")).upper() == "EX":
        _classificar_exportacao(nota)
    return nota


def _classificar_exportacao(nota: dict) -> None:
    """Exportação de bem sem classificação informada: 410004 (Exportações de bens e serviços), com aviso."""
    assumidos = []
    for n, item in enumerate(nota["itens"], 1):
        ibs = item.setdefault("ibs_cbs", {})
        if not ibs.get("cclass_trib"):
            ibs.update({"cst": "410", "cclass_trib": "410004"})
            assumidos.append(n)
    nota["_cclass_assumido"] = assumidos


def validar_municipio_da_nota(nota: dict, regime: RegimeCalculadora) -> None:
    """O IBS é do destino; na exportação vale a UF do emitente. O Simples não usa o município."""
    if regime is RegimeCalculadora.SIMPLES or not nota.get("municipio"):
        return
    exportacao = str(nota["destinatario"].get("uf", "")).upper() == "EX"
    uf = nota["emitente" if exportacao else "destinatario"].get("uf", "")
    validar_municipio(nota["municipio"], uf)

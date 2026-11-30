"""Leitura dos CSV de dados/ e filtros comuns a todas as tabelas."""

from __future__ import annotations

import csv
from datetime import date
from functools import cache
from importlib import resources


def _ler(nome: str) -> list[dict[str, str]]:
    with resources.files("tributos_br").joinpath("dados", *nome.split("/")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _vigente(linha: dict[str, str], data: date) -> bool:
    inicio = date.fromisoformat(linha["vigencia_inicio"])
    fim = linha.get("vigencia_fim") or ""
    return inicio <= data and (not fim or data <= date.fromisoformat(fim))


@cache
def _lista(nome: str) -> tuple[str, ...]:
    return tuple(linha["ncm"] for linha in _ler(f"listas/{nome}.csv"))


def _cobre(prefixos: tuple[str, ...], ncm: str) -> bool:
    return not prefixos or any(ncm.startswith(p) for p in prefixos)

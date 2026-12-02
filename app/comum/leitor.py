"""Lê os CSVs de dados. Cada tributo guarda os seus na pasta `dados/` do próprio pacote e lê com este leitor."""

from __future__ import annotations

import csv
from datetime import date
from importlib import resources


def ler(pacote: str, nome: str) -> list[dict[str, str]]:
    """Linhas do CSV `<pacote>/dados/<nome>`. Ex.: ler("app.comum", "ufs.csv")."""
    with resources.files(pacote).joinpath("dados", *nome.split("/")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def vigente(linha: dict[str, str], data: date) -> bool:
    """A linha vale na data: `vigencia_inicio` já passou e `vigencia_fim` (se houver) ainda não."""
    inicio = date.fromisoformat(linha["vigencia_inicio"])
    fim = linha.get("vigencia_fim") or ""
    return inicio <= data and (not fim or data <= date.fromisoformat(fim))

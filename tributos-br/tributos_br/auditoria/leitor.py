"""Leitura do XML da NF-e: nó, texto, decimal e grupo de ICMS/PIS."""

from __future__ import annotations

from decimal import Decimal


def _no(no, caminho: str):
    return no.find(caminho) if no is not None else None


def _txt(no, caminho: str) -> str | None:
    achado = _no(no, caminho)
    return achado.text.strip() if achado is not None and achado.text else None


def _dec(no, caminho: str) -> Decimal | None:
    valor = _txt(no, caminho)
    return Decimal(valor) if valor is not None else None


def _grupo(no, caminho: str):
    """Primeiro filho do grupo (ICMS00, ICMSSN102, PISAliq...)."""
    pai = _no(no, caminho)
    return pai[0] if pai is not None and len(pai) else None

"""Validações de entrada que dependem das tabelas."""

from __future__ import annotations

from . import tabelas
from .modelos import EntradaInvalida, Nota

# a TIPI do projeto é a de 2022 (NCM/SH 2022): em 2027 a NCM muda e a tabela deixa de valer como prova
ULTIMO_ANO_DA_TIPI = 2026


def validar_ncms(nota: Nota) -> None:
    """NCM que não existe na TIPI é erro de entrada, e não uma nota calculada com PIS/COFINS e ST adivinhados."""
    if nota.data.year > ULTIMO_ANO_DA_TIPI:
        return
    existentes = {ncm for ncm, _ in tabelas._tipi()}
    for n, item in enumerate(nota.itens):
        if item.ncm not in existentes:
            raise EntradaInvalida(f"NCM {item.ncm} não existe na TIPI", "ENT-011", "ncm", f"#/itens/{n}/ncm")

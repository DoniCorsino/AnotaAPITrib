"""Validações de entrada que dependem das tabelas."""

from __future__ import annotations

from . import tabelas
from .modelos import EntradaInvalida, Nota

# a tabela de NCM é a vigente em 30/11/2026 (Siscomex): para notas de 2027 em diante ela não vale como prova
ULTIMO_ANO_DA_TABELA_NCM = 2026


def validar_ncms(nota: Nota) -> None:
    """NCM inexistente na data da nota é erro de entrada, e não uma nota calculada com PIS/COFINS e ST adivinhados."""
    if nota.data.year > ULTIMO_ANO_DA_TABELA_NCM:
        return
    for n, item in enumerate(nota.itens):
        if not tabelas.ncm_existe(item.ncm, nota.data):
            raise EntradaInvalida(
                f"NCM {item.ncm} não existe na tabela de NCM vigente (Siscomex)", "ENT-011", "ncm", f"#/itens/{n}/ncm"
            )

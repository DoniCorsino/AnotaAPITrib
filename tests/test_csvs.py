"""Todo CSV de app/ abre, tem cabeçalho e linhas, tem datas de vigência válidas e mora numa pasta `dados/`.

Usa só o módulo csv, não o leitor do app, para continuar valendo quando as tabelas mudarem de pasta.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent / "app"
CSVS = sorted(APP.rglob("*.csv"))


def test_existem_csvs():
    assert len(CSVS) >= 24  # 9 tabelas + 15 listas no começo do refactor


@pytest.mark.parametrize("arquivo", CSVS, ids=lambda p: p.relative_to(APP).as_posix())
def test_csv_abre_e_tem_dados(arquivo):
    with arquivo.open(encoding="utf-8", newline="") as f:
        linhas = list(csv.DictReader(f))
    assert linhas, f"{arquivo.name} está vazio"
    assert all(None not in linha for linha in linhas), f"{arquivo.name} tem linha com colunas a mais"
    for linha in linhas:
        for coluna in ("vigencia_inicio", "vigencia_fim"):
            if linha.get(coluna):
                date.fromisoformat(linha[coluna])


@pytest.mark.parametrize("arquivo", CSVS, ids=lambda p: p.relative_to(APP).as_posix())
def test_csv_mora_em_pasta_dados(arquivo):
    assert "dados" in arquivo.relative_to(APP).parts[:-1], f"{arquivo} fora de uma pasta dados/"

"""Sugestão de cClassTrib pelo NCM e anexos da LC 214/2025. O IBS/CBS em si é calculado pela Receita."""

from datetime import date

import pytest

from app.tributos.ibs_cbs import tabelas
from app.tributos.ibs_cbs.tabelas import sugerir_cclass_trib

HOJE = date(2026, 10, 23)
ARROZ = "10063021"  # Anexo I: cesta básica, redução de 100%
MEL = "04090000"  # Anexo VII, item 3: redução de 60%
NOTEBOOK = "84713012"


@pytest.mark.parametrize(
    "ncm,codigo",
    [
        (ARROZ, "200003"),
        (MEL, "200034"),
        ("04072100", "200014"),  # ovos, Anexo XV
        ("08051000", "200014"),  # laranja, posição 08.05
        ("03061400", "200034"),  # caranguejo: 0306.1 entra, 0306.11 e 0306.15 não
        ("31021010", "200038"),  # ureia, insumo agropecuário
        ("96190000", "200035"),  # fraldas
    ],
)
def test_sugestao_pelo_ncm_citado_na_lei(ncm, codigo):
    assert codigo in [c for c, _ in sugerir_cclass_trib(ncm, HOJE)]


def test_excecao_citada_na_lei_nao_entra():
    # Anexo VII, item 1: "0306.1 ..., exceto os produtos da subposição 0306.11"
    assert "200034" not in [c for c, _ in sugerir_cclass_trib("03061100", HOJE)]
    # Anexo XV, item 2: hortícolas das posições 07.01 a 07.10, "exceto os cogumelos e trufas ... 0709.5 e 0710.80.00"
    assert tabelas.no_anexo_lc214(15, "07096000") is True
    assert tabelas.no_anexo_lc214(15, "07095100") is False
    assert tabelas.no_anexo_lc214(15, "07108000") is False


def test_tabela_oficial_completa():
    assert len(tabelas._cclass()) == 173
    assert tabelas.cclass_trib("200003", HOJE).red_cbs == 100

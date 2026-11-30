"""Tabela de NCM do Siscomex: existência por data e o conversor do script de atualização."""

import importlib.util
from datetime import date
from pathlib import Path

import pytest

from tributos_br import tabelas
from tributos_br.__main__ import nota_de_dict
from tributos_br.modelos import EntradaInvalida
from tributos_br.validacao import validar_ncms


def _nota(ncm, data="2026-11-24"):
    return nota_de_dict(
        {
            "emitente": {"uf": "SP"},
            "destinatario": {"uf": "SP"},
            "data": data,
            "itens": [{"ncm": ncm, "valor": "1"}],
        }
    )


def test_ncm_criado_depois_da_tipi_de_2022_e_aceito():
    assert tabelas.ncm_existe("85181020", date(2026, 11, 24))  # consta no Siscomex e não na TIPI do projeto
    validar_ncms(_nota("85181020"))


def test_ncm_inexistente_e_recusado():
    assert not tabelas.ncm_existe("99999999", date(2026, 11, 24))
    with pytest.raises(EntradaInvalida) as erro:
        validar_ncms(_nota("99999999"))
    assert (erro.value.codigo, erro.value.pointer) == ("ENT-011", "#/itens/0/ncm")


def test_ncm_ainda_nao_vigente_na_data_da_nota():
    ncm, (_, inicio) = max(tabelas._ncms().items(), key=lambda kv: kv[1][1])
    if inicio.year < 2023:
        pytest.skip("todos os NCM da tabela começam antes de 2023")
    assert tabelas.ncm_existe(ncm, inicio)
    assert not tabelas.ncm_existe(ncm, date.fromordinal(inicio.toordinal() - 1))


def test_nota_de_2027_nao_e_validada_pela_tabela():
    validar_ncms(_nota("99999999", data="2027-03-15"))  # a tabela é a de 2026


def test_descricao_do_ncm():
    assert tabelas.descricao_ncm("01012100") == "Reprodutores de raça pura"
    assert tabelas.descricao_ncm("99999999") is None


def _script():
    caminho = Path(__file__).resolve().parent.parent / "scripts" / "atualizar_ncm.py"
    spec = importlib.util.spec_from_file_location("atualizar_ncm", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_conversor_fica_so_com_ncm_de_8_digitos_vigentes():
    dados = {
        "Nomenclaturas": [
            {"Codigo": "01", "Descricao": "Animais vivos.", "Data_Inicio": "01/04/2022", "Data_Fim": "31/12/9999"},
            {"Codigo": "0101.21.00", "Descricao": "-- Reprodutores", "Data_Inicio": "01/04/2022", "Data_Fim": "31/12/9999"},
            {"Codigo": "0101.29.00", "Descricao": "-- Outros", "Data_Inicio": "01/04/2022", "Data_Fim": "31/03/2026"},
            {"Codigo": "8518.10.20", "Descricao": "- - Microfones", "Data_Inicio": "02/05/2026", "Data_Fim": "31/12/9999"},
        ]
    }
    assert list(_script().linhas(dados)) == [
        ("01012100", "Reprodutores", "2022-04-01"),
        ("85181020", "Microfones", "2026-05-02"),
    ]

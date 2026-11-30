"""Entrada recusada com código e ponteiro, NCM contra a TIPI e dinheiro com duas casas na saída."""

from datetime import date

import pytest

from tributos_br import EntradaInvalida, Item, Nota, Participante, calcular
from tributos_br.__main__ import nota_de_dict
from tributos_br.validacao import validar_ncms

BASE = {"emitente": {"uf": "SP"}, "destinatario": {"uf": "SP"}, "data": "2026-10-23"}


def recusada(**mudancas):
    dados = {**BASE, "itens": [{"ncm": "84713012", "valor": "1000"}], **mudancas}
    with pytest.raises(EntradaInvalida) as erro:
        nota_de_dict(dados)
    return erro.value


@pytest.mark.parametrize(
    "mudancas,codigo,pointer",
    [
        ({"itens": [{"ncm": "84713012", "valor": "100", "desconto": "150"}]}, "ENT-007", "#/itens/0/desconto"),
        ({"itens": [{"ncm": "84713012", "valor": "-5"}]}, "ENT-006", "#/itens/0/valor"),
        ({"itens": [{"ncm": "84713012", "valor": "10"}, {"ncm": "123", "valor": "10"}]}, "ENT-004", "#/itens/1/ncm"),
        ({"destinatario": {"uf": "XX"}}, "ENT-001", "#/destinatario/uf"),
        ({"emitente": {"uf": "XX"}}, "ENT-001", "#/emitente/uf"),
        ({"emitente": {"uf": "EX"}}, "ENT-009", "#/emitente/uf"),
        ({"metodo_difal": "qualquer"}, "ENT-010", "#/metodo_difal"),
    ],
)
def test_entrada_recusada_diz_o_codigo_e_onde(mudancas, codigo, pointer):
    erro = recusada(**mudancas)
    assert (erro.codigo, erro.pointer) == (codigo, pointer)


def test_continua_sendo_value_error():
    # quem já captura ValueError não quebra
    assert isinstance(recusada(destinatario={"uf": "XX"}), ValueError)


def test_ncm_inexistente_na_tipi_e_erro():
    nota = Nota(Participante("SP"), Participante("SP"), [Item("99999999", "1000")], data=date(2026, 10, 23))
    with pytest.raises(EntradaInvalida) as erro:
        validar_ncms(nota)
    assert (erro.value.codigo, erro.value.pointer) == ("ENT-011", "#/itens/0/ncm")


def test_ncm_existente_passa_e_2027_nao_valida():
    ok = Nota(Participante("SP"), Participante("SP"), [Item("84713012", "1000")], data=date(2026, 10, 23))
    validar_ncms(ok)
    depois = Nota(Participante("SP"), Participante("SP"), [Item("99999999", "1000")], data=date(2027, 3, 15))
    validar_ncms(depois)  # a TIPI é de 2022: em 2027 a NCM muda e não serve de prova


def test_dinheiro_sempre_com_duas_casas():
    nota = Nota(Participante("SP"), Participante("SP"), [Item("84713012", "1000")], data=date(2026, 10, 23))
    r = calcular(nota).como_dict()
    item = r["itens"][0]
    assert item["valor_operacao"] == "1000.00" and item["valor_total"] == "1000.00" and r["valor_nota"] == "1000.00"
    assert item["tributos"]["ICMS"]["valor"] == "180.00"
    isenta = Item("84713012", "1000", pis_cofins="aliquota_zero")
    t = calcular(Nota(Participante("SP"), Participante("SP"), [isenta], data=date(2026, 10, 23))).como_dict()
    assert t["itens"][0]["tributos"]["PIS"]["valor"] == "0.00" and t["totais"]["PIS"] == "0.00"


def test_arroz_a_aliquota_modal_avisa_que_a_uf_pode_ter_regra_propria():
    nota = Nota(
        Participante("SP"),
        Participante("MG", contribuinte_icms=False),
        [Item("10063021", "1000")],
        data=date(2026, 10, 23),
    )
    avisos = calcular(nota).como_dict()["itens"][0]["avisos"]
    texto = " ".join(a["aviso"] for a in avisos)
    assert "cesta básica nacional" in texto and "MG pode ter alíquota reduzida" in texto


def test_numero_invalido_e_erro_de_entrada_e_nao_excecao_do_decimal():
    with pytest.raises(ValueError, match="número inválido: 'abc'"):
        Item("84713012", "abc")

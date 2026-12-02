"""Município x UF antes de qualquer chamada, e o estado geral do IBS/CBS no topo da resposta."""

import pytest

from app.comum.erros import EntradaInvalida
from app.comum.municipio import validar_municipio
from app.services.consolidacao import estado_geral as _estado_geral
from app.services.nota import validar_municipio_da_nota as _validar_municipio
from app.tributos.ibs_cbs.regime import RegimeCalculadora

NOTA = {
    "emitente": {"uf": "SP"},
    "destinatario": {"uf": "MG"},
    "municipio": 3106200,  # Belo Horizonte
}


def test_municipio_da_uf_passa():
    validar_municipio(3106200, "MG")
    validar_municipio("3304557", "rj")


def test_municipio_de_outra_uf_falha_com_codigo():
    with pytest.raises(EntradaInvalida) as erro:
        validar_municipio(3304557, "MG")
    assert (erro.value.codigo, erro.value.pointer) == ("SVC-108", "#/municipio")


@pytest.mark.parametrize("ruim", ["abc", "123", 33045570, ""])
def test_municipio_malformado_falha(ruim):
    with pytest.raises(EntradaInvalida) as erro:
        validar_municipio(ruim, "MG")
    assert erro.value.codigo == "SVC-101"


def test_regime_regular_valida_contra_a_uf_do_destinatario():
    _validar_municipio(NOTA, RegimeCalculadora.REGULAR)
    with pytest.raises(EntradaInvalida, match="não pertence"):
        _validar_municipio({**NOTA, "municipio": 3304557}, RegimeCalculadora.REGULAR)


def test_exportacao_valida_contra_a_uf_do_emitente():
    exportacao = {**NOTA, "destinatario": {"uf": "EX"}, "municipio": 3550308}
    _validar_municipio(exportacao, RegimeCalculadora.REGULAR)
    with pytest.raises(EntradaInvalida):
        _validar_municipio({**exportacao, "municipio": 3106200}, RegimeCalculadora.REGULAR)


def test_simples_nao_usa_municipio():
    _validar_municipio({**NOTA, "municipio": 3304557}, RegimeCalculadora.SIMPLES)


def test_estado_geral():
    ok = {"estado": "CALCULADO"}
    simulado = {"estado": "CALCULO_SIMULADO"}
    erro = {"estado": "INCONSISTENCIA_ENTRADA"}
    nao_aplica = {"estado": "NAO_APLICAVEL"}
    assert _estado_geral([ok, simulado]) == "COMPLETO"
    assert _estado_geral([ok, erro]) == "PARCIAL"
    assert _estado_geral([erro, erro]) == "NAO_CALCULADO"
    assert _estado_geral([nao_aplica, nao_aplica]) == "NAO_APLICAVEL"

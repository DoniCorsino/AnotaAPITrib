"""Exportação: destinatário no exterior (UF EX). ICMS, IPI e PIS/COFINS não incidem; sem DIFAL, FCP nem ST."""

from datetime import date

import pytest

from tributos_br import Item, Nota, Participante, calcular

HOJE = date(2026, 10, 23)
EXTERIOR = Participante("EX", contribuinte_icms=False)


def tributos(emitente, item=None, **nota):
    item = item or Item("84713012", "1000")
    return calcular(Nota(emitente, EXTERIOR, [item], data=HOJE, **nota)).itens[0].tributos


def test_icms_nao_incide_na_exportacao():
    t = tributos(Participante("SP"))
    assert (t["ICMS"].cst, t["ICMS"].valor) == ("41", 0)
    assert not {"DIFAL", "FCP", "FCP_DIFAL", "ICMS_ST", "FCP_ST"} & set(t)


def test_pis_cofins_sem_incidencia_na_exportacao():
    t = tributos(Participante("SP"))
    assert (t["PIS"].cst, t["PIS"].valor, t["COFINS"].cst, t["COFINS"].valor) == ("08", 0, "08", 0)


def test_ipi_imune_na_exportacao():
    t = tributos(Participante("SP", industria=True))
    assert (t["IPI"].cst, t["IPI"].valor) == ("54", 0)


def test_simples_na_exportacao():
    t = tributos(Participante("SP", "simples"))
    assert t["ICMS"].cst == "400" and t["PIS"].cst == "49"


def test_valor_da_nota_na_exportacao_e_so_a_operacao():
    r = calcular(Nota(Participante("SP"), EXTERIOR, [Item("84713012", "1000", frete="50")], data=HOJE))
    assert r.valor_nota == 1050


def test_cest_e_beneficio_nao_mudam_a_exportacao():
    item = Item("22021000", "1000", cest="0301001", beneficio="conv52_91_anexo_i")
    assert tributos(Participante("SP"), item)["ICMS"].valor == 0


def test_exterior_vale_so_como_destino():
    with pytest.raises(ValueError, match="emitente não pode ser do exterior"):
        Nota(Participante("EX"), Participante("SP"), [Item("84713012", "1000")], data=HOJE)


def test_uf_inexistente_continua_recusada():
    with pytest.raises(ValueError, match="UF inválida"):
        Participante("XX")


def test_nao_e_interestadual():
    nota = Nota(Participante("SP"), EXTERIOR, [Item("84713012", "1000")], data=HOJE)
    assert nota.exportacao and not nota.interestadual

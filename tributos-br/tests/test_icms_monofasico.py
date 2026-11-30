"""ICMS monofásico sobre combustíveis (ad rem): cálculo com alíquota informada e auditoria das contas."""

from decimal import Decimal as D

import pytest

from tests.nfe import item, nfe
from tributos_br.__main__ import nota_de_dict
from tributos_br.auditoria import auditar
from tributos_br.calculo import calcular
from tributos_br.modelos import EntradaInvalida


def _nota(mono, regime="real", **extra):
    return nota_de_dict(
        {
            "emitente": {"uf": "SP", "regime": regime},
            "destinatario": {"uf": "SP", "contribuinte_icms": False},
            "data": "2026-10-23",
            "itens": [{"ncm": "27101259", "valor": "6000", "icms_monofasico": mono, **extra}],
        }
    )


def test_cst_02_quantidade_vezes_ad_rem():
    t = calcular(_nota({"quantidade": "1000", "ad_rem": "1.22"})).itens[0].tributos
    assert t["ICMS_MONO"].valor == D("1220.00") and t["ICMS_MONO"].cst == "02"
    assert t["ICMS_MONO"].base == D(1000) and t["ICMS_MONO"].aliquota == D("1.22")
    assert t["ICMS"].valor == 0 and t["ICMS"].cst == "02"  # sem ICMS ad valorem
    assert "conferir" in t["ICMS"].extras  # a alíquota ad rem é informada, não consultada


def test_cst_61_cobrado_anteriormente_nao_tem_nada_a_recolher():
    t = calcular(_nota({"cst": "61", "quantidade": "1000", "ad_rem": "1.22"})).itens[0].tributos
    assert "ICMS_MONO" not in t and t["ICMS"].cst == "61"
    assert t["ICMS"].extras["valor_retido_anteriormente"] == D("1220.00")


def test_sem_destaque_no_simples():
    t = calcular(_nota({"quantidade": "1000", "ad_rem": "1.22"}, regime="simples")).itens[0].tributos
    assert t["ICMS"].cst == "400"


def test_entrada_invalida():
    with pytest.raises(EntradaInvalida) as erro:
        _nota({"cst": "15", "quantidade": "1", "ad_rem": "1"})
    assert erro.value.codigo == "ENT-016"
    with pytest.raises(EntradaInvalida):
        _nota({"quantidade": "-1", "ad_rem": "1"})


def test_totais_e_bases_trazem_o_icms_monofasico():
    r = calcular(_nota({"quantidade": "1000", "ad_rem": "1.22"})).como_dict()
    assert r["totais"]["ICMS_MONO"] == "1220.00" and r["bases"]["ICMS_MONO"] == "1000.00"


# ---------- auditoria ----------


_PIS = {"PISAliq": {"CST": "01", "vBC": "6000.00", "pPIS": "1.65", "vPIS": "99.00"}}
_COFINS = {"COFINSAliq": {"CST": "01", "vBC": "6000.00", "pCOFINS": "7.60", "vCOFINS": "456.00"}}


def _item(icms):
    return item(v_prod="6000.00", icms=icms, pis=_PIS, cofins=_COFINS, ibscbs=False)


def _icms02(q="1000.0000", ad_rem="1.2200", v="1220.00"):
    return {"ICMS02": {"orig": 0, "CST": "02", "qBCMono": q, "adRemICMS": ad_rem, "vICMSMono": v}}


def test_auditoria_icms02_certo():
    xml = nfe(_item(_icms02()), v_nf="6000.00")
    assert not [a for a in auditar(xml).achados if a.tipo in ("conta", "regra")]


def test_auditoria_icms02_conta_errada():
    xml = nfe(_item(_icms02(v="1000.00")), v_nf="6000.00")
    campos = {(a.tipo, a.campo): (a.nota, a.esperado) for a in auditar(xml).achados}
    assert campos[("conta", "vICMSMono")] == (D("1000.00"), D("1220.00"))


def test_auditoria_icms61_cobrado_anteriormente():
    icms = {"ICMS61": {"orig": 0, "CST": "61", "qBCMonoRet": "1000.0000", "adRemICMSRet": "1.2200", "vICMSMonoRet": "1220.00"}}
    xml = nfe(_item(icms), v_nf="6000.00")
    assert not [a for a in auditar(xml).achados if a.tipo in ("conta", "regra")]
    errada = {"ICMS61": {**icms["ICMS61"], "vICMSMonoRet": "1.00"}}
    xml = nfe(_item(errada), v_nf="6000.00")
    assert ("conta", "vICMSMonoRet") in {(a.tipo, a.campo) for a in auditar(xml).achados}

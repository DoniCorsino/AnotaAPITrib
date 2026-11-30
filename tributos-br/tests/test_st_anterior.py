"""ICMS cobrado anteriormente por ST: CST 60 no regime normal e CSOSN 500 no Simples e no MEI."""

import pytest

from tests.nfe import item, nfe
from tributos_br.__main__ import nota_de_dict
from tributos_br.auditoria import auditar
from tributos_br.calculo import calcular
from tributos_br.modelos import EntradaInvalida


def _nota(regime="real", dest="SP", **item_extra):
    return nota_de_dict(
        {
            "emitente": {"uf": "SP", "regime": regime},
            "destinatario": {"uf": dest, "contribuinte_icms": True},
            "consumidor_final": False,
            "data": "2026-11-24",
            "itens": [{"ncm": "22021000", "valor": "1000", "cest": "0300700", "st_anterior": True, **item_extra}],
        }
    )


def _tributos(**kw):
    return calcular(_nota(**kw)).itens[0].tributos


def test_regime_normal_cst_60_sem_icms_nem_st():
    t = _tributos()
    assert t["ICMS"].cst == "60" and t["ICMS"].valor == 0 and "ICMS_ST" not in t
    assert "vICMSSTRet" in t["ICMS"].extras["conferir"]  # a nota precisa trazer os valores retidos


def test_simples_e_mei_csosn_500():
    assert _tributos(regime="simples")["ICMS"].cst == "500"
    assert _tributos(regime="mei")["ICMS"].cst == "500"


def test_pis_e_cofins_sem_icms_para_descontar():
    t = _tributos()
    assert t["PIS"].base == 1000 and t["COFINS"].base == 1000  # não há ICMS destacado na base


def test_exportacao_continua_sem_incidencia():
    assert _tributos(dest="EX")["ICMS"].cst == "41"


def test_nao_combina_com_mva():
    with pytest.raises(EntradaInvalida) as erro:
        _nota(mva="40")
    assert erro.value.codigo == "ENT-017"


def test_sem_a_marca_a_st_e_calculada_normalmente():
    nota = nota_de_dict(
        {
            "emitente": {"uf": "SP", "regime": "real"},
            "destinatario": {"uf": "SP", "contribuinte_icms": True},
            "consumidor_final": False,
            "data": "2026-11-24",
            "itens": [{"ncm": "25221000", "valor": "1000", "cest": "1000100"}],
        }
    )
    assert "ICMS_ST" in calcular(nota).itens[0].tributos


# ---------- auditoria ----------

_PIS = {"PISAliq": {"CST": "01", "vBC": "1000.00", "pPIS": "1.65", "vPIS": "16.50"}}
_COFINS = {"COFINSAliq": {"CST": "01", "vBC": "1000.00", "pCOFINS": "7.60", "vCOFINS": "76.00"}}


def test_auditoria_icms60_nao_acha_icms_nem_st_devidos():
    icms = {"ICMS60": {"orig": 0, "CST": "60", "vBCSTRet": "1000.00", "pST": "18.00", "vICMSSubstituto": "0.00", "vICMSSTRet": "180.00"}}
    xml = nfe(item(icms=icms, pis=_PIS, cofins=_COFINS, ibscbs=False), v_nf="1000.00")
    assert [a for a in auditar(xml).achados if a.tipo in ("conta", "regra")] == []


def test_auditoria_icmssn500_no_simples():
    icms = {"ICMSSN500": {"orig": 0, "CSOSN": "500", "vBCSTRet": "1000.00", "pST": "18.00", "vICMSSubstituto": "0.00", "vICMSSTRet": "180.00"}}
    pis = {"PISOutr": {"CST": "49", "vBC": "0.00", "pPIS": "0.0000", "vPIS": "0.00"}}
    cofins = {"COFINSOutr": {"CST": "49", "vBC": "0.00", "pCOFINS": "0.0000", "vCOFINS": "0.00"}}
    xml = nfe(item(icms=icms, pis=pis, cofins=cofins, ibscbs=False), crt=1, v_nf="1000.00")
    assert [a for a in auditar(xml).achados if a.tipo in ("conta", "regra")] == []

"""A resposta explica por que o CST/CSOSN não é o padrão e diz quando o CST final exige cBenef."""

from app.comum.entrada import nota_de_dict
from app.tributos.calculo import calcular


def _icms(regime="presumido", **item):
    nota = {
        "emitente": {"uf": "SP", "regime": regime},
        "destinatario": {"uf": "SP"},
        "data": "2026-12-03",
        "itens": [{"ncm": "94036000", "valor": 1000} | item],
    }
    return calcular(nota_de_dict(nota)).itens[0].tributos["ICMS"]


def test_isencao_sem_st_vira_cst_40_e_ensina_o_30():
    icms = _icms(beneficio={"tratamento": "isencao"})
    assert icms.cst == "40"
    assert "mva" in icms.extras["cst_motivo"]
    assert icms.extras["exige_cbenef"] is True


def test_isencao_com_st_vira_cst_30():
    icms = _icms(mva=30, beneficio={"tratamento": "isencao"})
    assert icms.cst == "30"
    assert "40" in icms.extras["cst_motivo"] and "ST" in icms.extras["cst_motivo"]
    assert icms.extras["exige_cbenef"] is True


def test_sem_beneficio_nao_tem_motivo_nem_exige_cbenef():
    icms = _icms()
    assert icms.cst == "00"
    assert "cst_motivo" not in icms.extras and "exige_cbenef" not in icms.extras


def test_simples_com_beneficio_explica_o_csosn_400():
    icms = _icms("simples", beneficio={"tratamento": "isencao"})
    assert icms.cst == "400"
    assert "102" in icms.extras["cst_motivo"]


def test_simples_sem_beneficio_segue_102():
    assert _icms("simples").cst == "102"


def test_zfm_avisa_da_inscricao_suframa():
    nota = {
        "emitente": {"uf": "SP", "regime": "presumido"},
        "destinatario": {"uf": "AM", "zfm": True},
        "consumidor_final": False,
        "data": "2026-12-03",
        "itens": [{"ncm": "22021000", "valor": 100}],
    }
    icms = calcular(nota_de_dict(nota)).itens[0].tributos["ICMS"]
    assert "ISUF" in icms.extras["conferir"]

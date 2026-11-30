"""Avisos que o motor deve dar quando não tem como decidir sozinho: cesta básica e ST sem CEST."""

from datetime import date

from tributos_br import Item, Nota, Participante, calcular

HOJE = date(2026, 10, 23)
ARROZ = "10063021"  # LC 214, Anexo I
REFRIGERANTE = "22021000"  # CEST 03.007.00, 03.010.00 e 03.010.01 no Conv. ICMS 142/18


def tributos(emit, dest, item):
    return calcular(Nota(emit, dest, [item], data=HOJE)).itens[0].tributos


def test_arroz_a_aliquota_cheia_avisa_da_cesta_basica():
    t = tributos(Participante("SP"), Participante("SP"), Item(ARROZ, "1000"))
    assert t["PIS"].valor > 0  # o motor não decide a alíquota zero sozinho: só avisa
    assert "Lei 10.925/2004" in t["PIS"].extras["conferir"]
    assert "aliquota_zero" in t["PIS"].extras["conferir"]


def test_arroz_declarado_aliquota_zero_nao_avisa():
    t = tributos(Participante("SP"), Participante("SP"), Item(ARROZ, "1000", pis_cofins="aliquota_zero"))
    assert t["PIS"].valor == 0 and "conferir" not in t["PIS"].extras


def test_ncm_fora_da_cesta_nao_avisa():
    t = tributos(Participante("SP"), Participante("SP"), Item("84713012", "1000"))
    assert "conferir" not in t["PIS"].extras


def test_revenda_sem_cest_avisa_que_a_st_nao_foi_calculada():
    t = tributos(Participante("SP"), Participante("RJ"), Item(REFRIGERANTE, "1000"))
    aviso = t["ICMS"].extras["conferir"]
    assert "CEST 0300700" in aviso and "informe o cest" in aviso and "valor da nota" in aviso
    assert "FEM" not in aviso


def test_destino_mg_cita_o_fem_nas_bebidas():
    t = tributos(Participante("SP"), Participante("MG"), Item(REFRIGERANTE, "1000"))
    assert "FEM" in t["ICMS"].extras["conferir"]


def test_consumidor_final_ou_com_cest_nao_avisa():
    final = tributos(Participante("SP"), Participante("RJ", contribuinte_icms=False), Item(REFRIGERANTE, "1000"))
    assert "conferir" not in final["ICMS"].extras
    com_cest = tributos(Participante("SP"), Participante("SP"), Item(REFRIGERANTE, "1000", cest="0301001"))
    assert "informe o cest" not in com_cest["ICMS"].extras.get("conferir", "")


def _para_revenda(regime="real", **item):
    emit = Participante("SP", regime)
    dest = Participante("SP", contribuinte_icms=True)
    nota = Nota(emit, dest, [Item(**item)], data=HOJE, consumidor_final=False)
    return calcular(nota).itens[0].tributos


def test_cest_sem_mva_na_tabela_avisa_que_a_st_nao_foi_calculada():
    t = _para_revenda(ncm="38151210", valor="1000", cest="0100100")  # sem MVA de SP na tabela
    assert "ICMS_ST" not in t
    assert "CEST 0100100 informado, mas a ST não foi calculada" in t["ICMS"].extras["conferir"]


def test_cest_sem_mva_no_simples_tambem_avisa():
    t = _para_revenda("simples", ncm="38151210", valor="1000", cest="0100100")
    assert "ICMS_ST" not in t and "a ST não foi calculada" in t["ICMS"].extras["conferir"]


def test_cest_com_mva_na_tabela_calcula_a_st_e_nao_avisa():
    t = _para_revenda(ncm="25221000", valor="1000", cest="1000100")
    assert "ICMS_ST" in t and "conferir" not in t["ICMS"].extras


def test_cest_com_mva_informada_nao_avisa():
    t = _para_revenda(ncm="38151210", valor="1000", cest="0100100", mva="40")
    assert "ICMS_ST" in t and "conferir" not in t["ICMS"].extras


def test_cest_em_venda_a_consumidor_final_nao_avisa():
    nota = Nota(Participante("SP"), Participante("SP", contribuinte_icms=False), [Item("38151210", "1000", cest="0100100")], data=HOJE)
    assert "conferir" not in calcular(nota).itens[0].tributos["ICMS"].extras

"""Esperados calculados à mão; a conta está no comentário."""

import json
from datetime import date
from decimal import Decimal as D

import pytest

from app.api.cli import main
from app.comum.erros import EntradaInvalida
from app.comum.dominio import Beneficio, Item, Nota, Participante, Regime
from app.tributos.calculo import calcular
from app.tributos.ipi import calculo as ipi

HOJE = date(2026, 10, 23)
NOTEBOOK = "84713012"  # IPI 15% na TIPI
CAL = "25221000"  # CEST 10.001.00, IVA-ST de SP 49%
MAQUINA = "84378010"  # Anexo I do Conv. 52/91
CATALISADOR = "38151210"  # CEST 01.001.00, autopeças


def nota(emit, dest, *itens, **kw):
    kw.setdefault("data", HOJE)
    return calcular(Nota(emit, dest, list(itens), **kw))


def tributos(resultado, i=0):
    return resultado.itens[i].tributos


def valores(resultado, i=0):
    return {nome: t.valor for nome, t in tributos(resultado, i).items()}


def test_venda_interna_lucro_real():
    r = nota(Participante("SP"), Participante("SP"), Item(NOTEBOOK, 1000))
    # ICMS 1000 × 18% = 180; PIS/COFINS sobre 1000 − 180 = 820
    assert valores(r) == {
        "ICMS": D("180.00"),
        "PIS": D("13.53"),
        "COFINS": D("62.32"),
    }
    assert tributos(r)["ICMS"].cst == "00"
    assert tributos(r)["PIS"].base == D(820)
    # IBS/CBS não são calculados aqui (vêm da Receita), então não entram no total
    assert r.valor_nota == D(1000)


def test_industria_para_revenda_interestadual_ipi_fora_da_base():
    r = nota(Participante("SP", industria=True), Participante("BA"), Item(NOTEBOOK, 1000))
    t = tributos(r)
    # IPI 15% = 150; entre contribuintes para revenda o IPI fica fora da base do ICMS: 1000 × 7% = 70
    assert (t["IPI"].valor, t["IPI"].cst) == (D(150), "50")
    assert (t["ICMS"].base, t["ICMS"].aliquota, t["ICMS"].valor) == (D(1000), D(7), D(70))
    # PIS 930 × 1,65% = 15,345 → 15,35; COFINS 930 × 7,6% = 70,68
    assert (t["PIS"].valor, t["COFINS"].valor) == (D("15.35"), D("70.68"))
    assert "DIFAL" not in t
    assert r.valor_nota == D(1150)


def test_industria_para_consumidor_final_ipi_na_base():
    r = nota(Participante("SP", industria=True), Participante("SP", contribuinte_icms=False), Item(NOTEBOOK, 1000))
    t = tributos(r)
    # base do ICMS 1000 + 150 de IPI = 1150 × 18% = 207; PIS/COFINS sobre 1000 − 207 = 793
    assert (t["ICMS"].base, t["ICMS"].valor) == (D(1150), D(207))
    assert (t["PIS"].valor, t["COFINS"].valor) == (D("13.08"), D("60.27"))


def test_difal_base_unica_com_fcp_rj():
    r = nota(Participante("SP", Regime.PRESUMIDO), Participante("RJ", contribuinte_icms=False), Item(NOTEBOOK, 1000))
    t = valores(r)
    # 12% de SP para RJ = 120; DIFAL 1000 × 20% − 120 = 80; FECP 1000 × 2% = 20
    assert (t["ICMS"], t["DIFAL"], t["FCP_DIFAL"]) == (D(120), D(80), D(20))
    # Presumido: PIS 880 × 0,65% = 5,72; COFINS 880 × 3% = 26,40
    assert (t["PIS"], t["COFINS"]) == (D("5.72"), D("26.40"))
    assert tributos(r)["DIFAL"].extras["metodo"] == "unica"
    # o DIFAL não compõe o valor da nota
    assert r.valor_nota == D(1000)


@pytest.mark.parametrize(
    "metodo,base,difal",
    [
        ("unica", D(1000), D(130)),  # 1000 × (20% − 7%)
        ("dupla", D("1162.50"), D("162.50")),  # 930 / 0,8 = 1162,50; × 20% = 232,50 − 70
        ("por_dentro", D("1162.50"), D("151.13")),  # 1162,50 × 13% = 151,125
    ],
)
def test_tres_metodos_do_difal(metodo, base, difal):
    # PB: interna de 20%, sem FCP geral
    r = nota(Participante("SP"), Participante("PB", contribuinte_icms=False), Item(NOTEBOOK, 1000), metodo_difal=metodo)
    t = tributos(r)["DIFAL"]
    assert (t.base, t.valor) == (base, difal)
    assert "conferir" not in t.extras  # método informado pelo usuário


def test_difal_sem_metodo_conferido_avisa():
    r = nota(Participante("SP"), Participante("MS", contribuinte_icms=False), Item(NOTEBOOK, 1000))
    t = tributos(r)["DIFAL"]
    assert t.extras["metodo"] == "dupla"
    assert "conferir" in t.extras


def test_difal_dupla_bahia():
    r = nota(
        Participante("SP"), Participante("BA", contribuinte_icms=False), Item(NOTEBOOK, 1000), metodo_difal="dupla"
    )
    t = tributos(r)["DIFAL"]
    # 930 / (1 − 20,5%) = 1169,81; × 20,5% = 239,81 − 70 = 169,81
    assert (t.base, t.aliquota, t.valor) == (D("1169.81"), D("20.5"), D("169.81"))


def test_simples_nao_recolhe_difal():
    # STF, ADI 5.464
    r = nota(Participante("SP", Regime.SIMPLES), Participante("BA", contribuinte_icms=False), Item(NOTEBOOK, 1000))
    assert "DIFAL" not in tributos(r)


def test_importado_quatro_por_cento():
    r = nota(Participante("SP"), Participante("BA"), Item(NOTEBOOK, 1000, origem=1))
    assert tributos(r)["ICMS"].aliquota == 4 and tributos(r)["ICMS"].valor == D(40)


def test_fcp_proprio_na_operacao_interna():
    r = nota(Participante("RJ"), Participante("RJ"), Item(NOTEBOOK, 1000))
    assert valores(r)["ICMS"] == D(200) and valores(r)["FCP"] == D(20)


def test_frete_seguro_outras_e_desconto():
    item = Item(NOTEBOOK, 1000, frete=D(50), seguro=D(10), outras=D(5), desconto=D(65))
    r = nota(Participante("SP", industria=True), Participante("SP"), item)
    t = tributos(r)
    # valor da operação 1000 + 50 + 10 + 5 − 65 = 1000: base do IPI e do ICMS
    assert t["IPI"].base == D(1000) and t["ICMS"].base == D(1000)
    # vNF = 1000 − 65 + 50 + 10 + 5 + 150 de IPI
    assert r.valor_nota == D(1150)


def test_st_interna_com_mva_da_tabela():
    item = Item(CAL, 1000, cest="1000100", aliquota_ipi=D(10))
    r = nota(Participante("SP", industria=True), Participante("SP"), item)
    t = tributos(r)
    # ICMS próprio 1000 × 18% = 180 (IPI fora: revenda); ST (1000 + 100) × 1,49 = 1639 × 18% = 295,02 − 180
    assert t["ICMS"].cst == "10"
    assert (t["ICMS_ST"].base, t["ICMS_ST"].valor) == (D("1639.00"), D("115.02"))
    assert t["ICMS_ST"].extras["mva_aplicada"] == D(49)
    assert r.valor_nota == D("1215.02")


def test_st_interestadual_mva_ajustada():
    # autopeça de MG para o RJ: Prot. 41/08, MVA do próprio ato de 71,78%
    r = nota(Participante("MG"), Participante("RJ"), Item(CATALISADOR, 1000, cest="0100100"))
    t = tributos(r)
    # MVA ajustada = 1,7178 × (1 − 12%) / (1 − 22%) − 1 = 93,8031% (a interna do RJ inclui o FECP, Consulta SEFAZ-RJ 58/2024); base 1938,03 × 20% = 387,61 − 120
    assert t["ICMS_ST"].extras["mva_aplicada"] == D("93.8031")
    assert (t["ICMS_ST"].base, t["ICMS_ST"].valor) == (D("1938.03"), D("267.61"))
    assert "Prot. ICMS 41/2008" in t["ICMS_ST"].fundamento
    # FECP do RJ sobre a base da ST: 1938,03 × 2%
    assert t["FCP_ST"].valor == D("38.76")


def test_st_do_simples_sem_mva_ajustada_e_com_deducao_presumida():
    r = nota(Participante("MG", Regime.SIMPLES), Participante("RJ"), Item(CATALISADOR, 1000, cest="0100100"))
    t = tributos(r)
    # Conv. 142/18, cl. 11ª, §1º: MVA original; cl. 13ª, §1º: deduz 12% × 1000 mesmo sem destaque
    assert t["ICMS"].cst == "202" and t["ICMS"].valor == 0
    assert t["ICMS_ST"].extras["mva_aplicada"] == D("71.78")
    assert t["ICMS_ST"].valor == D("223.56")  # 1717,80 × 20% = 343,56 − 120


def test_st_nao_se_aplica_a_consumidor_final():
    r = nota(Participante("SP"), Participante("SP", contribuinte_icms=False), Item(CAL, 1000, cest="1000100"))
    assert "ICMS_ST" not in tributos(r)
    with pytest.raises(ValueError, match="ST só cabe"):
        nota(Participante("SP"), Participante("SP", contribuinte_icms=False), Item(CAL, 1000, mva=D(40)))


def test_simples_csosn_e_credito():
    sem = nota(Participante("SP", Regime.SIMPLES), Participante("SP"), Item(NOTEBOOK, 1000))
    assert tributos(sem)["ICMS"].cst == "102"
    assert tributos(sem)["PIS"].cst == "49" and tributos(sem)["PIS"].valor == 0
    assert "CBS" not in tributos(sem)  # LC 214/2025, art. 348, III, c
    emit = Participante("SP", Regime.SIMPLES, aliquota_credito_sn=D("1.25"))
    com = nota(emit, Participante("SP"), Item(NOTEBOOK, 1000))
    assert tributos(com)["ICMS"].cst == "101" and tributos(com)["ICMS"].extras["valor_credito"] == D("12.50")
    # crédito só para quem está fora do Simples e revende
    assert tributos(nota(emit, Participante("SP", Regime.SIMPLES), Item(NOTEBOOK, 1000)))["ICMS"].cst == "102"


def test_conv52_91_reducao_interestadual():
    r = nota(Participante("SP"), Participante("BA"), Item(MAQUINA, 1000, beneficio="conv52_91_anexo_i"))
    icms = tributos(r)["ICMS"]
    # redução de 26,5714%: base 734,29 × 7% = 51,40 (carga de 5,14%)
    assert (icms.cst, icms.base, icms.valor) == ("20", D("734.29"), D("51.40"))
    assert icms.extras["valor_desonerado"] == D("18.60")


def test_conv52_91_difal_respeita_a_carga_interna_do_destino():
    # cl. 5ª: a carga total é a interna (8,80%). RJ: redução no destino de 1 − 8,8/20 = 56%
    r = nota(
        Participante("SP"),
        Participante("RJ", contribuinte_icms=False),
        Item(MAQUINA, 1000, beneficio="conv52_91_anexo_i"),
    )
    t = tributos(r)
    # origem: 12% com redução de 26,6667% = 88,00; destino: 440 × 20% = 88 − 88 = 0
    assert t["ICMS"].valor == D(88)
    assert (t["DIFAL"].base, t["DIFAL"].valor) == (D(440), D(0))
    assert t["DIFAL"].extras["reducao_base_destino"] == D(56)


def test_beneficio_recusado_com_motivo():
    with pytest.raises(ValueError, match="fora da lista"):
        nota(Participante("SP"), Participante("BA"), Item("87019100", 1000, beneficio="conv52_91_anexo_i"))


def test_isencao_manual_com_cbenef():
    b = Beneficio("isencao", cbenef="SP099999", fundamento="RICMS/SP, Anexo I")
    t = tributos(nota(Participante("SP"), Participante("SP"), Item(NOTEBOOK, 1000, beneficio=b)))["ICMS"]
    assert (t.cst, t.valor, t.extras["cbenef"], t.extras["valor_desonerado"]) == ("40", 0, "SP099999", D(180))


def test_diferimento_parcial():
    b = Beneficio("diferimento", percentual=D("33.33"))
    t = tributos(nota(Participante("SP"), Participante("SP"), Item(NOTEBOOK, 1000, beneficio=b)))["ICMS"]
    # vICMSOp 180; diferido 180 × 33,33% = 59,99; devido 120,01
    assert t.cst == "51"
    assert (t.extras["valor_operacao"], t.extras["valor_diferido"], t.valor) == (D(180), D("59.99"), D("120.01"))


def test_ipi_nao_tributado_e_aliquota_zero():
    nt = tributos(nota(Participante("SP", industria=True), Participante("SP"), Item("01012100", 1000)))["IPI"]
    assert (nt.cst, nt.valor) == ("53", 0)
    zero = tributos(nota(Participante("SP", industria=True), Participante("SP"), Item("30049099", 1000)))["IPI"]
    assert zero.cst == "51"


def test_ipi_zerado_a_partir_de_2027():
    n = Nota(Participante("SP", industria=True), Participante("SP"), [Item(NOTEBOOK, 1000)], data=date(2027, 1, 4))
    t = ipi.calcular(n, n.itens[0])
    assert (t.cst, t.valor) == ("51", 0) and "ADCT art. 126" in t.fundamento


def test_ibs_cbs_fora_antes_de_2026():
    r = nota(Participante("SP"), Participante("SP"), Item(NOTEBOOK, 1000), data=date(2025, 12, 31))
    assert "CBS" not in tributos(r)


def test_totais_de_nota_com_dois_itens():
    r = nota(Participante("SP"), Participante("SP"), Item(NOTEBOOK, 1000), Item(NOTEBOOK, D("500.50")))
    # 180 + 90,09
    assert r.totais["ICMS"] == D("270.09")
    assert r.valor_nota == D("1500.50")


@pytest.mark.parametrize(
    "kwargs,erro",
    [
        ({"ncm": "8471", "valor": 1}, "NCM"),
        ({"ncm": NOTEBOOK, "valor": 1, "origem": 9}, "origem"),
        ({"ncm": NOTEBOOK, "valor": -1}, "negativo"),
        ({"ncm": NOTEBOOK, "valor": 10, "desconto": 11}, "desconto"),
    ],
)
def test_validacao_do_item(kwargs, erro):
    with pytest.raises(ValueError, match=erro):
        Item(**kwargs)


def test_validacao_participante_e_cest():
    with pytest.raises(ValueError, match="UF"):
        Participante("XX")
    with pytest.raises(ValueError, match="não pertence"):
        nota(Participante("SP"), Participante("SP"), Item(NOTEBOOK, 1000, cest="1000100"))


def test_float_nao_herda_erro_binario():
    assert Item(NOTEBOOK, 0.1).valor == D("0.1")


def test_linha_de_comando(tmp_path, capsys):
    arquivo = tmp_path / "nota.json"
    arquivo.write_text(
        json.dumps(
            {
                "data": "2026-10-23",
                "emitente": {"uf": "SP", "regime": "presumido"},
                "destinatario": {"uf": "RJ", "contribuinte_icms": False},
                "itens": [{"ncm": NOTEBOOK, "valor": "1000"}],
            }
        ),
        encoding="utf-8",
    )
    assert main([str(arquivo)]) == 0
    saida = json.loads(capsys.readouterr().out)
    assert saida["totais"]["DIFAL"] == "80.00"
    assert saida["itens"][0]["tributos"]["ICMS"]["aliquota"] == "12"


def test_linha_de_comando_erro(tmp_path, capsys):
    arquivo = tmp_path / "nota.json"
    arquivo.write_text(
        json.dumps({"emitente": {"uf": "SP"}, "destinatario": {"uf": "ZZ"}, "itens": []}), encoding="utf-8"
    )
    assert main([str(arquivo)]) == 1
    assert "UF inválida" in capsys.readouterr().err


@pytest.mark.parametrize(
    "motivo,cst", [("monofasico", "04"), ("aliquota_zero", "06"), ("isenta", "07"), ("suspensao", "09")]
)
def test_pis_cofins_sem_incidencia(motivo, cst):
    r = nota(Participante("SP"), Participante("SP"), Item(NOTEBOOK, 1000, pis_cofins=motivo))
    t = tributos(r)
    assert (t["PIS"].cst, t["PIS"].valor, t["COFINS"].cst, t["COFINS"].valor) == (cst, 0, cst, 0)


def test_pis_cofins_motivo_invalido():
    with pytest.raises(ValueError, match="pis_cofins"):
        Item(NOTEBOOK, 1, pis_cofins="imune")


def test_st_interestadual_mva_ja_ajustada_nao_ajusta_de_novo():
    # pMVAST do XML é a MVA aplicada: a base é valor × (1 + MVA), sem a fórmula do ajuste
    r = nota(Participante("MG"), Participante("RJ"), Item(CATALISADOR, 1000, cest="0100100", mva=71.78, mva_ajustada=True))
    t = tributos(r)
    assert t["ICMS_ST"].extras["mva_aplicada"] == D("71.78")
    assert t["ICMS_ST"].base == D("1717.80")
    assert "já ajustada" in t["ICMS_ST"].fundamento


def test_livro_ncm_4901_sem_icms_pis_cofins():
    # NCM 4901: imunidade de ICMS (CF, art. 150, VI, d) e alíquota zero de PIS/COFINS (Lei 10.865/2004, art. 28, VI)
    r = nota(Participante("SP"), Participante("SP"), Item("49019900", 1000))
    t = tributos(r)
    assert (t["ICMS"].valor, t["ICMS"].cst) == (0, "41")
    assert "livros" in t["ICMS"].fundamento
    assert (t["PIS"].valor, t["COFINS"].valor, t["PIS"].cst) == (0, 0, "06")


def test_st_anterior_cst60_nao_deduz_icms_das_bases():
    # 3600 + frete 20 = 3620; CST 60: ICMS 0; PIS 3620 × 2,32% = 83,98 e COFINS × 10,68% = 386,62
    r = nota(Participante("SP"), Participante("SP"), Item("22021000", 3600, frete=20, st_anterior=True))
    t = tributos(r)
    assert (t["ICMS"].valor, t["ICMS"].cst) == (0, "60")
    assert (t["PIS"].base, t["PIS"].valor, t["COFINS"].valor) == (D("3620"), D("83.98"), D("386.62"))


def test_sem_st_anterior_o_icms_segue_calculado():
    r = nota(Participante("SP"), Participante("SP"), Item("22021000", 3600, frete=20))
    t = tributos(r)
    assert (t["ICMS"].valor, t["ICMS"].cst) == (D("651.60"), "00")


def test_st_anterior_no_simples_e_mei_vira_csosn_500():
    for regime in (Regime.SIMPLES, Regime.MEI):
        r = nota(Participante("SP", regime=regime), Participante("SP"), Item("22021000", 3600, st_anterior=True))
        t = tributos(r)
        assert (t["ICMS"].valor, t["ICMS"].cst) == (0, "500")
        assert "vICMSSTRet" in t["ICMS"].extras["conferir"]
        assert "ICMS_ST" not in t


def test_st_anterior_com_mva_volta_ent_017():
    with pytest.raises(EntradaInvalida) as erro:
        Item("22021000", 3600, st_anterior=True, mva=D("40"))
    assert erro.value.codigo == "ENT-017"


def test_bases_somam_a_base_de_cada_tributo():
    r = nota(Participante("SP"), Participante("SP"), Item("22021000", 1000), Item("22021000", 500))
    assert r.bases["ICMS"] == D("1500")
    assert r.como_dict()["bases"]["ICMS"] == "1500.00"


def test_beneficio_sem_cbenef_avisa_e_com_cbenef_nao():
    sem_cbenef = Beneficio("isencao", fundamento="x")
    sem = nota(Participante("SP", "real"), Participante("SP"), Item("22021000", 1000, beneficio=sem_cbenef))
    assert "cBenef" in tributos(sem)["ICMS"].extras["conferir"]
    ben = Beneficio("isencao", fundamento="x", cbenef="SP999999")
    com = nota(Participante("SP", "real"), Participante("SP"), Item("22021000", 1000, beneficio=ben))
    assert "conferir" not in tributos(com)["ICMS"].extras
    assert tributos(com)["ICMS"].extras["cbenef"] == "SP999999"


def test_beneficio_conhecido_de_sp_traz_o_cbenef_do_ricms():
    # Conv. 100/97, cl. 1ª = Anexo II, art. 9 do RICMS-SP; Conv. 52/91 = art. 12
    for codigo, esperado in (("conv100_97_cl1", "SP020090"), ("conv100_97_cl2", "SP020100")):
        r = nota(Participante("SP", "real"), Participante("MG"), Item("31010000", 1000, beneficio=codigo))
        extras = tributos(r)["ICMS"].extras
        assert extras["cbenef"] == esperado and "conferir" not in extras


def test_componentes_somam_as_parcelas_do_total_da_nfe():
    r = nota(
        Participante("SP", "real"),
        Participante("AM", zfm=True),
        Item("22021000", 1000, frete=20, seguro=5, outras=3, desconto=8),
        Item("22021000", 500),
    )
    comp = r.como_dict()["componentes"]
    assert comp["produtos"] == "1500.00" and comp["frete"] == "20.00" and comp["seguro"] == "5.00"
    assert comp["outras"] == "3.00" and comp["desconto"] == "8.00"
    assert D(comp["icms_desonerado"]) == sum(x.tributos["ICMS"].extras["valor_desonerado"] for x in r.itens)


def test_avisos_do_item_repetem_o_conferir_dos_tributos():
    sem = Beneficio("isencao", fundamento="x")
    r = nota(Participante("SP", "real"), Participante("SP"), Item("22021000", 1000, beneficio=sem), Item("22021000", 10))
    avisos = r.como_dict()["itens"]
    assert avisos[0]["avisos"][0]["tributo"] == "ICMS" and "cBenef" in avisos[0]["avisos"][0]["aviso"]
    esperado = [{"tributo": n, "aviso": t.extras["conferir"]} for n, t in r.itens[1].tributos.items() if t.extras.get("conferir")]
    assert avisos[1]["avisos"] == esperado


def test_dinheiro_sai_sempre_com_duas_casas():
    # ZFM: ICMS isento (CST 40) com tudo zero; PIS/COFINS a zero (CST 06); IPI com base inteira
    r = nota(Participante("SP", "real", industria=True), Participante("AM", zfm=True), Item(NOTEBOOK, 1000))
    saida = r.como_dict()
    t = saida["itens"][0]["tributos"]
    assert (t["ICMS"]["base"], t["ICMS"]["aliquota"], t["ICMS"]["valor"]) == ("0.00", "0.00", "0.00")
    assert t["IPI"]["base"] == "1000.00" and saida["bases"]["IPI"] == "1000.00"
    assert saida["totais"]["PIS"] == "0.00" and saida["totais"]["COFINS"] == "0.00"


def test_zfm_em_sp_usa_o_cbenef_da_tabela_oficial():
    r = nota(Participante("SP", "real"), Participante("AM", zfm=True), Item("22021000", 1000))
    extras = tributos(r)["ICMS"].extras
    assert extras["cbenef"] == "SP010840"
    assert "cBenef" not in extras["conferir"]  # só o aviso da inscrição SUFRAMA (ISUF)
    assert "ISUF" in extras["conferir"]


def test_isencao_devolve_motivo_da_desoneracao():
    r = nota(
        Participante("SP", "real"),
        Participante("AM", zfm=True),
        Item("22021000", 1000),
    )
    extras = tributos(r)["ICMS"].extras
    assert (extras["valor_desonerado"], extras["motivo_desoneracao"]) == (D("70.00"), "7")


def test_venda_para_zfm_zera_icms_pis_cofins():
    # 1000,00 de SP (real) para AM com SUFRAMA: ICMS isento (CST 40), PIS e COFINS a zero (CST 06), IPI segue tributado
    r = nota(
        Participante("SP", "real", industria=True),
        Participante("AM", zfm=True),
        Item(NOTEBOOK, D("1000.00")),
    )
    t = tributos(r)
    assert (t["ICMS"].cst, t["ICMS"].valor) == ("40", D(0))
    assert t["ICMS"].extras["valor_desonerado"] == D("70.00")  # 7% de 1000
    assert (t["PIS"].cst, t["PIS"].valor, t["COFINS"].cst, t["COFINS"].valor) == ("06", D(0), "06", D(0))
    assert "Lei nº 10.996/2004" in t["PIS"].extras["inf_adic"]
    assert t["IPI"].valor == D("150.00")


def test_zfm_respeita_beneficio_e_pis_cofins_informados():
    r = nota(
        Participante("SP", "real"),
        Participante("AM", zfm=True),
        Item(NOTEBOOK, D("1000.00"), pis_cofins="suspensao", beneficio=Beneficio("reducao_base", 50)),
    )
    t = tributos(r)
    assert t["ICMS"].cst == "20"
    assert t["PIS"].cst == "09"


def test_zfm_so_no_amazonas():
    with pytest.raises(ValueError, match="zfm"):
        Participante("SP", zfm=True)


def test_valor_operacao_e_icms_proprio_deduzido_com_duas_casas():
    # SP→SP, isento com ST (CST 30): icms_proprio_deduzido zero
    r = nota(
        Participante("SP", "real"),
        Participante("SP"),
        Item("94036000", 1000, mva=D("40"), beneficio=Beneficio("isencao", fundamento="x", cbenef="SP010840")),
    )
    item = r.como_dict()["itens"][0]
    assert item["valor_operacao"] == "1000.00" and item["valor_total"].count(".") == 1 and len(item["valor_total"].split(".")[1]) == 2
    assert item["tributos"]["ICMS_ST"]["extras"]["icms_proprio_deduzido"] == "0.00"

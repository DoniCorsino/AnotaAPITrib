"""RegimeCalculadora, roteamento e payloads: lógica pura, sem rede."""

from decimal import Decimal

import pytest

from app.comum import erros
from app.tributos.ibs_cbs import payloads
from app.tributos.ibs_cbs.regime import RegimeCalculadora, obter_regime
from app.tributos.ibs_cbs.roteamento import rota_para

NOTA = {
    "emitente": {"uf": "SP", "regime": "real"},
    "destinatario": {"uf": "RJ", "contribuinte_icms": False},
    "data": "2026-10-23",
    "municipio": 3304557,
    "itens": [
        {
            "ncm": "84713012",
            "valor": "1000",
            "frete": "50",
            "desconto": "20",
            "ibs_cbs": {"cst": "000", "cclass_trib": "000001"},
        }
    ],
}
LOCAIS = {
    "itens": [
        {
            "tributos": {
                "ICMS": {"valor": "123.60"},
                "PIS": {"valor": "14.22"},
                "COFINS": {"valor": "65.51"},
                "DIFAL": {"valor": "0.00"},
            }
        }
    ]
}


@pytest.mark.parametrize(
    "regime,esperado",
    [
        ("real", RegimeCalculadora.REGULAR),
        ("presumido", RegimeCalculadora.REGULAR),
        ("simples", RegimeCalculadora.SIMPLES),
        ("mei", RegimeCalculadora.MEI),
    ],
)
def test_regime_do_emitente(regime, esperado):
    assert obter_regime({"emitente": {"regime": regime}}) is esperado


def test_regime_e_obrigatorio():
    with pytest.raises(ValueError, match="regime é obrigatório"):
        obter_regime({"emitente": {"uf": "SP"}})


def test_regime_invalido():
    with pytest.raises(ValueError, match="regime desconhecido"):
        obter_regime({"emitente": {"regime": "lucro"}})
    with pytest.raises(ValueError, match="emitente ausente"):
        obter_regime({})


def test_roteamento_por_regime():
    assert rota_para(RegimeCalculadora.REGULAR).nome == "regime-regular"
    assert rota_para(RegimeCalculadora.REGULAR).url.endswith(
        "/calculadora/observabilidade/regime-geral"
    )
    assert rota_para(RegimeCalculadora.SIMPLES).nome == "simples-nacional"
    assert rota_para(RegimeCalculadora.SIMPLES).url.endswith(
        "/calculadora/observabilidade/simples-nacional"
    )


def test_regular_manda_componentes_da_base():
    p = payloads.montar_regular(NOTA, LOCAIS)
    item = p["itens"][0]
    assert p["uf"] == "RJ" and p["municipio"] == 3304557 and p["tpDoc"] == 55
    assert p["dhFatoGerador"] == "2026-10-23T00:00:00-03:00"
    assert (item["cst"], item["cClassTrib"]) == ("000", "000001")
    c = item["gComponentesBC"]
    assert (
        c["vProd"],
        c["vFrete"],
        c["vDesc"],
        c["vICMS"],
        c["vPIS"],
        c["vCOFINS"],
    ) == tuple(map(payloads._dec, ("1000", "50", "20", "123.60", "14.22", "65.51")))
    assert "aliquotasNominais" not in item  # proibido antes de 2027


def test_regular_manda_tributacao_regular_do_cst_550():
    ibs = {"cst": "550", "cclass_trib": "550003", "cst_reg": "000", "cclass_trib_reg": "000001"}
    nota = {**NOTA, "itens": [{**NOTA["itens"][0], "ibs_cbs": ibs}]}
    item = payloads.montar_regular(nota, LOCAIS)["itens"][0]
    assert item["tributacaoRegular"] == {"cst": "000", "cClassTrib": "000001"}


def test_regular_sem_cst_reg_nao_manda_tributacao_regular():
    assert "tributacaoRegular" not in payloads.montar_regular(NOTA, LOCAIS)["itens"][0]


def test_regular_preenche_aliquotas_de_2027():
    nota = {**NOTA, "data": "2027-01-01"}
    nominais = payloads.montar_regular(nota, LOCAIS)["itens"][0]["aliquotasNominais"]
    assert nominais == {"cbs": Decimal("10.4"), "ibsEstadual": Decimal("0.05"), "ibsMunicipal": Decimal("0.05")}


def test_aliquota_informada_vale_no_lugar_do_padrao():
    item = {**NOTA["itens"][0], "ibs_cbs": {"cst": "000", "cclass_trib": "000001", "aliquotas_nominais": {"cbs": "8.8"}}}
    nota = {**NOTA, "data": "2027-03-15", "itens": [item]}
    nominais = payloads.montar_regular(nota, LOCAIS)["itens"][0]["aliquotasNominais"]
    assert nominais == {"cbs": Decimal("8.8"), "ibsEstadual": Decimal("0.05"), "ibsMunicipal": Decimal("0.05")}


def test_compra_governamental_de_2027_nao_usa_o_padrao():
    nota = {**NOTA, "data": "2027-03-15", "compra_governamental": {"tp_ente_gov": 1}}
    with pytest.raises(erros.EntradaInvalida, match="aliquotas_nominais"):
        payloads.montar_regular(nota, LOCAIS)


def test_regular_exige_aliquotas_nominais_em_2028():
    nota = {**NOTA, "data": "2028-03-15"}
    with pytest.raises(erros.EntradaInvalida, match="aliquotas_nominais"):
        payloads.montar_regular(nota, LOCAIS)
    nota["itens"][0]["ibs_cbs"]["aliquotas_nominais"] = {
        "cbs": "8.8",
        "ibs_estadual": "0.05",
        "ibs_municipal": "0.05",
    }
    assert payloads.montar_regular(nota, LOCAIS)["itens"][0]["aliquotasNominais"][
        "cbs"
    ] == payloads._dec("8.8")


def test_regular_exige_municipio_e_classificacao():
    with pytest.raises(erros.EntradaInvalida, match="municipio"):
        payloads.montar_regular({**NOTA, "municipio": None}, LOCAIS)
    sem = {**NOTA, "itens": [{**NOTA["itens"][0], "ibs_cbs": {"cst": "000"}}]}
    with pytest.raises(erros.EntradaInvalida, match="cclass_trib"):
        payloads.montar_regular(sem, LOCAIS)


def test_simples_base_sem_subtrair_icms():
    nota = {
        **NOTA,
        "emitente": {"uf": "SP", "regime": "simples"},
        "itens": [
            {
                "ncm": "84713012",
                "valor": "1000",
                "frete": "50",
                "desconto": "20",
                "ibs_cbs": {
                    "cclass_trib": "000001",
                    "c_ativ_sn": "01",
                    "p_ibs_sn": "0.10",
                    "p_cbs_sn": "0.90",
                },
            }
        ],
    }
    locais = {"itens": [{"valor_operacao": "1030.00", "tributos": {}}]}
    p = payloads.montar_simples(nota, locais)
    item = p["itens"][0]
    assert p["CRT"] == "1" and p["tpDoc"] == "55"
    assert (
        item["baseCalculo"] == "1030.00"
    )  # valor_operacao do tributos-br, sem ICMS/PIS/COFINS
    assert (item["cAtivSN"], item["pIBSSN"], item["pCBSSN"]) == ("01", "0.10", "0.90")


def test_simples_envia_tp_regime_ibs_cbs_so_quando_informado():
    nota = {
        **NOTA,
        "emitente": {"uf": "SP", "regime": "simples", "crt": "3"},
        "itens": [
            {
                "ncm": "84713012",
                "valor": "1000",
                "ibs_cbs": {
                    "cclass_trib": "000001",
                    "c_ativ_sn": "01",
                    "p_ibs_sn": "1.25",
                    "p_cbs_sn": "2.75",
                },
            }
        ],
    }
    locais = {"itens": [{"valor_operacao": "1000.00", "tributos": {}}]}
    assert "tpRegimeIBSCBS" not in payloads.montar_simples(nota, locais)
    nota["emitente"]["tp_regime_ibs_cbs"] = 2
    p = payloads.montar_simples(nota, locais)
    assert p["CRT"] == "3" and p["tpRegimeIBSCBS"] == "2"


def test_ler_regular_resposta_da_receita():
    resposta = {
        "objetos": [
            {
                "nObj": 1,
                "estadoItem": "CALCULADO",
                "tribCalc": {
                    "IBSCBS": {
                        "gIBSCBS": {
                            "vBC": "826.67",
                            "gIBSUF": {"pIBSUF": "0.10", "vIBSUF": "0.83"},
                            "gIBSMun": {"pIBSMun": "0.00", "vIBSMun": "0.00"},
                            "vIBS": "0.83",
                            "gCBS": {"pCBS": "0.90", "vCBS": "7.44"},
                        }
                    }
                },
            }
        ]
    }
    item = payloads.ler_regular(resposta)[0]
    assert item["estado"] == "CALCULADO" and item["base_calculo"] == "826.67"
    assert item["cbs"] == {"aliquota": "0.90", "valor": "7.44"}
    assert item["ibs"] == {"valor": "0.83"} and item["ibs_uf"]["valor"] == "0.83"


def test_um_codigo_por_campo():
    esperado = {
        "cst": "SVC-102",
        "cclass_trib": "SVC-103",
    }
    for campo, codigo in esperado.items():
        ibs = {"cst": "000", "cclass_trib": "000001"}
        del ibs[campo]
        nota = {**NOTA, "itens": [{**NOTA["itens"][0], "ibs_cbs": ibs}]}
        with pytest.raises(erros.EntradaInvalida) as erro:
            payloads.montar_regular(nota, LOCAIS)
        assert erro.value.codigo == codigo
        assert erro.value.pointer == f"#/itens/0/ibs_cbs/{campo}"
    with pytest.raises(erros.EntradaInvalida) as erro:
        payloads.montar_regular({**NOTA, "municipio": None}, LOCAIS)
    assert (erro.value.codigo, erro.value.pointer) == ("SVC-101", "#/municipio")


def test_aliquota_nominal_incompleta_nao_vira_500():
    nota = {**NOTA, "data": "2028-03-15"}
    nota["itens"][0]["ibs_cbs"]["aliquotas_nominais"] = {"cbs": "8.8"}
    with pytest.raises(erros.EntradaInvalida) as erro:
        payloads.montar_regular(nota, LOCAIS)
    assert erro.value.codigo == "SVC-104" and erro.value.pointer.endswith(
        "/aliquotas_nominais/ibs_estadual"
    )


def test_antes_de_2026_nao_se_aplica():
    import asyncio

    from app.tributos.ibs_cbs.receita import calcular_ibs_cbs as _ibs_cbs

    nota = {**NOTA, "data": "2025-12-31"}
    [item] = asyncio.run(_ibs_cbs(nota, LOCAIS, rota_para(RegimeCalculadora.REGULAR)))
    assert item["estado"] == "NAO_APLICAVEL" and item["erros"] == []


NOTA2 = {"itens": [NOTA["itens"][0], NOTA["itens"][0]]}


def test_totais_null_se_algum_item_nao_foi_calculado():
    from app.api.resposta import juntar as _juntar

    rota = rota_para(RegimeCalculadora.REGULAR)
    ok = {"estado": "CALCULADO", "cbs": {"valor": "6.48"}, "ibs": {"valor": "0.72"}}
    erro = {"estado": "INCONSISTENCIA_ENTRADA", "erros": []}
    todos = _juntar(NOTA2, {"itens": [{}, {}]}, [ok, ok], rota)["totais"]
    assert (todos["CBS"], todos["IBS"]) == ("12.96", "1.44")
    parcial = _juntar(NOTA2, {"itens": [{}, {}]}, [ok, erro], rota)["totais"]
    assert parcial["CBS"] is None and parcial["IBS"] is None


def test_avisa_quando_o_cclass_trib_nao_esta_entre_os_sugeridos_do_ncm():
    from app.api.resposta import juntar as _juntar

    rota = rota_para(RegimeCalculadora.REGULAR)
    ok = {"estado": "CALCULADO", "cbs": {"valor": "1"}, "ibs": {"valor": "1"}}
    nota = {
        "itens": [
            {
                "ncm": "10063021",
                "valor": "100",
                "ibs_cbs": {"cst": "000", "cclass_trib": "000001"},
            }
        ]
    }
    # a consulta de NCM devolve objetos {codigo, nome} (ncm.py)
    ncms = {"10063021": {"cclass_trib_sugeridos": [{"codigo": "200003", "nome": "x"}, {"codigo": "200034", "nome": "y"}]}}
    locais = {"itens": [{}]}
    item = _juntar(nota, locais, [ok], rota, ncms)["itens"][0]
    assert (
        item["avisos"][0]["tributo"] == "IBS_CBS"
        and "200003" in item["avisos"][0]["aviso"]
    )
    # classificação coerente com o NCM: sem aviso
    nota["itens"][0]["ibs_cbs"]["cclass_trib"] = "200003"
    assert "avisos" not in _juntar(nota, {"itens": [{}]}, [ok], rota, ncms)["itens"][0]


def test_simples_nao_calculado_sem_motivo_avisa():
    from app.api.resposta import juntar as _juntar

    rota = rota_para(RegimeCalculadora.SIMPLES)
    nota = {"itens": [{"ncm": "84713012", "valor": "100"}]}
    sem_motivo = {"estado": "NAO_CALCULADO", "erros": []}
    item = _juntar(nota, {"itens": [{}]}, [sem_motivo], rota)["itens"][0]
    assert item["avisos"][0]["tributo"] == "IBS_CBS"
    com_motivo = {"estado": "NAO_CALCULADO", "erros": [{"code": "VSN-015"}]}
    assert "avisos" not in _juntar(nota, {"itens": [{}]}, [com_motivo], rota)["itens"][0]


def test_2028_sem_aliquotas_nominais_explica_o_motivo():
    nota = {**NOTA, "data": "2028-03-15"}
    with pytest.raises(erros.EntradaInvalida, match="não tem alíquota padrão") as erro:
        payloads.montar_regular(nota, LOCAIS)
    assert erro.value.codigo == "SVC-104"
    assert erro.value.pointer.startswith("#/itens/0/ibs_cbs/aliquotas_nominais/")


def test_tp_oper_gov_4_pede_icms_previsto_aos_locais():
    from app.calculo import tributos_locais as tributos_locais

    nota = {**NOTA, "compra_governamental": {"tp_ente_gov": 1, "tp_oper_gov": 4}}
    locais = tributos_locais.para_locais(nota)
    assert locais["icms_previsto"] is True and "compra_governamental" not in locais
    assert "icms_previsto" not in tributos_locais.para_locais(NOTA)


def _nota_is(**is_extra):
    item = {
        "ncm": "24022000",
        "valor": "1000",
        "ibs_cbs": {
            "cst": "000",
            "cclass_trib": "000001",
            "aliquotas_nominais": {
                "cbs": "8.8",
                "ibs_estadual": "0.1",
                "ibs_municipal": "0",
                "imposto_seletivo": {"ad_valorem": "10", "ad_rem": "0"},
            },
            "imposto_seletivo": {"cst": "000", "cclass_trib": "000001", **is_extra},
        },
    }
    return {**NOTA, "data": "2027-03-15", "itens": [item]}


def test_regular_com_imposto_seletivo_manda_o_grupo_sem_componentes():
    locais = {"itens": [{"valor_operacao": "1000.00", "tributos": {}}]}
    item = payloads.montar_regular(_nota_is(quantidade="1", unidade="UN"), locais)["itens"][0]
    assert "gComponentesBC" not in item
    assert item["impostoSeletivo"] == {
        "cst": "000",
        "cClassTrib": "000001",
        "baseCalculo": 1000,
        "quantidade": 1,
        "unidade": "UN",
    }
    assert item["aliquotasNominais"]["impostoSeletivo"] == {"adValorem": 10, "adRem": 0}


def test_imposto_seletivo_exige_cst_e_cclass_trib():
    locais = {"itens": [{"valor_operacao": "1000.00", "tributos": {}}]}
    nota = _nota_is()
    nota["itens"][0]["ibs_cbs"]["imposto_seletivo"].pop("cst")
    with pytest.raises(erros.EntradaInvalida) as erro:
        payloads.montar_regular(nota, locais)
    assert erro.value.codigo == "SVC-110"


def test_ler_regular_imposto_seletivo():
    resposta = {"objetos": [{"estadoItem": "CALCULO_SIMULADO", "tribCalc": {
        "IS": {"vBCIS": "1000.00", "pIS": "10.00", "adRemIS": "0.00", "vIS": "100.00"},
        "IBSCBS": {"gIBSCBS": {"vBC": "1100.00", "gCBS": {"pCBS": "8.80", "vCBS": "96.80"}}},
    }}]}
    item = payloads.ler_regular(resposta)[0]
    assert item["imposto_seletivo"]["valor"] == "100.00"
    assert item["imposto_seletivo"]["base_calculo"] == "1000.00"


def test_simples_manda_is_ja_calculado():
    locais = {"itens": [{"valor_operacao": "1000.00", "tributos": {}}]}
    nota = {**NOTA, "emitente": {"uf": "SP", "regime": "simples"}, "itens": [{
        "ncm": "24022000", "valor": "1000",
        "ibs_cbs": {"cclass_trib": "000001", "c_ativ_sn": "01", "p_ibs_sn": "1", "p_cbs_sn": "2",
                    "imposto_seletivo": {"valor": "100"}},
    }]}
    assert payloads.montar_simples(nota, locais)["itens"][0]["valorImpostoSeletivo"] == "100.00"



def _item_is(base=None):
    bloco = {"cst": "000", "cclass_trib": "000001"}
    if base:
        bloco["base_calculo"] = base
    return {"ncm": "24022000", "valor": "1000", "ibs_cbs": {"cst": "000", "cclass_trib": "000001", "imposto_seletivo": bloco}}


def test_base_padrao_do_is_desconta_icms_pis_e_cofins():
    resultado = {
        "valor_operacao": "1000.00",
        "tributos": {"ICMS": {"valor": "180.00"}, "PIS": {"valor": "13.53"}, "COFINS": {"valor": "62.32"}, "IPI": {"valor": "50.00"}},
    }
    grupo = payloads._imposto_seletivo(_item_is(), 1, resultado)
    assert grupo["baseCalculo"] == Decimal("744.15")  # 1000 - 180 - 13,53 - 62,32; o IPI não está no valor da operação


def test_base_do_is_informada_nao_e_alterada():
    resultado = {"valor_operacao": "1000.00", "tributos": {"ICMS": {"valor": "180.00"}}}
    assert payloads._imposto_seletivo(_item_is("900"), 1, resultado)["baseCalculo"] == 900


def test_base_do_is_em_2027_sem_pis_e_cofins():
    resultado = {"valor_operacao": "1000.00", "tributos": {"ICMS": {"valor": "162.00"}}}
    assert payloads._imposto_seletivo(_item_is(), 1, resultado)["baseCalculo"] == 838


def _juntar_com(data, calculadora, calculo, estado_extra=None):
    from app.api.resposta import juntar as _juntar

    locais = {"itens": [{"valor_total": "1000.00"}], "valor_nota": "1000.00"}
    nota = {"data": data, "itens": [{"ncm": "84713012", "valor": "1000", "ibs_cbs": {"cst": "000", "cclass_trib": "000001"}}]}
    return _juntar(nota, locais, [calculo], calculadora)


_CALCULADO = {"estado": "CALCULADO", "cbs": {"valor": "9.00"}, "ibs": {"valor": "1.00"}, "imposto_seletivo": {"valor": "100.00"}}


def test_valor_da_nota_em_2027_soma_ibs_cbs_e_is():
    r = _juntar_com("2027-03-15", "regime-regular", _CALCULADO)
    assert r["valor_nota"] == "1110.00" and r["itens"][0]["valor_total"] == "1110.00"
    assert r["valor_nota_inclui_ibs_cbs"] is True


def test_valor_da_nota_em_2026_nao_soma():
    r = _juntar_com("2026-10-23", "regime-regular", _CALCULADO)
    assert r["valor_nota"] == "1000.00" and r["valor_nota_inclui_ibs_cbs"] is False


def test_valor_da_nota_no_simples_nao_soma():
    r = _juntar_com("2027-03-15", "simples-nacional", _CALCULADO)
    assert r["valor_nota"] == "1000.00" and r["valor_nota_inclui_ibs_cbs"] is False


def test_valor_da_nota_nao_soma_se_algum_item_falhou():
    r = _juntar_com("2027-03-15", "regime-regular", {"estado": "INCONSISTENCIA_ENTRADA", "erros": []})
    assert r["valor_nota"] == "1000.00" and r["valor_nota_inclui_ibs_cbs"] is False


def test_w03_soma_os_itens_com_as_tags_do_xml():
    from app.api.resposta import juntar as _juntar

    def item(cbs, ibs_uf, ibs_mun, base, dif=None):
        return {
            "estado": "CALCULADO",
            "base_calculo": base,
            "cbs": {"valor": cbs} | ({"diferimento": {"valor": dif}} if dif else {}),
            "ibs_uf": {"valor": ibs_uf},
            "ibs_mun": {"valor": ibs_mun},
            "ibs": {"valor": str(Decimal(ibs_uf) + Decimal(ibs_mun))},
            "imposto_seletivo": {"valor": "10.00"},
            "oficial": {"IBSCBS": {"gIBSCBS": {"gIBSUF": {"gDevTrib": {"vDevTrib": "0.05"}}}}},
        }

    locais = {"itens": [{"valor_total": "1000.00"}, {"valor_total": "500.00"}], "valor_nota": "1500.00"}
    nota = {"data": "2027-03-15", "itens": [{"ibs_cbs": {"imposto_seletivo": {}}}, {"ibs_cbs": {}}]}
    r = _juntar(nota, locais, [item("9.00", "0.10", "0.20", "1000.00", "1.50"), item("4.50", "0.05", "0.10", "500.00")], "regime-regular")
    tot = r["w03"]["IBSCBSTot"]
    assert tot["vBCIBSCBS"] == "1500.00"
    assert tot["gCBS"]["vCBS"] == "13.50" and tot["gCBS"]["vDif"] == "1.50"
    assert tot["gIBS"]["gIBSUF"]["vIBSUF"] == "0.15" and tot["gIBS"]["gIBSUF"]["vDevTrib"] == "0.10"
    assert tot["gIBS"]["gIBSMun"]["vIBSMun"] == "0.30" and tot["gIBS"]["vIBS"] == "0.45"
    assert r["w03"]["ISTot"]["vIS"] == "20.00"
    assert r["w03"]["vNFTot"] == r["valor_nota"]


def test_w03_so_no_regime_regular_com_todos_os_itens_calculados():
    from app.api.resposta import juntar as _juntar

    ok = {"estado": "CALCULADO", "base_calculo": "100.00", "cbs": {"valor": "1"}, "ibs": {"valor": "1"}}
    nota = {"data": "2026-10-23", "itens": [{"ibs_cbs": {}}]}
    locais = {"itens": [{"valor_total": "100.00"}], "valor_nota": "100.00"}
    assert "w03" not in _juntar(nota, dict(locais, itens=[{"valor_total": "100.00"}]), [ok], "simples-nacional")
    assert "w03" not in _juntar(nota, dict(locais, itens=[{"valor_total": "100.00"}]), [{"estado": "FALHA_TECNICA", "erros": []}], "regime-regular")
    r = _juntar(nota, dict(locais, itens=[{"valor_total": "100.00"}]), [ok], "regime-regular")
    assert "w03" in r and "vNFTot" not in r["w03"] and "ISTot" not in r["w03"]  # 2026: sem soma e sem IS


def test_consulta_de_ncm_junta_siscomex_cclass_trib_e_imposto_seletivo():
    from app.calculo.ncm import montar_ncm

    locais = {"existe": True, "descricao": "Cigarros", "cclass_trib_sugeridos": [{"codigo": "200003", "nome": "x"}]}
    receita = {
        "capitulo": "Fumo",
        "posicao": "Cigarros",
        "tributadoPeloImpostoSeletivo": True,
        "temAliquotaAdValorem": True,
        "temAliquotaAdRem": True,
        "unidade": "VN",
    }
    r = montar_ncm("24022000", "2027-03-15", locais, receita)
    assert r["existe"] is True and r["descricao"] == "Cigarros" and r["avisos"] == []
    assert r["imposto_seletivo"] == {"sujeito": True, "ad_valorem": True, "ad_rem": True, "unidade": "VN"}
    assert r["classificacao"] == {"capitulo": "Fumo", "posicao": "Cigarros"}
    assert r["cclass_trib_sugeridos"][0]["codigo"] == "200003"


def test_consulta_de_ncm_com_uma_fonte_fora_do_ar_avisa_e_segue():
    from app.calculo.ncm import montar_ncm

    sem_receita = montar_ncm("84713012", "2026-11-30", {"existe": True, "descricao": "x"}, None)
    assert sem_receita["imposto_seletivo"] is None and sem_receita["existe"] is True
    assert "Imposto Seletivo" in sem_receita["avisos"][0]
    sem_locais = montar_ncm("84713012", "2026-11-30", None, {"tributadoPeloImpostoSeletivo": False})
    assert sem_locais["existe"] is None and sem_locais["imposto_seletivo"]["sujeito"] is False
    assert "tributos-br indisponível" in sem_locais["avisos"][0]


def test_estrutura_da_nota_antes_de_calcular():
    from app.calculo.nota import conferir_estrutura as _conferir_estrutura

    ok = {"emitente": {}, "destinatario": {}, "itens": [{}]}
    _conferir_estrutura(ok)
    for ruim, ponteiro in (
        ({**ok, "destinatario": None}, "#/destinatario"),
        ({k: v for k, v in ok.items() if k != "emitente"}, "#/emitente"),
        ({**ok, "emitente": "SP"}, "#/emitente"),
        ({**ok, "itens": {"a": 1}}, "#/itens"),
        ({**ok, "itens": ["x"]}, "#/itens/0"),
    ):
        with pytest.raises(erros.EntradaInvalida) as erro:
            _conferir_estrutura(ruim)
        assert (erro.value.codigo, erro.value.pointer) == ("SVC-117", ponteiro)

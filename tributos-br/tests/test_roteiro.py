"""Roteiro fixo de cenários de NF-e: roda a cada mudança e trava o que a API devolve hoje.

Cada cenário traz a nota e o que se espera na resposta de `calcular`. Os valores foram conferidos à mão
(base × alíquota). Lacunas conhecidas ficam como `xfail` estrito: quando alguém corrigir, o teste falha e
obriga a trocar a marca pela expectativa certa.

Chaves de `esperado`:
  "TRIBUTO.campo": valor      cst, aliquota, base ou valor do tributo do primeiro item (texto)
  "ausentes": [tributos]      que não podem aparecer
  "aviso_contem": texto       trecho que algum aviso do item deve ter
  "sem_avisos": True          o item não traz aviso
  "valor_nota": texto
"""

import copy

import pytest

from tributos_br.__main__ import nota_de_dict
from tributos_br.calculo import calcular


def nota(regime="real", dest="SP", contribuinte=False, data="2026-11-24", industria=False, **item):
    emitente = {"uf": "SP", "regime": regime} | ({"industria": True} if industria else {})
    return {
        "emitente": emitente,
        "destinatario": {"uf": dest, "contribuinte_icms": contribuinte},
        "data": data,
        "itens": [{"ncm": "84713012", "valor": "1000", **item}],
    }


def revenda(regime="real", **item):
    """Venda interna para contribuinte que vai revender."""
    n = nota(regime, contribuinte=True, **item)
    n["consumidor_final"] = False
    return n


def com_credito(n, aliquota):
    n = copy.deepcopy(n)
    n["emitente"]["aliquota_credito_sn"] = aliquota
    return n


CAL = {"ncm": "25221000", "cest": "1000100"}  # MVA de 49% na tabela de SP
SEM_MVA = {"ncm": "38151210", "cest": "0100100"}  # CEST sem MVA na tabela de SP

CENARIOS = [
    (
        "venda interna a consumidor final",
        nota(),
        {"ICMS.cst": "00", "ICMS.aliquota": "18", "ICMS.valor": "180.00", "PIS.cst": "01", "PIS.base": "820.00",
         "PIS.valor": "13.53", "COFINS.valor": "62.32", "ausentes": ["IPI", "ICMS_ST", "DIFAL"], "sem_avisos": True,
         "valor_nota": "1000.00"},
    ),
    (
        "indústria com IPI de 10%: o IPI entra na base do ICMS",
        nota(industria=True, aliquota_ipi="10"),
        {"IPI.cst": "50", "IPI.valor": "100.00", "ICMS.base": "1100.00", "ICMS.valor": "198.00",
         "PIS.valor": "13.23", "COFINS.valor": "60.95", "valor_nota": "1100.00"},
    ),
    ("sem industria: sem IPI", nota(aliquota_ipi="10"), {"ausentes": ["IPI"], "valor_nota": "1000.00"}),
    (
        "interestadual SP para RJ, consumidor final: interestadual de 12%, DIFAL e FCP",
        nota(dest="RJ"),
        {"ICMS.aliquota": "12", "ICMS.valor": "120.00", "DIFAL.aliquota": "20", "DIFAL.valor": "80.00",
         "FCP_DIFAL.valor": "20.00", "PIS.base": "880.00", "valor_nota": "1000.00"},
    ),
    (
        "ST interna SP para SP com MVA da tabela",
        revenda(**CAL),
        {"ICMS.cst": "10", "ICMS.valor": "180.00", "ICMS_ST.base": "1490.00", "ICMS_ST.valor": "88.20",
         "sem_avisos": True, "valor_nota": "1088.20"},
    ),
    (
        "ST com mva informada na nota",
        revenda(mva="40", **SEM_MVA),
        {"ICMS_ST.base": "1400.00", "ICMS_ST.valor": "72.00", "sem_avisos": True},
    ),
    (
        "CEST sem MVA na tabela: a ST não é calculada e a API avisa",
        revenda(**SEM_MVA),
        {"ausentes": ["ICMS_ST"], "ICMS.cst": "00", "aviso_contem": "a ST não foi calculada",
         "valor_nota": "1000.00"},
    ),
    (
        "CEST em venda a consumidor final: ST não cabe e não avisa",
        nota(**SEM_MVA),
        {"ausentes": ["ICMS_ST"], "sem_avisos": True},
    ),
    (
        "Simples: sem destaque de ICMS, PIS e COFINS no DAS",
        nota("simples"),
        {"ICMS.cst": "102", "ICMS.valor": "0.00", "PIS.cst": "49", "PIS.valor": "0.00", "COFINS.valor": "0.00",
         "valor_nota": "1000.00"},
    ),
    (
        "Simples com ST: CSOSN 202",
        revenda("simples", **CAL),
        {"ICMS.cst": "202", "ICMS_ST.valor": "88.20", "valor_nota": "1088.20"},
    ),
    (
        "Simples com ST e crédito: CSOSN 201",
        com_credito(revenda("simples", **CAL), "2.5"),
        {"ICMS.cst": "201", "ICMS_ST.valor": "88.20"},
    ),
    (
        "ST cobrada anteriormente (st_anterior): CST 60, sem ICMS nem ST",
        revenda(ncm="22021000", cest="0300700", st_anterior=True),
        {"ICMS.cst": "60", "ICMS.valor": "0.00", "ausentes": ["ICMS_ST"], "PIS.base": "1000.00",
         "aviso_contem": "vICMSSTRet"},
    ),
    (
        "Simples com ST cobrada anteriormente: CSOSN 500",
        revenda("simples", ncm="22021000", cest="0300700", st_anterior=True),
        {"ICMS.cst": "500", "ICMS.valor": "0.00", "ausentes": ["ICMS_ST"]},
    ),
    ("MEI: igual ao Simples", nota("mei"), {"ICMS.cst": "102", "PIS.cst": "49", "ausentes": ["IPI"]}),
    (
        "arroz (cesta básica): tributação cheia e aviso para o contador conferir",
        nota(ncm="10063021"),
        {"PIS.cst": "01", "PIS.valor": "13.53", "aviso_contem": "Lei 10.925/2004"},
    ),
    (
        "arroz declarado com alíquota zero",
        nota(ncm="10063021", pis_cofins="aliquota_zero"),
        {"PIS.cst": "06", "PIS.valor": "0.00", "COFINS.valor": "0.00"},
    ),
    (
        "exportação: sem ICMS, PIS e COFINS",
        nota(dest="EX"),
        {"ICMS.cst": "41", "ICMS.valor": "0.00", "PIS.cst": "08", "COFINS.cst": "08", "ausentes": ["DIFAL", "ICMS_ST"]},
    ),
    (
        "2027: PIS, COFINS e IPI zerados",
        nota(industria=True, data="2027-03-15"),
        {"IPI.cst": "51", "IPI.valor": "0.00", "ICMS.valor": "180.00", "ausentes": ["PIS", "COFINS"]},
    ),
    (
        "2030: ICMS interno a 8/10",
        nota(data="2030-06-01"),
        {"ICMS.aliquota": "14.4", "ICMS.valor": "144.00", "aviso_contem": "ADCT art. 128"},
    ),
    (
        "2030: a interestadual fica cheia",
        nota(dest="MG", data="2030-06-01"),
        {"ICMS.aliquota": "12", "ICMS.valor": "120.00"},
    ),
    ("2033: ICMS extinto", nota(data="2033-01-01"), {"ICMS.cst": "41", "ICMS.valor": "0.00"}),
    (
        "nota de crédito: só IBS/CBS, sem tributos legados",
        nota() | {"finalidade": "credito"},
        {"ausentes": ["ICMS", "PIS", "COFINS", "IPI"]},
    ),
    (
        "ICMS monofásico de combustível (CST 02): quantidade × ad rem",
        nota(icms_monofasico={"quantidade": "1000", "ad_rem": "1.22"}),
        {"ICMS.cst": "02", "ICMS.valor": "0.00", "ICMS_MONO.valor": "1220.00"},
    ),
    (
        "gasolina sem declarar o monofásico: tributação geral e aviso de combustível",
        nota(ncm="27101259"),
        {"PIS.cst": "01", "aviso_contem": "é de combustível"},
    ),
    (
        "gasolina declarada monofásica na revenda: CST 04 e sem aviso",
        nota(ncm="27101259", pis_cofins="monofasico"),
        {"PIS.cst": "04", "PIS.valor": "0.00", "COFINS.cst": "04", "sem_avisos": True},
    ),
    (
        "2027: combustível não leva aviso de PIS/COFINS, que acabaram",
        nota(ncm="27101259", data="2027-03-15"),
        {"ausentes": ["PIS", "COFINS"], "sem_avisos": True},
    ),
]


PARAMETROS = [c if hasattr(c, "marks") else pytest.param(*c, id=c[0]) for c in CENARIOS]


@pytest.mark.parametrize(("nome", "entrada", "esperado"), PARAMETROS)
def test_cenario(nome, entrada, esperado):
    resposta = calcular(nota_de_dict(copy.deepcopy(entrada))).como_dict()
    item = resposta["itens"][0]
    tributos = item["tributos"]
    for chave, valor in esperado.items():
        if chave == "ausentes":
            for tributo in valor:
                assert tributo not in tributos, f"{nome}: {tributo} não devia aparecer"
        elif chave == "aviso_contem":
            avisos = " | ".join(a["aviso"] for a in item["avisos"])
            assert valor in avisos, f"{nome}: nenhum aviso com {valor!r}; avisos: {avisos!r}"
        elif chave == "sem_avisos":
            assert item["avisos"] == [], f"{nome}: avisos inesperados {item['avisos']}"
        elif chave == "valor_nota":
            assert resposta["valor_nota"] == valor, f"{nome}: valor_nota"
        else:
            tributo, campo = chave.split(".")
            assert str(tributos[tributo][campo]) == valor, f"{nome}: {chave} = {tributos[tributo][campo]}, esperado {valor}"

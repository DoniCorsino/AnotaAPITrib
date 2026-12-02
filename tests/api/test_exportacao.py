"""Exportação (destinatário EX) no service: classificação assumida, UF do emitente e item sem grupo gIBSCBS."""

from app.services.consolidacao import juntar as _juntar
from app.services.nota import normalizar as _normalizar
from app.tributos.ibs_cbs import payloads
from app.tributos.ibs_cbs.regime import RegimeCalculadora
from app.tributos.ibs_cbs.roteamento import rota_para

EXPORTACAO = {
    "emitente": {"uf": "SP", "regime": "real"},
    "destinatario": {"uf": "EX", "contribuinte_icms": False},
    "data": "2026-10-23",
    "municipio": 3550308,
    "itens": [{"ncm": "84713012", "valor": "1000"}],
}
LEGADO = {"itens": [{"tributos": {"ICMS": {"valor": "0"}}}]}


def test_exportacao_sem_classificacao_assume_410004():
    nota = _normalizar(EXPORTACAO)
    assert nota["itens"][0]["ibs_cbs"] == {"cst": "410", "cclass_trib": "410004"}
    assert nota["_cclass_assumido"] == [1]


def test_exportacao_com_classificacao_informada_nao_e_sobrescrita():
    nota = {
        **EXPORTACAO,
        "itens": [
            {
                "ncm": "27101259",
                "valor": "1000",
                "ibs_cbs": {"cst": "410", "cclass_trib": "410013"},
            }
        ],
    }
    nota = _normalizar(nota)
    assert (
        nota["itens"][0]["ibs_cbs"]["cclass_trib"] == "410013"
        and nota["_cclass_assumido"] == []
    )


def test_exportacao_manda_a_uf_do_emitente_para_a_receita():
    payload = payloads.montar_regular(_normalizar(EXPORTACAO), LEGADO)
    assert payload["uf"] == "SP" and payload["itens"][0]["cClassTrib"] == "410004"


def test_item_calculado_sem_grupo_gibscbs_vale_zero():
    resposta = {
        "objetos": [
            {
                "estadoItem": "CALCULADO",
                "tribCalc": {"IBSCBS": {"CST": "410", "cClassTrib": "410004"}},
            }
        ]
    }
    [item] = payloads.ler_regular(resposta)
    assert item["cbs"]["valor"] == "0.00" and item["ibs"]["valor"] == "0.00"


def test_totais_e_aviso_da_classificacao_assumida():
    nota = _normalizar(EXPORTACAO)
    calculo = {
        "estado": "CALCULADO",
        "cbs": {"aliquota": None, "valor": "0.00"},
        "ibs": {"valor": "0.00"},
        "erros": [],
    }
    saida = _juntar(
        nota, {"itens": [{"avisos": []}]}, [calculo], rota_para(RegimeCalculadora.REGULAR)
    )
    assert saida["totais"]["CBS"] == "0.00" and saida["totais"]["IBS"] == "0.00"
    assert "410004" in saida["itens"][0]["avisos"][0]["aviso"]

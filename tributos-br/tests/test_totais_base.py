"""Totais de base do total da NF-e: vBC, vBCST, vProd, vFrete, vSeg, vOutro, vDesc, vICMSDeson."""

from decimal import Decimal

from tributos_br.__main__ import nota_de_dict
from tributos_br.calculo import calcular


def _nota(itens, **extra):
    return nota_de_dict(
        {
            "emitente": {"uf": "SP", "regime": "real"},
            "destinatario": {"uf": "SP", "contribuinte_icms": False},
            "data": "2026-10-23",
            "itens": itens,
            **extra,
        }
    )


def test_bases_somam_por_tributo():
    r = calcular(
        _nota([{"ncm": "84713012", "valor": "1000"}, {"ncm": "84713012", "valor": "500", "frete": "50"}])
    ).como_dict()
    por_item = [i["tributos"]["ICMS"]["base"] for i in r["itens"]]
    assert por_item == ["1000.00", "550.00"]
    assert r["bases"]["ICMS"] == "1550.00"
    assert Decimal(r["bases"]["PIS"]) == sum(Decimal(i["tributos"]["PIS"]["base"]) for i in r["itens"])


def test_componentes_da_nota():
    r = calcular(
        _nota([{"ncm": "84713012", "valor": "1000", "frete": "50", "seguro": "10", "outras": "5", "desconto": "20"}])
    ).como_dict()
    assert r["componentes"] == {
        "produtos": "1000.00",
        "frete": "50.00",
        "seguro": "10.00",
        "outras": "5.00",
        "desconto": "20.00",
        "icms_desonerado": "0.00",
    }


def test_icms_desonerado_soma_o_valor_desonerado():
    beneficio = {"tratamento": "isencao", "fundamento": "teste"}
    r = calcular(
        _nota([{"ncm": "84713012", "valor": "1000", "beneficio": beneficio}, {"ncm": "84713012", "valor": "100"}])
    ).como_dict()
    assert r["componentes"]["icms_desonerado"] == "180.00"  # 18% de 1000, do item isento
    assert r["bases"]["ICMS"] == "100.00"  # o isento não tem base


def test_bases_trazem_so_os_tributos_calculados():
    r = calcular(_nota([{"ncm": "84713012", "valor": "1000"}], finalidade="credito")).como_dict()
    assert r["bases"] == {}

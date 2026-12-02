"""Exemplos de entrada que aparecem na documentação (/docs) do POST /v1/calcular."""

from __future__ import annotations

EXEMPLOS = {
    "regime_regular": {
        "summary": "Lucro real, SP para RJ, consumidor final",
        "value": {
            "emitente": {"uf": "SP", "regime": "real"},
            "destinatario": {"uf": "RJ", "contribuinte_icms": False},
            "data": "2026-10-23",
            "municipio": 3304557,
            "itens": [
                {
                    "ncm": "84713012",
                    "quantidade": "2",
                    "valor": "1000",
                    "frete": "50",
                    "desconto": "20",
                    "ibs_cbs": {"cst": "000", "cclass_trib": "000001"},
                }
            ],
        },
    },
    "simples": {
        "summary": "Simples Nacional (IBS/CBS a partir de 2027)",
        "value": {
            "emitente": {"uf": "SP", "regime": "simples"},
            "destinatario": {"uf": "SP"},
            "data": "2027-03-15",
            "itens": [
                {
                    "ncm": "84713012",
                    "valor": "1000",
                    "ibs_cbs": {
                        "cclass_trib": "000001",
                        "c_ativ_sn": "01",
                        "p_ibs_sn": "0.10",
                        "p_cbs_sn": "0.90",
                    },
                }
            ],
        },
    },
    "imposto_seletivo": {
        "summary": "Imposto Seletivo (cigarros, 2027)",
        "value": {
            "emitente": {"uf": "SP", "regime": "real"},
            "destinatario": {"uf": "SP", "contribuinte_icms": False},
            "data": "2027-03-15",
            "municipio": 3550308,
            "itens": [
                {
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
                        "imposto_seletivo": {
                            "cst": "000",
                            "cclass_trib": "000001",
                            "quantidade": "1",
                            "unidade": "UN",
                        },
                    },
                }
            ],
        },
    },
    "simples_crt3_opcao_simples": {
        "summary": "CRT 3 que optou pelo Simples (tp_regime_ibs_cbs = 2)",
        "value": {
            "emitente": {
                "uf": "SP",
                "regime": "simples",
                "crt": "3",
                "tp_regime_ibs_cbs": 2,
            },
            "destinatario": {"uf": "SP"},
            "data": "2027-03-15",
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
        },
    },
}

"""Notas de entrada do teste de respostas salvas. Cada caso cobre um caminho do POST /v1/calcular.

Para acrescentar um caso: ponha a nota aqui, rode `REGRAVAR=1 python -m pytest tests/respostas_salvas`
e confira o arquivo novo em `golden/`.
"""

from __future__ import annotations

REAL = {"uf": "SP", "regime": "real"}
CONSUMIDOR_RJ = {"uf": "RJ", "contribuinte_icms": False}
CLASSE = {"cst": "000", "cclass_trib": "000001"}
SN = {"cclass_trib": "000001", "c_ativ_sn": "01", "p_ibs_sn": "0.10", "p_cbs_sn": "0.90"}


def item(ncm="84713012", valor="1000", **extra):
    return {"ncm": ncm, "valor": valor, "ibs_cbs": dict(CLASSE), **extra}


# capital de cada UF de destino: o regime regular exige o município do IBS
CAPITAL = {"SP": 3550308, "RJ": 3304557, "MG": 3106200, "BA": 2927408, "AL": 2704302, "AC": 1200401, "AM": 1302603}


def nota(emitente, destinatario, itens, data="2026-10-23", **extra):
    saida = {"emitente": emitente, "destinatario": destinatario, "data": data, "itens": itens, **extra}
    if emitente.get("regime") != "simples" and destinatario["uf"] in CAPITAL and "municipio" not in extra:
        saida["municipio"] = CAPITAL[destinatario["uf"]]
    return saida


# (nota, modo da Receita simulada): "ok" | "fora_do_ar" | "erro_500" | "recusa_400" | "item_com_erro"
CASOS: dict[str, tuple[dict, str]] = {
    "regular_sp_rj_consumidor_final": (
        nota(REAL, CONSUMIDOR_RJ, [item(frete="50", desconto="20")]),
        "ok",
    ),
    "regular_sp_sp_contribuinte": (nota(REAL, {"uf": "SP"}, [item()], municipio=3550308), "ok"),
    "regular_dois_itens": (
        nota(REAL, {"uf": "MG"}, [item(valor="500"), item(ncm="39173100", valor="300")], municipio=3106200),
        "ok",
    ),
    **{
        f"difal_{metodo}": (nota(REAL, CONSUMIDOR_RJ, [item()], municipio=3304557, metodo_difal=metodo), "ok")
        for metodo in ("unica", "dupla", "por_dentro", "unica_por_dentro")
    },
    **{
        f"difal_base_da_uf_{uf.lower()}": (
            nota(REAL, {"uf": uf, "contribuinte_icms": False}, [item(valor="800")]),
            "ok",
        )
        for uf in ("AL", "MG", "BA", "AC")
    },
    "st_mg_ba_cimento": (
        nota({"uf": "MG", "regime": "real"}, {"uf": "BA"}, [item(ncm="25232910", cest="0500100")]),
        "ok",
    ),
    "st_mg_ba_catalisador_com_mva": (
        nota({"uf": "MG", "regime": "real"}, {"uf": "BA"}, [item(ncm="38151210", cest="0100100", mva="50")]),
        "ok",
    ),
    "ipi_industria_pela_tipi": (
        nota({"uf": "SP", "regime": "real", "industria": True}, {"uf": "SP"}, [item()]),
        "ok",
    ),
    "ipi_aliquota_informada": (
        nota({"uf": "SP", "regime": "real", "industria": True}, {"uf": "RJ"}, [item(aliquota_ipi="5")]),
        "ok",
    ),
    "pis_cofins_monofasico": (
        nota(REAL, {"uf": "SP"}, [item(ncm="30049099", pis_cofins="monofasico")]),
        "ok",
    ),
    "pis_cofins_aliquota_zero": (nota(REAL, {"uf": "SP"}, [item(pis_cofins="aliquota_zero")]), "ok"),
    "beneficio_conv100_cl1": (
        nota(REAL, {"uf": "MG"}, [item(ncm="31010000", beneficio="conv100_97_cl1")]),
        "ok",
    ),
    "zona_franca_manaus": (nota(REAL, {"uf": "AM", "zfm": True}, [item()]), "ok"),
    "compra_governamental_icms_previsto": (
        nota(REAL, {"uf": "SP"}, [item()], compra_governamental={"tp_oper_gov": 4, "tp_ente_gov": 1}),
        "ok",
    ),
    "simples_nacional": (
        nota(
            {"uf": "SP", "regime": "simples"},
            {"uf": "SP"},
            [{"ncm": "84713012", "valor": "1000", "ibs_cbs": dict(SN)}],
            data="2027-03-15",
        ),
        "ok",
    ),
    "simples_com_credito_de_icms": (
        nota(
            {"uf": "SP", "regime": "simples", "aliquota_credito_sn": "2.5"},
            {"uf": "RJ"},
            [{"ncm": "84713012", "valor": "1000", "ibs_cbs": dict(SN)}],
            data="2027-03-15",
        ),
        "ok",
    ),
    # hoje a API responde 422 aqui ("mei" não é Regime em models/dominio.py); o teste guarda o comportamento atual
    "mei": (nota({"uf": "SP", "regime": "mei"}, {"uf": "SP"}, [item()]), "ok"),
    # hoje a API responde 422 aqui ("EX" não está em UFS); o teste guarda o comportamento atual
    "exportacao": (
        nota(REAL, {"uf": "EX"}, [{"ncm": "84713012", "valor": "1000"}], municipio=3550308),
        "ok",
    ),
    "imposto_seletivo": (
        nota(
            REAL,
            {"uf": "SP", "contribuinte_icms": False},
            [
                {
                    "ncm": "24022000",
                    "valor": "1000",
                    "ibs_cbs": {
                        **CLASSE,
                        "aliquotas_nominais": {
                            "cbs": "8.8",
                            "ibs_estadual": "0.1",
                            "ibs_municipal": "0",
                            "imposto_seletivo": {"ad_valorem": "10", "ad_rem": "0"},
                        },
                        "imposto_seletivo": {"cst": "000", "cclass_trib": "000001", "quantidade": "1", "unidade": "UN"},
                    },
                }
            ],
            data="2027-03-15",
            municipio=3550308,
        ),
        "ok",
    ),
    "antes_de_2026": (nota(REAL, {"uf": "SP"}, [item()], data="2025-06-01"), "ok"),
    "receita_fora_do_ar": (nota(REAL, {"uf": "SP"}, [item()]), "fora_do_ar"),
    "receita_responde_500": (nota(REAL, {"uf": "SP"}, [item()]), "erro_500"),
    "receita_recusa_400": (nota(REAL, {"uf": "SP"}, [item()]), "recusa_400"),
    "receita_item_com_erro": (nota(REAL, {"uf": "SP"}, [item(), item(valor="200")]), "item_com_erro"),
    "erro_municipio_de_outra_uf": (nota(REAL, {"uf": "MG"}, [item()], municipio=3304557), "ok"),
    "erro_sem_itens": (nota(REAL, {"uf": "SP"}, []), "ok"),
    "erro_regime_desconhecido": (nota({"uf": "SP", "regime": "lucro"}, {"uf": "SP"}, [item()]), "ok"),
    "erro_ncm_invalido": (nota(REAL, {"uf": "SP"}, [item(ncm="123")]), "ok"),
}

"""IBS/CBS na base do ICMS a partir de 2027, pela rota, com uma Receita simulada que calcula sobre os componentes."""

from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal

import httpx
import pytest
from fastapi.testclient import TestClient

from app.auditoria.auditoria import auditar
from app.main import app

CLASSE = {"cst": "000", "cclass_trib": "000001"}
SEM_DIFAL = {"uf": "SP", "contribuinte_icms": False}


def _c(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.01"), ROUND_HALF_UP)


def _objeto(item: dict) -> dict:
    """Como a Receita: base = componentes menos tributos; com IS, base do IS mais o IS."""
    imposto_sel = None
    if "impostoSeletivo" in item:
        base_is = Decimal(str(item["impostoSeletivo"]["baseCalculo"]))
        valor_is = _c(base_is * Decimal("0.10"))
        base, imposto_sel = base_is + valor_is, {"vBCIS": str(base_is), "vIS": str(valor_is)}
    else:
        v = {k: Decimal(str(x)) for k, x in item["gComponentesBC"].items()}
        soma = sum(v.get(k, 0) for k in ("vProd", "vFrete", "vSeg", "vOutro"))
        fora = ("vDesc", "vPIS", "vCOFINS", "vICMS", "vFCP", "vICMSUFDest", "vFCPUFDest")
        base = soma - sum(v.get(k, 0) for k in fora)
    cbs, uf, mun = (_c(base * Decimal(a) / 100) for a in ("10.4", "0.05", "0.05"))
    tributos = {
        "IBSCBS": {
            "gIBSCBS": {
                "vBC": str(base),
                "gIBSUF": {"pIBSUF": "0.05", "vIBSUF": str(uf)},
                "gIBSMun": {"pIBSMun": "0.05", "vIBSMun": str(mun)},
                "vIBS": str(uf + mun),
                "gCBS": {"pCBS": "10.4", "vCBS": str(cbs)},
            }
        }
    }
    if imposto_sel:
        tributos["IS"] = imposto_sel
    return {"estadoItem": "CALCULADO", "erros": [], "tribCalc": tributos}


@pytest.fixture
def receita(monkeypatch):
    estado = {"chamadas": 0, "cai_a_partir_de": None}

    async def post(self, url, **kw):
        estado["chamadas"] += 1
        if estado["cai_a_partir_de"] and estado["chamadas"] >= estado["cai_a_partir_de"]:
            raise httpx.ConnectError("sem rede")
        return httpx.Response(200, json={"objetos": [_objeto(i) for i in json.loads(kw["content"])["itens"]]})

    async def get(self, url, params=None, **kw):
        return httpx.Response(200, json={})

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    return estado


def _calcular(destinatario=None, emitente=None, data="2027-01-15", municipio=3550308, **item) -> dict:
    nota = {
        "emitente": {"uf": "SP", "regime": "real"} | (emitente or {}),
        "destinatario": destinatario or SEM_DIFAL,
        "data": data,
        "municipio": municipio,
        "itens": [{"ncm": "84713012", "valor": "1000", "aliquota_icms": "18", "ibs_cbs": CLASSE} | item],
    }
    with TestClient(app) as cliente:
        resposta = cliente.post("/v1/calcular", json=nota)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def _item(saida: dict) -> tuple[dict, dict]:
    return saida["itens"][0]["tributos"], saida["itens"][0]["ibs_cbs"]


def _devolvido(calculo: dict) -> Decimal:
    return sum(Decimal((calculo.get(n) or {}).get("valor", "0")) for n in ("cbs", "ibs", "imposto_seletivo"))


def _avisos(saida: dict) -> str:
    return " ".join(a["aviso"] for a in saida["itens"][0].get("avisos", []))


def test_venda_interna_em_sp(receita):
    saida = _calcular()
    tributos, ibs = _item(saida)
    assert (tributos["ICMS"]["base"], tributos["ICMS"]["valor"]) == ("1084.50", "195.21")
    assert tributos["ICMS"]["extras"]["ibs_cbs_na_base"] == "84.50"
    assert ibs["base_calculo"] == "804.79" and _devolvido(ibs) == Decimal("84.50")
    assert saida["w03"]["vNFTot"] == "1084.50"
    assert saida["estado_icms_ibs_cbs"] == "COMPLETO"
    assert receita["chamadas"] == 2


@pytest.mark.parametrize(
    "mudanca",
    [{"data": "2026-12-31"}, {"emitente": {"icms_inclui_ibs_cbs": False}}, {"emitente": {"regime": "simples"}}],
)
def test_regra_nao_vale(receita, mudanca):
    extra = {"ibs_cbs": CLASSE | {"c_ativ_sn": "01", "p_ibs_sn": "0.1", "p_cbs_sn": "0.9"}}
    if "emitente" not in mudanca or "regime" not in mudanca["emitente"]:
        extra = {}
    if extra:
        receita["cai_a_partir_de"] = 1
    saida = _calcular(**mudanca, **extra)
    assert "estado_icms_ibs_cbs" not in saida
    assert "ibs_cbs_na_base" not in saida["itens"][0]["tributos"]["ICMS"].get("extras", {})
    assert receita["chamadas"] == 1


def test_cliente_nao_informa_o_acrescimo(receita):
    tributos, _ = _item(_calcular(data="2026-05-01", ibs_cbs_na_base="500"))
    assert tributos["ICMS"]["base"] == "1000.00"


def test_opcao_que_nao_e_booleana_volta_422(receita):
    nota = {"emitente": {"uf": "SP", "regime": "real", "icms_inclui_ibs_cbs": "nao"}, "destinatario": SEM_DIFAL, "itens": [{}]}
    with TestClient(app) as cliente:
        assert cliente.post("/v1/calcular", json=nota).status_code == 422


def test_uf_desligada_avisa(receita):
    saida = _calcular(destinatario={"uf": "MG"}, emitente={"uf": "MG"}, municipio=3106200)
    assert saida["itens"][0]["tributos"]["ICMS"]["base"] == "1000.00"
    assert "não está ligada para MG" in _avisos(saida)


def test_reducao_de_base(receita):
    saida = _calcular(beneficio={"tratamento": "reducao_base", "percentual": "50"})
    tributos, ibs = _item(saida)
    esperado = _c((1000 + _devolvido(ibs)) / 2)
    assert abs(Decimal(tributos["ICMS"]["base"]) - esperado) <= Decimal("0.01")
    assert saida["estado_icms_ibs_cbs"] == "COMPLETO"


def test_st_soma_antes_da_mva(receita):
    tributos, ibs = _item(_calcular(destinatario={"uf": "SP"}, mva="40"))
    na_base = _devolvido(ibs)
    assert abs(Decimal(tributos["ICMS_ST"]["base"]) - _c((1000 + na_base) * Decimal("1.4"))) <= Decimal("0.02")
    assert abs(Decimal(tributos["ICMS"]["base"]) - (1000 + na_base)) <= Decimal("0.01")


def test_difal_com_destino_em_sp(receita):
    """RJ → SP: o ICMS próprio é do RJ (desligado) e o DIFAL é de SP (ligado)."""
    saida = _calcular(emitente={"uf": "RJ"}, aliquota_icms=None)
    tributos, ibs = _item(saida)
    assert tributos["ICMS"]["base"] == "1000.00"
    assert Decimal(tributos["DIFAL"]["extras"]["ibs_cbs_na_base"]) == _devolvido(ibs)
    assert "não está ligada para RJ" in _avisos(saida)


def test_imposto_seletivo_entra_na_base(receita):
    ibs_cbs = CLASSE | {"imposto_seletivo": {"cst": "000", "cclass_trib": "000001", "quantidade": "1", "unidade": "UN"}}
    saida = _calcular(ncm="24022000", ibs_cbs=ibs_cbs)
    tributos, ibs = _item(saida)
    assert abs(Decimal(tributos["ICMS"]["base"]) - (1000 + _devolvido(ibs))) <= Decimal("0.01")
    assert saida["estado_icms_ibs_cbs"] == "COMPLETO"


@pytest.mark.parametrize("cai_em", [1, 2])
def test_receita_fora_do_ar_marca_incompleto(receita, cai_em):
    receita["cai_a_partir_de"] = cai_em
    saida = _calcular()
    tributos, ibs = _item(saida)
    assert tributos["ICMS"]["base"] == "1000.00"
    assert saida["estado_icms_ibs_cbs"] == "INCOMPLETO"
    assert "Não emita" in _avisos(saida)
    # o IBS/CBS que já tinha vindo continua na resposta
    assert ibs["estado"] == ("FALHA_TECNICA" if cai_em == 1 else "CALCULADO")


def test_auditoria_aceita_a_base_com_ibs_cbs():
    def xml(base, icms):
        return (
            "<NFe><infNFe><ide><dhEmi>2027-01-15T10:00:00-03:00</dhEmi><tpNF>1</tpNF><finNFe>1</finNFe><indFinal>1</indFinal></ide>"
            "<emit><CRT>3</CRT><enderEmit><UF>SP</UF></enderEmit></emit><dest><enderDest><UF>SP</UF></enderDest></dest>"
            "<det nItem='1'><prod><NCM>84713012</NCM><vProd>1000.00</vProd></prod><imposto>"
            f"<ICMS><ICMS00><orig>0</orig><CST>00</CST><vBC>{base}</vBC><pICMS>18.00</pICMS><vICMS>{icms}</vICMS></ICMS00></ICMS>"
            "<IBSCBS><gIBSCBS><vBC>804.79</vBC><vIBS>0.80</vIBS><gCBS><vCBS>83.70</vCBS></gCBS></gIBSCBS></IBSCBS>"
            "</imposto></det></infNFe></NFe>"
        )

    def campos(relatorio):
        return {a.campo for a in relatorio.achados}

    assert not campos(auditar(xml("1084.50", "195.21"))) & {"vBC", "vICMS"}
    assert campos(auditar(xml("1000.00", "180.00"))) & {"vBC", "vICMS"}

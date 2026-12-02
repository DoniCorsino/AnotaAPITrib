"""Corte de vigência por rota: Simples só calcula IBS/CBS a partir de 2027."""

import asyncio

import pytest

from app.tributos.ibs_cbs import receita
from app.tributos.ibs_cbs.regime import RegimeCalculadora
from app.tributos.ibs_cbs.roteamento import rota_para


def _nota(data):
    return {"data": data, "itens": [{}, {}]}


def _chamadas(monkeypatch):
    chamadas = []

    async def post(url, payload):
        chamadas.append(url)
        raise receita.httpx.ConnectError("sem rede")

    monkeypatch.setattr(receita.clientes, "post", post)
    return chamadas


def test_simples_2026_nao_aplicavel_sem_chamar_a_receita(monkeypatch):
    chamadas = _chamadas(monkeypatch)
    itens = asyncio.run(receita.calcular_ibs_cbs(_nota("2026-06-01"), {}, rota_para(RegimeCalculadora.SIMPLES)))
    assert [i["estado"] for i in itens] == ["NAO_APLICAVEL", "NAO_APLICAVEL"]
    assert all("2027" in i["motivo"] for i in itens)
    assert chamadas == []


def test_simples_2027_chama_a_calculadora_do_simples(monkeypatch):
    chamadas = _chamadas(monkeypatch)
    rota = rota_para(RegimeCalculadora.SIMPLES)
    rota = type(rota)(**{**rota.__dict__, "montar": lambda nota, locais: {}})
    asyncio.run(receita.calcular_ibs_cbs(_nota("2027-01-01"), {}, rota))
    assert chamadas == [rota.url]


@pytest.mark.parametrize("data", ["2026-06-01", "2027-01-01"])
def test_regime_regular_2026_segue_chamando(monkeypatch, data):
    chamadas = _chamadas(monkeypatch)
    rota = rota_para(RegimeCalculadora.REGULAR)
    rota = type(rota)(**{**rota.__dict__, "montar": lambda nota, locais: {}})
    asyncio.run(receita.calcular_ibs_cbs(_nota(data), {}, rota))
    assert chamadas == [rota.url]


def test_motivo_estado_da_receita_aparece_no_item():
    from app.tributos.ibs_cbs import payloads

    resposta = {
        "objetos": [
            {
                "estadoItem": "NAO_CALCULADO",
                "motivoEstado": {"codigo": "CATIVSN_DESCONHECIDO", "descricao": "código '000000' não existe"},
                "tribCalc": {"vRBSNitem": "150.00"},
            }
        ]
    }
    for ler in (payloads.ler_simples, payloads.ler_regular):
        item = ler(resposta)[0]
        assert item["motivo"] == "CATIVSN_DESCONHECIDO: código '000000' não existe"

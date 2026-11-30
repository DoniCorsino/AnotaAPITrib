"""POST /v1/auditar: repasse do XML ao tributos-br, sem rede (post_xml é trocado por um dublê)."""

import httpx
import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from service import clientes, config  # noqa: E402
from service.main import app  # noqa: E402

NFE = b'<infNFe Id="NFe35261011222333000181550010000000011000000010"><ide><mod>55</mod></ide></infNFe>'
RELATORIO = {"chave": "35261011222333000181550010000000011000000010", "ok": True, "achados": []}


@pytest.fixture
def cliente():
    return TestClient(app)  # sem `with`: o ciclo de vida (pool HTTP) não abre


@pytest.fixture
def tributos_br(monkeypatch):
    """Registra as chamadas ao tributos-br e devolve a resposta combinada."""
    chamadas = []
    resposta = {"status": 200, "corpo": RELATORIO}

    async def post_xml(url, corpo, params=None):
        chamadas.append({"url": url, "corpo": corpo, "params": params})
        return httpx.Response(resposta["status"], json=resposta["corpo"])

    monkeypatch.setattr(clientes, "post_xml", post_xml)
    return chamadas, resposta


def test_repassa_o_xml_e_devolve_o_relatorio(cliente, tributos_br):
    chamadas, _ = tributos_br
    r = cliente.post("/v1/auditar", content=NFE, headers={"Content-Type": "application/xml"})
    assert r.status_code == 200 and r.json() == RELATORIO
    assert chamadas == [{"url": f"{config.TRIBUTOS_BR_URL}/auditar", "corpo": NFE, "params": None}]


def test_repassa_o_regime(cliente, tributos_br):
    chamadas, _ = tributos_br
    cliente.post("/v1/auditar?regime=presumido", content=NFE)
    assert chamadas[0]["params"] == {"regime": "presumido"}


def test_xml_sem_mod_passa(cliente, tributos_br):
    chamadas, _ = tributos_br
    assert cliente.post("/v1/auditar", content=b"<infNFe/>").status_code == 200
    assert len(chamadas) == 1


def test_modelo_diferente_de_55_nao_chega_ao_tributos_br(cliente, tributos_br):
    chamadas, _ = tributos_br
    r = cliente.post("/v1/auditar", content=b"<infNFe><ide><mod>65</mod></ide></infNFe>")
    assert r.status_code == 422 and r.json()["code"] == "SVC-114"
    assert chamadas == []


def test_modelo_com_namespace_tambem_e_lido(cliente, tributos_br):
    chamadas, _ = tributos_br
    r = cliente.post("/v1/auditar", content=b"<n:ide><n:mod>65</n:mod></n:ide>")
    assert r.status_code == 422 and chamadas == []


def test_corpo_acima_do_limite(cliente, tributos_br, monkeypatch):
    chamadas, _ = tributos_br
    monkeypatch.setattr(config, "MAX_XML_BYTES", 10)
    r = cliente.post("/v1/auditar", content=NFE)
    assert r.status_code == 413 and r.json()["code"] == "SVC-115"
    assert chamadas == []


def test_erro_do_tributos_br_passa_com_o_mesmo_status(cliente, tributos_br):
    _, resposta = tributos_br
    resposta.update(status=422, corpo={"erro": "XML sem infNFe: não é uma NF-e"})
    r = cliente.post("/v1/auditar", content=b"<x/>")
    assert r.status_code == 422 and r.json()["erro"].startswith("XML sem infNFe")


def test_tributos_br_fora_do_ar(cliente, monkeypatch):
    async def fora(url, corpo, params=None):
        raise httpx.ConnectError("sem conexão")

    monkeypatch.setattr(clientes, "post_xml", fora)
    r = cliente.post("/v1/auditar", content=NFE)
    assert r.status_code == 503 and r.json()["code"] == "SVC-004"

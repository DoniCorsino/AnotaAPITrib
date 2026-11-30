"""POST /v1/danfse: repasse do XML ao gerador-danfse, sem rede (post_xml é trocado por um dublê)."""

import httpx
import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from service import clientes, config  # noqa: E402
from service.main import app  # noqa: E402

XML = b"<NFSe><infNFSe/></NFSe>"
PDF = b"%PDF-1.7 fake"


@pytest.fixture
def cliente():
    return TestClient(app)


@pytest.fixture
def gerador(monkeypatch):
    chamadas = []
    resposta = {"status": 200, "corpo": PDF, "tipo": "application/pdf"}

    async def post_xml(url, corpo, params=None):
        chamadas.append({"url": url, "corpo": corpo, "params": params})
        return httpx.Response(
            resposta["status"],
            content=resposta["corpo"],
            headers={
                "content-type": resposta["tipo"],
                "content-disposition": 'attachment; filename="danfse.pdf"',
            },
        )

    monkeypatch.setattr(clientes, "post_xml", post_xml)
    return chamadas, resposta


def test_devolve_o_pdf(cliente, gerador):
    chamadas, _ = gerador
    r = cliente.post("/v1/danfse", content=XML, headers={"Content-Type": "application/xml"})
    assert r.status_code == 200 and r.content == PDF
    assert r.headers["content-type"] == "application/pdf"
    assert "danfse.pdf" in r.headers["content-disposition"]
    assert chamadas == [{"url": f"{config.GERADOR_DANFSE_URL}/api/danfse", "corpo": XML, "params": None}]


def test_repassa_stc_e_canhoto(cliente, gerador):
    chamadas, _ = gerador
    cliente.post("/v1/danfse?stc=2&canhoto=false", content=XML)
    assert chamadas[0]["params"] == {"stc": "2", "canhoto": "false"}


def test_repassa_o_erro_do_gerador(cliente, gerador):
    _, resposta = gerador
    resposta.update(status=400, corpo=b'{"mensagem":"Xml nao informado."}', tipo="application/json")
    r = cliente.post("/v1/danfse", content=b"")
    assert r.status_code == 400 and r.json() == {"mensagem": "Xml nao informado."}


def test_gerador_fora_do_ar(cliente, monkeypatch):
    async def post_xml(url, corpo, params=None):
        raise httpx.ConnectError("sem rede")

    monkeypatch.setattr(clientes, "post_xml", post_xml)
    r = cliente.post("/v1/danfse", content=XML)
    assert r.status_code == 503 and r.json()["code"] == "SVC-005"


def test_xml_grande_demais(cliente, gerador, monkeypatch):
    chamadas, _ = gerador
    monkeypatch.setattr(config, "MAX_XML_BYTES", 5)
    r = cliente.post("/v1/danfse", content=XML)
    assert r.status_code == 413 and r.json()["code"] == "SVC-115"
    assert chamadas == []

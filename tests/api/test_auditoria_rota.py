"""POST /v1/auditar: modelo 55, limite de tamanho, erros do motor e uma auditoria real (sem rede)."""

from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from app import config
from app.auditoria import servico as auditoria
from app.main import app

EXEMPLOS = Path(__file__).resolve().parents[2] / "exemplos"
NFE = b'<infNFe Id="NFe35261011222333000181550010000000011000000010"><ide><mod>55</mod></ide></infNFe>'


class _Relatorio:
    ok = True

    def como_dict(self):
        return {"ok": True, "achados": []}


@pytest.fixture
def cliente():
    return TestClient(app)  # sem `with`: o ciclo de vida (pool HTTP) não abre


@pytest.fixture
def motor(monkeypatch):
    """Troca o motor de auditoria por um dublê que registra as chamadas."""
    chamadas = []

    def auditar_xml(xml, regime=None):
        chamadas.append({"xml": xml, "regime": regime})
        return _Relatorio()

    monkeypatch.setattr(auditoria, "auditar_xml", auditar_xml)
    return chamadas


def test_passa_o_xml_ao_motor_e_devolve_o_relatorio(cliente, motor):
    r = cliente.post("/v1/auditar", content=NFE, headers={"Content-Type": "application/xml"})
    assert r.status_code == 200 and r.json() == {"ok": True, "achados": []}
    assert motor == [{"xml": NFE, "regime": None}]


def test_passa_o_regime(cliente, motor):
    cliente.post("/v1/auditar?regime=presumido", content=NFE)
    assert motor[0]["regime"] == "presumido"


def test_xml_sem_mod_passa(cliente, motor):
    assert cliente.post("/v1/auditar", content=b"<infNFe/>").status_code == 200
    assert len(motor) == 1


def test_modelo_diferente_de_55_nao_chega_ao_motor(cliente, motor):
    r = cliente.post("/v1/auditar", content=b"<infNFe><ide><mod>65</mod></ide></infNFe>")
    assert r.status_code == 422 and r.json()["code"] == "SVC-114"
    assert motor == []


def test_modelo_com_namespace_tambem_e_lido(cliente, motor):
    r = cliente.post("/v1/auditar", content=b"<n:ide><n:mod>65</n:mod></n:ide>")
    assert r.status_code == 422 and motor == []


def test_corpo_acima_do_limite(cliente, motor, monkeypatch):
    monkeypatch.setattr(config, "MAX_XML_BYTES", 10)
    r = cliente.post("/v1/auditar", content=NFE)
    assert r.status_code == 413 and r.json()["code"] == "SVC-115"
    assert motor == []


def test_xml_que_nao_e_nfe_vira_422(cliente):
    r = cliente.post("/v1/auditar", content=b"<x/>")
    assert r.status_code == 422 and "infNFe" in r.json()["erro"]


def test_xml_malformado_vira_422(cliente):
    r = cliente.post("/v1/auditar", content=b"<infNFe><ide>")
    assert r.status_code == 422 and "erro" in r.json()


def test_auditoria_real_acha_divergencia(cliente):
    r = cliente.post("/v1/auditar", content=(EXEMPLOS / "nfe-sp-rj-com-erros.xml").read_bytes())
    assert r.status_code == 200 and r.json()["ok"] is False and r.json()["achados"]


def test_auditoria_real_de_nota_correta(cliente):
    r = cliente.post("/v1/auditar", content=(EXEMPLOS / "nfe-sp-sp-correta.xml").read_bytes())
    assert r.status_code == 200 and r.json()["ok"] is True

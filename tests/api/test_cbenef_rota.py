"""GET /v1/cbenef: códigos da tabela oficial da UF, filtrados por CST, Simples e texto."""

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def cliente():
    return TestClient(app)  # sem `with`: o ciclo de vida (pool HTTP) não abre


def test_filtra_por_cst_e_texto(cliente):
    r = cliente.get("/v1/cbenef", params={"uf": "sp", "cst": "40", "busca": "zona franca"})
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["uf"] == "SP"
    assert [c["cbenef"] for c in corpo["codigos"]] == ["SP010840"]
    assert "40" in corpo["codigos"][0]["cst"]


def test_so_codigos_do_cst_pedido(cliente):
    corpo = cliente.get("/v1/cbenef", params={"uf": "SP", "cst": "51"}).json()
    assert corpo["total"] == len(corpo["codigos"]) > 0
    assert all("51" in c["cst"] for c in corpo["codigos"])


def test_uf_sem_tabela_volta_422(cliente):
    r = cliente.get("/v1/cbenef", params={"uf": "MG"})
    assert r.status_code == 422
    assert "MG" in r.json()["erro"]


def test_com_ncm_codigos_genericos_vao_para_o_fim(cliente):
    corpo = cliente.get("/v1/cbenef", params={"uf": "SP", "cst": "20", "ncm": "94036000"}).json()
    codigos = corpo["codigos"]
    assert codigos and all("relevancia" in c for c in codigos)
    ordem = [c["relevancia"] for c in codigos]
    assert ordem == sorted(ordem, key={"ncm": 0, "especifico": 1, "generico": 2}.get)
    assert not any(c["cbenef"].startswith("SP099") for c in codigos[:5])


def test_codigo_que_cita_o_ncm_vem_primeiro(cliente):
    # SP053274: "cátodo de cobre, NCM 7403.11.00"
    corpo = cliente.get("/v1/cbenef", params={"uf": "SP", "cst": "50", "ncm": "74031100"}).json()
    assert corpo["codigos"][0]["cbenef"] == "SP053274"
    assert corpo["codigos"][0]["relevancia"] == "ncm"

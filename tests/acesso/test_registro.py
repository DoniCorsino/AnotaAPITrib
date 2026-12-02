"""Registro por chamada (rota, status, duração, IP, nome da chave) e erro interno sem vazar a chave."""

import logging

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from app.api import calculo as rota_calculo
from app.main import app


def test_chamada_autenticada_registra_nome_status_e_duracao_sem_valor(banco, chave, caplog):
    caplog.set_level(logging.INFO, logger="app.acesso")
    client = TestClient(app)
    client.post("/v1/calcular", json={}, headers={"X-API-Key": chave})
    linhas = [r.getMessage() for r in caplog.records if r.getMessage().startswith("chamada ")]
    assert linhas, "faltou a linha de registro da chamada"
    linha = linhas[-1]
    assert "rota=/v1/calcular" in linha
    assert "status=" in linha and " ms=" in linha
    assert "chave=erp-principal" in linha
    assert chave not in caplog.text


def test_erro_interno_nao_vaza_a_chave(banco, chave, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG)

    async def quebra(_nota):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(rota_calculo.calculo, "calcular", quebra)
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/v1/calcular", json={}, headers={"X-API-Key": chave})
    assert r.status_code == 500
    assert chave not in r.text
    assert chave not in caplog.text

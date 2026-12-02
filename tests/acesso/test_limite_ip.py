"""Limite de falhas por IP: só falhas contam, o bloqueio vem antes da consulta de chave, a janela expira."""

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from app.acesso import armazenamento
from app.main import app

client = TestClient(app)


def _falhar(n):
    for _ in range(n):
        client.post("/v1/calcular", json={}, headers={"X-API-Key": "anota_prod_errada"})


def test_ip_bloqueado_responde_429_com_retry_after_mesmo_com_chave_valida(banco, chave):
    _falhar(3)
    r = client.post("/v1/calcular", json={}, headers={"X-API-Key": chave})
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) >= 1
    assert r.json()["erro"] == "limite_excedido"


def test_chave_valida_nao_conta_como_falha(banco, chave):
    for _ in range(10):
        assert client.post("/v1/calcular", json={}, headers={"X-API-Key": chave}).status_code != 429


def test_bloqueio_nao_consulta_o_armazenamento(banco, chave, monkeypatch):
    _falhar(3)

    def proibido(_):
        raise AssertionError("não deveria consultar a chave com o IP bloqueado")

    monkeypatch.setattr(armazenamento, "chave_ativa", proibido)
    assert client.post("/v1/calcular", json={}, headers={"X-API-Key": chave}).status_code == 429


def test_janela_expira_e_o_ip_volta(banco):
    ip = "10.0.0.1"
    for t in (100.0, 101.0, 102.0):
        armazenamento.registrar_falha(ip, t)
    assert armazenamento.segundos_de_bloqueio(ip, 103.0) is not None
    assert armazenamento.segundos_de_bloqueio(ip, 160.0) is None


def test_x_forwarded_for_forjado_nao_muda_o_ip_sem_proxy_confiavel(banco, chave):
    _falhar(3)
    r = client.post(
        "/v1/calcular",
        json={},
        headers={"X-API-Key": chave, "X-Forwarded-For": "203.0.113.9"},
    )
    assert r.status_code == 429


def test_falhas_de_outro_ip_nao_bloqueiam_este(banco):
    for t in (1.0, 2.0, 3.0):
        armazenamento.registrar_falha("198.51.100.7", t)
    assert armazenamento.segundos_de_bloqueio("testclient", 4.0) is None


def test_bloqueio_gera_linha_de_log_sem_a_chave(banco, chave, caplog):
    import logging

    caplog.set_level(logging.INFO, logger="app.acesso")
    _falhar(3)
    client.post("/v1/calcular", json={}, headers={"X-API-Key": chave})
    bloqueios = [r for r in caplog.records if "ip bloqueado" in r.getMessage()]
    assert bloqueios and "testclient" in bloqueios[0].getMessage() and "/v1/calcular" in bloqueios[0].getMessage()
    assert chave not in caplog.text

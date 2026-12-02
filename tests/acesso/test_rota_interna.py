"""GET /_interno/validar-chave: 204 com chave válida, 401 sem. É a consulta que o nginx faz por auth_request."""

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from app import config
from app.main import app

client = TestClient(app)


def test_valida_com_chave_ativa(banco, chave):
    assert client.get("/_interno/validar-chave", headers={"X-API-Key": chave}).status_code == 204


def test_recusa_sem_chave(banco):
    r = client.get("/_interno/validar-chave")
    assert r.status_code == 401
    assert r.headers["X-Motivo"] == "chave"


def test_flag_desligada_responde_204(banco, monkeypatch):
    monkeypatch.setattr(config, "AUTENTICACAO_OBRIGATORIA", False)
    assert client.get("/_interno/validar-chave").status_code == 204


def test_ip_bloqueado_responde_403_com_motivo_limite(banco, chave):
    for _ in range(3):
        client.get("/_interno/validar-chave", headers={"X-API-Key": "anota_prod_errada"})
    r = client.get("/_interno/validar-chave", headers={"X-API-Key": chave})
    assert r.status_code == 403
    assert r.headers["X-Motivo"] == "limite"
    assert int(r.headers["Retry-After"]) >= 1

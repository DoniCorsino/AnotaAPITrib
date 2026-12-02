"""Rotas de negócio exigem chave; a resposta de chave ausente, desconhecida e revogada é igual."""

import logging

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from app import config
from app.acesso import armazenamento, chaves
from app.api import danfse as rota_danfse
from app.main import app

client = TestClient(app)


def test_sem_cabecalho_responde_401_e_nao_calcula(banco):
    r = client.post("/v1/calcular", json={})
    assert r.status_code == 401
    assert r.json() == {"erro": "chave_ausente_ou_invalida", "mensagem": "Chave de API ausente ou inválida."}


def test_chave_desconhecida_e_revogada_respondem_igual(banco, chave):
    desconhecida = client.post("/v1/calcular", json={}, headers={"X-API-Key": "anota_prod_inexistente"})
    armazenamento.revogar("erp-principal")
    revogada = client.post("/v1/calcular", json={}, headers={"X-API-Key": chave})
    assert desconhecida.status_code == revogada.status_code == 401
    assert desconhecida.json() == revogada.json()


def test_chave_valida_passa_pela_autenticacao(banco, chave):
    r = client.post("/v1/calcular", json={}, headers={"X-API-Key": chave})
    assert r.status_code != 401


def test_saude_sem_chave(banco):
    assert client.get("/saude").status_code == 200


def test_danfse_sem_chave_nao_chama_o_gerador(banco, monkeypatch):
    chamadas = []

    async def falso(*args, **kwargs):
        chamadas.append(args)
        return None

    monkeypatch.setattr(rota_danfse.danfse, "gerar", falso)
    r = client.post("/v1/danfse", content=b"<x/>")
    assert r.status_code == 401
    assert chamadas == []


def test_flag_desligada_nao_exige_chave(banco, monkeypatch):
    monkeypatch.setattr(config, "AUTENTICACAO_OBRIGATORIA", False)
    assert client.post("/v1/calcular", json={}).status_code != 401


def test_rotacao_com_janela_e_revogacao_isolada(banco):
    velha, nova = chaves.gerar(), chaves.gerar()
    armazenamento.criar("erp-principal", chaves.hash_de(velha), chaves.prefixo_de(velha))
    armazenamento.criar("erp-principal-2", chaves.hash_de(nova), chaves.prefixo_de(nova))
    assert client.post("/v1/calcular", json={}, headers={"X-API-Key": velha}).status_code != 401
    assert client.post("/v1/calcular", json={}, headers={"X-API-Key": nova}).status_code != 401
    armazenamento.revogar("erp-principal")
    assert client.post("/v1/calcular", json={}, headers={"X-API-Key": velha}).status_code == 401
    assert client.post("/v1/calcular", json={}, headers={"X-API-Key": nova}).status_code != 401


def test_cabecalho_da_chave_nao_aparece_em_log(banco, chave, caplog):
    caplog.set_level(logging.DEBUG)
    client.post("/v1/calcular", json={}, headers={"X-API-Key": chave})
    client.post("/v1/calcular", json={}, headers={"X-API-Key": "anota_prod_errada"})
    assert chave not in caplog.text
    assert chaves.hash_de(chave) not in caplog.text

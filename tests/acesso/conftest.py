"""Banco de chaves temporário e autenticação ligada, para os testes de acesso."""

import pytest

from app import config


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CHAVES_DB_PATH", str(tmp_path / "chaves.db"))
    monkeypatch.setattr(config, "AUTENTICACAO_OBRIGATORIA", True)
    monkeypatch.setattr(config, "LIMITE_FALHAS_POR_IP", 3)
    monkeypatch.setattr(config, "JANELA_SEGUNDOS", 60)
    return tmp_path / "chaves.db"


@pytest.fixture
def chave(banco):
    """Cria uma chave ativa chamada `erp-principal` e devolve o valor em claro."""
    from app.acesso import armazenamento, chaves

    valor = chaves.gerar("prod")
    armazenamento.criar("erp-principal", chaves.hash_de(valor), chaves.prefixo_de(valor))
    return valor

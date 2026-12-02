"""Modo opt-in: com TESTE_COM_AUTENTICACAO=1, todo TestClient manda uma chave válida (banco temporário).

Sem a variável, nada muda. Os testes de tests/acesso/ definem a própria autenticação e não devem rodar nesse modo.
"""

import os

import pytest


@pytest.fixture(autouse=True, scope="session")
def _chave_de_teste(tmp_path_factory):
    if os.getenv("TESTE_COM_AUTENTICACAO") != "1":
        yield
        return

    from fastapi.testclient import TestClient

    from app import config
    from app.acesso import armazenamento, chaves

    config.CHAVES_DB_PATH = str(tmp_path_factory.mktemp("chaves") / "chaves.db")
    config.AUTENTICACAO_OBRIGATORIA = True
    valor = chaves.gerar("prod")
    armazenamento.criar("suite-de-testes", chaves.hash_de(valor), chaves.prefixo_de(valor))

    original = TestClient.request

    def com_chave(self, method, url, **kwargs):
        cabecalhos = dict(kwargs.pop("headers", None) or {})
        cabecalhos.setdefault("X-API-Key", valor)
        return original(self, method, url, headers=cabecalhos, **kwargs)

    TestClient.request = com_chave
    yield
    TestClient.request = original

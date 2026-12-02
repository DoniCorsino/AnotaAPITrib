"""Geração, armazenamento só como hash, listagem sem valor, revogação pelo nome e data de criação."""

import sqlite3

import pytest

from app.acesso import armazenamento, chaves


def test_chave_tem_formato_ambiente_e_entropia():
    valor = chaves.gerar("hml")
    assert valor.startswith("anota_hml_")
    assert len(valor) - len("anota_hml_") >= 43
    assert chaves.gerar() != chaves.gerar()


def test_ambiente_invalido_e_recusado():
    with pytest.raises(ValueError):
        chaves.gerar("dev")


def test_valor_em_claro_nao_vai_para_o_banco(banco, chave):
    con = sqlite3.connect(banco)
    partes = []
    for tabela in ("chaves", "falhas_ip"):
        partes.extend(str(linha) for linha in con.execute(f"SELECT * FROM {tabela}"))
    con.close()
    conteudo = " ".join(partes)
    assert chave not in conteudo
    assert chaves.hash_de(chave) in conteudo


def test_criar_com_nome_repetido_e_recusado(banco, chave):
    with pytest.raises(ValueError):
        armazenamento.criar("erp-principal", chaves.hash_de("outra"), "outra")


def test_criar_com_nome_vazio_e_recusado_pela_cli(banco):
    from app.acesso.cli import main

    assert main(["criar-chave", ""]) == 1
    assert armazenamento.listar() == []


def test_listar_mostra_nome_data_e_situacao_sem_valor(banco, chave, capsys):
    from app.acesso.cli import main

    assert main(["listar-chaves"]) == 0
    saida = capsys.readouterr().out
    assert "erp-principal" in saida and "ativa" in saida
    assert chave not in saida
    assert armazenamento.listar()[0]["criada_em"]


def test_revogar_pelo_nome_mantem_a_linha_e_a_data(banco, chave):
    antes = armazenamento.listar()[0]["criada_em"]
    assert armazenamento.revogar("erp-principal") is True
    depois = armazenamento.listar()[0]
    assert depois["situacao"] == "revogada"
    assert depois["criada_em"] == antes
    assert armazenamento.chave_ativa(chaves.hash_de(chave)) is None


def test_revogar_nome_inexistente_nao_muda_nada(banco, chave):
    assert armazenamento.revogar("nao-existe") is False
    assert armazenamento.listar()[0]["situacao"] == "ativa"


def test_cli_criar_imprime_valor_uma_vez(banco, capsys):
    from app.acesso.cli import main

    assert main(["criar-chave", "portal-x"]) == 0
    linhas = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("anota_prod_")]
    assert len(linhas) == 1
    assert armazenamento.chave_ativa(chaves.hash_de(linhas[0]))


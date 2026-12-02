"""Erros de autenticação: chave ausente ou inválida (401) e limite de falhas por IP (429).

Camada: Acesso. Responde: quais erros de autenticação a API devolve ao cliente.
"""

from __future__ import annotations


class ChaveInvalida(Exception):
    """Chave ausente, desconhecida ou revogada. Não diz qual dos três casos."""


class LimiteExcedido(Exception):
    """IP com falhas demais na janela. `retry_after` em segundos."""

    def __init__(self, retry_after: int):
        super().__init__("limite de falhas por IP excedido")
        self.retry_after = retry_after

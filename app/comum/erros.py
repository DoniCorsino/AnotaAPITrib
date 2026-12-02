"""Erros da API: entrada inválida (um código SVC-1xx por campo) e recusa do cálculo local."""

from __future__ import annotations

CODIGOS = {
    "municipio": "SVC-101",
    "cst": "SVC-102",
    "cclass_trib": "SVC-103",
    "aliquotas_nominais": "SVC-104",
    "c_ativ_sn": "SVC-105",
    "p_ibs_sn": "SVC-106",
    "p_cbs_sn": "SVC-107",
    "compra_governamental": "SVC-109",
    "imposto_seletivo.cst": "SVC-110",
    "imposto_seletivo.cclass_trib": "SVC-111",
}


class EntradaInvalida(ValueError):
    """Um código por campo (SVC-1xx), com o caminho do campo no JSON de entrada."""

    def __init__(
        self, mensagem: str, codigo: str = "SVC-100", pointer: str | None = None
    ):
        super().__init__(mensagem)
        self.codigo, self.pointer = codigo, pointer


class CalculoLocalRecusou(Exception):
    """O cálculo local recusou a entrada: o status e o corpo do erro são repassados ao cliente."""

    def __init__(self, status: int, corpo):
        self.status, self.corpo = status, corpo

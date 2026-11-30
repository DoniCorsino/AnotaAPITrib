"""Município x UF: os dois primeiros dígitos do código IBGE do município são o código da UF."""

from __future__ import annotations

from .payloads import CODIGOS, EntradaInvalida

CODIGOS["municipio_uf"] = "SVC-108"

UF_IBGE = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17",
    "MA": "21", "PI": "22", "CE": "23", "RN": "24", "PB": "25", "PE": "26", "AL": "27", "SE": "28", "BA": "29",
    "MG": "31", "ES": "32", "RJ": "33", "SP": "35",
    "PR": "41", "SC": "42", "RS": "43",
    "MS": "50", "MT": "51", "GO": "52", "DF": "53",
}  # fmt: skip


def validar_municipio(municipio, uf: str) -> None:
    """Falha o pedido inteiro antes de chamar qualquer dependência: a Receita só recusaria depois (REG-018)."""
    codigo = str(municipio).strip()
    if not (codigo.isdigit() and len(codigo) == 7):
        raise EntradaInvalida(
            f"municipio deve ter 7 dígitos (código IBGE): {municipio!r}",
            CODIGOS["municipio"],
            "#/municipio",
        )
    esperado = UF_IBGE.get(uf.upper())
    if esperado is not None and not codigo.startswith(esperado):
        raise EntradaInvalida(
            f"município {codigo} não pertence à UF {uf.upper()}",
            CODIGOS["municipio_uf"],
            "#/municipio",
        )

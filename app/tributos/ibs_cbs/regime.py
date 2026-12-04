"""Regime do emitente para o IBS/CBS: reduz real, presumido, simples ou mei a regular, simples ou mei, que decide a calculadora da Receita.

Camada: Tributo IBS/CBS. Responde: como o regime do emitente vira regular, simples ou mei.
"""

from __future__ import annotations

from enum import StrEnum


class RegimeCalculadora(StrEnum):
    REGULAR = "regular"  # lucro real ou presumido: calculadora do regime geral
    SIMPLES = "simples"  # Simples Nacional: calculadora própria
    MEI = "mei"  # CRT 4: não informa IBS/CBS (NT 2026.005), nenhuma calculadora é chamada


# valores aceitos hoje pelo tributos-br no campo emitente.regime
_REGIMES = {
    "real": RegimeCalculadora.REGULAR,
    "presumido": RegimeCalculadora.REGULAR,
    "simples": RegimeCalculadora.SIMPLES,
    "mei": RegimeCalculadora.MEI,
}


def obter_regime(nota: dict) -> RegimeCalculadora:
    """`emitente.regime` é obrigatório: é ele que decide a calculadora (e o Simples/MEI nos tributos locais)."""
    emitente = nota.get("emitente")
    if not isinstance(emitente, dict):
        raise ValueError("emitente ausente na nota")  # 422, não 500
    if not emitente.get("regime"):
        raise ValueError("emitente.regime é obrigatório (use real, presumido, simples ou mei)")
    bruto = str(emitente["regime"]).lower()
    try:
        return _REGIMES[bruto]
    except KeyError:
        raise ValueError(
            f"regime desconhecido: {bruto!r} (use real, presumido, simples ou mei)"
        ) from None

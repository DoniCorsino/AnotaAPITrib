"""Lê o regime do emitente na nota e o reduz ao que importa para o IBS/CBS."""

from __future__ import annotations

from enum import Enum


class Regime(str, Enum):
    REGULAR = "regular"  # lucro real ou presumido: calculadora do regime geral
    SIMPLES = "simples"  # Simples Nacional: calculadora própria
    MEI = "mei"  # CRT 4: não informa IBS/CBS (NT 2026.005), nenhuma calculadora é chamada


# valores aceitos hoje pelo tributos-br no campo emitente.regime
_REGIMES = {
    "real": Regime.REGULAR,
    "presumido": Regime.REGULAR,
    "simples": Regime.SIMPLES,
    "mei": Regime.MEI,
}


def obter_regime(nota: dict) -> Regime:
    """`emitente.regime`; sem ele vale o padrão do tributos-br (lucro real)."""
    emitente = nota.get("emitente")
    if not isinstance(emitente, dict):
        raise ValueError("emitente ausente na nota")  # noqa: TRY004  (422, não 500)
    bruto = str(emitente.get("regime", "real")).lower()
    try:
        return _REGIMES[bruto]
    except KeyError:
        raise ValueError(
            f"regime desconhecido: {bruto!r} (use real, presumido, simples ou mei)"
        ) from None

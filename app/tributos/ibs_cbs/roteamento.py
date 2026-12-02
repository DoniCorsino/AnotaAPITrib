"""Escolhe a calculadora da Receita pelo regime: Simples Nacional ou regime regular.

Camada: Tributo IBS/CBS. Responde: qual calculadora da Receita atende cada regime.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app import config
from app.tributos.ibs_cbs import payloads
from app.tributos.ibs_cbs.regime import RegimeCalculadora


@dataclass(frozen=True)
class Rota:
    nome: str
    url: str  # endereço completo do POST de cálculo
    montar: Callable[
        [dict, dict], dict
    ]  # (nota, resultado local) -> payload da calculadora
    ler: Callable[[dict], list[dict]]  # resposta da calculadora -> IBS/CBS por item


def rota_para(regime: RegimeCalculadora) -> Rota:
    if regime is RegimeCalculadora.SIMPLES:
        return Rota(
            "simples-nacional",
            f"{config.SIMPLES_NACIONAL_URL}/calculadora/observabilidade/simples-nacional",
            payloads.montar_simples,
            payloads.ler_simples,
        )
    return Rota(
        "regime-regular",
        f"{config.REGIME_REGULAR_URL}/calculadora/observabilidade/regime-geral",
        payloads.montar_regular,
        payloads.ler_regular,
    )

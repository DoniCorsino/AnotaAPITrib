"""Escolhe a calculadora da Receita pelo regime: Simples Nacional ou regime regular.

Camada: Tributo IBS/CBS. Responde: qual calculadora da Receita atende cada regime.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app import config
from app.tributos.ibs_cbs import payloads
from app.tributos.ibs_cbs.regime import RegimeCalculadora

ANO_INICIO_REGULAR = 2026
ANO_INICIO_SIMPLES = 2026  # a nota de 2026 é calculada com a data 2027 (payloads.DATA_MINIMA_SIMPLES)


@dataclass(frozen=True)
class Rota:
    nome: str
    url: str  # endereço completo do POST de cálculo
    montar: Callable[
        [dict, dict], dict
    ]  # (nota, resultado local) -> payload da calculadora
    ler: Callable[[dict], list[dict]]  # resposta da calculadora -> IBS/CBS por item
    ano_inicio: int  # antes deste ano a nota é NAO_APLICAVEL, sem chamar a Receita
    motivo_antes_do_ano: str


def rota_para(regime: RegimeCalculadora) -> Rota:
    if regime is RegimeCalculadora.SIMPLES:
        return Rota(
            "simples-nacional",
            f"{config.SIMPLES_NACIONAL_URL}/calculadora/observabilidade/simples-nacional",
            payloads.montar_simples,
            payloads.ler_simples,
            ANO_INICIO_SIMPLES,
            f"a calculadora do Simples Nacional só calcula IBS/CBS a partir de {ANO_INICIO_SIMPLES}",
        )
    return Rota(
        "regime-regular",
        f"{config.REGIME_REGULAR_URL}/calculadora/observabilidade/regime-geral",
        payloads.montar_regular,
        payloads.ler_regular,
        ANO_INICIO_REGULAR,
        f"IBS e CBS só existem a partir de {ANO_INICIO_REGULAR}",
    )

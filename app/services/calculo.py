"""Ordem do cálculo: prepara a nota, calcula os tributos locais, depois o IBS/CBS na Receita, e junta tudo."""

from __future__ import annotations

import asyncio

from app.models.regime import Regime, obter_regime
from app.services import consolidacao, ibs_cbs_receita, tributos_legados
from app.services import nota as entrada
from app.services.ncm import consultar_ncms_da_nota
from app.services.roteamento import rota_para


async def calcular(nota: dict) -> dict:
    regime = obter_regime(nota)  # models/regime.py
    nota = entrada.normalizar(nota)
    entrada.validar_municipio_da_nota(nota, regime)  # antes de chamar qualquer dependência
    legado, ncms = await asyncio.gather(
        tributos_legados.calcular_legado(nota),  # 1º: ICMS, DIFAL, ST, IPI, PIS/COFINS
        consultar_ncms_da_nota(nota),  # avisos de NCM
    )
    if regime is Regime.MEI:  # MEI (CRT 4) não informa IBS/CBS: a Receita recusa (VSN-019)
        n = len(nota["itens"])
        ibs = [
            {
                "estado": "NAO_APLICAVEL",
                "erros": [],
                "motivo": "MEI (CRT 4) não informa IBS/CBS (NT 2026.005)",
            }
            for _ in range(n)
        ]
        return consolidacao.juntar(nota, legado, ibs, None, ncms)
    rota = rota_para(regime)  # services/roteamento.py: qual calculadora da Receita
    ibs = await ibs_cbs_receita.calcular_ibs_cbs(nota, legado, rota)  # 2º: IBS/CBS, com os valores do passo 1
    return consolidacao.juntar(nota, legado, ibs, rota.nome, ncms)

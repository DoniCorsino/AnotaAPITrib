"""Ordem do cálculo: prepara a nota, calcula os tributos locais, depois o IBS/CBS na Receita, e junta tudo."""

from __future__ import annotations

import asyncio

from app.api import resposta
from app.services import nota as entrada
from app.services import tributos_legados
from app.services.ncm import consultar_ncms_da_nota
from app.tributos.ibs_cbs import receita
from app.tributos.ibs_cbs.regime import RegimeCalculadora, obter_regime
from app.tributos.ibs_cbs.roteamento import rota_para


async def calcular(nota: dict) -> dict:
    regime = obter_regime(nota)  # tributos/ibs_cbs/regime.py
    nota = entrada.normalizar(nota)
    entrada.validar_municipio_da_nota(nota, regime)  # antes de chamar qualquer dependência
    legado, ncms = await asyncio.gather(
        tributos_legados.calcular_legado(nota),  # 1º: ICMS, DIFAL, ST, IPI, PIS/COFINS
        consultar_ncms_da_nota(nota),  # avisos de NCM
    )
    if regime is RegimeCalculadora.MEI:  # MEI (CRT 4) não informa IBS/CBS: a Receita recusa (VSN-019)
        n = len(nota["itens"])
        ibs = [
            {
                "estado": "NAO_APLICAVEL",
                "erros": [],
                "motivo": "MEI (CRT 4) não informa IBS/CBS (NT 2026.005)",
            }
            for _ in range(n)
        ]
        return resposta.juntar(nota, legado, ibs, None, ncms)
    rota = rota_para(regime)  # tributos/ibs_cbs/roteamento.py: qual calculadora da Receita
    ibs = await receita.calcular_ibs_cbs(nota, legado, rota)  # 2º: IBS/CBS, com os valores do passo 1
    return resposta.juntar(nota, legado, ibs, rota.nome, ncms)

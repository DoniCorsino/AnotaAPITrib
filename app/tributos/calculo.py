"""Calcula os tributos de cada item na ordem IPI, ICMS e PIS/COFINS. A ordem importa: um entra na base do outro. IBS/CBS não é calculado aqui: vem da Receita.

Camada: Tributos. Responde: em que ordem IPI, ICMS e PIS/COFINS rodam.
"""

from __future__ import annotations

from app.comum.dominio import ZERO, Nota, ResultadoItem, ResultadoNota
from app.tributos.icms import calculo as icms
from app.tributos.ipi import calculo as ipi
from app.tributos.pis_cofins import calculo as pis_cofins


def calcular(nota: Nota) -> ResultadoNota:
    resultados = []
    for item in nota.itens:
        tributos = {}
        if (t_ipi := ipi.calcular(nota, item)) is not None:
            tributos["IPI"] = t_ipi
        valor_ipi = t_ipi.valor if t_ipi else ZERO
        tributos |= icms.calcular(nota, item, valor_ipi)
        valor_icms = tributos["ICMS"].valor
        previsto = valor_icms if nota.icms_previsto else None  # ICMS próprio; 0 quando não há
        if nota.so_ibs_cbs:  # crédito e débito: só IBS/CBS
            resultados.append(ResultadoItem(item, {}, previsto))
            continue
        tributos |= pis_cofins.calcular(nota, item, valor_icms)
        resultados.append(ResultadoItem(item, tributos, previsto))
    return ResultadoNota(resultados, nota.finalidade)

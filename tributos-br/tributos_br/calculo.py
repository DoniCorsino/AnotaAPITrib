"""A ordem importa: IPI entra na base do ICMS/ST e ICMS na do PIS/COFINS. IBS/CBS não são calculados aqui."""

from __future__ import annotations

from . import icms, ipi, pis_cofins
from .modelos import ZERO, Nota, ResultadoItem, ResultadoNota


def calcular(nota: Nota) -> ResultadoNota:
    resultados = []
    for item in nota.itens:
        tributos = {}
        if (t_ipi := ipi.calcular(nota, item)) is not None:
            tributos["IPI"] = t_ipi
        valor_ipi = t_ipi.valor if t_ipi else ZERO
        tributos |= icms.calcular(nota, item, valor_ipi)
        valor_icms = tributos["ICMS"].valor
        tributos |= pis_cofins.calcular(nota, item, valor_icms)
        resultados.append(ResultadoItem(item, tributos))
    return ResultadoNota(resultados)

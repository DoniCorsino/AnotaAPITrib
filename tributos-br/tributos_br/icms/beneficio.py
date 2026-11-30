"""Benefício fiscal do item: o declarado na nota ou o da tabela, já com a redução do destino."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .. import tabelas
from ..modelos import ZERO, Beneficio, Item, Nota, Tratamento
from .aliquotas import _interna


@dataclass(frozen=True)
class _Aplicado:
    tratamento: Tratamento
    percentual: Decimal
    cbenef: str | None
    fundamento: str
    # redução que o destino aplica no DIFAL/ST (ex.: Conv. 52/91, cl. 5ª)
    reducao_destino: Decimal


def _beneficio(item: Item, nota: Nota, aliquota: Decimal) -> _Aplicado | None:
    b = item.beneficio
    if b is None:
        return None
    if isinstance(b, Beneficio):
        if b.tratamento == Tratamento.REDUCAO_BASE and not b.percentual:
            return None
        return _Aplicado(b.tratamento, b.percentual, b.cbenef, b.fundamento, b.reducao_destino or ZERO)
    emit, dest = nota.emitente.uf, nota.destinatario.uf
    regra = tabelas.regra(b, item.ncm, emit, dest, aliquota, nota.data)
    destino = ZERO
    if emit != dest:
        try:
            aliquota_dest = _interna(item, dest, nota)[0]
            interna = tabelas.regra(b, item.ncm, dest, dest, aliquota_dest, nota.data)
            if interna.tratamento == Tratamento.REDUCAO_BASE:
                destino = interna.percentual
        except ValueError:
            pass  # regra sem versão interna: destino na base cheia
    if regra.tratamento == Tratamento.REDUCAO_BASE and not regra.percentual:
        return None
    return _Aplicado(regra.tratamento, regra.percentual, regra.cbenef, regra.fundamento, destino)

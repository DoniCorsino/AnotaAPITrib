"""Achado e Relatorio: o resultado da auditoria."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from ..modelos import ResultadoNota


@dataclass
class Achado:
    tipo: str  # conta | regra | aviso
    campo: str
    nota: Decimal | str | None
    esperado: Decimal | str | None
    item: int | None = None
    detalhe: str = ""


@dataclass
class Relatorio:
    chave: str
    achados: list[Achado] = field(default_factory=list)
    recalculo: ResultadoNota | None = None

    @property
    def ok(self) -> bool:
        return not any(a.tipo in ("conta", "regra") for a in self.achados)

    def como_dict(self) -> dict:
        def texto(v):
            return str(v) if isinstance(v, Decimal) else v

        return {
            "chave": self.chave,
            "ok": self.ok,
            "achados": [
                {
                    "tipo": a.tipo,
                    "item": a.item,
                    "campo": a.campo,
                    "nota": texto(a.nota),
                    "esperado": texto(a.esperado),
                    "detalhe": a.detalhe,
                }
                for a in self.achados
            ],
        }

"""Auditoria de NF-e: a conta do próprio XML e o recálculo pela legislação.

'conta': o XML não fecha com ele mesmo (vICMS ≠ vBC × pICMS).
'regra': o recálculo dá outro valor (alíquota interestadual, DIFAL ausente, CST, CEST).
'aviso': a nota pode estar certa, mas vale olhar (alíquota interna própria do produto, ICMS na base do PIS).

Benefício, cBenef, MVA e alíquota interna própria não têm como ser inferidos: vêm da nota, e a conferência
deles é só aritmética.
"""

from .auditor import auditar
from .base import TOLERANCIA
from .lote import auditar_pasta, resumo_texto
from .relatorio import Achado, Relatorio

__all__ = ["TOLERANCIA", "Achado", "Relatorio", "auditar", "auditar_pasta", "resumo_texto"]

"""ICMS próprio, FCP, DIFAL, ST e benefícios."""

from .aliquotas import aliquota_interestadual
from .calculo import calcular

__all__ = ["aliquota_interestadual", "calcular"]

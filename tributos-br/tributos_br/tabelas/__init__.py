# ruff: noqa: F401  (reexporta a API pública e os auxiliares que os testes usam)
"""Tabelas de dados/, por vigência: alíquota nova é linha nova no CSV, e nota antiga segue com a regra antiga."""

from ._base import _cobre, _ler, _lista, _vigente
from .beneficios import Regra, _beneficios, _ncms_da_regra, _percentual, regra, sugerir
from .classificacao import ClassTrib, _cclass, cclass_trib, no_anexo_lc214, sugerir_cclass_trib
from .ncm import _ncms, descricao_ncm, ncm_existe
from .pis_cofins import Monofasico, _casa_monofasico, _ex_da_lista, _monofasicos, monofasico
from .produto import AliquotaProduto, _aliquotas_produto, aliquota_produto
from .substituicao_tributaria import (
    AcordoST,
    _acordos,
    _cest,
    _excluido,
    _mva,
    acordo_st,
    cests_do_ncm,
    conferir_cest,
    mva,
)
from .tipi import _tipi, aliquota_tipi
from .uf import DadosUF, _ufs, dados_uf

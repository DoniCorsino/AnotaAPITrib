"""Os exemplos do Swagger (/docs) precisam passar pela entrada da API: o exemplo com `quantidade` quebrou sem ninguém ver."""

import pytest

from app.api.exemplos import EXEMPLOS
from app.calculo.tributos_locais import para_locais
from app.comum.entrada import nota_de_dict
from app.tributos.calculo import calcular


@pytest.mark.parametrize("nome", sorted(EXEMPLOS))
def test_exemplo_do_swagger_calcula(nome):
    nota = nota_de_dict(para_locais(EXEMPLOS[nome]["value"]))
    assert calcular(nota).itens

# Padrão de código

Todo arquivo `.py` de `app/` segue o mesmo molde. Quem abre qualquer arquivo sabe onde procurar cada coisa. O código é funcional (funções soltas); classes só para dados (`dataclass`, `Enum`).

## Ordem do arquivo

1. Docstring do módulo, com `Camada:` e `Responde:`.
2. `from __future__ import annotations`.
3. Imports em três grupos, separados por linha em branco: biblioteca padrão, terceiros, `app`. Ordem alfabética em cada grupo (o `ruff` confere).
4. Constantes (`MAIUSCULAS`). A constante que usa um tipo (ex.: dicionário de membros de um `Enum`) vem logo depois dele.
5. Tipos (`dataclass`, `Enum`).
6. Funções privadas (`_nome`), antes de quem as usa.
7. Funções públicas.

Seção vazia é omitida; a ordem das outras não muda.

## Ordem dentro da função

1. **Entrada**: valida e sai cedo se a regra não se aplica (ex.: o tributo não incide).
2. **Variáveis**: declara o que a lógica usa.
3. **Lógica**: a conta.
4. **Saída**: `return` no fim da função.

Retorno antecipado só para não incidência. Fora isso, um `return` final.

## Arquivo-modelo

```python
"""IPI pela TIPI. Só indústria ou equiparado, fora do Simples.

Camada: Tributo IPI. Responde: qual é a conta do IPI.
"""

# 2. Futuro
from __future__ import annotations

# 3. Imports: padrão → terceiros → app
from dataclasses import dataclass
from decimal import Decimal

from app.comum.dominio import Item, Nota, Tributo, centavos, pct

# 4. Constantes
CST_TRIBUTADO = "50"


# 5. Tipos
@dataclass
class Aliquota:
    valor: Decimal
    fundamento: str


# 6. Funções privadas
def _aliquota(item: Item, nota: Nota) -> Aliquota:
    ...


# 7. Funções públicas
def calcular(nota: Nota, item: Item) -> Tributo | None:
    # Entrada
    if not nota.emitente.industria:
        return None

    # Variáveis
    aliquota = _aliquota(item, nota)
    base = item.valor_operacao

    # Lógica
    valor = centavos(base * pct(aliquota.valor))

    # Saída
    return Tributo(base, aliquota.valor, valor, CST_TRIBUTADO, aliquota.fundamento)
```

## Exceções

- `__init__.py`: só a docstring.
- `app/main.py`: `app = FastAPI(...)` vem depois de `ciclo_de_vida`, que ele usa.
- `app/auditoria/auditoria.py`: a classe privada `_Auditoria` (com estado) vem depois dos helpers que usa.
- Arquivos de rota (`app/api/*.py`): `router = APIRouter()` fica na seção de constantes.

## O que é conferido por máquina

- `ruff check app`: ordem dos imports.
- `tests/test_padrao_arquivo.py`: docstring do módulo, `from __future__` logo depois dela, constantes e classes antes da primeira função.

Privadas antes de públicas e a ordem dentro da função ficam na revisão.

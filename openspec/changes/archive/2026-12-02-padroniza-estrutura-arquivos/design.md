# Design

## Context

`app/` já tem um estilo parcial: docstring de módulo com `Camada:`/`Responde:`, `from __future__ import annotations`, ruff com regra `I` ativa (imports ordenados). Falta ordem para constantes, tipos, privados e públicos, e a ordem dentro da função. Ver `proposal.md` para a motivação. Moldes lidos: `app/tributos/ipi/calculo.py`, `app/tributos/difal/calculo.py`, `app/comum/cnpj.py`, `app/api/calculo.py`.

## Goals / Non-Goals

**Goals:**
- Um molde simples, escrito em português, com arquivo-modelo comentado.
- Checagem automática do que máquina verifica; o resto fica na revisão.
- Reordenação mecânica, sem mudar comportamento.

**Non-Goals:**
- Formatar o código além do que o ruff já faz.
- Mexer em calculadoras Java, `scripts/` e testes existentes.
- Impor um único `return` quando a saída precoce deixa a regra mais clara.

## Decisions

**Molde de arquivo (ordem fixa):**
1. docstring do módulo (+ `Camada`/`Responde`)
2. `from __future__ import annotations`
3. imports: padrão → terceiros → `app`
4. constantes (`MAIUSCULAS`)
5. tipos (dataclass, Enum, TypedDict)
6. funções privadas (`_nome`)
7. funções públicas

Alternativa descartada: públicas primeiro, privadas depois. Lê como resumo de cima para baixo, mas inverte a ordem de definição. Fica definição antes do uso.

**Molde de função:** entrada → variáveis → lógica → saída. Retorno antecipado só para não incidência. Alternativa descartada: exigir `return` único sempre; piora casos como "IPI não se aplica" ao forçar aninhamento.

**Checagem automática:** ruff já cobre imports (`I`). Um teste em `tests/` percorre `app/**/*.py` com `ast` e confere: docstring de módulo presente, `from __future__` logo após a docstring, e que nenhuma constante ou classe de módulo aparece depois de uma função. A ordem privadas-antes-de-públicas fica na revisão, porque depende de quem chama quem.

**Documentação:** `docs/padrao-de-codigo.md` com o molde, um arquivo-modelo e as exceções (`__init__.py`, arquivos de rota).

**Exceções:** `__init__.py` pode ter só a docstring. `main.py` e `api/*.py` seguem o molde, com `router = APIRouter()` na seção de constantes.

## Risks / Trade-offs

- [Reordenar quebra import circular ou efeito de ordem] → rodar a suíte inteira após cada pasta migrada; uma pasta por commit.
- [Diff grande dificulta revisão] → commits por pasta, só movimentação de blocos, sem edição de lógica.
- [Teste de conformidade vira obstáculo em arquivos atípicos] → lista curta de exceções explícitas no próprio teste.

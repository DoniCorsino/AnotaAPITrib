# Proposal

## Why

Cada arquivo de `app/` tem uma ordem própria: constantes no meio das funções, helpers privados depois de quem os usa, `return` espalhado, comentários em estilos diferentes. Quem abre um arquivo novo precisa reaprender onde procurar cada coisa. Um molde único para todo arquivo deixa a leitura previsível e dá um critério claro de revisão.

## What Changes

- Define um **molde de arquivo Python** com ordem fixa: docstring do módulo → `from __future__` → imports → constantes → tipos → funções privadas → funções públicas (entrada → variáveis → lógica → saída).
- Define um **molde de função**: validar entrada, declarar variáveis, aplicar a lógica, devolver a saída num ponto só quando possível.
- Documenta o molde em `docs/padrao-de-codigo.md`, com um arquivo-modelo comentado.
- Reordena os arquivos existentes de `app/` para seguir o molde, sem mudar comportamento.
- Adiciona uma checagem automática (ruff e um teste) para o que dá para verificar por máquina: ordem dos imports, docstring de módulo, `from __future__`.
- Fora do escopo: calculadoras Java, `tests/` existentes, `scripts/`, qualquer mudança de regra tributária ou de JSON de saída.

## Capabilities

### New Capabilities
- `padrao-arquivo-python`: ordem obrigatória das seções de um arquivo Python de `app/` e da estrutura interna de uma função.

### Modified Capabilities

## Impact

- Código: todos os `.py` de `app/` (só reordenação; sem mudança de lógica).
- Docs: novo `docs/padrao-de-codigo.md`; link em `docs/mapa-do-codigo.md`.
- Config: `pyproject.toml` (regras do ruff), novo teste de conformidade em `tests/`.
- APIs e JSON de saída: sem mudança. A suíte de testes atual deve passar igual antes e depois.

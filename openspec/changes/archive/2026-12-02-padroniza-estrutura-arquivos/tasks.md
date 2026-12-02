# Tasks

## 1. Documentar o molde

- [x] 1.1 Escrever `docs/padrao-de-codigo.md` com o molde de arquivo, o molde de função e um arquivo-modelo comentado; verificar que cada requisito da spec aparece no doc
- [x] 1.2 Linkar o doc em `docs/mapa-do-codigo.md` e verificar que o link abre o arquivo certo

## 2. Checagem automática

- [x] 2.1 Conferir no `pyproject.toml` que o ruff mantém a regra `I` e rodar `ruff check app` para registrar a linha de base
- [x] 2.2 Criar `tests/test_padrao_arquivo.py` com `ast`: docstring de módulo, `from __future__` após a docstring, constantes e classes antes de funções; verificar que o teste falha num arquivo de exemplo fora do molde e passa num dentro do molde

## 3. Reordenar `app/` por pasta

Cada pasta vira um commit; após cada uma, rodar `pytest` e verificar que passa igual à linha de base.

- [x] 3.1 Rodar `pytest` e guardar o resultado como linha de base
- [x] 3.2 Reordenar `app/comum/` e verificar `pytest` + `ruff check app/comum` + teste de conformidade
- [x] 3.3 Reordenar `app/tributos/` (icms, difal, st, ipi, pis_cofins, ibs_cbs, calculo.py) e verificar `pytest` + `ruff check app/tributos`
- [x] 3.4 Reordenar `app/calculo/`, `app/auditoria/`, `app/danfse/` e verificar `pytest` + `ruff check`
- [x] 3.5 Reordenar `app/api/`, `main.py`, `__main__.py`, `config.py` e verificar `pytest` + `ruff check`
- [x] 3.6 Nas funções de cálculo, ajustar a ordem entrada → variáveis → lógica → saída onde estiver fora do molde, sem mudar lógica; verificar `pytest`

## 4. Integração

- [x] 4.1 Rodar `pytest` completo e `ruff check app`, e comparar com a linha de base: mesmos testes passando, nenhum resultado de cálculo alterado
- [x] 4.2 Verificar com `git diff --stat` que só `app/`, `docs/`, `tests/test_padrao_arquivo.py` e `pyproject.toml` mudaram

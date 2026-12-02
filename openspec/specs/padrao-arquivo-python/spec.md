# padrao-arquivo-python Specification

## Purpose

Fixa a ordem das seções de cada arquivo Python de `app/` e a estrutura interna de uma função, para que qualquer arquivo seja lido do mesmo jeito e a revisão tenha um critério objetivo.

## Requirements

### Requirement: Ordem das seções do arquivo
Todo arquivo `.py` de `app/` SHALL seguir esta ordem: docstring do módulo, `from __future__ import annotations`, imports, constantes, tipos, funções privadas, funções públicas. Seções vazias são omitidas; a ordem das demais não muda.

#### Scenario: Arquivo com todas as seções
- **WHEN** um arquivo tem imports, constantes, uma dataclass, um helper `_x` e uma função pública
- **THEN** aparecem nessa ordem, de cima para baixo

#### Scenario: Arquivo sem constantes nem tipos
- **WHEN** um arquivo só tem imports e funções
- **THEN** as seções de constantes e tipos não existem e a ordem das restantes é mantida

### Requirement: Docstring do módulo
Todo arquivo SHALL começar com uma docstring que diga o que o arquivo faz e termine com a linha `Camada: <nome>. Responde: <pergunta>.` quando o arquivo pertencer a uma camada do mapa do código.

#### Scenario: Arquivo sem docstring
- **WHEN** a checagem automática encontra um `.py` de `app/` sem docstring de módulo
- **THEN** a checagem falha e aponta o arquivo

### Requirement: Imports em três grupos
Os imports SHALL ficar em três grupos separados por linha em branco: biblioteca padrão, bibliotecas de terceiros, módulos de `app`. Dentro de cada grupo, a ordem é alfabética.

#### Scenario: Import fora de ordem
- **WHEN** um import de `app` aparece antes de um import da biblioteca padrão
- **THEN** o `ruff check` falha com a regra de ordenação de imports

### Requirement: Constantes e privados antes do uso
Constantes e funções privadas (prefixo `_`) SHALL ser definidas antes das funções públicas que as usam. Uma constante que depende de um tipo fica logo depois dele.

#### Scenario: Helper definido depois do uso
- **WHEN** uma função pública chama `_helper` definido mais abaixo no arquivo
- **THEN** a revisão aponta a inversão e o helper sobe para a seção de privadas

### Requirement: Estrutura interna da função
Cada função de cálculo SHALL seguir a ordem: validar a entrada, declarar as variáveis, aplicar a lógica, devolver a saída. A saída SHALL ser devolvida no fim da função; retorno antecipado só é permitido para saída precoce de regra (por exemplo, tributo não se aplica).

#### Scenario: Função com regra de não incidência
- **WHEN** uma função detecta que o tributo não se aplica ao item
- **THEN** devolve o resultado vazio logo no início, antes de declarar as demais variáveis

#### Scenario: Função de cálculo normal
- **WHEN** a função calcula base, alíquota e valor
- **THEN** declara as variáveis, calcula e devolve o resultado num único `return` final

### Requirement: Comportamento preservado
A reordenação para o molde SHALL NOT mudar nenhum resultado de cálculo, JSON de saída ou rota da API.

#### Scenario: Suíte antes e depois
- **WHEN** a suíte de testes roda antes e depois da reordenação
- **THEN** todos os testes que passavam continuam passando, sem alteração nos valores esperados

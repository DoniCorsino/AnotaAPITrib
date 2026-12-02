# auditoria-nfe-difal Specification

## Purpose

Define como a auditoria valida o grupo ICMSUFDest de uma NF-e pelas regras do próprio XML e compara valores com tolerância, separando erro real de diferença de centavos.

## Requirements

### Requirement: Base do DIFAL por dentro no XML
Para destino cujo método é base única por dentro (hoje PR), a auditoria SHALL emitir aviso (não erro) quando `vBCUFDest` do item diferir de `vProd ÷ (1 − (pICMSUFDest + pFCPUFDest))` por mais de R$ 0,01.

#### Scenario: Base do XML é o DIFAL por fora
- **WHEN** o item 1 traz `vBCUFDest` 133,35 e `vProd` 1778,10
- **THEN** a auditoria emite aviso de `vBCUFDest` com esperado 2208,82

### Requirement: Consistência do grupo ICMSUFDest
Em qualquer destino, a auditoria SHALL apontar erro quando `vICMSUFDest` diferir de `vBCUFDest × (pICMSUFDest − pICMSInter) × pICMSInterPart` por mais de R$ 0,01 (NA15-10 do MOC), usando só os campos do XML.

#### Scenario: Grupo inconsistente
- **WHEN** `vBCUFDest` 133,35, `pICMSUFDest` 19,5, `pICMSInter` 12 e `vICMSUFDest` 165,66
- **THEN** a auditoria aponta inconsistência do grupo

#### Scenario: Grupo consistente
- **WHEN** `vBCUFDest` 2208,82 e `vICMSUFDest` 165,66
- **THEN** nenhum achado de consistência

### Requirement: Valor do DIFAL independente da API
Para destino com base única por dentro, a auditoria SHALL recalcular o valor esperado do DIFAL a partir de `vProd`, `pICMSInter`, `pICMSUFDest` e `pFCPUFDest` do XML e aceitar o `vICMSUFDest` informado dentro de R$ 0,01.

#### Scenario: Valor correto com base errada
- **WHEN** o item 1 traz `vICMSUFDest` 165,66 e `vBCUFDest` 133,35
- **THEN** o valor é aceito e só a base e a consistência são apontadas

#### Scenario: Truncamento de centavo
- **WHEN** o item 3 traz `vICMSUFDest` 132,52 e o esperado é 132,53
- **THEN** não há achado

### Requirement: Total do DIFAL da nota
Quando a nota informa `ICMSTot/vICMSUFDest`, a auditoria SHALL comparar a soma dos `vICMSUFDest` dos itens com ele, com tolerância de R$ 0,01.

#### Scenario: Total diverge
- **WHEN** a soma dos itens difere do total por mais de 0,01
- **THEN** a auditoria aponta o total

### Requirement: Tolerância de R$ 0,01
Toda comparação de valor entre XML e cálculo SHALL marcar divergência só quando a diferença absoluta passar de R$ 0,01.

#### Scenario: Diferença de truncamento
- **WHEN** o XML traz ICMS, PIS ou COFINS 0,01 abaixo do valor arredondado da API
- **THEN** não há achado

#### Scenario: Diferença real
- **WHEN** a diferença é 0,02 ou mais
- **THEN** há achado

### Requirement: UF com outro método de base não é acusada
A auditoria MUST NOT aplicar as regras de base e de consistência a destinos cujo método de DIFAL não seja base única por dentro.

#### Scenario: Destino com base única
- **WHEN** o destino é RJ e `vBCUFDest` é o valor da operação
- **THEN** não há achado de base nem de consistência

### Requirement: Partilha por ano e parte da UF de origem
A auditoria SHALL apontar erro quando `pICMSInterPart` diferir do percentual do ano da emissão (40% em 2016, 60% em 2017, 80% em 2018, 100% desde 2019) ou quando `vICMSUFRemet` diferir da fração restante da partilha por mais de R$ 0,01.

#### Scenario: Partilha errada
- **WHEN** uma nota de 2026 traz `pICMSInterPart` 80
- **THEN** a auditoria aponta `pICMSInterPart` com esperado 100

#### Scenario: Remetente com valor
- **WHEN** a partilha é 100 e `vICMSUFRemet` é 5,00
- **THEN** a auditoria aponta `vICMSUFRemet` com esperado 0,00

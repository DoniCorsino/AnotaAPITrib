# calculo-icms-retido-st Specification

## Purpose

Define como o cálculo trata o item cujo ICMS próprio e ST já foram recolhidos anteriormente (CST 60), para que o ICMS não destacado não seja deduzido das bases de PIS/COFINS e do IBS/CBS.

## Requirements

### Requirement: ICMS próprio zero com ICMS retido
Quando o item é marcado com ICMS retido anteriormente, o cálculo SHALL devolver ICMS com valor 0, base 0, alíquota 0 e CST 60, sem FCP, e MUST NOT calcular ICMS próprio pela alíquota do produto.

#### Scenario: Item 4 da nota de teste
- **WHEN** o item vale 3620,00 em SP→SP, regime normal, e está marcado com ICMS retido
- **THEN** o ICMS tem valor 0,00 e CST 60

#### Scenario: Item sem a marcação
- **WHEN** o mesmo item não está marcado
- **THEN** o ICMS segue calculado como hoje (651,60 a 18%, CST 00)

### Requirement: PIS/COFINS sem exclusão de ICMS retido
Com ICMS retido anteriormente, o cálculo SHALL calcular PIS e COFINS sobre o valor da operação, sem excluir ICMS, porque a nota não o destaca.

#### Scenario: PIS e COFINS do item 4
- **WHEN** o item de 3620,00 está marcado com ICMS retido, com alíquotas de 2,32% e 10,68%
- **THEN** PIS é 83,98 e COFINS é 386,62

### Requirement: Base do IBS/CBS sem o ICMS retido
Com ICMS retido anteriormente, a base do IBS/CBS SHALL deduzir PIS e COFINS calculados, e MUST NOT deduzir ICMS próprio.

#### Scenario: Base do item 4
- **WHEN** o item de 3620,00 está marcado com ICMS retido, com PIS 83,98 e COFINS 386,62
- **THEN** a base do IBS/CBS é 3149,40

### Requirement: Marcação não vale para Simples Nacional
O sistema SHALL ignorar a marcação de ICMS retido quando o emitente é do Simples Nacional, que segue o tratamento próprio do regime.

#### Scenario: Emitente do Simples
- **WHEN** o item marcado é de emitente do Simples Nacional
- **THEN** o resultado é o mesmo que sem a marcação

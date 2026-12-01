# Design

## Context

Código alvo: `tributos-br` (Python, `Decimal`). O relatório traz trechos em TypeScript/decimal.js e testes vitest/fast-check; aqui viram Python `Decimal`, pytest e (opcional) hypothesis. Ver proposal.md para a motivação.

Estado observado em `tributos_br/icms.py::_difal`:
- 3 métodos por UF (`ufs.csv`, coluna `difal_base`): `unica`, `dupla`, `por_dentro`. Outras UFs dependem deles (TO, MS `dupla`; MG, GO, CE, PI, PB, MT `por_dentro`); `test_calculo.py` fixa os valores de cada método.
- `por_dentro`: `base = (v − ICMS origem) ÷ (1 − a)`, `valor = base × (a − inter)`. É o que dava 145,78 em PR (desconta a origem duas vezes).
- `dupla`: mesma base, `valor = base × a − ICMS origem`. A cópia de trabalho já aponta PR (desde 07/01/2025) para `dupla`: valor 165,66, mas `vBCUFDest` 1943,76, e o teste espera base 1093,17 / DIFAL 93,17 para R$ 1.000.
- `_difal` usa `centavos()` na base antes de calcular o valor, então o valor deriva da base já arredondada.
- `auditoria.py:344-351` compara `vBCUFDest` e `vICMSUFDest` do XML com o resultado da API (`TOLERANCIA = 0,01` já existe e vale em `comparar`). Não há regra própria do XML para o grupo `ICMSUFDest`, nem checagem do total.
- Não achei a string "1943.76 × 19.5% = 145.78" na biblioteca nem no `service`. A única geração de "conta" do DIFAL está em `teste_front/index.html:915-921` (`contaDifal`), no cliente.

## Goals / Non-Goals

**Goals:**
- PR devolve base `V ÷ (1 − a)` e DIFAL `base × (a − inter)`, sem mudar o resultado das demais UFs.
- Auditoria valida `ICMSUFDest` só com campos do XML.
- Um único ponto onde nasce a "conta" do DIFAL.

**Non-Goals:**
- Mudar métodos das outras UFs, FCP/redução de base fora do que já existe, Java, NFC-e, NFS-e, devolução.

## Decisions

1. **Novo método `unica_por_dentro` em vez de redefinir `por_dentro` ou `dupla`.** `base = V ÷ (1 − a)`, `valor = base × (a − inter)`. Alternativa: mudar `por_dentro`/`dupla`, rejeitada porque quebra MG/GO/CE/PI/PB/MT/TO/MS e seus testes. `ufs.csv` de PR (vigência a partir de 2025-01-07) passa a `unica_por_dentro`; `modelos.py` e `tabelas.py` aceitam o novo valor em `metodo_difal`.
2. **Redução de base e FCP.** `v = base_cheia × (1 − redução)` entra no numerador. O divisor usa `1 − (a + fcp)` só quando o destino exige FCP dentro do divisor (hoje PR tem FCP 0; para UFs com FCP o método novo não é usado até a conferência, Conv. 236/21, cl. 2ª, §4º e §5º).
3. **Arredondar uma vez.** Base e valor em precisão cheia; `centavos()` só ao montar o `Tributo`. O valor não deriva da base arredondada. Sem `quantize` intermediário.
4. **Cruzamento interno (opção B).** Em `_difal`, para o método novo, recalcular `((V − ICMS origem) ÷ (1 − a)) × a − ICMS origem` e levantar `ValueError` se a diferença para a opção A passar de 0,01. `icms_origem` já é argumento da função; sem ICMS de origem calculado (Simples, sem ICMS) a checagem é pulada. As duas formas são algebricamente iguais (`V(a−i)/(1−a)`).
5. **Conta única.** `Tributo.extras` do DIFAL ganha `conta` (texto) montada em `_difal` com os mesmos `Decimal` do cálculo, no formato `2208.82 × (19.5% − 12%) = 165.66` (um formato por método). `teste_front` exibe `extras.conta` em vez de remontar e remove `contaDifal`.
6. **Auditoria do XML.** Em `auditoria.py`, por item com `ICMSUFDest`: (a) base por dentro: `vBCUFDest` vs `vProd ÷ (1 − interna)`; (b) consistência: `vICMSUFDest` vs `vBCUFDest × (pICMSUFDest − pICMSInter)`; (c) valor: `vICMSUFDest` vs `vProd ÷ (1 − interna) × (interna − inter)`; (d) soma dos `vICMSUFDest` vs total da nota. `interna = pICMSUFDest [+ pFCPUFDest]`, como no relatório. Achados do tipo `regra`, com `TOLERANCIA`. O comparador com a API continua; os dois conjuntos de achados convivem.
7. **Tolerância.** `TOLERANCIA` já cobre `comparar`; varrer chamadas que comparem por igualdade ou com outra tolerância.
8. **Testes primeiro.** Golden tests pytest com os 5 valores da nota (devem falhar antes), teste de propriedade A = B e teste de auditoria com os 9 itens do XML (`baseOk` e `consistenciaOk` falham, `valorOk` passa).

## Risks / Trade-offs

- [`vBCUFDest = V ÷ (1 − a)` e a regra de consistência do grupo vêm da NT 2015.003 "de memória", sem leitura da fonte oficial] → marcar a regra (b) como não bloqueante/`conferir` até confirmar no MOC; validar em homologação SEFAZ.
- [Alíquota de 19,5%, FCP zero para NCM 85444900 e texto do art. 541 não conferidos na legislação do PR] → manter observação em `ufs.csv`; conferir no Portal SVRS (5 a 10 casos).
- [Debate judicial sobre a base por dentro] → método configurável por UF e vigência; `metodo_difal` na nota sobrescreve.
- [Cópia de trabalho com mudanças não commitadas em `ufs.csv`, `icms.py` e testes] → o apply parte delas, troca `dupla` de PR pelo método novo e ajusta `test_difal_oficial.py` (PR 2025, R$ 1.000: base 1242,24, DIFAL 93,17).
- [`vBCUFDest` devolvido muda para quem consome o JSON] → registrar no CHANGELOG de `tributos-br`.

## Migration Plan

Sem migração de dados. Rollback: reverter a linha de PR em `ufs.csv` para o método anterior. O ERP ainda grava `vBCUFDest` errado no XML; corrigir lá fica fora desta mudança (tasks, seção 5).

## Open Questions

- O MOC/NT 2015.003 exige a regra de consistência como erro bloqueante? Só muda a severidade do achado.

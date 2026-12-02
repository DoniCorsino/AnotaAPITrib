## 1. Testes primeiro (devem falhar com o código atual)

- [x] 1.1 Golden tests de PR em `tributos-br/tests/test_difal_oficial.py` com os 5 valores da nota (1778,10 / 1422,48 / 2667,15 / 2951,50 / 1693,20; tolerância 0,01), checando base e DIFAL
- [x] 1.2 Ajustar o caso PR 2025 (R$ 1.000): base 1242,24, DIFAL 93,17; manter PR antes de 07/01/2025 (1000 / 75)
- [x] 1.3 Teste de propriedade: opção A = opção B para interestaduais 4/7/12% e internas 17/18/19,5/20,5% (pytest parametrizado, ou hypothesis se já for dependência)
- [x] 1.4 Teste de auditoria com os 9 itens do XML: `vBCUFDest` e consistência acusam erro, valor passa; item 3 (132,52 contra 132,53) passam por tolerância

## 2. Cálculo do DIFAL

- [x] 2.1 Aceitar `unica_por_dentro` em `modelos.py` (validação de `metodo_difal`) e `tabelas.py`
- [x] 2.2 Implementar o método em `_difal` (`icms.py`): base `v ÷ (1 − a)`, valor `base × (a − inter)`, precisão cheia, `centavos()` só no final
- [x] 2.3 Cruzamento interno com `ValueError` se a diferença passar de 0,01 (pular sem ICMS de origem)
- [x] 2.4 Gerar `extras["conta"]` a partir dos mesmos números
- [x] 2.5 `ufs.csv`: PR desde 2025-01-07 passa a `unica_por_dentro`; atualizar fonte e observação; confirmar que `test_tabelas_uf.py` aceita o novo valor
- [x] 2.6 Rodar `pytest` em `tributos-br` e `service`; MG/GO/CE/PI/PB/MT/TO/MS não podem mudar de resultado

## 3. Auditoria do XML

- [x] 3.1 Regras por item em `auditoria.py`: base por dentro, consistência do grupo, valor do DIFAL (tolerância 0,01)
- [x] 3.2 Regra do total: soma de `vICMSUFDest` dos itens vs total da nota
- [x] 3.3 Varrer `comparar` e `conta` e confirmar `TOLERANCIA` em todas as comparações de valor (ICMS, PIS, COFINS)
- [x] 3.4 Rodar os 9 itens: DIFAL sem divergência, 15 divergências de centavos fora, só o `vBCUFDest` do XML original apontado

## 4. Front e docs

- [x] 4.1 `tributos-br/teste_front/index.html`: usar `extras.conta` e remover `contaDifal`
- [x] 4.2 `service/payloads.py`: conferir que `vICMSUFDest` e `gComponentesBC` não dependem da base antiga; ajustar `service/tests/test_servico.py` se houver valor de PR
- [x] 4.3 CHANGELOG de `tributos-br`: base de PR muda para `V ÷ (1 − a)`

## 5. Verificação externa (manual, fora do código)

- [x] 5.2 Ler NT 2015.003 e MOC; definir severidade (resumo corrigido pelo usuário; não abri o MOC v1.80 nem a v1.80 da NT)
  - NA11-10: `pICMSInterPart` conforme o ano (40% 2016, 60% 2017, 80% 2018, 100% desde 2019): erro (`conta`). Implementado.
  - NA15-10: `vICMSUFDest = vBCUFDest × (pICMSUFDest − pICMSInter) × pICMSInterPart`, tolerância R$ 0,01: erro (`conta`). Implementado. Na NT v1.00 que li, essa fórmula aparece numerada NA11-10; a numeração mudou nas versões novas.
  - NA17-10: `vICMSUFRemet` pela fração restante da partilha (zero desde 2019): erro (`conta`). Implementado.
  - W04b-10: total de `vICMSUFDest` igual à soma dos itens: erro (`conta`). Implementado.
  - `vBCUFDest` sozinho: sem validação autônoma na NT/MOC; a regra própria da base (UF de base única por dentro) só emite `aviso`. Implementado.
  - Rejeição 528 (vICMS ≠ vBC × pICMS acima de R$ 0,01) vem de wiki de fornecedor: não é fundamento primário.
  - A tolerância de R$ 0,01 é nota (*) do MOC para valores calculados (segundo o resumo do usuário; não li o MOC).
- [x] 5.3 Confirmar FCP do NCM 8544.49.00 no Anexo XII do RICMS/PR antes de fixar FCP = 0 como regra auditada
  - 19,5% (Lei 21.850/2023 e Decreto 5.143/2024, desde 18/03/2024) e art. 541 do RICMS/PR (base única, ICMS total pela alíquota interna, menos o ICMS da origem): confirmados no resumo do usuário, com fontes legislacao.pr.gov.br e sefanet.pr.gov.br que eu não abri.
  - FCP 0 do NCM 8544.49.00: confirmado pelo resumo do usuário, que lista o art. 1º do Anexo XII do RICMS/PR (água mineral 22.01, refrigerantes 22.02, joias 71.13/71.14, bebidas 22.03 a 22.06 e 22.08, fumo 24.02/24.03 e 24.01 a 24.99, perfumes e cosméticos 33.03/33.04/33.05/33.07, veículos) sem 8544 nem cabos. Fonte legislacaotributaria.pr.gov.br que eu não abri. Um resumo de busca do Decreto 3.339/2016 (que criou o Anexo XII) é coerente com essa lista, mas também não foi lido por mim. `ufs.csv` mantém FCP 0 para PR.

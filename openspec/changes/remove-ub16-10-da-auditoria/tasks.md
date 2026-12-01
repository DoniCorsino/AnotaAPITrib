## 1. Testes primeiro (devem falhar com o código atual)

- [x] 1.1 `tributos-br/tests/test_auditoria.py` (linha ~107): trocar a expectativa de `conta` em `vBC (IBS/CBS)` por `aviso` com esperado 743,15, mantendo `("vCBS", 1)` e `("vICMS", 1)` como `conta`
- [x] 1.2 Teste de auditoria do item 4 (CST 60, vProd 3600 + frete 20): `vBC (IBS/CBS)` 2582,50 gera só `aviso`; ICMS não gera achado
- [x] 1.3 Teste de cálculo (`tests/test_calculo.py`): item de 3620,00 com `icms_retido=True` dá ICMS 0,00 e CST 60, PIS 83,98, COFINS 386,62 e base de IBS/CBS 3149,40; sem a marcação, ICMS 651,60 e CST 00
- [x] 1.4 Teste de cálculo: `icms_retido=True` com emitente do Simples Nacional dá o mesmo resultado que sem a marcação
- [x] 1.5 Rodar e ver os testes novos falharem com o código atual

## 2. Cálculo

- [x] 2.1 `modelos.py`: campo `Item.icms_retido: bool = False`, com comentário (ICMS próprio e ST já recolhidos antes, CST 60)
- [x] 2.2 `icms.py::calcular`: com `icms_retido` e regime normal, ICMS `Tributo(ZERO, ZERO, ZERO, "60", fundamento)`, sem FCP e sem usar `icms_cheio` como origem; Simples ignora a marcação
- [x] 2.3 Conferir que `pis_cofins.calcular` recebe ICMS zero (base = valor da operação) e que `ibs_cbs.calcular` deixa de deduzir ICMS; sem mudar `ibs_cbs.py` além do comentário da linha 15

## 3. Auditoria

- [x] 3.1 `auditoria.py::conta_base_ibs_cbs`: anotar `aviso` (não `conta`) com detalhe "LC 214, art. 12, §2º: conferir a base", mantendo a soma e a tolerância
- [x] 3.2 `auditoria.py::item()`: passar `icms_retido=True` quando o CST de ICMS do XML é 60 e o regime não é Simples
- [x] 3.3 Atualizar o docstring do módulo (linha 3): a base do IBS/CBS passa de exemplo de `conta` para `aviso`
- [x] 3.4 `ibs_cbs.py` linha 15: tirar "NT 2025.002, UB16-10" do comentário, mantendo "LC 214, art. 12, §2º, V"

## 4. Front e serviço

- [x] 4.1 `tributos-br/teste_front/index.html`: campo de item `icms_retido`, preenchido pelo CST 60 do XML e convertido a booleano como `mva_ajustada`
- [x] 4.2 Conferir no `service/` (e em `tributos-br/api/main.py`) que o item com `icms_retido` chega à biblioteca sem mudança de código; se não chegar, abrir pergunta antes de mexer

## 5. Verificação

- [x] 5.1 `pytest` em `tributos-br` e `service`: tudo passa
- [x] 5.2 Rodar `auditar` em `nfe_teste_complexa (3).xml` e registrar o resultado: ICMS do item 4 sem achado e PIS, COFINS e base do IBS/CBS do XML atual divergindo da API (decisão do usuário); depois montar uma cópia do item 4 com PIS 83,98, COFINS 386,62, CBS 28,34 e IBS_UF 3,15 e confirmar que não há aviso nem divergência
- [x] 5.3 CHANGELOG de `tributos-br`: UB16-10 removida pela NT 2026.008 (erro vira aviso) e `icms_retido` no item

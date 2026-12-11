# Mudanças

## Não lançado

- IBS/CBS de 2027 no regime regular: sem `aliquotas_nominais` no item, a API usa CBS 10,4%, IBS estadual 0,05% e IBS municipal 0,05% (LC 214/2025, arts. 344 e 347; Resolução do Senado 61/2026). Antes o item voltava sem IBS e CBS (SVC-104). Compra governamental continua exigindo as alíquotas.
- `Participante.zfm`: venda para a Zona Franca de Manaus zera o ICMS (isenção, CST 40, Conv. ICM 65/88, só interestadual) e o PIS/COFINS (CST 06, Lei 10.996/2004, art. 2º), com a frase exigida pelo §5º em `extras.inf_adic`. O Conv. ICM 65/88 não foi conferido no texto oficial.

- DIFAL de PR desde 07/01/2025 (método `unica_por_dentro`): base `valor ÷ (1 − 19,5%)` e DIFAL `base × (19,5% − interestadual)`. O `vBCUFDest` devolvido muda (R$ 1.778,10 de SP: base 2208,82, DIFAL 165,66).
- O DIFAL traz `extras.conta`, montada dos mesmos números do cálculo.
- Auditoria: base, consistência do grupo e valor do `ICMSUFDest` conferidos só com os campos do XML (destinos de base única por dentro), e total `vICMSUFDest` da nota.
- Auditoria: nota com `pRedBC` e `ICMSUFDest` não cobra mais `vBCUFDest`/`vICMSUFDest` pela base cheia (o XML não informa a redução do destino); emite só `aviso` em `vBCUFDest`. A NA15-10 continua valendo.

- Item com `st_anterior` (antes `icms_retido`) (CST 60: ICMS e ST já recolhidos antes): ICMS 0 com CST 60, sem FCP, e esse ICMS deixa de ser excluído das bases de PIS/COFINS e do IBS/CBS (R$ 3.620,00 de 22021000: PIS 83,98, COFINS 386,62, base do IBS/CBS 3.149,40). A auditoria marca o campo a partir do CST 60 do XML.
- Auditoria: a regra UB16-10 foi removida pela NT 2026.008; a base do IBS/CBS fora da soma da LC 214, art. 12, §2º, passa de erro (`conta`) a `aviso`.

## 0.2.0

- Método do DIFAL de cada UF conferido nas normas estaduais, com exemplos oficiais das SEFAZ como teste.
- IBS/CBS por cClassTrib, com a tabela oficial e os anexos da LC 214/2025.
- Auditoria de NF-e (`auditar`, `tributos-br nota.xml`).
- ICMS-ST interestadual pelos acordos de segmento (signatários e exceções com vigência).
- PIS/COFINS monofásico pelo NCM; PIS e COFINS deixam de ser calculados a partir de 2027.

## 0.1.0

- IPI, ICMS próprio, FCP, DIFAL, ICMS-ST, benefícios (Conv. 52/91 e 100/97), Simples Nacional, PIS/COFINS e
  IBS/CBS de 2026, com fundamento legal e vigência em cada valor.

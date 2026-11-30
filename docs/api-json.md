# API de cálculo: desenho do JSON de entrada e saída

Rascunho para discussão. Nada aqui está implementado ainda.

## Objetivo

Uma única chamada recebe a operação, calcula os tributos atuais com o `tributos-br` (IPI, ICMS, FCP, DIFAL, ST, PIS/COFINS) e depois calcula IBS/CBS na calculadora oficial da Receita, escolhida pelo regime do emitente. O resultado volta num JSON só.

A ordem importa: a base do IBS/CBS desconta ICMS, PIS, COFINS e outros valores, então os tributos atuais precisam estar prontos antes.

```
cliente -> API -> tributos-br (tributos atuais, base do IBS/CBS)
                    |
                    +-- regime real/presumido -> calculadora-rtc-regime-regular
                    +-- regime simples        -> calculadora-rtc-simples-nacional
                    |
cliente <- JSON único <-----------------------------+
```

## Entrada: `POST /v1/calcular`

```json
{
  "emitente":     { "uf": "SP", "regime": "real" },
  "destinatario": { "uf": "RJ", "contribuinte_icms": false },
  "data": "2026-10-23",
  "consumidor_final": true,
  "municipio": 3550308,
  "itens": [
    {
      "ncm": "84713012",
      "valor": "1000",
      "frete": "50",
      "desconto": "20",
      "origem": 0,
      "ibs_cbs": { "cst": "000", "cclass_trib": "000001" }
    }
  ]
}
```

- Os campos que já existem no `tributos-br` ficam como estão. Entram somente `municipio` (código IBGE) na nota e o bloco `ibs_cbs` em cada item, com `cst` e `cclass_trib`.
- O `regime` do emitente (`real`, `presumido` ou `simples`) decide qual calculadora da Receita é chamada.
- O `numero` do item e o `id` da operação, que a Receita exige, são gerados pela API: a posição do item (começando em 1) e um UUID.
- A partir de 2027 a Receita exige `aliquotasNominais` em cada item e proíbe antes disso. Ver decisão 1.

## Saída

```json
{
  "valor_nota": "1030.00",
  "itens": [
    {
      "numero": 1,
      "tributos": {
        "ICMS":   { "base": "1030.00", "aliquota": "12", "valor": "123.60", "cst": "00", "fundamento": "..." },
        "PIS":    { "...": "..." },
        "COFINS": { "...": "..." }
      },
      "ibs_cbs": {
        "estado": "CALCULADO",
        "base_calculo": "744.15",
        "cst": "000",
        "cclass_trib": "000001",
        "cbs":     { "aliquota": "0.9", "valor": "6.70" },
        "ibs_uf":  { "aliquota": "0.1", "valor": "0.74" },
        "ibs_mun": { "aliquota": "0",   "valor": "0.00" },
        "erros": [],
        "oficial": { "...": "tribCalc da Receita, sem alteração" }
      }
    }
  ],
  "totais": { "ICMS": "123.60", "PIS": "...", "COFINS": "...", "CBS": "6.70", "IBS": "0.74" }
}
```

## Regras do desenho

- **Sucesso parcial.** Se o IBS/CBS de um item falhar, os tributos atuais voltam normalmente. O item traz `ibs_cbs.estado` igual a `INCONSISTENCIA_ENTRADA` e a lista `erros` com o código devolvido pela Receita (por exemplo `REG-011`). Para isso a API usa a variante `/observabilidade` da calculadora, que não aborta a nota inteira no primeiro erro.
- **`estado`** copia os valores da Receita: `CALCULADO`, `CALCULO_SIMULADO`, `INCONSISTENCIA_ENTRADA`, `NAO_IMPLEMENTADO` ou `FALHA_TECNICA`. Em 2026 a Receita devolve `CALCULO_SIMULADO`, e o cliente precisa saber disso.
- **`oficial`** guarda a resposta da Receita sem alteração. Os campos resumidos (`cbs`, `ibs_uf`, `ibs_mun`) são atalhos. Assim nenhum dado se perde e o código de tradução fica pequeno.
- **`base_calculo`** aparece na resposta para o cliente poder conferir a conta.
- **Versionamento** pelo caminho (`/v1`).
- **Entrada inválida** (UF inexistente, JSON malformado) devolve HTTP 422 com `{"erro": "..."}`, como o `tributos-br` já faz hoje.

## Decisões em aberto

1. **Alíquotas nominais a partir de 2027.** O cliente informa, ou a API busca nas consultas de dados abertos da própria calculadora e guarda em cache? Recomendação: a API busca, para o cliente não precisar conhecer essas alíquotas.
2. **`cst` e `cclass_trib` por item.** Obrigatórios do cliente? O `tributos-br` sugere o `cClassTrib` pelo NCM (`sugerir_cclass_trib`), mas é só sugestão. Recomendação: manter obrigatório, porque escolher a classificação é responsabilidade de quem emite.
3. **`municipio`.** A Receita pede o município do fato gerador. Falta verificar se, para mercadoria, é o do emitente ou o do destinatário, antes de nomear o campo.
4. **Nomes dos campos.** `snake_case` em português, como o `tributos-br`, em vez de `camelCase` como a Receita. Proposta: manter `snake_case`.

## Pontos ainda não verificados

- O endpoint `/simples-nacional` aceita a base de cálculo pronta ou espera outros dados? O exemplo da documentação dele não foi lido em detalhe.
- O `Item.cclass_trib` foi removido do `tributos-br` num commit anterior e precisa voltar (ou o bloco `ibs_cbs` o substitui).
- Os limites de carga das calculadoras não foram medidos.

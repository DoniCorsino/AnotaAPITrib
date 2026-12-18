# API de cálculo: desenho do JSON de entrada e saída

Os exemplos de entrada e saída abaixo são chamadas reais ao `app` (`POST /v1/calcular`), feitas pelo nginx com o cabeçalho `X-API-Key` (ver [arquitetura.md](arquitetura.md#acesso-à-api)). Sem a chave, a resposta é `401` com `{"erro": "chave_ausente_ou_invalida", "mensagem": "..."}`; IP bloqueado por falhas recebe `429` com `Retry-After`.

```bash
curl -sS https://localhost/v1/calcular -H "X-API-Key: $CHAVE" -H "Content-Type: application/json" -d @nota.json
``` As seções finais descrevem o que já está implementado.

## Objetivo

Uma única chamada recebe a operação, calcula os tributos atuais com o `app/tributos` (IPI, ICMS, FCP, DIFAL, ST, PIS/COFINS) e depois calcula IBS/CBS na calculadora oficial da Receita, escolhida pelo regime do emitente. O resultado volta num JSON só.

A ordem importa: a base do IBS/CBS desconta ICMS, PIS, COFINS e outros valores, então os tributos atuais precisam estar prontos antes.

```
cliente -> API -> app/tributos (tributos atuais, base do IBS/CBS)
                    |
                    +-- regime real/presumido -> calculadora-rtc-regime-regular
                    +-- regime simples        -> calculadora-rtc-simples-nacional
                    |
cliente <- JSON único <-----------------------------+
```

## Entrada: `POST /v1/calcular`

Payload real, aceito pelo `app` (resposta abaixo gerada com ele):

```json
{
  "emitente": { "uf": "SP", "regime": "real", "industria": true, "cnpj": "12345678000195" },
  "destinatario": { "uf": "RJ", "contribuinte_icms": false },
  "data": "2026-10-23",
  "consumidor_final": true,
  "finalidade": "normal",
  "municipio": 3304557,
  "itens": [
    {
      "ncm": "84713012",
      "descricao": "Notebook 14 pol",
      "quantidade": "2",
      "valor": "1000",
      "frete": "50",
      "seguro": "10",
      "outras": "5",
      "desconto": "20",
      "origem": 0,
      "ibs_cbs": { "cst": "000", "cclass_trib": "000001" }
    },
    {
      "ncm": "38151210",
      "descricao": "Catalisador automotivo",
      "cest": "0100100",
      "valor": "300",
      "frete": "15",
      "origem": 1,
      "ibs_cbs": { "cst": "000", "cclass_trib": "000001" }
    }
  ]
}
```

- Os campos que já existem no `app/tributos` ficam como estão. Entram somente `municipio` (código IBGE) na nota e o bloco `ibs_cbs` em cada item, com `cst` e `cclass_trib`.
- `itens[].quantidade` é opcional, deve ser maior que zero e volta na resposta. `itens[].valor` continua sendo o valor total do item (`vProd`); a quantidade é informativa e não multiplica `valor`.
- O `regime` do emitente (`real`, `presumido` ou `simples`) decide qual calculadora da Receita é chamada.
- O `numero` do item e o `id` da operação, que a Receita exige, são gerados pela API: a posição do item (começando em 1) e um UUID.
- A partir de 2027 a Receita exige `aliquotasNominais` em cada item e proíbe antes disso. Em 2027 a API preenche CBS 10,4, IBS estadual 0,05 e IBS municipal 0,05 quando o cliente não informa (LC 214, arts. 344 e 347; Resolução do Senado 61/2026). De 2028 em diante, e em compra governamental, o cliente informa (SVC-104).

## Saída

Resposta real do `app` para a entrada acima (HTTP 200, dois itens):

```json
{
  "itens": [
    {
      "ncm": "84713012",
      "quantidade": "2",
      "valor_operacao": "1045.00",
      "valor_total": "1201.75",
      "tributos": {
        "IPI": {
          "base": "1045.00",
          "aliquota": "15",
          "valor": "156.75",
          "cst": "50",
          "fundamento": "TIPI (Decreto 11.158/2022), NCM 84713012",
          "extras": {}
        },
        "ICMS": {
          "base": "1201.75",
          "aliquota": "12",
          "valor": "144.21",
          "cst": "00",
          "fundamento": "Res. Senado 22/1989",
          "extras": {}
        },
        "DIFAL": {
          "base": "1201.75",
          "aliquota": "20",
          "valor": "96.14",
          "cst": null,
          "fundamento": "EC 87/2015, LC 190/2022; base única em RJ (Consulta SEFAZ-RJ 69/2024); alíquota modal de RJ (Lei RJ 10.253/2023 (art. 14 da Lei 2.657/1996); FECP: LC 210/2023)",
          "extras": {
            "aliquota_interestadual": "12",
            "aliquota_diferenca": "8",
            "valor_icms_origem": "144.21",
            "metodo": "unica"
          }
        },
        "FCP_DIFAL": {
          "base": "1201.75",
          "aliquota": "2",
          "valor": "24.04",
          "cst": null,
          "fundamento": "FCP de RJ",
          "extras": {}
        },
        "PIS": {
          "base": "900.79",
          "aliquota": "1.65",
          "valor": "14.86",
          "cst": "01",
          "fundamento": "não cumulativo (Leis 10.637/2002 e 10.833/2003); base sem o ICMS (STF, Tema 69)",
          "extras": {}
        },
        "COFINS": {
          "base": "900.79",
          "aliquota": "7.6",
          "valor": "68.46",
          "cst": "01",
          "fundamento": "não cumulativo (Leis 10.637/2002 e 10.833/2003); base sem o ICMS (STF, Tema 69)",
          "extras": {}
        }
      },
      "avisos": [],
      "cclass_trib_sugeridos": [],
      "numero": 1,
      "ibs_cbs": {
        "estado": "CALCULADO",
        "erros": [],
        "oficial": {
          "IBSCBS": {
            "CST": "000",
            "cClassTrib": "000001",
            "gIBSCBS": {
              "vBC": "697.29",
              "gIBSUF": {
                "pIBSUF": "0.10",
                "vIBSUF": "0.70"
              },
              "gIBSMun": {
                "pIBSMun": "0.00",
                "vIBSMun": "0.00"
              },
              "vIBS": "0.70",
              "gCBS": {
                "pCBS": "0.90",
                "vCBS": "6.28"
              }
            },
            "memoriaCalculo": {
              "cbs": "Operação de consumo com enquadramento legal em LC 214/2025, tributada conforme Tributação integral. A base de cálculo utilizada é de R$ 697,29, com alíquota de 0,90%.",
              "ibsUF": "Operação de consumo com enquadramento legal em LC 214/2025, tributada conforme Tributação integral. A base de cálculo utilizada é de R$ 697,29, com alíquota de 0,10%.",
              "ibsMun": "Operação de consumo com enquadramento legal em LC 214/2025, tributada conforme Tributação integral. A base de cálculo utilizada é de R$ 697,29, com alíquota de 0,00%."
            }
          }
        },
        "base_calculo": "697.29",
        "cbs": {
          "aliquota": "0.90",
          "valor": "6.28"
        },
        "ibs_uf": {
          "aliquota": "0.10",
          "valor": "0.70"
        },
        "ibs_mun": {
          "aliquota": "0.00",
          "valor": "0.00"
        },
        "ibs": {
          "valor": "0.70"
        }
      }
    },
    {
      "ncm": "38151210",
      "valor_operacao": "315.00",
      "valor_total": "335.48",
      "tributos": {
        "IPI": {
          "base": "315.00",
          "aliquota": "6.5",
          "valor": "20.48",
          "cst": "50",
          "fundamento": "TIPI (Decreto 11.158/2022), NCM 38151210",
          "extras": {}
        },
        "ICMS": {
          "base": "335.48",
          "aliquota": "4",
          "valor": "13.42",
          "cst": "00",
          "fundamento": "Res. Senado 13/2012 (mercadoria importada, origem 1)",
          "extras": {}
        },
        "DIFAL": {
          "base": "335.48",
          "aliquota": "20",
          "valor": "53.68",
          "cst": null,
          "fundamento": "EC 87/2015, LC 190/2022; base única em RJ (Consulta SEFAZ-RJ 69/2024); alíquota modal de RJ (Lei RJ 10.253/2023 (art. 14 da Lei 2.657/1996); FECP: LC 210/2023)",
          "extras": {
            "aliquota_interestadual": "4",
            "aliquota_diferenca": "16",
            "valor_icms_origem": "13.42",
            "metodo": "unica"
          }
        },
        "FCP_DIFAL": {
          "base": "335.48",
          "aliquota": "2",
          "valor": "6.71",
          "cst": null,
          "fundamento": "FCP de RJ",
          "extras": {}
        },
        "PIS": {
          "base": "301.58",
          "aliquota": "1.65",
          "valor": "4.98",
          "cst": "01",
          "fundamento": "não cumulativo (Leis 10.637/2002 e 10.833/2003); base sem o ICMS (STF, Tema 69)",
          "extras": {}
        },
        "COFINS": {
          "base": "301.58",
          "aliquota": "7.6",
          "valor": "22.92",
          "cst": "01",
          "fundamento": "não cumulativo (Leis 10.637/2002 e 10.833/2003); base sem o ICMS (STF, Tema 69)",
          "extras": {}
        }
      },
      "avisos": [],
      "cclass_trib_sugeridos": [],
      "numero": 2,
      "ibs_cbs": {
        "estado": "CALCULADO",
        "erros": [],
        "oficial": {
          "IBSCBS": {
            "CST": "000",
            "cClassTrib": "000001",
            "gIBSCBS": {
              "vBC": "213.29",
              "gIBSUF": {
                "pIBSUF": "0.10",
                "vIBSUF": "0.21"
              },
              "gIBSMun": {
                "pIBSMun": "0.00",
                "vIBSMun": "0.00"
              },
              "vIBS": "0.21",
              "gCBS": {
                "pCBS": "0.90",
                "vCBS": "1.92"
              }
            },
            "memoriaCalculo": {
              "cbs": "Operação de consumo com enquadramento legal em LC 214/2025, tributada conforme Tributação integral. A base de cálculo utilizada é de R$ 213,29, com alíquota de 0,90%.",
              "ibsUF": "Operação de consumo com enquadramento legal em LC 214/2025, tributada conforme Tributação integral. A base de cálculo utilizada é de R$ 213,29, com alíquota de 0,10%.",
              "ibsMun": "Operação de consumo com enquadramento legal em LC 214/2025, tributada conforme Tributação integral. A base de cálculo utilizada é de R$ 213,29, com alíquota de 0,00%."
            }
          }
        },
        "base_calculo": "213.29",
        "cbs": {
          "aliquota": "0.90",
          "valor": "1.92"
        },
        "ibs_uf": {
          "aliquota": "0.10",
          "valor": "0.21"
        },
        "ibs_mun": {
          "aliquota": "0.00",
          "valor": "0.00"
        },
        "ibs": {
          "valor": "0.21"
        }
      }
    }
  ],
  "finalidade": "normal",
  "totais": {
    "IPI": "177.23",
    "ICMS": "157.63",
    "DIFAL": "149.82",
    "FCP_DIFAL": "30.75",
    "PIS": "19.84",
    "COFINS": "91.38",
    "CBS": "8.20",
    "IBS": "0.91"
  },
  "valor_nota": "1537.23",
  "calculadora_ibs_cbs": "regime-regular",
  "estado_ibs_cbs": "COMPLETO"
}
```

## Regras do desenho

- **Sucesso parcial.** Se o IBS/CBS de um item falhar, os tributos atuais voltam normalmente. O item traz `ibs_cbs.estado` igual a `INCONSISTENCIA_ENTRADA` e a lista `erros` com o código devolvido pela Receita (por exemplo `REG-011`). Para isso a API usa a variante `/observabilidade` da calculadora, que não aborta a nota inteira no primeiro erro.
- **`estado`** copia os valores da Receita: `CALCULADO`, `CALCULO_SIMULADO`, `INCONSISTENCIA_ENTRADA`, `NAO_IMPLEMENTADO` ou `FALHA_TECNICA`. Não há regra fixa por ano: o `estado` vem da Receita. Nos testes, 2026 voltou `CALCULADO` e 2027 voltou `CALCULO_SIMULADO`. O cliente deve tratar os dois como cálculo feito.
- **`oficial`** guarda a resposta da Receita sem alteração. Os campos resumidos (`cbs`, `ibs_uf`, `ibs_mun`) são atalhos. Assim nenhum dado se perde e o código de tradução fica pequeno.
- **`base_calculo`** aparece na resposta para o cliente poder conferir a conta.
- **Versionamento** pelo caminho (`/v1`).
- **Entrada inválida** (UF inexistente, JSON malformado) devolve HTTP 422 com `{"erro": "..."}`, como a API já faz hoje.

## Decisões em aberto

1. **Alíquotas nominais a partir de 2028.** 2027 está resolvido (a API preenche). Falta o Senado fixar a referência da CBS e do IBS de cada ano seguinte.
2. **`cst` e `cclass_trib` por item.** Obrigatórios do cliente? O `app/tributos` sugere o `cClassTrib` pelo NCM (`sugerir_cclass_trib`), mas é só sugestão. Recomendação: manter obrigatório, porque escolher a classificação é responsabilidade de quem emite.
3. **`municipio`.** A Receita pede o município do fato gerador. O `app` usa a UF do destinatário (o IBS é do destino, LC 214) e o `municipio` informado na nota. Essa leitura da lei ainda não foi confirmada na documentação da calculadora.
4. **Nomes dos campos.** `snake_case` em português, como o `app/tributos`, em vez de `camelCase` como a Receita. Proposta: manter `snake_case`.

## Pontos ainda não verificados

- O endpoint `/simples-nacional` aceita a base de cálculo pronta ou espera outros dados? O exemplo da documentação dele não foi lido em detalhe.
- O `Item.cclass_trib` foi removido do `app/tributos` num commit anterior e precisa voltar (ou o bloco `ibs_cbs` o substitui).
- Os limites de carga das calculadoras não foram medidos.

## Implementado em `app/`

O código de `app/` é organizado por tributo. `api/` tem as rotas HTTP (`calculo.py`, `auditoria.py`, `danfse.py`, `saude.py`), a tradução de erros e `resposta.py`, que monta o JSON de saída. `calculo/` tem a ordem do cálculo (`calculo.py`), o preparo da nota (`nota.py`) e a chamada aos tributos locais (`tributos_locais.py`). `tributos/` tem um módulo por tributo (`icms/`, `difal/`, `st/`, `ipi/`, `pis_cofins/`, `ibs_cbs/`), cada um com a conta, as tabelas e os CSVs. `tributos/ibs_cbs/` tem `regime.py`, `roteamento.py` (escolhe a calculadora), `receita.py` (chama a Receita) e `payloads.py` (formato de cada calculadora). `comum/` tem o que mais de um tributo usa (tipos, erros, município, HTTP, alíquotas de UF). `main.py` só monta o app. Ver [mapa-do-codigo.md](mapa-do-codigo.md).

Campos do bloco `ibs_cbs` de cada item, conforme o regime:

- **Regime regular:** `cst`, `cclass_trib` e, a partir de 2027, `aliquotas_nominais` (opcional em 2027; `cbs`, `ibs_estadual`, `ibs_municipal`). A base de cálculo vai como `gComponentesBC` e a calculadora aplica a vigência de cada componente.
- **Simples Nacional:** `cclass_trib`, `c_ativ_sn`, `p_ibs_sn` e `p_cbs_sn`. A base é produtos + frete + seguro + outras − desconto, sem subtrair ICMS, PIS e COFINS. O emitente pode informar `crt` (padrão `1`) e, para CRT 3 que optou pelo Simples, `tp_regime_ibs_cbs` (`2`); só é enviado quando informado. Sem ele, CRT 3 volta VSN-019 da Receita. MEI (CRT 4) também volta VSN-019.

Limitação observada: a calculadora do Simples só aceita NF-e a partir de 2027 (VSN-015, tpDoc não suportado). Para nota anterior, a API a chama com a data `2027-01-01` e cada item traz `ibs_cbs.data_calculo` com a data usada. A nota mantém a data real. O valor de 2026 é informativo, sem recolhimento: o contribuinte continua pagando o DAS. No Simples o IBS vem como valor único em `ibs {aliquota, valor}`, sem divisão estadual e municipal.

## Compra governamental e campos extras do IBS/CBS

- **Entrada**, na nota: `compra_governamental: {"tp_ente_gov": 1 a 4, "tp_oper_gov": 1 a 5}` (`tp_oper_gov` é opcional e só vale no regime regular). Vai como `gCompraGov` no regime regular e como `tpEnteGov` no Simples. Valor inválido volta SVC-109 no item.
- **Saída do regime regular**, no `ibs_cbs` do item, só quando a Receita devolve: `diferimento` (`percentual`, `valor`) dentro de `cbs`, `ibs_uf` e `ibs_mun`; `tributacao_regular`, `compra_governamental`, `monofasico`, `credito_presumido`, `estorno_credito`, `ajuste_competencia` e `transferencia_credito`. O texto original continua em `oficial`.
- **Saída do Simples:** `pendente_suspenso` (`cbs`, `ibs`). No CRT 3 que optou pelo Simples, `cbs.valor` e `ibs.valor` saem `0.00` porque o imposto fica pendente ou suspenso; o valor está aqui.

## MEI e finalidade da nota

- **MEI:** `emitente.regime = "mei"` (CRT 4). Recolhe tudo no DAS como o Simples: ICMS CSOSN 102, IPI CST 99, PIS/COFINS CST 49, sem DIFAL. O IBS/CBS volta `NAO_APLICAVEL` (a Receita recusa o MEI com VSN-019) e `calculadora_ibs_cbs` fica `null`.
- **`finalidade`** (nota, padrão `normal`): `normal`, `complementar`, `ajuste`, `devolucao`, `credito` ou `debito`. Outro valor volta 422 com ENT-012.
  - `devolucao`, `complementar` e `ajuste`: calcula como nota normal e traz em `itens[].avisos` um aviso de tributo `NOTA` para conferir contra a nota de origem. A API não recebe a nota original, então não copia os valores dela.
  - `credito` e `debito`: sem ICMS, IPI, PIS e COFINS (`tributos` vazio). Só o IBS/CBS é calculado.
- A Receita não recebe a finalidade: as calculadoras ignoram `finNFe`.

## Consulta de NCM (interna, sem rota pública)

`app/calculo/ncm.py` (`consultar(ncm, data)`) junta fontes para uso interno. Não há mais `GET /v1/ncm/{ncm}`:
- **Tabelas locais (`app/tributos/ibs_cbs`):** `cclass_trib_sugeridos`, os cClassTrib dos anexos da LC 214 que listam o NCM (vazio se o NCM não consta em nenhum anexo).
- **Calculadora da Receita** (`/dados-abertos/ncm`): `classificacao` (capítulo, posição, subposição, item, subitem) e `imposto_seletivo` (`sujeito`, `ad_valorem`, `ad_rem`, `unidade`). A API não devolve as alíquotas do IS, só se elas existem.

Se uma das duas fontes falhar, a resposta traz um aviso em `avisos` e continua com a outra. NCM com formato inválido volta 422 (SVC-116).

## Auditoria de NF-e

`POST /v1/auditar` recebe o XML de uma NF-e (`Content-Type: application/xml`) e devolve o relatório de `app/auditoria`: confere as contas da nota, recalcula os tributos pela legislação e compara com o que veio no XML.

- **Parâmetro `regime`** (`real` ou `presumido`): só vale quando o CRT é 3 e o PIS da nota não revela o regime.
- **Resposta:** `{chave, ok, achados[]}`. Cada achado tem `tipo` (`conta`, `regra` ou `aviso`), `item`, `campo`, `nota` (o que veio), `esperado` e `detalhe`. `ok` é `false` se houver achado de `conta` ou de `regra`.
- **Devolução, complementar, ajuste e nota de entrada:** só as contas são conferidas, com um aviso.
- **IBS/CBS no XML** (NT 2025.002 v1.53), como achados do tipo `conta` (o XML contra ele mesmo): `vIBSUF`, `vIBSMun` e `vCBS` = base × alíquota (a efetiva, se houver `gRed`) − diferimento − devolução (UB35-10, UB54-10, UB67-10); `pAliqEfet` = alíquota × (1 − redução) (UB28-10, UB66-10); `vIBS` = `vIBSUF` + `vIBSMun` (UB54a-10); `vItem` (VB01-10; de 2027 soma `vIBS`, `vCBS` e `vIS`); os totais do grupo W03 (`IBSCBSTot` e `ISTot`) como soma dos itens; e `vNFTot` como soma dos `vItem` (W60-10).
- **Avisos do IBS/CBS:** a base `vBC` fora de valor da operação − ICMS − PIS − COFINS − FCP − DIFAL + IS (UB16-10, que a NT ainda marca como implementação futura) e o `cClassTrib` diferente dos sugeridos para um NCM dos anexos da LC 214.
- **O que não é conferido:** o valor do IBS/CBS contra a calculadora da Receita. A auditoria só confere a aritmética que a SEFAZ confere na autorização.
- **ICMS monofásico** (`ICMS02`, `ICMS15`, `ICMS61`): `vICMSMono` = `qBCMono` × `adRemICMS` e `vICMSMonoRet` = `qBCMonoRet` × `adRemICMSRet`. O `ICMS53` (diferido) não é conferido.
- **Erros:** XML que não é NF-e volta 422; `mod` diferente de 55 volta SVC-114 (a NFC-e não é auditada); corpo acima de 5 MB (`MAX_XML_BYTES`) volta 413 com SVC-115.

## Valor da nota a partir de 2027

Regra da NT 2025.002 v1.53 (VB01-10 e W60-10): em 2025 e 2026 o `vItem` não soma IBS, CBS e IS; de 2027 em diante soma, e o `vNFTot` é a soma dos `vItem`. A NT marca essas regras como "implementação futura", sem data, e a NT 2026.008 v1.00 diz o contrário (IBS e CBS dentro do `vProd`); seguimos a 2025.002 v1.53.

- **Regime regular, data a partir de 2027, todos os itens calculados:** `valor_nota` e `itens[].valor_total` somam CBS, IBS e IS, e `valor_nota_inclui_ibs_cbs` é `true`.
- **Em qualquer outro caso** (2026, Simples, MEI, ou algum item sem cálculo) os valores ficam como vêm do `app/tributos` e o campo é `false`. No Simples o IBS/CBS fica em `gTribSN`, que a regra não soma: o `valor_nota` não inclui IBS/CBS, mesmo com o IBS/CBS calculado em 2026.

## IBS/CBS na base do ICMS (a partir de 2027)

No regime regular, com data a partir de 2027, o IBS, a CBS e o IS entram na base do ICMS, do FCP, da ST (antes da MVA) e do DIFAL, só nas UFs ligadas em `app/tributos/icms/dados/base_ibs_cbs.csv` (hoje, só SP). ICMS próprio e FCP seguem a UF do emitente; ST e DIFAL, a do destinatário. Simples, MEI, exportação e notas de crédito ou débito não mudam.

- **Entrada:** `emitente.icms_inclui_ibs_cbs: false` desliga a regra na nota (decisão judicial, devolução de venda de 2026). O padrão é `true`.
- **Saída:** `itens[].tributos.<nome>.extras.ibs_cbs_na_base` traz o valor somado à base. `estado_icms_ibs_cbs` é `COMPLETO` ou `INCOMPLETO` e só aparece quando a regra vale.
- **`INCOMPLETO`:** a Receita não devolveu o IBS/CBS (fora do ar, item recusado ou a conta não fechou). O ICMS vem sem a inclusão e **a nota não deve ser emitida**.
- **Chamadas à Receita:** pelo menos duas quando a regra vale, no máximo quatro. Diferença de R$ 0,01 por arredondamento é aceita.
- **Auditoria:** soma à base o `vIBS`, `vCBS` e `vIS` do próprio XML. Ela não sabe se a empresa desligou a regra.
- **A confirmar com o contador:** a forma de resolver a dependência entre as duas bases, a ST e o DIFAL.

## Grupo W03 (totais do IBS/CBS/IS)

No regime regular, com todos os itens calculados, a resposta traz `w03` com as tags do XML, prontas para o total da NF-e: `IBSCBSTot` (`vBCIBSCBS`, `gIBS` com `gIBSUF`, `gIBSMun`, `vIBS`, e `gCBS`, cada um com `vDif`, `vDevTrib` e o valor), `ISTot.vIS` (só quando algum item tem IS) e `vNFTot` (só quando `valor_nota_inclui_ibs_cbs` é `true`). `vCredPres` e `vCredPresCondSus` saem `0.00`: crédito presumido não é calculado. No Simples e no MEI o campo não vem.

## ICMS monofásico de combustíveis

No `app/tributos`, `itens[].icms_monofasico` (`quantidade`, `ad_rem`, `cst`) troca o ICMS ad valorem pelo ad rem (LC 192/2022, Conv. ICMS 199/2022):
- `cst` `02` (padrão): `ICMS_MONO` = `quantidade` × `ad_rem` (R$ por unidade, ex.: litro). O `ICMS` do item sai zerado com CST 02.
- `cst` `61` (cobrado anteriormente): nada a recolher; o valor aparece em `ICMS.extras.valor_retido_anteriormente`.
- **Combustíveis no PIS/COFINS (até 2026):** NCM de gasolina, diesel, GLP, GN liquefeito e etanol, sem `pis_cofins` declarado, sai com a tributação geral e um aviso em `extras.conferir`: o PIS/COFINS desses produtos é monofásico, concentrado no produtor ou importador (Lei 9.718/1998, arts. 4º e 5º; Decreto 5.059/2004, cujas alíquotas mudam por decreto). Na revenda, informe `pis_cofins: "monofasico"` (CST 04) e confirme o CST com o contador: as fontes oficiais que li não fecham se é 04 ou 06.
- A `ad_rem` é informada pelo cliente: **a API não consulta a tabela do Confaz**, que muda por ato. O item traz um aviso. Os CST 15 e 53 não são calculados (ENT-016). Sem destaque no Simples (CSOSN 400).
- O `vICMSMono` entra nos componentes da base do IBS/CBS e `ICMS_MONO` aparece em `totais` e `bases`. O PIS/COFINS segue a regra de sempre; não há tratamento específico para combustíveis.

## IPI e substituição tributária

- **IPI:** só é calculado com `emitente.industria: true` (indústria, equiparado ou importador). A alíquota vem da TIPI pelo NCM, ou de `itens[].aliquota_ipi`. Sem a flag, o IPI não aparece na resposta. No Simples e no MEI o IPI não é destacado, e a partir de 2027 ele é zerado.
- **ST:** é calculada em venda para contribuinte que vai revender (`destinatario.contribuinte_icms: true` e `consumidor_final: false`), com MVA da tabela da UF de destino para o CEST e o NCM, ou com `itens[].mva`. Na operação interestadual exige acordo de ST entre as UFs.
- **cBenef:** a tabela oficial é por dispositivo legal, não por NCM, então a API não adivinha o código de um benefício qualquer. Saindo de SP, já voltam com `ICMS.extras.cbenef`: venda para a ZFM (`SP010840`), `conv100_97_cl1` (`SP020090`, Anexo II art. 9), `conv100_97_cl2` (`SP020100`, art. 10) e `conv52_91_anexo_i` e `_ii` (`SP020120`, art. 12). Esses pares foram conferidos no RICMS-SP; `conv100_97_cl3a` ficou sem código por não ter artigo conferido. Nos demais casos, informe `itens[].beneficio.cbenef` (volta em `ICMS.extras.cbenef`) e consulte os códigos com `GET /v1/cbenef?uf=SP&cst=40&busca=texto` (filtros `cst`, `simples`, `busca` e `ncm`; com `ncm` cada código traz `relevancia` e a lista vem ordenada: `ncm` quando o texto da tabela cita o NCM ou a posição, depois `especifico`, e por último `generico`, os SP099xxx que servem a qualquer produto. A tabela quase não cita NCM, então a maioria vem como `especifico`; só a tabela de SP está carregada, outra UF volta 422). Com benefício aplicado em CST 20, 30, 40, 51, 70 ou 90 e sem `cbenef`, `ICMS.extras.conferir` avisa que a SEFAZ pode rejeitar a nota. Fonte: Tabela cBenef SP v20260901 (portal.fazenda.sp.gov.br), em `app/tributos/icms/dados/cbenef.csv`.
- **ZFM e SUFRAMA:** a API não recebe a inscrição SUFRAMA. Com `destinatario.zfm: true` em venda interestadual, `ICMS.extras.conferir` lembra de informá-la na tag `ISUF` do XML; sem ela a SEFAZ rejeita a isenção.
- **Motivo da desoneração:** com `valor_desonerado` (CST 20, 30, 40 e 41), `ICMS.extras.motivo_desoneracao` traz o `motDesICMS`: `7` (SUFRAMA) na venda para a ZFM e `9` (outros) nos demais casos, porque o benefício informado não diz o motivo.
- **Por que o CST/CSOSN mudou:** a API não recebe CST; ela o deriva. Com benefício aplicado, `ICMS.extras.cst_motivo` explica a escolha (isenção vira 40, não tributada 41, redução 20, diferimento 51; a ST calculada leva 40/41 a 30, 20 a 70 e 00 a 10; no Simples, isenção ou não tributada vira CSOSN 400 em vez de 102). `ICMS.extras.exige_cbenef: true` aparece quando o CST final é 20, 30, 40, 51, 70 ou 90 com benefício: sem `cbenef`, SP rejeita (cStat 930). **CST 30** (isenta com cobrança de ST) só sai quando a ST é calculada: use `beneficio.tratamento: "isencao"` junto com `mva` (ou `cest` com MVA na tabela) em venda a contribuinte que revende; sem ST a resposta é CST 40.
- **ST cobrada anteriormente (`itens[].st_anterior: true`):** o substituído revende a mercadoria sem ICMS próprio nem ST: CST 60 no regime normal e CSOSN 500 no Simples e no MEI. O ICMS sai zerado, o aviso lembra de informar na nota os valores retidos (`vBCSTRet`, `pST`, `vICMSSubstituto` e `vICMSSTRet`), e a combinação com `mva` ou `icms_monofasico` volta 422 (ENT-017). A auditoria reconhece `ICMS60` e `ICMSSN500`.
- **ST não calculada:** quando há `cest` e a API não consegue aplicar a ST (sem MVA na tabela, sem `mva` informada ou sem acordo entre as UFs), o ICMS do item traz um aviso em `extras.conferir`. Sem `cest`, o aviso aparece se o NCM consta no Conv. ICMS 142/2018.

## Totais de base

O topo da resposta traz o que o emissor precisa para o total da NF-e:

- **`bases`:** soma da base de cada tributo calculado (`ICMS` = vBC, `ICMS_ST` = vBCST, `FCP`, `DIFAL`, `PIS`, `COFINS`, `IPI`), mais `IBS_CBS` (base do IBS/CBS, `null` se algum item não foi calculado). Em nota de crédito ou débito o objeto vem vazio.
- **`componentes`:** `produtos` (vProd), `frete`, `seguro`, `outras`, `desconto` e `icms_desonerado` (vICMSDeson, soma do `valor_desonerado` do ICMS).

## Imposto Seletivo

A calculadora da Receita calcula o IS a partir de 2027 (em 2026 não há classificação de IS). Um NCM sujeito ao IS sem o grupo volta REG-013.

- **Entrada, regime regular**, em `ibs_cbs` do item: `imposto_seletivo: {cst, cclass_trib, base_calculo, quantidade, unidade, imposto_informado}`. `cst` e `cclass_trib` são obrigatórios (SVC-110 e SVC-111); sem `base_calculo` vale o `valor_operacao` do `app/tributos`. As alíquotas vão em `aliquotas_nominais.imposto_seletivo: {ad_valorem, ad_rem}`.
- **Base do IS.** Sem `base_calculo`, vale o `valor_operacao` menos ICMS, PIS e COFINS do `app/tributos` (LC 214/2025, arts. 415 e 417 e art. 12, § 2º). O IPI não está no `valor_operacao`. Informar `base_calculo` substitui esse padrão.
- **Base do IBS/CBS com IS.** É a base do IS mais o IS (o IS não está entre as exclusões do art. 12, § 2º). A API envia o IS no lugar dos componentes da base, e o item traz um aviso.
- **Saída:** `itens[].ibs_cbs.imposto_seletivo` (`base_calculo`, `aliquota_ad_valorem`, `aliquota_ad_rem`, `valor`) e `totais.IS`, que só existe quando algum item tem IS e vira `null` se algum item não foi calculado.
- **Simples:** `imposto_seletivo.valor` é o IS já calculado, repassado como `valorImpostoSeletivo`. A base do Simples não inclui o IS.

## ICMS previsto e transição do ICMS

- **`icms_previsto`** (nota, `true`): cada item traz `icms_previsto`, o ICMS próprio que o fornecimento futuro terá (`"0.00"` se não houver). Serve à nota de débito tipo 06 (`finalidade: "debito"`) e à nota com `tpOperGov` 4, e a API o liga sozinha quando `compra_governamental.tp_oper_gov` é 4. Em `credito` e `debito` os `tributos` seguem vazios; o valor sai só em `icms_previsto`.
- **Transição (EC 132/2023, ADCT art. 128):** o ICMS usa 9/10, 8/10, 7/10 e 6/10 das alíquotas fixadas na legislação em 2029, 2030, 2031 e 2032 (art. 128, conferido no texto da EC 132 publicado pelo Senado), e não existe mais a partir de 2033 (art. 129; CST 41, ou 400 no Simples). A redução vale para a alíquota interna (própria, do destino no DIFAL e da ST). A interestadual (4%, 7% ou 12%) fica cheia, porque o art. 128 trata das alíquotas fixadas nas legislações estaduais e a interestadual é do Senado; interpretação não confirmada. O ICMS traz `aliquota_cheia`, `fator_transicao` e um aviso em `conferir`. **Não aplicado:** a redução dos benefícios fiscais e o FCP, que seguem como antes. Confirme os percentuais e a alíquota fixada pela UF na fonte oficial.

## Códigos e estados do IBS/CBS no item

`ibs_cbs.estado`: `CALCULADO`, `CALCULO_SIMULADO`, `INCONSISTENCIA_ENTRADA`, `NAO_APLICAVEL`, `NAO_IMPLEMENTADO` ou `FALHA_TECNICA`.

- `NAO_APLICAVEL`: data do fato gerador anterior a 2026, ou MEI. O `app` responde sem chamar a Receita. No Simples, nota de 2026 é calculada (ver `data_calculo`).
- `totais.CBS` e `totais.IBS` são `null` quando algum item não foi calculado. Nunca `"0"`, que pareceria um cálculo de valor zero.

Erros do próprio `app` (a Receita traz os seus, como `REG-011` e `VSN-019`):

| Código | Campo |
|---|---|
| SVC-100 | nota sem itens |
| SVC-101 | `municipio` |
| SVC-102 | `ibs_cbs.cst` |
| SVC-103 | `ibs_cbs.cclass_trib` |
| SVC-104 | `ibs_cbs.aliquotas_nominais` (e seus subcampos) |
| SVC-105 | `ibs_cbs.c_ativ_sn` |
| SVC-106 | `ibs_cbs.p_ibs_sn` |
| SVC-107 | `ibs_cbs.p_cbs_sn` |
| SVC-002 | calculadora da Receita indisponível |
| SVC-003 | calculadora da Receita respondeu 5xx |

Cada erro traz `pointer` com o caminho do campo (`#/itens/0/ibs_cbs/cst`).

O `municipio` precisa pertencer à UF do destinatário. A Receita recusa com `REG-018` ("Município não pertencente à UF") se não pertencer.

## Campos novos no resultado dos tributos locais

- `itens[].avisos`: lista `{tributo, aviso}` com tudo o que o emissor deve conferir, sem abrir cada tributo. Sempre presente, vazia quando não há aviso; repete o `extras.conferir` de cada tributo. O `extras.conferir` continua onde estava.
- `DIFAL.extras.aliquota_diferenca`: alíquota interna do destino menos a interestadual. A `aliquota` do DIFAL continua sendo a interna do destino.
- `itens[].valor_operacao`: valor do produto + frete + seguro + outras − desconto.


## Exportação

Destinatário com `uf: "EX"` é exportação (vale só como destino; emitente `EX` é recusado).

- **app/tributos:** ICMS sem incidência (CST 41; CSOSN 400 no Simples), sem DIFAL, FCP nem ST; PIS/COFINS CST 08 (49 no Simples); IPI imune, CST 54. O valor da nota é só a operação.
- **app:** sem `ibs_cbs` no item, assume `cst` 410 e `cclass_trib` 410004 (Exportações de bens e serviços) e avisa. Outro código (por exemplo 410013, combustíveis) deve ser informado no item.
- **Receita:** a calculadora aceita a UF e o município do emitente numa exportação; com UF `EX` ela recusa (`REG-018`). O `app` envia a UF do emitente, então `municipio` deve ser o do emitente.
- Item sem alíquota (imunidade, não incidência, exportação) volta `CALCULADO` com CBS e IBS em `0.00`: a Receita não devolve o grupo `gIBSCBS` nesses casos.

## Validações e erros de entrada

Erros de entrada voltam com HTTP 422 e `{ "erro", "code", "pointer" }`.

| Código | Quem emite | Significado |
|---|---|---|
| ENT-001 | app/tributos | UF inválida (`EX` vale só como destino) |
| ENT-002 | app/tributos | percentual fora de 0 a 100 |
| ENT-003 | app/tributos | `pis_cofins` inválido |
| ENT-004 | app/tributos | NCM sem 8 dígitos |
| ENT-005 | app/tributos | origem fora de 0 a 8 |
| ENT-006 | app/tributos | valor negativo |
| ENT-007 | app/tributos | desconto maior que o valor do item |
| ENT-008 | app/tributos | nota sem itens |
| ENT-009 | app/tributos | emitente no exterior |
| ENT-010 | app/tributos | `metodo_difal` inválido |
| ENT-012 | app/tributos | `finalidade` inválida |
| ENT-016 | app/tributos | `icms_monofasico` inválido (CST fora de 02 e 61, ou valor negativo) |
| ENT-017 | app/tributos | `st_anterior` combinado com `mva` ou `icms_monofasico` |
| SVC-108 | service | município não pertence à UF (regime regular: UF do destinatário; exportação: UF do emitente) |
| SVC-005 | service | `gerador-danfse` fora do ar (HTTP 503) |
| SVC-109 | service | `compra_governamental` inválida |
| SVC-110 | service | `ibs_cbs.imposto_seletivo.cst` ausente |
| SVC-111 | service | `ibs_cbs.imposto_seletivo.cclass_trib` ausente |
| SVC-114 | service | XML da auditoria com `mod` diferente de 55 |
| SVC-115 | service | XML acima de `MAX_XML_BYTES` (HTTP 413) |
| SVC-116 | service | NCM da consulta sem 8 dígitos |
| SVC-117 | service | `emitente` ou `destinatario` ausente ou fora de objeto; `itens` fora de lista; item fora de objeto |

O município x UF é validado pelos dois primeiros dígitos do código IBGE, antes de chamar o `app/tributos` ou a Receita. O Simples não usa o município e não é validado.

## Topo da resposta

- `estado_ibs_cbs`: `COMPLETO` (todos os itens calculados), `PARCIAL`, `NAO_CALCULADO` ou `NAO_APLICAVEL` (data anterior a 2026).
- `calculadora_ibs_cbs`: qual calculadora da Receita foi usada.
- Valores em dinheiro saem sempre com duas casas (`"0.00"`, nunca `"0"`).

## Ainda sem fonte oficial confirmada

- Método de DIFAL de AP, BA, MA, MS e SP (`difal_conferido = nao` no `ufs.csv`): a nota sai com aviso.
- Alíquota interna de ICMS de cesta básica por UF (arroz em MG, por exemplo): o motor usa a modal e avisa.

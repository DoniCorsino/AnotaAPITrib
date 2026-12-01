# AnotaAPITrib

**Versão atual: 0.4.0**

API de cálculo tributário para NF-e. Uma chamada devolve os tributos atuais (ICMS, DIFAL, ST, IPI, PIS/COFINS, IS) e o IBS/CBS da reforma tributária, calculado nas calculadoras oficiais da Receita.

## O que esta API atende

Esta API ajuda a calcular tributos de produtos, conferir notas fiscais e gerar o PDF auxiliar de uma NFS-e.

- **Cálculo de tributos de produtos em NF-e modelo 55:** calcula ICMS, DIFAL, substituição tributária (ST), FCP, IPI, PIS e COFINS, conforme os dados informados e as regras disponíveis. O IPI depende de o emitente ser informado como indústria ou equiparado.
- **IBS e CBS da reforma tributária:** para empresas no regime regular (lucro real ou presumido), a API encaminha os dados para a calculadora da Receita. Para o Simples Nacional, usa a calculadora correspondente, atualmente a partir de 2027. O MEI não tem cálculo de IBS/CBS nesta API.
- **Notas de 2026 e 2027:** para o regime regular, a API aceita os campos de IBS/CBS de 2026 e o formato de 2027. Em 2027, é necessário informar as alíquotas nominais de CBS, IBS estadual e IBS municipal em cada item; a API não busca essas alíquotas automaticamente.
- **Imposto Seletivo:** aceita os dados necessários para calcular o IS quando aplicável à operação e ao produto.
- **Casos específicos de operação:** contempla exportações, compra governamental, notas de crédito e débito, ICMS monofásico de combustíveis, mercadoria com ICMS-ST já cobrado e transição do ICMS prevista para 2029 a 2033.
- **Conferência de NF-e:** recebe o XML de uma NF-e modelo 55, recalcula tributos e aponta diferenças encontradas. Para IBS/CBS, confere a aritmética dos campos e totais da nota; não compara os valores com um novo cálculo da calculadora da Receita.
- **Geração de DANFSe:** recebe o XML da NFS-e nacional e gera o PDF correspondente. Esse recurso gera o documento auxiliar; não calcula os tributos do serviço.

### Limites importantes

- O cálculo de produtos cobre NF-e modelo 55. A API não emite a nota nem a transmite à SEFAZ.
- A quantidade do item é aceita e devolvida na resposta, mas é informativa: o campo `valor` já deve conter o valor total daquele item.
- Para IBS/CBS em 2027 no regime regular, informe as alíquotas nominais aplicáveis. A API faz o mapeamento para a calculadora, mas não escolhe os percentuais por você.
- A conferência de NF-e não audita NFC-e modelo 65.

## Versões

| Versão | O que faz |
|---|---|
| **0.4.0** (atual) | `POST /v1/auditar` (confere o XML da NF-e), `POST /v1/danfse` (PDF), base do IS corrigida, `valor_nota` com IBS/CBS/IS em 2027, `Makefile` |
| 0.3.0 | MEI, `finalidade`, `icms_previsto`, transição do ICMS (2029–2033), Imposto Seletivo, `bases` nos totais |
| 0.2.0 | `service` com IBS/CBS por regime, resposta única, docs de arquitetura e JSON |
| 0.1.0 | `tributos-br`, calculadoras da Receita e Docker Compose |

## Como funciona

```
cliente -> service -> tributos-br        (1º: tributos atuais)
                   -> regime-regular     (2º: IBS/CBS, lucro real/presumido)
                   -> simples-nacional   (2º: IBS/CBS, Simples)
```

O regime do emitente escolhe a calculadora: `real` e `presumido` vão ao `regime-regular`, `simples` ao `simples-nacional`, `mei` a nenhuma. Se a Receita falhar, os tributos atuais continuam na resposta.

## O cálculo

1. **Valor da operação** = produtos + frete + seguro + outras − desconto.
2. **Tributos atuais:** IPI, ICMS, DIFAL, ST, PIS/COFINS (sem ICMS na base, STF Tema 69).
3. **Base do IBS/CBS** = valor da operação − ICMS − FCP − DIFAL − PIS − COFINS.
4. **IBS/CBS** = base × alíquota. O IBS é do destino (`municipio`).
5. **`valor_nota`** soma CBS, IBS e IS a partir de 2027 (regime regular).

Com IS, a base do IBS/CBS é a base do IS + o IS. No Simples, a base é o valor da operação inteiro.

**Exemplo** (SP → RJ, consumidor final, lucro real, 2026):

| Passo | Resultado |
|---|---|
| Valor da operação (1000 + 50 + 10 + 5 − 20) | 1.045,00 |
| ICMS 144,21, DIFAL + FCP 120,18, PIS 14,86, COFINS 68,46 | |
| **Base do IBS/CBS** (1.045,00 − 144,21 − 120,18 − 14,86 − 68,46) | **697,29** |
| CBS 0,90% / IBS 0,10% | 6,28 / 0,70 |

## Reforma tributária

| Mudança | O que a API faz |
|---|---|
| IBS e CBS (EC 132, LC 214/2025) | Calcula nas calculadoras da Receita e devolve base, alíquota e valor |
| Base sem os tributos antigos | Desconta ICMS, PIS, COFINS, FCP e DIFAL antes de chamar a Receita |
| IBS no destino | Exige `municipio` e confere com a UF |
| Imposto Seletivo (arts. 415 e 417) | Calcula o IS e soma na base do IBS/CBS |
| PIS/COFINS e IPI zerados em 2027 | Já vêm zerados |
| ICMS: 9/10 a 6/10 em 2029–2032, extinto em 2033 (ADCT 128 e 129) | Aplica o fator e devolve `fator_transicao` |
| NT 2025.002 e NT 2026.005 | CST e `cClassTrib` por item, `valor_nota`, MEI |

| Período | Regra |
|---|---|
| 2026 | IBS/CBS em teste; `valor_nota` sem IBS/CBS/IS |
| 2027 | `aliquotas_nominais` obrigatórias; `valor_nota` soma IBS/CBS/IS |
| 2029–2032 | ICMS interno reduzido; interestadual cheia |
| 2033 | ICMS extinto |

Limites:

- `cst` e `cclass_trib` vêm do emissor.
- De 2027 em diante a Receita não publica alíquota, então `aliquotas_nominais` é obrigatória (sem elas: `INCONSISTENCIA_ENTRADA`).
- A redução dos benefícios fiscais do ICMS só gera aviso.

Fonte dos arts. 128 e 129: [Senado](https://legis.senado.leg.br/norma/37959796/publicacao/37963893) (não substitui o Diário Oficial).

## Subir

Requisito: Docker.

```bash
make up        # sobe a stack
make update    # git pull nas calculadoras da Receita e sobe de novo
make down      # derruba
```

Sem `make`: `docker compose up -d --build`. A primeira subida demora (compila as calculadoras Java).

- Swagger: <http://localhost:9000/docs>
- Saúde: `GET http://localhost:9000/saude`

| Serviço | Tecnologia | Porta | Função |
|---|---|---|---|
| `service` | Python | 9000 | API pública |
| `tributos-br` | Python | interna | ICMS, DIFAL, ST, IPI, PIS/COFINS |
| `regime-regular` | Java | interna | IBS/CBS, real e presumido |
| `simples-nacional` | Java | interna | IBS/CBS, Simples |
| `gerador-danfse` | Go | 9001 | PDF do DANFSe, fora do cálculo |

Só `service` e `gerador-danfse` abrem porta, e apenas em `127.0.0.1`. O cálculo cobre só NF-e (modelo 55).

## Endpoints

### `POST /v1/calcular`

Exemplo para **2026** (regime regular; não envia `aliquotas_nominais`):

```bash
curl -X POST http://localhost:9000/v1/calcular \
  -H "Content-Type: application/json" \
  -d '{
    "emitente": {"uf": "SP", "regime": "real"},
    "destinatario": {"uf": "RJ", "contribuinte_icms": false},
    "data": "2026-10-23",
    "municipio": 3304557,
    "itens": [{
      "ncm": "84713012",
      "quantidade": "2",
      "valor": "1000",
      "ibs_cbs": {"cst": "000", "cclass_trib": "000001"}
    }]
  }'
```

Exemplo para **2027** (regime regular; `aliquotas_nominais` obrigatórias em cada item):

```bash
curl -X POST http://localhost:9000/v1/calcular \
  -H "Content-Type: application/json" \
  -d '{
    "emitente": {"uf": "SP", "regime": "real"},
    "destinatario": {"uf": "SP", "contribuinte_icms": false},
    "data": "2027-01-01",
    "municipio": 3550308,
    "itens": [{
      "ncm": "84713012",
      "quantidade": "2",
      "valor": "1000",
      "ibs_cbs": {
        "cst": "000",
        "cclass_trib": "000001",
        "aliquotas_nominais": {
          "cbs": "0.90",
          "ibs_estadual": "0.10",
          "ibs_municipal": "0.00"
        }
      }
    }]
  }'
```

#### Suporte ao padrão de IBS/CBS de 2027

A API já está mapeada para receber as alíquotas nominais no payload de 2027. No regime regular (`real` ou `presumido`), informe `ibs_cbs.aliquotas_nominais` em **cada item**, com `cbs`, `ibs_estadual` e `ibs_municipal`. A API converte esses campos para `aliquotasNominais` no formato da calculadora oficial da Receita. Os percentuais do exemplo são ilustrativos: envie os valores aplicáveis à operação.

Com data a partir de 2027, esses três campos são obrigatórios no regime regular. Quando todos os itens forem calculados, a resposta inclui IBS/CBS nos totais e soma IBS, CBS e IS (quando houver) em `itens[].valor_total` e `valor_nota`. Se faltar uma alíquota, os tributos atuais ainda são retornados, mas o IBS/CBS do item vem como `INCONSISTENCIA_ENTRADA`.

No Simples Nacional, a API usa a calculadora própria e recebe `cclass_trib`, `c_ativ_sn`, `p_ibs_sn` e `p_cbs_sn` em `ibs_cbs`; não use `aliquotas_nominais` nesse regime. O MEI não calcula IBS/CBS nesta API.

Campos principais:

- `emitente.regime`: `real` (padrão), `presumido`, `simples` ou `mei`.
- `itens[].beneficio`: benefício de ICMS que a base de regras não tem. Pode ser o código da base (ex.: `conv52_91_anexo_i`) ou um objeto com `tratamento` (`reducao_base`, `isencao`, `nao_tributada` ou `diferimento`), `percentual`, `cbenef`, `fundamento` e `reducao_destino`. O `cbenef` fica dentro dele.
- `emitente.industria`: `true` para indústria ou equiparado a industrial (inclui importador). **Só com ele o IPI é calculado**, pela TIPI do NCM ou por `itens[].aliquota_ipi`. Sem a flag, a nota sai sem IPI. O Simples e o MEI não destacam IPI.
- `municipio`: código IBGE do **destinatário** (o IBS é do destino); os 2 primeiros dígitos batem com a UF do destinatário. Na exportação vale o município do emitente. O Simples não usa.
- `data`: padrão é hoje. Antes de 2026 o IBS/CBS vem `NAO_APLICAVEL`.
- `itens[].quantidade`: opcional e informativa; deve ser maior que zero. `itens[].valor` continua sendo o valor total do item e não é multiplicado pela quantidade.
- `itens[].st_anterior: true`: mercadoria que já veio com o ICMS-ST cobrado anteriormente. O ICMS sai com CST 60 (CSOSN 500 no Simples e no MEI), sem valor e sem ST. A nota precisa trazer os valores retidos (`vBCSTRet`, `pST`, `vICMSSubstituto`, `vICMSSTRet`), que a API não deduz. Não combina com `mva`.
- `itens[].cest` e `itens[].mva`: a ST só é calculada em venda para contribuinte que vai revender, com MVA na tabela da UF de destino ou informada em `mva`. Com `cest` informado e sem como aplicar a ST, o ICMS traz um aviso em `extras.conferir`.
- `itens[].ibs_cbs`: `cst` e `cclass_trib`. No Simples, também `c_ativ_sn`, `p_ibs_sn` e `p_cbs_sn`.

Resposta: `itens[].tributos`, `itens[].ibs_cbs`, `totais`, `bases`, `w03` (totais do IBS/CBS/IS com as tags do XML, regime regular), `valor_nota` e `estado_ibs_cbs` (`COMPLETO`, `PARCIAL`, `NAO_CALCULADO` ou `NAO_APLICAVEL`).

Todos os campos (IS, compra governamental, `finalidade`, `icms_previsto`, `icms_monofasico` de combustíveis, exportação) estão em [docs/api-json.md](docs/api-json.md).


### `POST /v1/auditar`

Recebe o XML da NF-e (`Content-Type: application/xml`), recalcula os tributos e compara com a nota. Só modelo 55. Parâmetro opcional `regime` (`real` ou `presumido`) quando o CRT é 3.

Confere as contas do ICMS, PIS, COFINS, IPI, DIFAL, ST e ICMS monofásico e, no IBS/CBS, a aritmética do grupo `IBSCBS`, o `vItem`, os totais do W03 e o `vNFTot`. Não compara o IBS/CBS com o valor da calculadora da Receita.

### `POST /v1/danfse`

Recebe o XML da NFS-e e devolve o PDF.

```bash
curl -X POST "http://localhost:9000/v1/danfse?canhoto=false" \
  -H "Content-Type: application/xml" \
  --data-binary @nfse.xml \
  -o danfse.pdf
```

Parâmetros: `stc` (`0` válida, `1` substituída, `2` cancelada) e `canhoto` (`true` ou `false`).

### `GET /saude`

Retorna `{"status": "ok"}`.

## Erros

| HTTP | Quando | Código |
|---|---|---|
| 422 | Entrada inválida | `SVC-xxx`, com `pointer` para o campo |
| 413 | XML acima do limite | `SVC-115` |
| 503 | `tributos-br` fora do ar | `SVC-004` |
| 503 | `gerador-danfse` fora do ar | `SVC-005` |

Falha da calculadora de IBS/CBS não derruba a chamada: fica no item (`FALHA_TECNICA` ou `INCONSISTENCIA_ENTRADA`).

## Testes

```bash
docker compose -f docker-compose.teste.yml run --rm service   # ruff + pytest
```

Para auditar uma pasta de XMLs de NF-e e ver quantas notas batem (resumo no terminal e relatório completo em JSON; saída 0 se todas batem, 3 se há divergência):

```bash
cd tributos-br && python -m tributos_br ../caminho/da/pasta --json relatorio.json
```

```powershell
.\testar.ps1              # testa tudo e sobe a stack
.\testar.ps1 -ComJava     # inclui os testes Maven
```

## Estrutura

```
service/                          API (FastAPI)
tributos-br/                      ICMS, DIFAL, ST, IPI, PIS/COFINS, auditoria
calculadora-rtc-regime-regular/   IBS/CBS, regime geral (Receita)
calculadora-rtc-simples-nacional/ IBS/CBS, Simples (Receita)
calculadora-rtc-gerador-danfse/   gerador de DANFSe
docs/                             arquitetura e desenho do JSON
```

Mais detalhes: [docs/arquitetura.md](docs/arquitetura.md) e [docs/api-json.md](docs/api-json.md).

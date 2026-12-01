# AnotaAPITrib

**Versão atual: 0.4.0**

API de cálculo tributário para NF-e modelo 55. Uma chamada devolve os tributos atuais (ICMS, DIFAL, ST, IPI, PIS/COFINS, IS) e o IBS/CBS da reforma, calculado nas calculadoras oficiais da Receita.

Também confere XML de NF-e e gera o PDF do DANFSe.

Não emite nem transmite a nota.

## Versões

| Versão | O que faz |
|---|---|
| **0.4.0** (atual) | `POST /v1/auditar`, `POST /v1/danfse`, base do IS corrigida, `valor_nota` com IBS/CBS/IS em 2027, `Makefile` |
| 0.3.0 | MEI, `finalidade`, `icms_previsto`, transição do ICMS, Imposto Seletivo, `bases` |
| 0.2.0 | `service` com IBS/CBS por regime, resposta única |
| 0.1.0 | `tributos-br`, calculadoras da Receita, Docker Compose |

## Como funciona

```
cliente -> service -> tributos-br        (1º: tributos atuais)
                   -> regime-regular     (2º: IBS/CBS, real/presumido)
                   -> simples-nacional   (2º: IBS/CBS, Simples)
```

- `real` e `presumido` vão ao `regime-regular`; `simples` ao `simples-nacional`; `mei` não calcula IBS/CBS.
- Se a Receita falhar, os tributos atuais continuam na resposta.

## Cálculo

1. **Valor da operação** = produtos + frete + seguro + outras − desconto.
2. **Tributos atuais:** IPI, ICMS, DIFAL, ST, PIS/COFINS (sem ICMS na base, STF Tema 69).
3. **Base do IBS/CBS** = valor da operação − ICMS − FCP − DIFAL − PIS − COFINS.
4. **IBS/CBS** = base × alíquota. O IBS é do destino (`municipio`).
5. **`valor_nota`** soma CBS, IBS e IS a partir de 2027 (regime regular).

Exemplo (SP → RJ, consumidor final, lucro real, 2026):

| Passo | Resultado |
|---|---|
| Valor da operação (1000 + 50 + 10 + 5 − 20) | 1.045,00 |
| **Base do IBS/CBS** (1.045,00 − ICMS 144,21 − DIFAL+FCP 120,18 − PIS 14,86 − COFINS 68,46) | **697,29** |
| CBS 0,90% / IBS 0,10% | 6,28 / 0,70 |

## Reforma tributária

| Ano | Regra |
|---|---|
| 2026 | IBS/CBS em teste; `valor_nota` sem IBS/CBS/IS |
| 2027 | `aliquotas_nominais` obrigatórias; `valor_nota` soma IBS/CBS/IS; PIS/COFINS e IPI zerados |
| 2029–2032 | ICMS interno em 9/10 a 6/10 da alíquota (ADCT 128); interestadual cheia |
| 2033 | ICMS extinto (ADCT 129) |

Fonte dos arts. 128 e 129: [Senado](https://legis.senado.leg.br/norma/37959796/publicacao/37963893) (não substitui o Diário Oficial).

Limites:

- `cst` e `cclass_trib` vêm do emissor.
- A Receita não publica alíquota de referência para 2027; informe `aliquotas_nominais` em cada item.
- Benefícios fiscais de ICMS: a redução só gera aviso.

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

| Serviço | Porta | Função |
|---|---|---|
| `service` | 9000 | API pública |
| `tributos-br` | interna | ICMS, DIFAL, ST, IPI, PIS/COFINS |
| `regime-regular` | interna | IBS/CBS, real e presumido |
| `simples-nacional` | interna | IBS/CBS, Simples |
| `gerador-danfse` | 9001 | PDF do DANFSe |

Só `service` e `gerador-danfse` abrem porta, e só em `127.0.0.1`.

## Endpoints

### `POST /v1/calcular`

```bash
curl -X POST http://localhost:9000/v1/calcular \
  -H "Content-Type: application/json" \
  -d '{
    "emitente": {"uf": "SP", "regime": "real", "industria": true},
    "destinatario": {"uf": "RJ", "contribuinte_icms": false},
    "data": "2026-10-23",
    "municipio": 3304557,
    "itens": [{
      "ncm": "84713012",
      "valor": "1000",
      "ibs_cbs": {"cst": "000", "cclass_trib": "000001"}
    }]
  }'
```

Para 2027, cada item precisa de `aliquotas_nominais`:

```json
"ibs_cbs": {
  "cst": "000",
  "cclass_trib": "000001",
  "aliquotas_nominais": {"cbs": "0.90", "ibs_estadual": "0.10", "ibs_municipal": "0.00"}
}
```

Campos principais:

- `emitente.regime`: `real` (padrão), `presumido`, `simples` ou `mei`.
- `emitente.industria`: `true` para calcular IPI. Sem ele, o IPI não sai.
- `municipio`: IBGE do destinatário (na exportação, do emitente).
- `data`: padrão é hoje. Antes de 2026, o IBS/CBS vem `NAO_APLICAVEL`.
- `itens[].valor`: valor total do item. `quantidade` é só informativa.
- `itens[].cest` e `itens[].mva`: ST só para venda a contribuinte que revende.
- `itens[].beneficio`: código de benefício (ex.: `conv52_91_anexo_i`) ou objeto com `tratamento`, `percentual`, `cbenef`.
- `itens[].st_anterior: true`: ICMS-ST já cobrado antes. Exige os valores retidos.

Resposta: `itens[].tributos`, `itens[].ibs_cbs`, `totais`, `bases`, `valor_nota` e `estado_ibs_cbs` (`COMPLETO`, `PARCIAL`, `NAO_CALCULADO` ou `NAO_APLICAVEL`).

Todos os campos (IS, compra governamental, `finalidade`, `icms_previsto`, exportação, combustíveis) estão em [docs/api-json.md](docs/api-json.md).

### `POST /v1/auditar`

Recebe o XML da NF-e (`Content-Type: application/xml`) e confere as contas e tributos. Só modelo 55. `regime` (`real` ou `presumido`) é opcional e usado quando o CRT é 3.

No IBS/CBS, confere só a aritmética da nota. Não compara com a calculadora da Receita.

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

Falha na calculadora de IBS/CBS não derruba a chamada: fica no item (`FALHA_TECNICA` ou `INCONSISTENCIA_ENTRADA`).

## Testes

```bash
docker compose -f docker-compose.teste.yml run --rm service   # ruff + pytest
```

```powershell
.\testar.ps1              # testa tudo e sobe a stack
.\testar.ps1 -ComJava     # inclui os testes Maven
```

Auditar uma pasta de XMLs:

```bash
cd tributos-br && python -m tributos_br ../caminho/da/pasta --json relatorio.json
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

Detalhes: [docs/arquitetura.md](docs/arquitetura.md) e [docs/api-json.md](docs/api-json.md).

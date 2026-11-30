# AnotaAPITrib

**Versão atual: 0.4.0**

## Versões

### 0.4.0 (atual)

Auditoria de NF-e, DANFSe e `valor_nota` com IBS/CBS/IS.

- `POST /v1/auditar`: confere o XML de uma NF-e e recalcula os tributos.
- `POST /v1/danfse`: gera o PDF do DANFSe pelo `gerador-danfse`.
- Base do Imposto Seletivo corrigida (valor da operação sem ICMS, PIS e COFINS).
- `valor_nota` soma CBS, IBS e IS a partir de 2027 no regime regular.
- `Makefile` com `up`, `update` e `down`.

### 0.3.0

Cobertura fiscal ampliada.

- MEI (sem IBS/CBS), `finalidade` da nota e `icms_previsto`.
- Transição do ICMS: redução de 2029 a 2032 e extinção em 2033.
- Imposto Seletivo no cálculo.
- `bases` e `componentes` nos totais da resposta.
- Portas publicadas só em `127.0.0.1` (9000 e 9001).

### 0.2.0

IBS/CBS pelo `service`.

- `POST /v1/calcular`: chama o `tributos-br` e depois a calculadora da Receita, escolhida pelo regime do emitente (`real`/`presumido` no `regime-regular`, `simples` no `simples-nacional`).
- Resposta única, com `estado_ibs_cbs` e sucesso parcial se a Receita falhar.
- Documentos de arquitetura e de desenho do JSON.

### 0.1.0

Base do projeto.

- `tributos-br`: ICMS, DIFAL, ST, IPI, PIS e COFINS, sem IBS/CBS.
- Calculadoras oficiais da Receita (RTC) incluídas.
- `docker compose up` sobe tudo.

## Sobre

API única de cálculo tributário para NF-e. Numa chamada, devolve os tributos atuais (ICMS, DIFAL, ST, IPI, PIS/COFINS, Imposto Seletivo) e o IBS/CBS da reforma tributária, calculado nas calculadoras oficiais da Receita.

## Como funciona

O `service` (FastAPI) é a porta de entrada. Ele orquestra três passos:

1. **Tributos atuais:** chama o `tributos-br`. A base do IBS/CBS desconta ICMS, PIS e COFINS, então esse passo vem primeiro.
2. **IBS/CBS:** escolhe a calculadora pelo regime do emitente e envia a ela o resultado do passo 1.
   - `real` e `presumido`: `regime-regular`.
   - `simples`: `simples-nacional`.
   - `mei`: nenhuma calculadora é chamada (a NT 2026.005 não prevê IBS/CBS para o MEI).
3. **Resposta única:** junta tudo num JSON, com totais, bases e o `estado_ibs_cbs` da nota (`COMPLETO`, `PARCIAL`, `NAO_CALCULADO` ou `NAO_APLICAVEL`).

Se a calculadora de IBS/CBS falhar, os tributos atuais já calculados continuam na resposta, e cada item traz o estado e o erro do IBS/CBS.

```
cliente -> service -> tributos-br        (tributos atuais)
                   -> regime-regular     (IBS/CBS, lucro real/presumido)
                   -> simples-nacional   (IBS/CBS, Simples)
```

## Serviços

| Serviço | Tecnologia | Porta | Função |
|---|---|---|---|
| `service` | Python / FastAPI | 9000 (localhost) | API pública, orquestra o cálculo |
| `tributos-br` | Python / FastAPI | 8000 (interna) | ICMS, DIFAL, ST, IPI, PIS/COFINS |
| `regime-regular` | Java | 8080 (interna) | IBS/CBS para lucro real e presumido |
| `simples-nacional` | Java | 8082 (interna) | IBS/CBS para o Simples Nacional |
| `gerador-danfse` | Go | 9001 (localhost) | Gera o PDF do DANFSe (NFS-e), fora do cálculo |

Só `service` e `gerador-danfse` são publicados, e apenas em `127.0.0.1`. As portas internas só existem na rede do Docker Compose.

O cálculo cobre NF-e (modelo 55). NFC-e e NFS-e ficam fora do escopo; o DANFSe é só um gerador de PDF.

## Subir

Requisitos: Docker e Docker Compose.

```bash
make up        # build + docker compose up -d
make update    # git pull nas 3 calculadoras da Receita e sobe de novo
make down      # derruba a stack
```

Sem `make`: `docker compose up -d --build`.

A primeira subida compila as calculadoras Java e demora. O `service` só inicia depois que `tributos-br`, `regime-regular` e `simples-nacional` ficam saudáveis (até cerca de 1 min após o build).

- Documentação interativa (Swagger): <http://localhost:9000/docs>
- Saúde: `GET http://localhost:9000/saude`

## Endpoints

### `POST /v1/calcular`

Recebe a operação e devolve tributos atuais e IBS/CBS.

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
      "valor": "1000",
      "frete": "50",
      "desconto": "20",
      "ibs_cbs": {"cst": "000", "cclass_trib": "000001"}
    }]
  }'
```

Pontos principais da entrada:

- `emitente.regime`: `real`, `presumido`, `simples` ou `mei`. Sem o campo, vale `real`.
- `municipio`: código IBGE de 7 dígitos. Os dois primeiros dígitos precisam bater com a UF do destinatário (na exportação, com a UF do emitente). O Simples não usa o campo.
- `data`: sem o campo, vale a data de hoje. Antes de 2026 o IBS/CBS vem como `NAO_APLICAVEL`.
- `itens[].ibs_cbs`: classificação do item (`cst`, `cclass_trib`). No Simples entram também `c_ativ_sn`, `p_ibs_sn` e `p_cbs_sn`.
- `itens[].ibs_cbs.aliquotas_nominais` (`cbs`, `ibs_estadual`, `ibs_municipal`): **obrigatório no regime regular a partir de 2027**. A Receita ainda não publica alíquota de referência para esse ano, então a API não consegue preencher. Sem elas, o item volta `INCONSISTENCIA_ENTRADA` (SVC-104 / REG-037).
- `itens[].ibs_cbs.imposto_seletivo` (`cst`, `cclass_trib` e, opcionais, `base_calculo`, `quantidade`, `unidade`, `imposto_informado`): obrigatório para NCM sujeito ao IS. As alíquotas ficam em `aliquotas_nominais.imposto_seletivo` (`ad_valorem`, `ad_rem`). Sem `base_calculo`, a base do IS é o valor da operação sem ICMS, PIS e COFINS (LC 214/2025, arts. 415 e 417).
- `emitente.crt` e `emitente.tp_regime_ibs_cbs`: para o CRT 3 que optou pelo Simples (`regime: "simples"`, `crt: "3"`, `tp_regime_ibs_cbs: 2`).
- `compra_governamental` (`tp_ente_gov` 1 a 4, `tp_oper_gov` 1 a 5): compra feita por ente público. Com `tp_oper_gov` 4, a API também devolve o `icms_previsto`.
- `finalidade`: `normal` (padrão), `complementar`, `ajuste`, `devolucao`, `credito` ou `debito`. Crédito e débito saem sem ICMS, IPI, PIS e COFINS. Devolução, complementar e ajuste só trazem um aviso para conferir contra a nota de origem.
- `icms_previsto: true`: cada item traz `icms_previsto`, o ICMS do fornecimento futuro (nota de débito tipo 06).
- Destino `EX` (exportação) sem classificação assume `cclass_trib` `410004` (CST 410) e devolve um aviso.

Pontos principais da saída:

- `itens[].tributos`: ICMS, FCP, DIFAL, ST, IPI, PIS e COFINS de cada item, com base, alíquota, valor e fundamento legal. `itens[].avisos` lista o que o emissor deve conferir.
- `itens[].ibs_cbs`: estado, base, CBS, IBS e, quando a Receita devolve, `diferimento`, `imposto_seletivo`, `compra_governamental`, `pendente_suspenso` (Simples) e outros grupos. O texto original da Receita fica em `oficial`.
- `totais`: soma de cada tributo (CBS, IBS e IS são `null` se algum item não foi calculado). `bases` e `componentes` trazem as bases e as parcelas do total da NF-e (vBC, vBCST, vProd, frete, desconto, ICMS desonerado).
- `valor_nota`: a partir de 2027, no regime regular, soma CBS, IBS e IS (NT 2025.002 v1.53). O campo `valor_nota_inclui_ibs_cbs` diz se a soma foi feita.

O Swagger traz exemplos prontos: regime regular, Simples, Imposto Seletivo e CRT 3 optante pelo Simples. O desenho completo do JSON de entrada e saída está em [docs/api-json.md](docs/api-json.md).

### `POST /v1/auditar`

Recebe o XML de uma NF-e (`Content-Type: application/xml`), confere as contas, recalcula os tributos e compara com a nota.

- Cobre só o modelo 55.
- Parâmetro opcional `regime` (`real` ou `presumido`), usado quando o CRT é 3 e o PIS não revela o regime.
- Limite de tamanho do XML: 5 MB por padrão.

### `POST /v1/danfse`

Recebe o XML da NFS-e nacional (`Content-Type: application/xml`) e devolve o DANFSe em PDF. O `service` repassa o XML ao `gerador-danfse`.

```bash
curl -X POST "http://localhost:9000/v1/danfse?canhoto=false"   -H "Content-Type: application/xml"   --data-binary @nfse.xml   -o danfse.pdf
```

- `stc` (opcional): situação da nota, `0` válida, `1` substituída ou `2` cancelada. Sem o parâmetro, vale `0`.
- `canhoto` (opcional): `true` ou `false`. Sem o parâmetro, o canhoto aparece.
- Erros do gerador (XML vazio ou inválido, parâmetro inválido) voltam com o status e o corpo originais.
- Limite de tamanho do XML: 5 MB por padrão.

### `GET /saude`

Retorna `{"status": "ok"}`.

## Regras por ano

| Período | O que muda |
|---|---|
| 2026 | IBS/CBS calculados em modo de teste (`CALCULO_SIMULADO`). PIS/COFINS ainda existem. `valor_nota` não soma IBS/CBS/IS. |
| 2027 | PIS/COFINS e IPI zerados (EC 132). `aliquotas_nominais` obrigatórias. O Simples passa a ser calculado. `valor_nota` soma IBS, CBS e IS no regime regular. |
| 2029 a 2032 | ICMS interno reduzido a 9/10, 8/10, 7/10 e 6/10 (ADCT art. 128). A alíquota interestadual fica cheia. A redução dos benefícios fiscais só gera aviso. |
| 2033 em diante | ICMS extinto (ADCT art. 129). |

Os percentuais de 2029 a 2032 e a extinção em 2033 foram conferidos no texto da EC 132 publicado pelo [Senado](https://legis.senado.leg.br/norma/37959796/publicacao/37963893) (ADCT, arts. 128 e 129). A página avisa que não substitui o Diário Oficial.

## Erros

| HTTP | Quando | Código |
|---|---|---|
| 422 | Entrada inválida (campo, município, regime) | `SVC-xxx`, com `pointer` para o campo |
| 413 | XML da auditoria ou do DANFSe acima do limite | `SVC-115` |
| 503 | `tributos-br` fora do ar | `SVC-004` |
| 503 | `gerador-danfse` fora do ar | `SVC-005` |
| repassado | `tributos-br` recusou a nota | corpo e status originais |

Falhas na calculadora de IBS/CBS não derrubam a chamada. Ficam no item, como `FALHA_TECNICA` (`SVC-002`, `SVC-003`) ou `INCONSISTENCIA_ENTRADA`.

## Configuração

Variáveis de ambiente do `service`. Os padrões servem para o `docker compose`.

| Variável | Padrão | Função |
|---|---|---|
| `TRIBUTOS_BR_URL` | `http://tributos-br:8000` | endereço do `tributos-br` |
| `REGIME_REGULAR_URL` | `http://regime-regular:8080/api` | calculadora do regime regular |
| `SIMPLES_NACIONAL_URL` | `http://simples-nacional:8082/api` | calculadora do Simples |
| `GERADOR_DANFSE_URL` | `http://gerador-danfse:8080` | gerador de DANFSe |
| `TIMEOUT_SEGUNDOS` | `5` | tempo máximo por chamada a um serviço interno |
| `MAX_CONEXOES` | `100` | conexões HTTP simultâneas para os serviços internos |
| `MAX_XML_BYTES` | `5242880` (5 MB) | limite do XML em `/v1/auditar` e `/v1/danfse` |
| `WORKERS` | `4` (no compose) | processos do servidor |

## Testes

Para rodar os testes de todos os projetos em Docker e subir a stack para um teste de fumaça:

```powershell
.\testar.ps1              # atualiza os repositórios, testa tudo e sobe a stack
.\testar.ps1 -SemPull     # sem git pull
.\testar.ps1 -SemSobe     # sem subir a stack no final
.\testar.ps1 -ComJava     # inclui os testes Maven das calculadoras Java
```

Só o `service`:

```bash
docker compose -f docker-compose.teste.yml run --rm service
```

Esse comando roda `ruff` e `pytest`.

O `tributos-br` tem README e testes próprios em [tributos-br/](tributos-br/README.md).

## Estrutura

```
service/                          API de cálculo (FastAPI)
  main.py                         rotas e tratamento de erros
  calculo.py                      orquestra legado -> IBS/CBS -> resposta única
  roteamento.py                   regime -> calculadora da Receita
  payloads.py                     monta e lê os payloads das calculadoras
  regime.py, municipio.py         regime do emitente, validação município x UF
  clientes.py, config.py          HTTP, configuração
  tests/                          pytest
tributos-br/                      ICMS, DIFAL, ST, IPI, PIS/COFINS, auditoria
calculadora-rtc-regime-regular/   calculadora oficial IBS/CBS (regime geral)
calculadora-rtc-simples-nacional/ calculadora oficial IBS/CBS (Simples)
calculadora-rtc-gerador-danfse/   gerador de DANFSe
docker/                           Dockerfile das calculadoras Java
docs/                             arquitetura e desenho do JSON
docker-compose.yml                stack completa
docker-compose.teste.yml          testes do service
Makefile, testar.ps1              atalhos para subir e testar
```

## Documentação

- [docs/arquitetura.md](docs/arquitetura.md): containers e fluxo de uma chamada.
- [docs/api-json.md](docs/api-json.md): entrada, saída, códigos de erro e decisões de desenho.

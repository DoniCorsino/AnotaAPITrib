# AnotaAPITrib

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
| `tributos-br` | Python / FastAPI | interna | ICMS, DIFAL, ST, IPI, PIS/COFINS |
| `regime-regular` | Java | interna | IBS/CBS para lucro real e presumido |
| `simples-nacional` | Java | interna | IBS/CBS para o Simples Nacional |
| `gerador-danfse` | Go | 9001 (localhost) | Gera o PDF do DANFSe (NFS-e), fora do cálculo |

Só `service` e `gerador-danfse` são publicados, e apenas em `127.0.0.1`.

## Subir

Requisitos: Docker e Docker Compose.

```bash
docker compose up --build
```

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
- Destino `EX` (exportação) sem classificação assume `cclass_trib` `410004` (CST 410) e devolve um aviso.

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

## Erros

| HTTP | Quando | Código |
|---|---|---|
| 422 | Entrada inválida (campo, município, regime) | `SVC-xxx`, com `pointer` para o campo |
| 413 | XML da auditoria ou do DANFSe acima do limite | `SVC-115` |
| 503 | `tributos-br` fora do ar | `SVC-004` |
| 503 | `gerador-danfse` fora do ar | `SVC-005` |
| repassado | `tributos-br` recusou a nota | corpo e status originais |

Falhas na calculadora de IBS/CBS não derrubam a chamada. Ficam no item, como `FALHA_TECNICA` (`SVC-002`, `SVC-003`) ou `INCONSISTENCIA_ENTRADA`.

## Testes

Para rodar os testes de todos os projetos em Docker e subir a stack para um teste de fumaça:

```powershell
.\testar.ps1              # atualiza os repositórios, testa tudo e sobe a stack
.\testar.ps1 -SemPull     # sem git pull
.\testar.ps1 -SemSobe     # sem subir a stack no final
```

Só o `service`:

```bash
docker compose -f docker-compose.teste.yml run --rm service
```

Esse comando roda `ruff` e `pytest`.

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
```

## Documentação

- [docs/arquitetura.md](docs/arquitetura.md): containers e fluxo de uma chamada.
- [docs/api-json.md](docs/api-json.md): entrada, saída, códigos de erro e decisões de desenho.

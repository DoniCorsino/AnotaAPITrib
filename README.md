# AnotaAPITrib

**Versão atual: 0.4.0**

API centralizada de cálculo tributário para NF-e, com integração às calculadoras oficiais da Receita Federal para IBS/CBS.

---

# 1. O QUE A API ATENDE

A API possui três funcionalidades principais:

### 1.1 Cálculo tributário — NF-e modelo 55

Calcula os seguintes tributos por produto:

- ICMS próprio
- DIFAL
- ICMS-ST
- FCP
- IPI
- PIS
- COFINS
- IBS
- CBS
- Imposto Seletivo (IS)

### 1.2 Reforma Tributária

- Integração com a calculadora oficial do regime regular.
- Integração com a calculadora oficial do Simples Nacional.
- Suporte aos formatos de 2026 e 2027.
- Transição do ICMS entre 2029 e 2033.
- Tratamento de operações específicas da reforma.

### 1.3 Auditoria e documentos fiscais

- **Auditoria de NF-e:** recebe XML, recalcula tributos e identifica divergências.
- **Geração de DANFSe:** recebe XML da NFS-e nacional e devolve o PDF auxiliar.

### Limitações

- Não emite nem transmite notas à SEFAZ.
- Não audita NFC-e modelo 65.
- Não calcula tributos de serviços.
- Não calcula IBS/CBS para MEI.
- A auditoria do IBS/CBS confere a aritmética do XML, não compara com um novo cálculo da Receita.
- DIFAL de AP, BA, MA, MS e SP: sem fórmula oficial para o consumidor final; a nota sai com aviso em `extras.conferir`.
- Monofásico: autopeça vendida a montadora, caminhão com redução de 30,2% e bebida fria revendida a zero (use `pis_cofins: "aliquota_zero"`) saem com aviso.
- Combustíveis: PIS/COFINS sai com aviso (informe `pis_cofins: "monofasico"` na revenda); ICMS por litro (ad rem) não é calculado, informe a alíquota.

---

# 2. ARQUITETURA DO PROJETO

### Fluxo principal de cálculo

```mermaid
flowchart TD
    A["SISTEMA CLIENTE"] --> B["APP - PYTHON / FASTAPI"]
    
    B --> C["REGRAS DE TRIBUTOS (app/tributos)"]
    C --> D["Cálculo de ICMS, DIFAL, ST, FCP, IPI e PIS/COFINS"]
    
    D --> E{"REGIME TRIBUTÁRIO"}
    
    E -->|"Lucro Real"| F["CALCULADORA REGIME REGULAR"]
    E -->|"Lucro Presumido"| F
    E -->|"Simples Nacional"| G["CALCULADORA SIMPLES NACIONAL"]
    E -->|"MEI"| H["Sem cálculo de IBS/CBS"]
    
    F --> I["IBS / CBS"]
    G --> I
    
    I --> J["APP CONSOLIDA OS RESULTADOS"]
    H --> J
    
    J --> K["RESPOSTA JSON"]
    K --> L["SISTEMA CLIENTE"]
```

### Fluxos independentes

```mermaid
flowchart TD
    A["SISTEMA CLIENTE"] --> B["APP"]
    
    B --> C["POST /v1/auditar"]
    C --> D["REGRAS DE AUDITORIA (app/auditoria)"]
    D --> E["Conferência e recálculo do XML"]
    E --> F["Relatório de divergências"]
    
    B --> G["POST /v1/danfse"]
    G --> H["GERADOR DANFSE - GO"]
    H --> I["PDF DA NFS-e"]
```

### Responsabilidade de cada serviço

| Serviço | Tecnologia | Responsabilidade |
|---|---|---|
| app | Python / FastAPI | Recebe requisições, valida, calcula os tributos atuais (`app/tributos`) e direciona o IBS/CBS |
| regime-regular | Java | Calcula IBS/CBS para Lucro Real e Presumido |
| simples-nacional | Java | Calcula IBS/CBS para o Simples |
| gerador-danfse | Go | Gera o PDF da NFS-e |

**Integração:** o `app` chama por HTTP interno só as calculadoras da Receita. As regras de ICMS, IPI, PIS/COFINS e a auditoria rodam dentro dele. Somente o `app` é a entrada principal para cálculo e auditoria.

---

# 2.1 ESTRUTURA DO REPOSITÓRIO

| Pasta ou arquivo | O que é |
|---|---|
| `app/` | A API (Python / FastAPI), organizada por tributo: `tributos/` (um módulo por tributo, com a conta, as tabelas e os CSVs), `api/`, `calculo/`, `auditoria/` e `comum/`. Guias: [docs/mapa-do-codigo.md](docs/mapa-do-codigo.md) (qual arquivo abrir) e [docs/padrao-de-codigo.md](docs/padrao-de-codigo.md) (como cada arquivo é escrito) |
| `tests/` | Testes: `api/`, `auditoria/`, `comum/`, `tributos/` (um por tributo), `regras/` (cálculo ponta a ponta), `test_csvs.py` e `test_padrao_arquivo.py` (confere o padrão de código) |
| `calculadora-rtc-*` | Calculadoras oficiais da Receita (Java e Go). São clones: só leitura |
| `docker/` | `app.Dockerfile`, `calculadoras.Dockerfile` e `docker-compose.teste.yml` |
| `docker-compose.yml` | Sobe a stack (`make up`) |
| `docs/` | Arquitetura, contrato do JSON, mapa e padrão de código e `regras/` (como cada tributo é calculado) |
| `exemplos/` | XMLs de NF-e usados nos testes e na auditoria |
| `scripts/` | `testar.ps1`, atualização das tabelas (`atualizar_*.py`) e `teste_front/` |
| `openspec/` | Especificações e mudanças |
| `bkp/` | Código antigo (`service/`, `tributos-br/`). Fora do git |
| `Makefile`, `pyproject.toml`, `requirements.txt` | Comandos, configuração de lint/teste e dependências |

---

# 3. COMO INICIALIZAR E COMANDOS MAKEFILE

### Requisitos

- Docker
- Docker Compose
- Git
- Make (para utilizar os comandos Makefile)

### Inicializar

Na raiz do projeto:

```bash
make up
```

O comando constrói as imagens e inicia todos os serviços.

### Comandos disponíveis

| Comando | Função |
|---|---|
| `make up` | Constrói e inicia os serviços |
| `make update` | Atualiza os três repositórios das calculadoras oficiais e reconstrói a stack |
| `make down` | Encerra os serviços |
| `make logs` | Segue os logs de todos os serviços (`make logs S=app` para um só) |

### Sem Makefile

```bash
docker compose up -d --build
```

### Acessos

| Recurso | Endereço |
|---|---|
| Swagger | https://localhost/docs (com `X-API-Key`; o nginx valida a chave em toda rota) |
| Saúde | https://localhost/saude (com `X-API-Key`) |

Cálculo: `https://localhost/v1/calcular`. DANFSe: `https://localhost/danfse/api/danfse`. Ambos pedem `X-API-Key`.

### Chaves de API

```bash
make chave            # pede o nome do cliente (ex.: erp-principal) e mostra o valor uma única vez
make chaves           # lista nome, prefixo, situação e data de criação (sem o valor)
make revogar NOME=erp-principal
```

Os alvos chamam `app.acesso.cli` dentro do container `app`. Requer `make` instalado no terminal. Sem `make`, use `docker compose exec app python -m app.acesso.cli criar-chave <nome>`.

Certificados do nginx ficam em `docker/nginx/certs/` (`fullchain.pem` e `privkey.pem`), fora do git.

A primeira inicialização pode demorar devido à compilação das calculadoras Java.

---

# 4. VERSÕES DO PROJETO

| Versão | Implementações |
|---|---|
| **0.4.0** | Auditoria de NF-e, geração de DANFSe, ajustes no IS e totais de 2027 |
| 0.3.0 | MEI, finalidade, ICMS previsto, transição do ICMS e Imposto Seletivo |
| 0.2.0 | Integração IBS/CBS por regime e resposta unificada |
| 0.1.0 | Estrutura inicial, tributos-br e calculadoras da Receita |

---

# 5. COMO OS CÁLCULOS SÃO REALIZADOS POR REGIME

O cálculo é separado em duas etapas:

1. Cálculo dos tributos atuais.
2. Cálculo do IBS/CBS, conforme o regime tributário.

## 5.1 Lucro Real

**Primeira etapa — Tributos atuais**

As regras de tributos (`app/tributos`) calculam:

- ICMS
- DIFAL
- ICMS-ST
- FCP
- IPI, quando aplicável
- PIS: 1,65%
- COFINS: 7,6%

PIS e COFINS utilizam a base sem ICMS, conforme STF Tema 69.

**Segunda etapa — IBS/CBS**

O app encaminha os dados para a calculadora oficial do regime regular.

Fluxo:

```text
REGRAS DE TRIBUTOS (app/tributos)
    |
    v
Calcula tributos atuais
    |
    v
Calcula a base do IBS/CBS
    |
    v
APP
    |
    v
CALCULADORA OFICIAL - REGIME REGULAR
    |
    v
Calcula IBS estadual
Calcula IBS municipal
Calcula CBS
    |
    v
Retorna resultado ao APP
```

Base do IBS/CBS:

```text
Valor da operação
- ICMS
- FCP
- DIFAL
- PIS
- COFINS
= Base do IBS/CBS
```

A calculadora oficial recebe os componentes da base e aplica as regras tributárias correspondentes.

Em 2027, a API preenche as alíquotas nominais (CBS 10,4%, IBS estadual 0,05% e IBS municipal 0,05%) quando o payload não as informa.

## 5.2 Lucro Presumido

**Primeira etapa — Tributos atuais**

As regras de tributos (`app/tributos`) calculam:

- ICMS
- DIFAL
- ICMS-ST
- FCP
- IPI, quando aplicável
- PIS: 0,65%
- COFINS: 3%

PIS e COFINS seguem o regime cumulativo.

**Segunda etapa — IBS/CBS**

Utiliza a mesma calculadora oficial do Lucro Real: `regime-regular`.

Fluxo:

```text
REGRAS DE TRIBUTOS (app/tributos)
    |
    v
Calcula tributos atuais
    |
    v
Calcula a base do IBS/CBS
    |
    v
APP
    |
    v
CALCULADORA OFICIAL - REGIME REGULAR
    |
    v
Calcula IBS estadual
Calcula IBS municipal
Calcula CBS
    |
    v
Retorna resultado ao APP
```

A base segue a mesma estrutura do Lucro Real.

A diferença entre os regimes está principalmente no cálculo dos tributos atuais, especialmente PIS e COFINS.

## 5.3 Simples Nacional

**Primeira etapa — Tributos atuais**

As regras de tributos aplicam as do Simples Nacional:

- ICMS conforme CSOSN.
- ICMS-ST, quando aplicável.
- IPI sem destaque.
- PIS e COFINS sem destaque, recolhidos no DAS.
- Sem cálculo de DIFAL nesta implementação.

**Segunda etapa — IBS/CBS**

O app direciona os dados para a calculadora oficial do Simples Nacional.

Fluxo:

```text
REGRAS DE TRIBUTOS (app/tributos)
    |
    v
Calcula tributos do Simples
    |
    v
APP
    |
    v
CALCULADORA OFICIAL - SIMPLES NACIONAL
    |
    v
Recebe dados específicos do Simples
    |
    v
Calcula IBS/CBS conforme regras do regime
    |
    v
Retorna resultado ao APP
```

Campos específicos:

- `cclass_trib`
- `c_ativ_sn`
- `p_ibs_sn`
- `p_cbs_sn`

A base utilizada pela calculadora do Simples é o valor integral da operação:

```text
Produtos
+ Frete
+ Seguro
+ Outras despesas
- Desconto
= Base do IBS/CBS
```

Não utiliza a dedução de ICMS, PIS e COFINS aplicada ao regime regular.

**Disponibilidade:** a integração atual da calculadora do Simples aceita NF-e a partir de 2027. Em 2026 a API não chama a calculadora: o IBS/CBS de cada item volta `NAO_APLICAVEL`, com o motivo explicado.

## 5.4 MEI

**Tributos atuais**

As regras de tributos aplicam o tratamento do MEI:

- ICMS conforme CSOSN 102.
- Sem DIFAL.
- Sem destaque de IPI.
- PIS e COFINS sem destaque.

**IBS/CBS**

Não é calculado nesta versão. O app não direciona o MEI para nenhuma calculadora.

## 5.5 Resumo dos regimes

| Regime | Tributos atuais | Calculadora IBS/CBS |
|---|---|---|
| Lucro Real | app/tributos | regime-regular |
| Lucro Presumido | app/tributos | regime-regular |
| Simples Nacional | app/tributos | simples-nacional |
| MEI | app/tributos | Não utiliza |

### Regras gerais da Reforma Tributária

| Período | Tratamento |
|---|---|
| 2026 | IBS/CBS em fase de teste |
| 2027 | CBS 10,4% e IBS 0,1% preenchidos pela API no regime regular |
| 2029–2032 | Transição gradual do ICMS |
| 2033 | Extinção do ICMS |

**Importante:** a API preenche somente as alíquotas de 2027. De 2028 em diante elas precisam ser informadas pelo cliente.

---

# 6. O QUE A API ACEITA NO PAYLOAD

Endpoint principal: `POST /v1/calcular`

A API recebe um JSON com os dados do emitente, destinatário, operação e produtos.

## 6.1 Estrutura principal

```json
{
  "emitente": {},
  "destinatario": {},
  "data": "2027-01-01",
  "consumidor_final": true,
  "finalidade": "normal",
  "municipio": 3550308,
  "itens": []
}
```

## 6.2 Dados do emitente

| Campo | Tipo | Descrição |
|---|---|---|
| `uf` | String | UF do emitente |
| `regime` | String | `real`, `presumido`, `simples` ou `mei` |
| `industria` | Boolean | Identifica indústria ou equiparado |
| `cnpj` | String | CNPJ do emitente |

## 6.3 Dados do destinatário

| Campo | Tipo | Descrição |
|---|---|---|
| `uf` | String | UF do destinatário |
| `contribuinte_icms` | Boolean | Indica se é contribuinte do ICMS |
| `regime` | String | Regime do destinatário, quando aplicável |

## 6.4 Dados gerais da nota

| Campo | Tipo | Descrição |
|---|---|---|
| `data` | Date | Data da operação |
| `consumidor_final` | Boolean | Identifica consumidor final |
| `finalidade` | String | Normal, complementar, ajuste, devolução, crédito ou débito |
| `municipio` | Integer | Código IBGE do município de destino |
| `metodo_difal` | String | `unica`, `dupla` ou `por_dentro` |
| `compra_governamental` | Object | Dados de compra governamental |
| `icms_previsto` | Boolean | Ativa o cálculo do ICMS previsto |

## 6.5 Dados dos produtos

| Campo | Tipo | Descrição |
|---|---|---|
| `ncm` | String | NCM do produto |
| `descricao` | String | Descrição do produto |
| `quantidade` | Number | Quantidade informativa |
| `valor` | Number | Valor total do item |
| `origem` | Integer | Origem da mercadoria |
| `frete` | Number | Frete |
| `seguro` | Number | Seguro |
| `outras` | Number | Outras despesas |
| `desconto` | Number | Desconto |
| `cest` | String | Código CEST |
| `ex_tipi` | String | Exceção da TIPI |
| `aliquota_ipi` | Number | Alíquota manual do IPI |
| `aliquota_icms` | Number | Alíquota manual do ICMS |
| `mva` | Number | Margem de valor agregado |
| `beneficio` | String/Object | Benefício fiscal |
| `pis_cofins` | String | Tratamento específico de PIS/COFINS |
| `st_anterior` | Boolean | Indica ICMS-ST recolhido anteriormente |
| `icms_monofasico` | Object | Dados do ICMS monofásico de combustíveis |

**Observação:** `valor` já representa o total do item. A API não multiplica esse valor pela quantidade.

## 6.6 Campos de IBS/CBS — Regime Regular

Bloco enviado dentro de cada produto:

```json
{
  "ibs_cbs": {
    "cst": "000",
    "cclass_trib": "000001",
    "aliquotas_nominais": {
      "cbs": "0.90",
      "ibs_estadual": "0.10",
      "ibs_municipal": "0.00"
    }
  }
}
```

| Campo | Descrição |
|---|---|
| `cst` | Código de situação tributária |
| `cclass_trib` | Classificação tributária |
| `aliquotas_nominais.cbs` | Alíquota nominal da CBS |
| `aliquotas_nominais.ibs_estadual` | Alíquota nominal do IBS estadual |
| `aliquotas_nominais.ibs_municipal` | Alíquota nominal do IBS municipal |

No regime regular, as alíquotas nominais são opcionais em 2027 e obrigatórias de 2028 em diante. O valor informado vale no lugar do padrão. Em compra governamental não há padrão: a calculadora não aplica o redutor de 39,7%, então as alíquotas continuam obrigatórias.

Padrão de 2027: IBS 0,05% estadual e 0,05% municipal (LC 214/2025, art. 344) e CBS 10,4% (referência de 10,5% da Resolução do Senado 61/2026, DOU 11/12/2026, menos 0,1 ponto do art. 347 da LC 214).

## 6.7 Campos de IBS/CBS — Simples Nacional

```json
{
  "ibs_cbs": {
    "cclass_trib": "000001",
    "c_ativ_sn": "000000",
    "p_ibs_sn": "0.10",
    "p_cbs_sn": "0.90"
  }
}
```

| Campo | Descrição |
|---|---|
| `cclass_trib` | Classificação tributária |
| `c_ativ_sn` | Código de atividade do Simples |
| `p_ibs_sn` | Percentual do IBS no Simples |
| `p_cbs_sn` | Percentual da CBS no Simples |

Não utilizar `aliquotas_nominais` nesse regime.

O emitente também pode informar `crt` e `tp_regime_ibs_cbs` quando aplicável.

## 6.8 Imposto Seletivo

Dentro de `ibs_cbs`:

```json
{
  "imposto_seletivo": {
    "cst": "000",
    "cclass_trib": "000001",
    "base_calculo": "1000",
    "quantidade": "10",
    "unidade": "UN",
    "imposto_informado": null
  }
}
```

As alíquotas do IS são informadas em `aliquotas_nominais.imposto_seletivo`, com `ad_valorem` e `ad_rem`.

## 6.9 Outros campos e operações especiais

A API também aceita:

- `beneficio`: tratamento, percentual, cBenef, fundamento e redução no destino.
- `compra_governamental`: tipo de ente governamental e tipo de operação.
- `icms_monofasico`: quantidade, alíquota ad rem e CST.
- `st_anterior`: mercadoria com ICMS-ST já recolhido.
- `finalidade`: normal, complementar, ajuste, devolução, crédito ou débito.
- `icms_previsto`: ICMS previsto para operações específicas.
- Exportação: destinatário com UF `EX`.

## 6.10 Outros endpoints e entradas

| Endpoint | Entrada | Retorno |
|---|---|---|
| `POST /v1/calcular` | JSON com dados da operação e produtos | JSON com cálculos e totais |
| `POST /v1/auditar` | XML de NF-e modelo 55 | Relatório de divergências |
| `POST /v1/danfse` | XML de NFS-e nacional | Arquivo PDF |
| `GET /saude` | Nenhuma | Status da API |

### Documentação completa dos payloads

A especificação detalhada dos campos, parâmetros, regras, validações, códigos de erro e exemplos de entrada e saída está disponível em:

[docs/api-json.md — Documentação completa dos payloads](https://github.com/DoniCorsino/AnotaAPITrib/blob/main/docs/api-json.md)

[Repositório AnotaAPITrib](https://github.com/DoniCorsino/AnotaAPITrib)

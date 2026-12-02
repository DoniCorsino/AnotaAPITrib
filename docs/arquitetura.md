# Arquitetura

A API de cálculo (`app`) recebe a nota, calcula os tributos atuais com as regras de `app/services/tributos/` e depois o IBS/CBS na calculadora oficial da Receita, escolhida pelo regime do emitente. O resultado volta num JSON só. O formato do JSON está em [api-json.md](api-json.md).

## Containers

```mermaid
flowchart LR
    cliente([Cliente / emissor de NF-e])

    subgraph compose["docker compose (rede interna)"]
        direction LR
        service["app<br/>FastAPI :9000<br/>POST /v1/calcular<br/>ICMS, DIFAL, ST, IPI, PIS/COFINS"]
        regular["regime-regular<br/>Java :8080<br/>IBS/CBS - Lucro Real/Presumido"]
        simples["simples-nacional<br/>Java :8082<br/>IBS/CBS - Simples"]
        danfse["gerador-danfse<br/>Go :9001<br/>fora do cálculo"]
    end

    cliente -- "única porta aberta: 9000" --> service
    service -- "2º regime real/presumido" --> regular
    service -- "2º regime simples" --> simples
    cliente -. "publicado à parte: 9001" .-> danfse
```

## Fluxo de uma chamada

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente
    participant S as app (controllers e services)
    participant T as app/services/tributos
    participant R as Calculadora da Receita

    C->>S: POST /v1/calcular (nota + ibs_cbs por item)
    S->>S: lê emitente.regime e valida município x UF
    S->>T: chamada em memória (sem os campos de IBS/CBS)
    T-->>S: ICMS, DIFAL, ST, IPI, PIS, COFINS e valor_operacao

    alt regime real ou presumido
        S->>R: regime-regular (base = valor menos ICMS, PIS, COFINS)
    else regime simples
        S->>R: simples-nacional (base = valor da operação)
    else regime mei
        S-->>S: IBS/CBS NAO_APLICAVEL, sem chamar a Receita
    end

    R-->>S: CBS e IBS por item (ou erro, ex.: REG-037)
    S-->>C: JSON único: tributos atuais + ibs_cbs + totais + estado_ibs_cbs
```

## Regras que o desenho mostra

- **Ordem fixa.** As regras de `app/services/tributos/` rodam primeiro, porque a base do IBS/CBS desconta ICMS, PIS e COFINS.
- **Origem do IBS/CBS.** Vem só das calculadoras da Receita. O `app` traduz o formato e junta as respostas.
- **Sucesso parcial.** Se a Receita falhar num item, os tributos atuais voltam normalmente. Só o `ibs_cbs` daquele item traz o erro.
- **Exposição.** Só o `app` fica aberto ao cliente. O `gerador-danfse` é publicado à parte e não entra no cálculo.

## Camadas do código (`app/`)

| Pasta | Papel |
|---|---|
| `controllers/` | Rotas HTTP, tradução de erros e o CLI (`python -m app`). Não têm regra de negócio. |
| `services/` | Regras e orquestração, um arquivo por assunto: `calculo.py` (ordem do cálculo), `nota.py` (prepara e valida a entrada), `tributos_legados.py` (chama o cálculo local), `consolidacao.py` (junta o resultado), `roteamento.py`, `ibs_cbs_receita.py`, `auditoria.py`, `danfse.py`, `ncm.py`. As contas de IPI, ICMS, PIS/COFINS e a auditoria de XML ficam em `services/tributos/`. |
| `models/` | Dados: entrada e saída (`dominio.py`, `entrada.py`), formato das calculadoras (`payloads.py`), erros, regime, município e as tabelas com vigência (`tabelas.py`, lendo `app/dados/*.csv`). |
| `clients/` | HTTP para as calculadoras da Receita (um pool só, com timeout). |

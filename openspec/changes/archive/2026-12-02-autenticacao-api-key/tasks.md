# Tasks

## 1. Armazenamento de chaves

- [x] 1.1 Criar o módulo de armazenamento em SQLite (tabela `chaves` com `nome` único, `hash` indexado, `prefixo`, `situacao`, `criada_em`), com caminho vindo de `CHAVES_DB_PATH` em `app/config.py`; verificar que o arquivo e a tabela existem após a primeira execução.
- [x] 1.2 Implementar geração `anota_<ambiente>_<token>` com `secrets.token_urlsafe` e gravação só do SHA-256; verificar com teste que o valor em claro não aparece em nenhuma linha do banco.
- [x] 1.3 Implementar busca por hash, revogação por nome e listagem sem valor; verificar com teste que chave revogada e chave inexistente retornam o mesmo resultado de "não válida", e que a data de criação não muda após revogar.
- [x] 1.4 Documentar formato da chave, caminho do arquivo e política de backup em `docs/arquitetura.md`; verificar que o trecho cita `CHAVES_DB_PATH`.
- [x] 1.5 Verificar com teste que criar com nome vazio ou nome já existente é recusado e não grava linha.

## 2. Validação nas rotas

- [x] 2.1 Criar a dependência que lê `X-API-Key`, consulta o armazenamento a cada chamada e devolve `401` com o corpo padrão para ausente, desconhecida ou revogada; verificar com teste que `POST /v1/calcular` sem cabeçalho não chama as regras nem a Receita.
- [x] 2.2 Aplicar a dependência aos routers de `calculo`, `auditoria` e `danfse`, deixando a rota de saúde interna fora; verificar com teste que `POST /v1/danfse` sem chave responde `401` e não chama o `gerador-danfse`.
- [x] 2.6 Criar a rota interna `GET /_interno/validar-chave` (responde `204` com chave válida, `401` caso contrário) que só a rede interna alcança; verificar com teste que ela responde `204` e `401` nos mesmos casos da dependência.
- [x] 2.3 Ler `AUTENTICACAO_OBRIGATORIA` (padrão `false`) em `app/config.py` e aplicar a dependência só quando `true`; verificar com teste nos dois valores.
- [x] 2.4 Registrar o código `chave_ausente_ou_invalida` em `app/api/erros.py`; verificar com teste que o corpo segue o formato padrão e é idêntico para chave desconhecida e revogada.
- [x] 2.5 Atualizar `docs/api-json.md` com o cabeçalho `X-API-Key` e o `401`; verificar que um exemplo com `curl` está no documento.

## 3. Limite de falhas por IP

- [x] 3.1 Criar o contador por IP na tabela `falhas_ip` do SQLite, compartilhado entre workers (janela fixa, incremento em transação), com `LIMITE_FALHAS_POR_IP` (padrão `20`) e `JANELA_SEGUNDOS` (padrão `60`) em `app/config.py`; verificar com teste unitário que a 21ª falha do mesmo IP na janela é bloqueada.
- [x] 3.2 Aplicar a verificação de bloqueio antes da consulta de chave, com resposta `429` e `Retry-After`; verificar com teste que IP bloqueado recebe `429` mesmo com chave válida e que o armazenamento não é consultado.
- [x] 3.3 Garantir que chave válida não incrementa o contador; verificar com teste que 100 chamadas válidas do mesmo IP não recebem `429`.
- [x] 3.4 Ler o IP real de `request.client.host` e, com `IPS_PROXY_CONFIAVEIS` configurado, aceitar `X-Forwarded-For` só dessas origens (`--proxy-headers` e `--forwarded-allow-ips` no uvicorn); verificar com teste que `X-Forwarded-For` de origem não listada é ignorado.
- [x] 3.5 Registrar o `429` por IP no log, sem valor de chave; verificar com teste de log que a linha tem IP e rota e não tem o cabeçalho.
- [x] 3.6 Registrar o código `limite_excedido` (429) em `app/api/erros.py` com corpo padrão, idêntico para bloqueio por IP e para chave inválida onde o corpo não pode revelar nada; verificar com teste.

## 4. Proteção do cabeçalho em log

- [x] 4.1 Garantir que a dependência registra só nome da chave ou prefixo, rota, status e duração; verificar com teste que a linha de log não contém o valor da chave nem o hash.
- [x] 4.2 Confirmar na execução do uvicorn que o log de acesso não inclui cabeçalhos; verificar subindo o serviço e lendo a saída de uma chamada com `X-API-Key`.
- [x] 4.3 Garantir que `app/api/erros.py` não inclui cabeçalhos em resposta nem em log; verificar com teste que força erro interno em rota autenticada e procura o valor da chave em toda a saída.

## 5. Gestão por linha de comando

- [x] 5.1 Adicionar em `app/api/cli.py` os comandos `criar-chave <nome>` (imprime o valor uma única vez), `listar-chaves` e `revogar-chave <nome>`; verificar com teste de CLI que criar imprime o valor, que listar não imprime, e que revogar pelo nome marca a chave como `revogada`.
- [x] 5.2 Adicionar ao `Makefile` os alvos `chave` (pede o nome com `printf` e `read`, compatível com `sh`), `chaves` e `revogar NOME=...`; verificar que `make chave` pede o nome, imprime um valor `anota_<ambiente>_...` e que o banco guarda só o hash.
- [x] 5.3 Verificar com teste que revogar uma chave faz a próxima chamada receber `401` sem reiniciar o serviço, e que a linha continua na listagem como `revogada`.
- [x] 5.4 Documentar os comandos e os alvos do `Makefile` no README da raiz e em `docs/mapa-do-codigo.md`; verificar que cada comando citado existe em `--help` ou no `Makefile`.

## 6. Integração e entrega

- [x] 6.1 Rodar a suíte completa com `AUTENTICACAO_OBRIGATORIA=true` e verificar que os testes de cálculo passam quando a chave de teste é enviada.
- [x] 6.2 Subir o compose com volume persistente para `CHAVES_DB_PATH`, criar um cliente de teste e verificar com `curl`: `401` sem chave, `200` com chave, `401` com chave revogada, `429` após o limite de falhas por IP.
- [x] 6.3 Verificar o rollback: com `AUTENTICACAO_OBRIGATORIA=false`, a chamada sem cabeçalho volta a responder `200`.
- [x] 6.4 Adicionar o serviço `nginx` ao `docker-compose.yml` com TLS; repasse de `/v1/` ao `app` e de `/danfse/` ao `gerador-danfse` (prefixo removido); `auth_request /_interno/validar-chave` em todas as rotas públicas; `/_interno/` não repassado (404 pelo nginx); `proxy_set_header X-Forwarded-For $remote_addr;`; `client_max_body_size` acima de 5 MiB; remover `ports` públicos de `app` e o mapeamento 9001 de `gerador-danfse`. Verificar com `curl` direto na porta 9000 de fora (deve falhar), `curl http://` (deve redirecionar ou recusar), `curl https://.../danfse/api/danfse` sem chave (deve responder `401`), com chave (deve gerar o PDF) e `curl https://.../_interno/validar-chave` (deve responder `404`).
- [x] 6.6 Atualizar `docs/arquitetura.md` (remover "publicado à parte: 9001", descrever nginx e `/danfse/`) e o README do gerador (novo caminho público, com chave); verificar que os exemplos de `curl` citam `/danfse/api/danfse` e `X-API-Key`.
- [x] 6.5 Verificar com teste que `IPS_PROXY_CONFIAVEIS` contém só o IP do nginx e que um `X-Forwarded-For` enviado pelo cliente não altera o IP usado no limite por IP.

# Proposal

## Why

A API de cálculo (`app`, FastAPI na porta 9000) hoje não exige identificação de quem chama. O `gerador-danfse` (porta 9001) também não exige nada e é publicado para uso externo, conforme `api/swagger/swagger.yaml` do próprio gerador. Sem chave por cliente, não dá para saber quem fez cada chamada nem revogar um acesso sem derrubar os outros.

Ainda não está decidido como as chaves serão criadas, guardadas e rotacionadas. Esta proposta fixa o comportamento exigido e deixa a forma de gestão para o `design.md`, com recomendação.

## What Changes

- **nginx como única entrada pública**: termina TLS e repassa todas as rotas públicas. `/v1/...` vai para o `app` (porta 9000). `/danfse/...` vai para o `gerador-danfse` (porta 9001), com o prefixo removido. Só o nginx publica porta no host; `app` e `gerador-danfse` ficam na rede interna.
- **Chave obrigatória em todas as rotas públicas**: o nginx valida o cabeçalho `X-API-Key` em toda requisição, consultando uma rota interna do `app` por `auth_request`. Sem chave válida, responde `401`. Não há rota pública sem chave.
- **Caminho muda, contrato não muda**: clientes do `gerador-danfse` passam a chamar `POST /danfse/api/danfse` no mesmo host, com a mesma chave. O corpo, os parâmetros e a resposta são os mesmos do swagger.
- Toda rota de cálculo e auditoria do `app` (`POST /v1/calcular` e rotas de `auditoria`) e a rota `POST /v1/danfse` passam a exigir `X-API-Key` também no próprio `app`, como segunda verificação.
- Cada chave pertence a um cliente nomeado (ex.: `erp-principal`, `portal-x`). Revogar uma chave não afeta as outras.
- Chaves são guardadas só como hash SHA-256. O valor em claro aparece uma única vez, na criação.
- Limite de falhas de autenticação por IP: quando um IP acumula falhas (`401`) além do limite na janela, suas chamadas recebem `429` até a janela acabar, antes de qualquer consulta de chave. Só falhas contam; chave válida não é limitada por IP.
- Chaves podem ser revogadas e rotacionadas sem reiniciar o serviço. Para isso, a validação lê o armazenamento a cada chamada.
- O cabeçalho `X-API-Key` nunca aparece em log: nem o log da aplicação, nem o log de acesso do nginx ou do uvicorn, nem mensagens de erro ou traceback.
- Health checks internos do compose continuam sem chave, pela rede interna. Pelo nginx, qualquer rota de saúde pública exige chave.
- **BREAKING**: clientes que chamam o `app` ou o gerador sem cabeçalho passam a receber `401`. Clientes do gerador também precisam trocar o caminho de `/api/danfse` para `/danfse/api/danfse`. Precisam de uma chave antes de subir esta versão.

Fora de escopo nesta mudança:

- **Permissão por rota (escopos por chave).** Qualquer chave válida acessa as rotas de negócio. Sem `403` nesta versão. Se for preciso separar clientes por rota, é outra mudança.
- **Limite de uso por chave (requisições por minuto por chave).** Vai para uma mudança própria. Precisa de contador compartilhado para funcionar com mais de um worker.
- **Login de usuário final, OAuth ou JWT.** A autenticação é entre sistemas.
- **Interface gráfica de gestão de chaves.** A gestão é por linha de comando.
- **Alterações no código do `gerador-danfse`.** Ele continua sem chave; a proteção fica no nginx e no `app`.

## Capabilities

### New Capabilities

- `controle-acesso-api`: como o nginx e o `app` identificam o cliente que chama uma rota pública, e o ciclo de vida das chaves (criar, revogar, rotacionar), incluindo a proteção do cabeçalho em logs.

### Modified Capabilities

Nenhuma. Os specs existentes (`calculo-difal`, `calculo-icms-retido-st`, `auditoria-nfe-*`, `padrao-arquivo-python`) não mudam de comportamento. O JSON de saída também não muda.

## Impact

- **Infraestrutura**: `docker-compose.yml` (serviço `nginx`; remoção de `ports` públicos de `app` e do mapeamento 9001 de `gerador-danfse`), arquivo de configuração do nginx com TLS, `auth_request` e os prefixos `/v1/` e `/danfse/`.
- **Código**: `app/main.py`; routers de `app/api/calculo.py`, `app/api/auditoria.py` e `app/api/danfse.py` (dependência de autenticação e contador de falhas por IP); nova rota interna de validação, não publicada pelo nginx; `app/api/erros.py` (corpo do `401` e do `429`); `app/api/cli.py` (`criar-chave`, `listar-chaves`, `revogar-chave`); `Makefile` (alvos `chave`, `chaves` e `revogar`); `app/config.py` (caminho do armazenamento, flag de obrigatoriedade, `LIMITE_FALHAS_POR_IP`, `JANELA_SEGUNDOS` e `IPS_PROXY_CONFIAVEIS`).
- **Armazenamento**: arquivo SQLite com uma tabela `chaves` (nome, hash, prefixo, situação, data de criação) e uma tabela `falhas_ip` (contador de `401` por IP, compartilhado entre workers). Forma detalhada no `design.md`.
- **Clientes**: ERP, demais sistemas e clientes do gerador passam a enviar `X-API-Key`. Clientes do gerador trocam o caminho. Mudança de contrato HTTP, a comunicar antes do deploy.
- **Docs**: `docs/api-json.md`, `docs/arquitetura.md` (remover "publicado à parte: 9001"), `docs/mapa-do-codigo.md`, README da raiz e README do gerador citam o cabeçalho, os códigos `401` e `429`, os comandos da CLI, os alvos do `Makefile`, o nginx e o novo caminho do DANFE.
- **Testes**: chave válida, ausente, desconhecida, revogada; rotação; chave em claro ausente do banco; limite de falhas por IP (bloqueio, chave válida não contada, `X-Forwarded-For` forjado ignorado); cabeçalho ausente de qualquer saída de log; portas internas inacessíveis de fora do nginx; `/danfse/api/danfse` sem chave retorna `401`; `/danfse/api/danfse` com chave gera o PDF; health interno sem chave.

# make up      sobe a stack (build + docker compose up)
# make update  git pull nos 3 repositórios da Receita e sobe a stack de novo
# make down    derruba a stack
# make logs    segue os logs de todos os serviços (ou só um: make logs S=app)
# make chave  cria uma chave de API (pede o nome) e mostra o valor uma única vez
# make chaves lista as chaves (nome, prefixo, situação, data), sem o valor
# make revogar NOME=<nome>  revoga a chave pelo nome

REPOS := calculadora-rtc-gerador-danfse calculadora-rtc-regime-regular calculadora-rtc-simples-nacional

.PHONY: up update down logs chave chaves revogar

up:
	docker compose up -d --build

update:
	$(foreach r,$(REPOS),git -C $(r) pull --ff-only &&) true
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=100 $(S)

chave:
	@printf "Nome da chave: "; read nome; docker compose exec app python -m app.acesso.cli criar-chave "$$nome"

chaves:
	docker compose exec app python -m app.acesso.cli listar-chaves

revogar:
	docker compose exec app python -m app.acesso.cli revogar-chave $(NOME)

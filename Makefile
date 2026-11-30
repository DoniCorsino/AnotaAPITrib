# make up      sobe a stack (build + docker compose up)
# make update  git pull nos 3 repositórios da Receita e sobe a stack de novo
# make down    derruba a stack

REPOS := calculadora-rtc-gerador-danfse calculadora-rtc-regime-regular calculadora-rtc-simples-nacional

.PHONY: up update down

up:
	docker compose up -d --build

update:
	$(foreach r,$(REPOS),git -C $(r) pull --ff-only &&) true
	docker compose up -d --build

down:
	docker compose down

.PHONY: up down models test

up:
	docker compose up -d --build

down:
	docker compose down

models:
	docker compose run --rm --build models

test:
	docker compose run --rm --build --no-deps -v ./apps/api:/app api python -B -m unittest
	cd apps/web && npm test

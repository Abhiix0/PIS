.PHONY: up up-detached down migrate test-backend test-ui lint-backend tauri-build

COMPOSE = docker compose -f deploy/docker-compose.yml

# NexGauge stack only. The legacy root docker-compose.yml is not used here.
up:
	$(COMPOSE) up --build

up-detached:
	$(COMPOSE) up --build -d

down:
	$(COMPOSE) down

migrate:
	$(COMPOSE) exec api alembic upgrade head

test-backend:
	cd backend && python -m pytest

lint-backend:
	cd backend && ruff check src tests && ruff format --check src tests && mypy src && lint-imports

test-ui:
	cd apps/desktop && npm run typecheck && npm run lint && npm run format && npm test

tauri-build:
	cd apps/desktop && npm run tauri:build

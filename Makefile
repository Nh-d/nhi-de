.PHONY: help up down build logs ps db-up be-install be-rust be-migrate be-dev be-worker be-test be-lint fe-install fe-dev fe-build fe-lint clean

ifeq ($(OS),Windows_NT)
    DETECTED_OS := Windows
    SYS_PYTHON  ?= python
else
    DETECTED_OS := $(shell uname -s 2>/dev/null || echo Unknown)
    SYS_PYTHON  ?= python3
endif

help:
	@echo "Nhị Đệ - AI Scientific Research Assistant (RAG + NMF)"
	@echo "  OS detected : $(DETECTED_OS)"
	@echo ""
	@echo "Docker Compose:"
	@echo "  make up          Start full stack (postgres+pgvector, redis, be, worker, fe)"
	@echo "  make db-up       Start only postgres (pgvector) and redis for local dev"
	@echo "  make down        Stop all containers"
	@echo "  make build       Rebuild Docker images"
	@echo "  make logs        Follow container logs"
	@echo ""
	@echo "Backend (uv / Python 3.14t no-GIL):"
	@echo "  make be-install  Full BE setup: .env + be/envs (uv) + deps + build Rust nmf_rs"
	@echo "                   (add RUST=0 to skip Rust, TOOL=venv|conda to change tool)"
	@echo "  make be-rust     Rebuild Rust nmf_rs into be/envs (after editing be/rust)"
	@echo "  make be-migrate  Run Alembic migrations (includes pgvector extension)"
	@echo "  make be-dev      Run FastAPI dev server on :8000"
	@echo "  make be-worker   Run Celery background worker"
	@echo "  make be-test     Run pytest"
	@echo "  make be-lint     Run ruff check"
	@echo ""
	@echo "Frontend (npm / Node v24.24.0):"
	@echo "  make fe-install  Install FE dependencies via npm"
	@echo "  make fe-dev      Run Next.js dev server on :3000"
	@echo "  make fe-build    Build Next.js production bundle"
	@echo "  make fe-lint     Run ESLint & TypeScript check"

up:
	docker compose up -d --build

db-up:
	docker compose up -d postgres redis

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f

ps:
	docker compose ps

be-install:
	$(MAKE) -C be install

be-rust:
	$(MAKE) -C be rust-build

be-migrate:
	$(MAKE) -C be migrate

be-dev:
	$(MAKE) -C be dev

be-worker:
	$(MAKE) -C be worker

be-test:
	$(MAKE) -C be test

be-lint:
	$(MAKE) -C be lint

fe-install:
	cd fe && npm install

fe-dev:
	cd fe && npm run dev

fe-build:
	cd fe && npm run build

fe-lint:
	cd fe && npm run lint && npm run typecheck

clean:
	$(SYS_PYTHON) -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ['be/envs', 'be/.pytest_cache', 'be/.ruff_cache', 'fe/.next', 'fe/node_modules']]"

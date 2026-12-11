.PHONY: help install-uv install-venv install-conda check-gil dev worker migrate makemigrations rollback history current test lint format clean

ENV_DIR := envs
PYTHON_VERSION ?= 3.14t
APP_HOST ?= 0.0.0.0
APP_PORT ?= 8000
CELERY_LOGLEVEL ?= info

# ==========================================
# OS Detection (Linux / macOS / Windows)
# ==========================================
ifeq ($(OS),Windows_NT)
    DETECTED_OS := Windows
    ENV_BIN_DIR := $(ENV_DIR)/Scripts
    ENV_PYTHON  := $(ENV_BIN_DIR)/python.exe
    ENV_PIP     := $(ENV_BIN_DIR)/pip.exe
    SYS_PYTHON  ?= python
    VENV_PYTHON ?= py -3.14t
    EXE_EXT     := .exe
else
    DETECTED_OS := $(shell uname -s 2>/dev/null || echo Unknown)
    ENV_BIN_DIR := $(ENV_DIR)/bin
    ENV_PYTHON  := $(ENV_BIN_DIR)/python
    ENV_PIP     := $(ENV_BIN_DIR)/pip
    SYS_PYTHON  ?= python3
    VENV_PYTHON ?= python3.14t
    EXE_EXT     :=
endif

ifneq ($(wildcard $(ENV_PYTHON)),)
    BIN := $(ENV_BIN_DIR)/
else
    BIN :=
endif

help:
	@echo "Nhị Đệ Backend - Makefile"
	@echo "  OS detected : $(DETECTED_OS)"
	@echo "  Virtual env : ./$(ENV_DIR) ($(ENV_BIN_DIR))"
	@echo "  Python      : $(PYTHON_VERSION) (no-GIL)"
	@echo ""
	@echo "Setup (chọn 1 trong 3):"
	@echo "  make install-uv      Tạo ./$(ENV_DIR) với $(PYTHON_VERSION) bằng uv và cài dependencies"
	@echo "  make install-venv    Tạo ./$(ENV_DIR) với $(VENV_PYTHON) -m venv và cài dependencies"
	@echo "  make install-conda   Tạo ./$(ENV_DIR) với python-freethreading=3.14 (conda-forge)"
	@echo "  make check-gil       Kiểm tra Python version & trạng thái GIL (False = đã bỏ GIL)"
	@echo ""
	@echo "Run App & Worker:"
	@echo "  make dev             Chạy FastAPI server (port $(APP_PORT))"
	@echo "  make worker          Chạy Celery background worker"
	@echo ""
	@echo "Database (Alembic):"
	@echo "  make migrate         Chạy alembic upgrade head"
	@echo "  make makemigrations m=\"...\"  Tạo revision mới (--autogenerate)"
	@echo "  make rollback        Rollback 1 version (alembic downgrade -1)"
	@echo "  make current         Xem revision hiện tại"
	@echo "  make history         Xem lịch sử migration"
	@echo ""
	@echo "Quality:"
	@echo "  make test            Chạy pytest"
	@echo "  make lint            Chạy ruff check"
	@echo "  make format          Chạy ruff check --fix"
	@echo "  make clean           Xóa ./$(ENV_DIR) và cache"

install-uv: export UV_PROJECT_ENVIRONMENT := $(ENV_DIR)
install-uv:
	uv python install $(PYTHON_VERSION)
	uv sync --python $(PYTHON_VERSION)

install-venv:
	$(VENV_PYTHON) -m venv $(ENV_DIR)
	$(ENV_PYTHON) -m pip install --upgrade pip
	$(ENV_PIP) install -r requirements.txt

install-conda:
	conda create -p ./$(ENV_DIR) -c conda-forge python=3.14 python-freethreading -y
	$(ENV_PYTHON) -m pip install --upgrade pip
	$(ENV_PIP) install -r requirements.txt

check-gil:
	$(BIN)python$(EXE_EXT) -c "import sys; print('OS:', '$(DETECTED_OS)'); print('Python:', sys.version); print('GIL enabled:', sys._is_gil_enabled())"

dev:
	$(BIN)uvicorn$(EXE_EXT) app.main:app --reload --host $(APP_HOST) --port $(APP_PORT)

worker:
ifeq ($(DETECTED_OS),Windows)
	$(BIN)celery$(EXE_EXT) -A app.workers.celery_app.celery_app worker --loglevel=$(CELERY_LOGLEVEL) --pool=solo
else
	$(BIN)celery$(EXE_EXT) -A app.workers.celery_app.celery_app worker --loglevel=$(CELERY_LOGLEVEL)
endif

migrate:
	$(BIN)alembic$(EXE_EXT) upgrade head

makemigrations:
ifndef m
	$(error Lỗi: truyền message qua make makemigrations m="mo ta")
endif
	$(BIN)alembic$(EXE_EXT) revision --autogenerate -m "$(m)"

rollback:
	$(BIN)alembic$(EXE_EXT) downgrade -1

current:
	$(BIN)alembic$(EXE_EXT) current

history:
	$(BIN)alembic$(EXE_EXT) history --verbose

test:
	$(BIN)pytest$(EXE_EXT)

lint:
	$(BIN)ruff$(EXE_EXT) check .

format:
	$(BIN)ruff$(EXE_EXT) check --fix .

clean:
	$(SYS_PYTHON) -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ['$(ENV_DIR)', '.pytest_cache', '.ruff_cache']]"

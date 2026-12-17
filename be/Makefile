.PHONY: help install install-env install-uv install-venv install-conda env-file \
	rust-check rust-build rust-test rust-wheel rust-clean check-rust check-gil dev worker migrate makemigrations rollback history current test lint format clean

ENV_DIR := envs
PYTHON_VERSION ?= 3.14t
APP_HOST ?= 0.0.0.0
APP_PORT ?= 8000
CELERY_LOGLEVEL ?= info
# make install TOOL=uv|venv|conda   (mặc định: uv)
TOOL ?= uv
# make install RUST=0 để bỏ qua bước build thư viện Rust (máy chưa cài Rust)
RUST ?= 1
RUST_DIR := rust
RUST_MODULE := nmf_rs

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

# maturin: ưu tiên chạy qua uvx (không cần cài), nếu không có uv thì cài vào envs
ifneq ($(shell uv --version 2>/dev/null),)
    MATURIN ?= uvx maturin
    MATURIN_FROM_ENV :=
else
    MATURIN ?= $(abspath $(ENV_BIN_DIR))/maturin$(EXE_EXT)
    MATURIN_FROM_ENV := 1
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
	@echo "Setup nhanh (1 lệnh):"
	@echo "  make install                 .env + ./$(ENV_DIR) (uv) + dependencies + build Rust $(RUST_MODULE) + kiểm tra"
	@echo "  make install TOOL=venv|conda Như trên nhưng tạo env bằng venv / conda"
	@echo "  make install RUST=0          Bỏ qua bước build Rust (máy chưa cài Rust)"
	@echo ""
	@echo "Setup từng bước (chọn 1 trong 3):"
	@echo "  make install-uv      Tạo ./$(ENV_DIR) với $(PYTHON_VERSION) bằng uv và cài dependencies"
	@echo "  make install-venv    Tạo ./$(ENV_DIR) với $(VENV_PYTHON) -m venv và cài dependencies"
	@echo "  make install-conda   Tạo ./$(ENV_DIR) với python-freethreading=3.14 (conda-forge)"
	@echo "  make env-file        Tạo .env từ .env.example (nếu chưa có)"
	@echo "  make check-gil       Kiểm tra Python version & trạng thái GIL (False = đã bỏ GIL)"
	@echo ""
	@echo "Rust NMF ($(RUST_DIR)/ -> import $(RUST_MODULE)):"
	@echo "  make rust-build      Build (release) & cài $(RUST_MODULE) vào ./$(ENV_DIR) - chạy lại sau mỗi lần sửa code Rust"
	@echo "  make check-rust      Kiểm tra import $(RUST_MODULE) & trạng thái GIL"
	@echo "  make rust-test       Chạy cargo test"
	@echo "  make rust-wheel      Build file .whl vào $(RUST_DIR)/target/wheels/"
	@echo "  make rust-clean      Xóa thư mục build $(RUST_DIR)/target"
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

# ==========================================
# Setup 1 lệnh
# ==========================================
install: env-file install-env
ifeq ($(RUST),1)
	$(MAKE) rust-build
	$(MAKE) check-rust
else
	@echo ">> Bỏ qua build Rust (RUST=0)"
endif
	$(MAKE) check-gil
	@echo ">> Setup xong. Chạy: make migrate && make dev"

install-env:
	$(MAKE) install-$(TOOL)

env-file:
	@$(SYS_PYTHON) -c "import os, shutil; e = os.path.exists('.env'); e or shutil.copy('.env.example', '.env'); print('>> .env đã tồn tại, giữ nguyên' if e else '>> Đã tạo .env từ .env.example')"

# --inexact: giữ lại các package cài ngoài uv.lock (vd: nmf_rs từ maturin develop),
# nếu không uv sync sẽ gỡ nmf_rs mỗi lần chạy
install-uv: export UV_PROJECT_ENVIRONMENT := $(ENV_DIR)
install-uv:
	uv python install $(PYTHON_VERSION)
	uv sync --inexact --python $(PYTHON_VERSION)

install-venv:
	$(VENV_PYTHON) -m venv $(ENV_DIR)
	$(ENV_PYTHON) -m pip install --upgrade pip
	$(ENV_PIP) install -r requirements.txt

install-conda:
	conda create -p ./$(ENV_DIR) -c conda-forge python=3.14 python-freethreading -y
	$(ENV_PYTHON) -m pip install --upgrade pip
	$(ENV_PIP) install -r requirements.txt

# ==========================================
# Rust NMF (PyO3 + maturin)
# ==========================================
rust-check:
	@cargo --version >/dev/null 2>&1 || { echo "Lỗi: chưa cài Rust (cargo). Cài: curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh"; echo "Hoặc bỏ qua bước Rust: make install RUST=0"; exit 1; }
	@test -f $(ENV_PYTHON) || { echo "Lỗi: chưa có ./$(ENV_DIR). Chạy make install-$(TOOL) trước."; exit 1; }

# maturin develop cài vào env được chỉ định bởi VIRTUAL_ENV (đường dẫn tuyệt đối,
# tránh cảnh báo "Unexpected value in sys.prefix")
rust-build: export VIRTUAL_ENV := $(abspath $(ENV_DIR))
rust-build: rust-check
ifdef MATURIN_FROM_ENV
	$(ENV_PYTHON) -m pip install -q "maturin>=1.16,<2.0"
endif
	cd $(RUST_DIR) && $(MATURIN) develop --release

check-rust:
	$(BIN)python$(EXE_EXT) -c "import sys, $(RUST_MODULE); print('$(RUST_MODULE):', $(RUST_MODULE).__file__); print('GIL enabled:', sys._is_gil_enabled())"

rust-test:
	cd $(RUST_DIR) && cargo test

rust-wheel: rust-check
	cd $(RUST_DIR) && $(MATURIN) build --release --interpreter $(abspath $(ENV_PYTHON))

rust-clean:
	cd $(RUST_DIR) && cargo clean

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

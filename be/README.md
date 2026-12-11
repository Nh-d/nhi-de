# Nhị Đệ — Backend (FastAPI + PostgreSQL/pgvector + NMF + Celery)

Backend chịu trách nhiệm:
- **Flow 1 (Ingestion & NMF Factorization):** Bóc tách PDF (`pypdf`), cào web từ Google Search (`Serper.dev` + `Trafilatura`), phân mảnh `chunks` (400–600 tokens, overlap 15%), vector hóa `TfidfVectorizer` (10.000D) và phân rã ma trận **NMF** 2 tầng (Global $k=128$ lưu `pgvector`, Project-level $k=5\text{--}8$ trích xuất từ khóa từ $H$ và trọng số từ $W$).
- **Flow 2 (Topic-Guided RAG Query):** Chiếu câu truy vấn qua `nmf_global.transform()`, tìm Cosine Similarity trên `pgvector` (có fallback `Full-Text Search` khi $\Vert q_{\text{nmf}} \Vert_2 = 0$), lọc đa dạng theo `dominant_topic_id` xuống Top 6 chunks và Stream câu trả lời qua **SSE**.

---

## 1. Yêu cầu môi trường

- **Python:** `3.14t` — bản **Free-Threaded (bỏ khóa GIL, PEP 703/779)**, xem `.python-version`.
  > Lưu ý: Bản `3.14` / `3.14.11` thông thường (không có hậu tố `t`) **vẫn bật GIL**. Cần dùng đúng `3.14t` (hoặc `python-freethreading=3.14` trên `conda-forge`) để tắt GIL mặc định.
- **PostgreSQL:** `17` có cài sẵn extension `pgvector` (kết nối thuần async qua `asyncpg` + connection pooling)
- **Redis:** `7.x` (làm broker/backend cho Celery worker)

Nếu chưa có PostgreSQL và Redis local, có thể bật nhanh từ thư mục gốc bằng Docker:

```bash
cd ..
docker compose up -d postgres redis
cd be
```

---

## 2. Cấu hình biến môi trường

```bash
cp .env.example .env
```

Chỉnh sửa các key trong `.env` nếu cần dùng Google Search & LLM:
- `DATABASE_URL`: Chuỗi kết nối PostgreSQL thuần async (`postgresql+asyncpg://...`).
- `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`, `DB_POOL_PRE_PING`, `DB_WORKER_POOL_SIZE`, `DB_WORKER_MAX_OVERFLOW`: Tham số connection pooling cho FastAPI và Celery worker.
- `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`: Kết nối Redis.
- `SERPER_API_KEY`: API Key của Serper.dev cho luồng thu thập Google Search.
- `GEMINI_API_KEY` hoặc `OPENAI_API_KEY` & `LLM_PROVIDER`: Cấu hình LLM tổng hợp báo cáo.

---

## 3. Tạo môi trường ảo `envs` & Cài đặt thư viện (Chọn 1 trong 3 cách)

Cả 3 công cụ dưới đây đều thống nhất tạo môi trường ảo tại thư mục **`be/envs`** để dùng chung với `be/Makefile`.

### Cách 1: Dùng `uv` (Khuyên dùng)

#### Cài đặt `uv` (nếu chưa có)
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

#### Tạo virtual environment `envs` (Python 3.14t no-GIL) và cài đặt thư viện
```bash
# Cài đúng phiên bản Free-Threaded Python 3.14t (bỏ khóa GIL)
uv python install 3.14t

# Tạo virtual env tên ./envs và cài toàn bộ packages từ pyproject.toml
UV_PROJECT_ENVIRONMENT=envs uv sync --python 3.14t
# (Hoặc dùng Makefile: make install-uv)
```

Hoặc nếu muốn tạo trực tiếp bằng `uv venv` và cài từ `requirements.txt`:
```bash
uv venv envs --python 3.14t
source envs/bin/activate
uv pip install -r requirements.txt
```

---

### Cách 2: Dùng `conda`

#### Tạo virtual environment `envs` với bản Free-Threaded (`python-freethreading`) và cài thư viện
```bash
# Tạo env tại thư mục ./envs từ kênh conda-forge (bản 3.14 bỏ GIL)
conda create -p ./envs -c conda-forge python=3.14 python-freethreading -y
conda activate ./envs

# Cài đặt thư viện
pip install --upgrade pip
pip install -r requirements.txt
# (Hoặc chạy nhanh bằng Makefile: make install-conda)
```

> Nếu thích dùng tên global thay vì đường dẫn `./envs`, có thể chạy `conda create -n envs -c conda-forge python=3.14 python-freethreading -y && conda activate envs` rồi `pip install -r requirements.txt`.

---

### Cách 3: Dùng `venv` mặc định của Python

Đảm bảo hệ thống đã cài sẵn binary **`python3.14t`** (biên dịch kèm `--disable-gil`, kiểm tra bằng `python3.14t -VV`):

```bash
# Tạo virtual environment tại ./envs bằng python3.14t
python3.14t -m venv envs

# Kích hoạt môi trường:
# Linux / macOS:
source envs/bin/activate
# Windows (PowerShell):
# .\envs\Scripts\Activate.ps1

# Cài đặt thư viện
pip install --upgrade pip
pip install -r requirements.txt
# (Hoặc chạy nhanh bằng Makefile: make install-venv)
```

---

### Cách kích hoạt (Activate) môi trường `envs`

> Nếu bạn chạy app/worker qua `make dev`, `make worker`, `make migrate`, `make test`..., bạn **không cần activate thủ công** vì `be/Makefile` tự động gọi đúng binary trong `./envs/bin/` (Linux/macOS) hoặc `./envs/Scripts/` (Windows).
> Khi cần chạy trực tiếp lệnh `python`, `uvicorn`, `celery`, `alembic`, `pytest` trong terminal, hãy activate `envs` tương ứng theo công cụ và hệ điều hành:

#### 1. Với `uv` hoặc `venv`
- **Linux (Fedora, Ubuntu, WSL) / macOS:**
  ```bash
  source envs/bin/activate
  ```
- **Windows (PowerShell):**
  ```powershell
  .\envs\Scripts\Activate.ps1
  ```
  *(Nếu PowerShell báo lỗi ExecutionPolicy, chạy 1 lần: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`)*
- **Windows (Command Prompt - CMD):**
  ```bat
  envs\Scripts\activate.bat
  ```
- **Windows (Git Bash):**
  ```bash
  source envs/Scripts/activate
  ```
- **Thoát môi trường:**
  ```bash
  deactivate
  ```

#### 2. Với `conda`
- **Linux / macOS / Windows (Anaconda Prompt, PowerShell, Bash):**
  ```bash
  conda activate ./envs
  # (Hoặc `conda activate envs` nếu bạn tạo bằng `-n envs`)
  ```
- **Thoát môi trường:**
  ```bash
  conda deactivate
  ```

### Kiểm tra trạng thái bỏ khóa GIL
```bash
make check-gil
# Hoặc trực tiếp:
./envs/bin/python -c "import sys; print(sys.version); print('GIL enabled:', sys._is_gil_enabled())"
# Kết quả kỳ vọng: GIL enabled: False
```

> **Lưu ý về C-extensions:** Nếu import thư viện C bên thứ 3 chưa đánh dấu tương thích free-threading (`Py_MOD_GIL_NOT_USED`), Python runtime có thể tự bật lại GIL để đảm bảo an toàn bộ nhớ. Có thể ép tắt để kiểm thử với `PYTHON_GIL=0` hoặc `python -X gil=0`.

---

## 4. Chạy App, Worker, Test bằng Makefile (Hỗ trợ Linux / macOS / Windows)

`be/Makefile` tự động nhận diện hệ điều hành (`Linux`, `Darwin`/macOS, `Windows`):
- Trên **Linux / macOS**: tự động dùng `./envs/bin/` (`.venv`/`envs` chuẩn POSIX).
- Trên **Windows**: tự động dùng `./envs/Scripts/*.exe`, và riêng Celery worker tự thêm `--pool=solo` (do `prefork` không chạy trên Windows).
- Nếu dùng Windows mà chưa có `make`, bạn có thể chạy qua **Git Bash** / **WSL**, hoặc cài GNU Make (`winget install ezwinports.make` / `choco install make`).

```bash
# 1. Chạy migration DB (tạo extension pgvector & các bảng)
make migrate

# 2. Terminal 1 — Chạy FastAPI server (http://localhost:8000)
make dev

# 3. Terminal 2 — Chạy Celery background worker (xử lý ingestion & NMF)
make worker
```

Các lệnh hữu ích khác trong `be/Makefile`:
```bash
make test       # Chạy unit tests (pytest)
make lint       # Kiểm tra code style (ruff check .)
make format     # Tự động format/fix lint (ruff check --fix .)
make help       # Xem toàn bộ các target hỗ trợ
```

### Chạy thủ công không qua Makefile (nếu đã activate `envs`)
```bash
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
celery -A app.workers.celery_app.celery_app worker --loglevel=info
pytest
ruff check .
```

*(Nếu dùng `uv` mà không activate `envs`, thêm `UV_PROJECT_ENVIRONMENT=envs uv run ...` trước các lệnh trên).*

---

## 5. Quản lý Database Migration với Alembic

> Khi dùng Makefile tại `be/`, các lệnh phổ biến đã có sẵn shortcut (`make migrate`, `make makemigrations m="..."`, `make rollback`, `make current`, `make history`). Dưới đây là các lệnh `alembic` đầy đủ (chạy sau khi đã activate `envs`, hoặc qua `./envs/bin/alembic`).

### 5.1. Kiểm tra trạng thái & lịch sử migration
```bash
# Xem revision hiện tại đang áp dụng trên DB
alembic current       # hoặc: make current

# Xem toàn bộ lịch sử các phiên bản migration
alembic history --verbose   # hoặc: make history

# Xem các branch/head hiện có
alembic heads
```

### 5.2. Tạo phiên bản (version) migration mới
Sau khi chỉnh sửa hoặc thêm model trong `app/models/` (nhớ export model mới vào `app/models/__init__.py` để `alembic/env.py` nhận diện):

```bash
# Tự động sinh file migration từ thay đổi trong ORM models
alembic revision --autogenerate -m "mo ta thay doi ngan gon"
# Hoặc: make makemigrations m="mo ta thay doi ngan gon"

# Hoặc tạo file migration trống để tự viết SQL / Python thủ công (ví dụ: thêm extension, index đặc biệt)
alembic revision -m "mo ta thay doi thu cong"
```

> **Lưu ý:** Sau khi chạy `--autogenerate`, luôn mở file vừa sinh trong `alembic/versions/` để kiểm tra lại hàm `upgrade()` và `downgrade()` (đặc biệt với kiểu `Vector(128)` của `pgvector` hoặc `TSVECTOR` / `HNSW` index) trước khi chạy lên DB.

### 5.3. Áp dụng / Update migration (Upgrade)
```bash
# Cập nhật DB lên phiên bản mới nhất (khuyên dùng)
alembic upgrade head    # hoặc: make migrate

# Chỉ chạy tiến thêm 1 phiên bản tiếp theo
alembic upgrade +1

# Cập nhật tới một revision cụ thể
alembic upgrade <revision_id>
```

### 5.4. Rollback migration (Downgrade)
```bash
# Lùi lại 1 phiên bản gần nhất
alembic downgrade -1    # hoặc: make rollback

# Rollback về một revision cụ thể
alembic downgrade <revision_id>

# Rollback toàn bộ schema về trạng thái trắng ban đầu (cẩn trọng!)
alembic downgrade base
```

---

## 6. Chạy bằng Docker

```bash
docker build --build-arg PYTHON_VERSION=3.14t -t nhide-be .
docker run --env-file .env -p 8000:8000 nhide-be
```

---

## 7. Cấu trúc thư mục Backend

```text
be/
├── alembic/
│   ├── versions/            # Alembic migrations (0001_init_pgvector: extension vector + schema)
│   ├── env.py               # Alembic environment cấu hình từ app.core.config & app.models.Base
│   └── script.py.mako       # Template sinh migration mới
├── alembic.ini              # Cấu hình Alembic
├── app/
│   ├── api/v1/routes/       # Endpoints v1: health, projects, ingestion, query (SSE)
│   ├── core/                # Config (.env) & SQLAlchemy async database + connection pooling
│   ├── models/              # ORM models tách riêng (base, project, resource, project_topic, document_chunk)
│   ├── schemas/             # Pydantic request/response schemas
│   ├── services/            # Chunker, Extractor (pypdf/Trafilatura), NMF Pipeline, Query Engine
│   ├── workers/             # Celery app & background ingestion tasks
│   └── main.py              # FastAPI entrypoint
├── tests/                   # Unit tests cho NMF, chunking và API
├── .env.example             # Mẫu biến môi trường
├── .python-version          # 3.14t (Free-Threaded / no-GIL)
├── Dockerfile               # Docker image cho Backend
├── Makefile                 # Lệnh cài đặt, chạy dev/worker, migrate, test, lint
├── pyproject.toml           # Metadata & dependencies chuẩn uv/PEP 621
├── requirements.txt         # Danh sách package cho pip/conda/venv
└── README.md                # Tài liệu hướng dẫn Backend
```

---

## 8. Kiểm tra API nhanh

- Swagger UI: http://localhost:8000/docs
- Health Check: http://localhost:8000/api/v1/health

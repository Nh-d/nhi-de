# Nhị Đệ — Backend (FastAPI + PostgreSQL/pgvector + NMF + Celery)

Backend chịu trách nhiệm:
- **Flow 1 (Ingestion & NMF Factorization):** Bóc tách PDF (`pypdf`), cào web từ Google Search (`Serper.dev` + `Trafilatura`), phân mảnh `chunks` (400–600 tokens, overlap 15%), vector hóa `TfidfVectorizer` (10.000D) và phân rã ma trận **NMF** 2 tầng (Global $k=128$ lưu `pgvector`, Project-level $k=5\text{--}8$ trích xuất từ khóa từ $H$ và trọng số từ $W$).
- **Flow 2 (Topic-Guided RAG Query):** Chiếu câu truy vấn qua `nmf_global.transform()`, tìm Cosine Similarity trên `pgvector` (có fallback `Full-Text Search` khi $\Vert q_{\text{nmf}} \Vert_2 = 0$), lọc đa dạng theo `dominant_topic_id` xuống Top 6 chunks và Stream câu trả lời qua **SSE**.

---

## ⚡ Cài đặt nhanh (1 lệnh)

Yêu cầu: đã cài [`uv`](https://docs.astral.sh/uv/) và [Rust (`cargo`)](https://rustup.rs) — xem mục 1 và mục 7.1.

```bash
cd be
make install
```

Lệnh `make install` tự động thực hiện:
1. Tạo `.env` từ `.env.example` (nếu chưa có, **không ghi đè** `.env` đang có).
2. Cài Python `3.14t` (no-GIL), tạo `./envs` và cài toàn bộ dependencies (`uv sync`).
3. Build thư viện Rust `be/rust` (bản release) và cài module `nmf_rs` vào `./envs`.
4. Kiểm tra `import nmf_rs` và xác nhận `GIL enabled: False`.

Các biến tùy chọn:

| Lệnh | Ý nghĩa |
|---|---|
| `make install` | Mặc định: dùng `uv` + build Rust |
| `make install TOOL=venv` | Tạo env bằng `python3.14t -m venv` (cài từ `requirements.txt`) |
| `make install TOOL=conda` | Tạo env bằng `conda` (`python-freethreading`) |
| `make install RUST=0` | Bỏ qua bước build Rust (máy chưa cài Rust) |

Từ thư mục gốc của repo có thể chạy tương đương: `make be-install` (cũng nhận `RUST=0`, `TOOL=...`).

Sau đó: sửa key trong `.env` (mục 2), rồi `make migrate && make dev` (mục 4).

> Các mục 2–3 bên dưới mô tả từng bước thủ công, chỉ cần đọc khi muốn tự cài hoặc gặp lỗi.

---

## 1. Yêu cầu môi trường

- **Python:** `3.14t` — bản **Free-Threaded (bỏ khóa GIL, PEP 703/779)**, xem `.python-version`.
  > Lưu ý: Bản `3.14` / `3.14.11` thông thường (không có hậu tố `t`) **vẫn bật GIL**. Cần dùng đúng `3.14t` (hoặc `python-freethreading=3.14` trên `conda-forge`) để tắt GIL mặc định.
- **PostgreSQL:** `17` có cài sẵn extension `pgvector` (kết nối thuần async qua `asyncpg` + connection pooling)
- **Redis:** `7.x` (làm broker/backend cho Celery worker)
- **Rust:** toolchain `stable` (`cargo`, `rustc`) để build thư viện NMF `be/rust` — xem mục 7.1. Không bắt buộc nếu cài bằng `make install RUST=0`.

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
- `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`: Cấu hình LLM tổng hợp báo cáo qua OpenAI SDK (dùng được cho cả Gemini với `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/`, OpenAI với `https://api.openai.com/v1`, hoặc Ollama/vLLM).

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
# --inexact: không gỡ các package cài ngoài uv.lock (vd: nmf_rs build từ Rust)
UV_PROJECT_ENVIRONMENT=envs uv sync --inexact --python 3.14t
# (Hoặc dùng Makefile: make install-uv)
```

> ⚠️ `uv sync` **không có** `--inexact` sẽ **gỡ `nmf_rs`** (vì `nmf_rs` không nằm trong `uv.lock`). Nếu lỡ chạy, build lại bằng `make rust-build`.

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

# Thư viện Rust NMF (be/rust -> import nmf_rs), xem mục 7
make rust-build # Build release & cài nmf_rs vào ./envs (chạy lại sau mỗi lần sửa code Rust)
make check-rust # Kiểm tra import nmf_rs & trạng thái GIL
make rust-test  # cargo test
make rust-wheel # Build file .whl vào rust/target/wheels/
make rust-clean # Xóa thư mục build rust/target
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

## 7. Thư viện NMF viết bằng Rust (`be/rust`)

Thư mục `be/rust/` chứa crate Rust cài đặt thuật toán NMF tùy chỉnh. Crate được biên dịch thành **Python extension** (file `.so` / `.pyd`) bằng [PyO3](https://pyo3.rs) + [maturin](https://www.maturin.rs), sau đó `import` trực tiếp trong Python như một thư viện bình thường (nhận/trả `numpy.ndarray`).

> Crate phải nằm **bên trong `be/`** vì Docker build với `context: ./be` (xem `docker-compose.yml`), thư mục ngoài `be/` sẽ không được `COPY` vào image.

### 7.1. Cài đặt công cụ

```bash
# Rust toolchain (cargo, rustc)
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
rustup update stable

# maturin: không cần cài global, chạy qua uvx
uvx maturin --version
# (Hoặc: pip install maturin trong envs)
```

### 7.2. Cấu hình crate (chỉ làm 1 lần)

`be/rust/Cargo.toml`: thêm mục `[lib]` để build ra Python extension. `name` chính là tên module khi `import` trong Python:

```toml
[package]
name = "nmf_rs"
version = "0.1.0"
edition = "2024"

[lib]
name = "nmf_rs"            # Python: import nmf_rs
crate-type = ["cdylib"]    # build ra thư viện động cho Python

[dependencies]
pyo3 = "0.30"              # pyo3 và numpy PHẢI cùng phiên bản (0.30)
numpy = "0.30"
ndarray = "0.17"
```

`be/rust/pyproject.toml`: khai báo maturin làm build backend:

```toml
[build-system]
requires = ["maturin>=1.16,<2.0"]
build-backend = "maturin"

[project]
name = "nmf_rs"
requires-python = ">=3.14"
dynamic = ["version"]
```

`be/rust/src/lib.rs`: module Python phải khai báo `gil_used = false`, nếu không Python 3.14t sẽ **tự bật lại GIL** khi import:

```rust
use pyo3::prelude::*;

#[pymodule(gil_used = false)] // bắt buộc với Free-Threaded Python 3.14t
mod nmf_rs {
    use pyo3::prelude::*;
    // #[pyfunction] fn nmf(...) { ... }
}
```

> **Không** bật feature `abi3` của pyo3: Python free-threaded (`3.14t`) không hỗ trợ stable ABI.

### 7.3. Build & cài vào `envs` (khi phát triển)

Chạy từ thư mục `be/`, **sau mỗi lần sửa code Rust**:

```bash
make rust-build    # build release & cài nmf_rs vào ./envs
make check-rust    # kiểm tra import nmf_rs, kỳ vọng: GIL enabled: False
make rust-test     # chạy cargo test
```

(Từ thư mục gốc repo: `make be-rust`.)

`make rust-build` sẽ:
- Kiểm tra đã cài `cargo` và đã có `./envs` (nếu thiếu sẽ báo lỗi kèm hướng dẫn).
- Chạy `maturin develop --release` với `VIRTUAL_ENV` là đường dẫn **tuyệt đối** tới `./envs` (đường dẫn tương đối gây cảnh báo `Unexpected value in sys.prefix`).
- Dùng `uvx maturin` nếu máy có `uv`; nếu không (env tạo bằng `venv`/`conda`) thì tự `pip install maturin` vào `./envs`.
- Luôn build `--release`: bản debug chậm hơn nhiều lần với tính toán ma trận.

<details>
<summary>Lệnh tương đương không dùng Makefile</summary>

```bash
cd rust
VIRTUAL_ENV="$(realpath ../envs)" uvx maturin develop --release
cd ..
./envs/bin/python -c "import sys, nmf_rs; print(nmf_rs); print('GIL enabled:', sys._is_gil_enabled())"
cd rust && cargo test && cd ..
```

</details>

> Sau khi build lại, **khởi động lại** `make dev` / `make worker` để Python nạp bản `nmf_rs` mới.

### 7.4. Build file wheel (`.whl`) để cài ở nơi khác

```bash
make rust-wheel
# Tương đương:
cd rust
uvx maturin build --release --interpreter ../envs/bin/python
# Wheel được tạo tại: rust/target/wheels/nmf_rs-0.1.0-cp314-cp314t-<platform>.whl
cd ..

uv pip install --python envs/bin/python rust/target/wheels/nmf_rs-*.whl
```

> Wheel gắn với đúng phiên bản Python (`cp314t`) và hệ điều hành lúc build. Muốn dùng trên Windows/macOS thì phải build lại trên máy đó.

### 7.5. Thêm vào dependencies của Backend (tùy chọn)

Để `uv sync` / `pip install` tự build và cài `nmf_rs` cùng các thư viện khác:

- **`pyproject.toml`** (dùng với `uv sync`):
  ```toml
  [project]
  dependencies = [
      # ...
      "nmf_rs",
  ]

  [tool.uv.sources]
  nmf_rs = { path = "rust", editable = true }
  ```
- **`requirements.txt`** (dùng với `pip` / `conda` / `venv`, chạy từ thư mục `be/`):
  ```text
  ./rust
  ```

> Khi đã thêm vào dependencies, **mọi máy cài đặt Backend đều cần Rust toolchain** (mục 7.1). Nếu chưa muốn bắt buộc, hãy chỉ dùng `make rust-build` (mục 7.3).

### 7.6. Sử dụng trong Python

Viết wrapper trong `app/libs/customs/nmf/base.py` để dùng giống `sklearn.decomposition.NMF`:

```python
import numpy as np
import nmf_rs


class CustomNMF:
    def __init__(self, n_components: int, max_iter: int = 200, tol: float = 1e-4):
        self.n_components = n_components
        self.max_iter = max_iter
        self.tol = tol

    def fit_transform(self, X) -> np.ndarray:
        # TfidfVectorizer trả về sparse matrix -> chuyển sang dense float64
        X = X.toarray() if hasattr(X, "toarray") else np.asarray(X, dtype=np.float64)
        W, self.components_, self.reconstruction_err_ = nmf_rs.nmf(
            X, self.n_components, self.max_iter, self.tol
        )
        return W
```

So sánh kết quả với sklearn bằng ví dụ có sẵn:

```bash
python -m app.libs.customs.nmf.example
```

### 7.7. Docker

Image cần Rust toolchain để build crate. Thêm vào `Dockerfile` **trước** bước cài `requirements.txt`:

```dockerfile
# Cài Rust toolchain
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
ENV PATH="/root/.cargo/bin:${PATH}"

# Build & cài crate Rust
COPY rust ./rust
RUN uv pip install --python /app/envs/bin/python ./rust
```

> Để image nhỏ hơn, có thể dùng **multi-stage build**: build wheel ở stage đầu (có Rust), stage cuối chỉ `COPY` file `.whl` và cài đặt.

### 7.8. Lỗi thường gặp

| Lỗi | Nguyên nhân & cách sửa |
|---|---|
| `package pyo3 links to the native library pyo3-python, but it conflicts...` | `pyo3` và `numpy` khác phiên bản. Đặt cả hai cùng phiên bản (vd: `0.30`). |
| `ModuleNotFoundError: No module named 'nmf_rs'` | Chưa chạy `make rust-build`, hoặc cài nhầm vào env khác (kiểm tra `VIRTUAL_ENV`). |
| `nmf_rs` biến mất sau khi chạy `uv sync` | `uv sync` (không có `--inexact`) gỡ package nằm ngoài `uv.lock`. Dùng `make install-uv` (đã có `--inexact`) hoặc chạy lại `make rust-build`. |
| `make install` báo `chưa cài Rust (cargo)` | Cài Rust (mục 7.1), hoặc bỏ qua bằng `make install RUST=0`. |
| `ImportError: dynamic module does not define module export function (PyInit_nmf_rs)` | `lib.rs` chưa có `#[pymodule]` tên `nmf_rs` (tên phải trùng `[lib] name` trong `Cargo.toml`). |
| `GIL enabled: True` sau khi import | Thiếu `#[pymodule(gil_used = false)]` trong `lib.rs`. |
| `RuntimeWarning: Unexpected value in sys.prefix` | Dùng đường dẫn tương đối cho `VIRTUAL_ENV`, đổi sang `$(realpath ../envs)`. |
| `git` coi `be/rust/` là "embedded repository" | `cargo new`/`cargo init` đã tạo `.git` riêng. Xóa `be/rust/.git`; lần sau dùng `cargo new --vcs none`. |
| Code Rust đã sửa nhưng Python vẫn chạy bản cũ | Chạy lại `make rust-build` và khởi động lại Python/uvicorn/celery. |

> Thư mục build `target/` đã được ignore trong `.gitignore`. **Nên commit `Cargo.lock`** để cố định phiên bản dependency.

---

## 8. Cấu trúc thư mục Backend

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
│   ├── libs/customs/nmf/    # Wrapper Python cho NMF tùy chỉnh (CustomNMF) & ví dụ so sánh với sklearn
│   ├── services/            # Chunker, Extractor (pypdf/Trafilatura), NMF Pipeline, Query Engine
│   ├── workers/             # Celery app & background ingestion tasks
│   └── main.py              # FastAPI entrypoint
├── rust/                    # Crate Rust (PyO3 + maturin) cài đặt NMF -> Python module `nmf_rs`
│   ├── src/lib.rs           # Khai báo #[pymodule] & các hàm export sang Python
│   ├── Cargo.toml           # Dependencies Rust (pyo3, numpy, ndarray)
│   └── pyproject.toml       # Cấu hình build bằng maturin
├── tests/                   # Unit tests cho NMF, chunking và API
├── .env.example             # Mẫu biến môi trường
├── .python-version          # 3.14t (Free-Threaded / no-GIL)
├── Dockerfile               # Docker image cho Backend
├── Makefile                 # make install (setup 1 lệnh), dev/worker, migrate, test, lint, rust-build
├── pyproject.toml           # Metadata & dependencies chuẩn uv/PEP 621
├── requirements.txt         # Danh sách package cho pip/conda/venv
└── README.md                # Tài liệu hướng dẫn Backend
```

---

## 9. Kiểm tra API nhanh

- Swagger UI: http://localhost:8000/docs
- Health Check: http://localhost:8000/api/v1/health

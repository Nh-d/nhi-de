# Nhị Đệ — Hệ thống AI Hỗ trợ Nghiên cứu Khoa học (RAG + NMF)

**Nhị Đệ** là đồ án xây dựng hệ thống trợ lý nghiên cứu khoa học ứng dụng **Phân rã Ma trận Không âm (Nonnegative Matrix Factorization — NMF)** kết hợp **Google Search API (Serper.dev)**, **PostgreSQL + pgvector**, **Celery/Redis** và **LLM Streaming (Gemini / OpenAI)**.

---

## 1. Kiến trúc tổng quan

Dự án được tổ chức theo mô hình Monorepo gồm 2 phần chính:

```text
nhi_de/
├── be/                     # Backend API & Background Worker (Python 3.14.11 + FastAPI + NMF)
├── fe/                     # Frontend Web App (Next.js App Router + TypeScript, Node v24.24.0)
├── docker-compose.yml      # PostgreSQL (pgvector), Redis, BE API, Celery Worker, FE
├── Makefile                # Lệnh chạy nhanh cho Docker, BE và FE
├── .env.example            # Biến môi trường mẫu cho Docker Compose
└── README.md               # Tài liệu tổng quan (file này)
```

### Hai luồng xử lý cốt lõi

1. **Flow 1 — Data Ingestion & Topic Factorization (Chạy nền qua Celery + Redis):**
   - Bóc tách văn bản từ PDF (`pypdf`, tương thích Python `3.14t` no-GIL) hoặc thu thập URL từ Google Search (`Serper.dev` + `Trafilatura`).
   - Phân mảnh văn bản (`Semantic Chunking`: 400–600 tokens, overlap 15%).
   - Biến đổi TF-IDF không âm $V \in \mathbb{R}_+^{m \times 10000}$ (`TfidfVectorizer`).
   - Phân rã ma trận NMF 2 tầng:
     - **Global NMF ($k = 128$):** Nén vector TF-IDF $10.000\text{D} \to 128\text{D}$ lưu vào **PostgreSQL `pgvector`**.
     - **Project-level NMF ($k_{\text{topic}} = 5\text{--}8$):** Trích xuất bộ từ khóa chủ đề từ ma trận $H$ và gán `dominant_topic_id` từ ma trận $W$ để vẽ biểu đồ & lọc đa dạng chủ đề.

2. **Flow 2 — Topic-Guided Query & Synthesis (Real-time SSE):**
   - Biến câu hỏi thành vector TF-IDF $q_{\text{tfidf}}$ rồi chiếu qua Global NMF ($q_{\text{nmf}} \in \mathbb{R}_+^{128}$).
   - Tìm Top 20 chunks bằng Cosine Similarity trên `pgvector` (có cơ chế **Full-Text Search fallback** khi $\Vert q_{\text{nmf}} \Vert_2 = 0$).
   - Lọc đa dạng hóa theo `dominant_topic_id` xuống **Top 6 chunks** tiêu biểu.
   - Tổng hợp báo cáo qua LLM kèm trích dẫn `[1]`, `[2]` và trả về bằng **Server-Sent Events (SSE)**.

---

## 2. Yêu cầu phiên bản môi trường

| Thành phần | Phiên bản khuyến nghị |
| :--- | :--- |
| **Python (Backend)** | `3.14t` (Free-Threaded / no-GIL) |
| **Node.js (Frontend)** | `v24.24.0` |
| **PostgreSQL** | `17` kèm extension `pgvector` |
| **Redis** | `7.x` |
| **Docker & Docker Compose** | Bản mới nhất (khuyên dùng để khởi chạy DB/Redis nhanh) |

---

## 3. Khởi chạy nhanh (Quick Start)

### Cách 1: Chạy toàn bộ bằng Docker Compose

```bash
# 1. Tạo file .env từ mẫu
cp .env.example .env
cp be/.env.example be/.env
cp fe/.env.example fe/.env.local

# 2. Khởi chạy toàn bộ stack (PostgreSQL + pgvector, Redis, BE, Celery Worker, FE)
make up
# hoặc: docker compose up -d --build
```

Sau khi khởi động thành công:
- **Frontend:** http://localhost:3000
- **Backend API & Swagger Docs:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/api/v1/health

### Cách 2: Chỉ chạy Database + Redis bằng Docker, chạy BE & FE trực tiếp

```bash
# 1. Khởi chạy Postgres (pgvector) và Redis
make db-up

# 2. Cài đặt và chạy Backend -> xem hướng dẫn chi tiết tại be/README.md
# 3. Cài đặt và chạy Frontend -> xem hướng dẫn chi tiết tại fe/README.md
```

---

## 4. Tài liệu chi tiết từng module

- **Backend (`be/`):** Xem hướng dẫn cài đặt (`uv`, `conda`, `venv`), cấu hình `.env` và chạy API/Celery worker tại [be/README.md](./be/README.md).
- **Frontend (`fe/`):** Xem hướng dẫn cài đặt (`npm`, `yarn`), cấu hình `.env` và chạy Next.js (SSR + Client SPA) tại [fe/README.md](./fe/README.md).

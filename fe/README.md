# Nhị Đệ — Frontend (Next.js App Router + TypeScript)

Frontend được xây dựng bằng **Next.js (TypeScript)** kết hợp song song:
- **SSR (Server-Side Rendering):** Các Server Components (`src/app/page.tsx`) tải trước danh sách Project và trạng thái Backend ngay trên server.
- **SPA / Client Interactivity:** Component tương tác (`"use client"` — `ResearchWorkspace.tsx`) xử lý tạo project, upload PDF, kích hoạt thu thập Google Search, trực quan hóa phân bổ chủ đề NMF ($H$ keywords & $W$ weights) và stream câu trả lời RAG qua **SSE**.

---

## 1. Yêu cầu môi trường

- **Node.js:** `v24.24.0` (xem `.nvmrc`)
- Nếu dùng `nvm` hoặc `fnm`:
  ```bash
  nvm use   # hoặc fnm use
  node -v   # v24.24.0
  ```

---

## 2. Cấu hình biến môi trường

```bash
cp .env.example .env.local
```

Các biến trong `.env.local`:
- `NEXT_PUBLIC_API_URL`: URL Backend cho các request từ trình duyệt (mặc định `http://localhost:8000`).
- `API_INTERNAL_URL`: URL Backend cho Next.js SSR trên server (local là `http://localhost:8000`, trong Docker là `http://be:8000`).

---

## 3. Cài đặt & Chạy Frontend (Chọn `npm` hoặc `yarn`)

### Cách 1: Dùng `npm`

```bash
# Cài đặt dependencies
npm install

# Chạy chế độ phát triển (Development - port 3000)
npm run dev

# Kiểm tra TypeScript & ESLint
npm run typecheck
npm run lint

# Build production & chạy server
npm run build
npm run start
```

### Cách 2: Dùng `yarn`

Nếu máy chưa bật `yarn`, có thể kích hoạt qua Corepack (đi kèm Node.js) hoặc cài global:
```bash
corepack enable
```

Sau đó cài đặt và chạy bằng `yarn`:
```bash
# Cài đặt dependencies
yarn install

# Chạy chế độ phát triển (Development - port 3000)
yarn dev

# Kiểm tra TypeScript & ESLint
yarn typecheck
yarn lint

# Build production & chạy server
yarn build
yarn start
```

---

## 4. Chạy bằng Docker

```bash
docker build --build-arg NODE_VERSION=24.24.0 -t nhide-fe .
docker run -p 3000:3000 -e NEXT_PUBLIC_API_URL=http://localhost:8000 nhide-fe
```

---

## 5. Cấu trúc thư mục Frontend

```text
fe/
├── public/                  # Static assets
├── src/
│   ├── app/
│   │   ├── globals.css      # Tailwind CSS v4 styles
│   │   ├── layout.tsx       # Root layout (SSR)
│   │   └── page.tsx         # Trang chủ SSR nạp dữ liệu ban đầu từ BE
│   ├── components/
│   │   └── ResearchWorkspace.tsx  # Giao diện tương tác SPA (Ingestion, NMF Topics, RAG SSE)
│   ├── lib/
│   │   └── api.ts           # Typed REST & SSE client gọi FastAPI
│   └── types/
│       └── research.ts      # TypeScript interfaces đồng bộ với BE schemas
├── .env.example             # Mẫu biến môi trường
├── .nvmrc                   # v24.24.0
├── Dockerfile               # Multi-stage standalone Next.js Dockerfile
├── next.config.ts           # Next.js config (output: standalone)
├── package.json             # Dependencies & scripts (npm / yarn)
├── tsconfig.json            # Strict TypeScript config
└── README.md                # Tài liệu hướng dẫn Frontend
```

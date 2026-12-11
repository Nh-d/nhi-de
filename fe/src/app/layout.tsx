import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Nhị Đệ — AI Scientific Research Assistant (RAG + NMF)",
  description:
    "Hệ thống AI hỗ trợ nghiên cứu khoa học ứng dụng Nonnegative Matrix Factorization (NMF), pgvector và LLM Streaming.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="vi">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}

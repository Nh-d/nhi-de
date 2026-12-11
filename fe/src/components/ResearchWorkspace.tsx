"use client";

import { useState } from "react";
import {
  BookOpen,
  FileUp,
  FolderPlus,
  Globe,
  Loader2,
  Send,
  Sparkles,
} from "lucide-react";

import {
  createProject,
  fetchProjects,
  streamResearchQuery,
  triggerWebSearchIngest,
  uploadPdfResource,
} from "@/lib/api";
import type { CitationChunk, Project } from "@/types/research";

interface Props {
  initialProjects: Project[];
  initialBackendOnline: boolean;
}

export default function ResearchWorkspace({
  initialProjects,
  initialBackendOnline,
}: Props) {
  const [projects, setProjects] = useState<Project[]>(initialProjects);
  const [selectedId, setSelectedId] = useState<number | null>(
    initialProjects[0]?.id ?? null
  );
  const [backendOnline, setBackendOnline] = useState(initialBackendOnline);

  const [newProjectName, setNewProjectName] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [retrievalMode, setRetrievalMode] = useState("");
  const [citations, setCitations] = useState<CitationChunk[]>([]);
  const [statusMessage, setStatusMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const activeProject = projects.find((p) => p.id === selectedId) || null;

  async function refreshProjects(preferId?: number) {
    try {
      const latest = await fetchProjects();
      setProjects(latest);
      setBackendOnline(true);
      if (preferId !== undefined) {
        setSelectedId(preferId);
      } else if (selectedId === null && latest[0]) {
        setSelectedId(latest[0].id);
      }
    } catch {
      setBackendOnline(false);
    }
  }

  async function handleCreateProject(e: React.FormEvent) {
    e.preventDefault();
    if (!newProjectName.trim()) return;
    setLoading(true);
    try {
      const created = await createProject(newProjectName.trim());
      setNewProjectName("");
      await refreshProjects(created.id);
      setStatusMessage(`Đã tạo project "${created.name}".`);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Lỗi tạo project");
    } finally {
      setLoading(false);
    }
  }

  async function handlePdfUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !activeProject) return;
    setLoading(true);
    try {
      const res = await uploadPdfResource(activeProject.id, file);
      setStatusMessage(res.message);
      await refreshProjects(activeProject.id);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Lỗi upload PDF");
    } finally {
      setLoading(false);
      e.target.value = "";
    }
  }

  async function handleWebSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!activeProject || !searchQuery.trim()) return;
    setLoading(true);
    try {
      const res = await triggerWebSearchIngest(activeProject.id, searchQuery.trim());
      setStatusMessage(res.message);
      setSearchQuery("");
      await refreshProjects(activeProject.id);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Lỗi kích hoạt Google Search");
    } finally {
      setLoading(false);
    }
  }

  async function handleAsk(e: React.FormEvent) {
    e.preventDefault();
    if (!activeProject || !question.trim()) return;
    setLoading(true);
    setAnswer("");
    setCitations([]);
    setRetrievalMode("");

    try {
      await streamResearchQuery(activeProject.id, question.trim(), {
        onMetadata: (meta) => {
          setRetrievalMode(meta.retrieval_mode);
          setCitations(meta.citations);
        },
        onToken: (text) => setAnswer((prev) => prev + text),
        onDone: () => setLoading(false),
      });
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Lỗi truy vấn RAG");
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <div className="flex items-center gap-2 text-indigo-600">
            <BookOpen className="h-5 w-5" />
            <span className="text-xs font-semibold tracking-wider uppercase">
              Nhị Đệ • Scientific Research Assistant
            </span>
          </div>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">
            RAG + Nonnegative Matrix Factorization (NMF)
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Nén vector TF-IDF 10.000D xuống 128D với pgvector, khám phá chủ đề từ ma trận H/W và tổng hợp báo cáo có trích dẫn.
          </p>
        </div>

        <span
          className={`inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-medium ${
            backendOnline
              ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
              : "bg-amber-50 text-amber-700 ring-1 ring-amber-200"
          }`}
        >
          <span
            className={`h-2 w-2 rounded-full ${
              backendOnline ? "bg-emerald-500" : "bg-amber-500"
            }`}
          />
          {backendOnline ? "Backend API Connected" : "Backend Offline (Check port 8000)"}
        </span>
      </header>

      {statusMessage && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm text-indigo-800">
          {statusMessage}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Sidebar: Projects & Ingestion */}
        <aside className="space-y-6 lg:col-span-4">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-800">
              <FolderPlus className="h-4 w-4 text-indigo-600" />
              Projects Nghiên cứu
            </h2>

            <form onSubmit={handleCreateProject} className="mt-3 flex gap-2">
              <input
                type="text"
                value={newProjectName}
                onChange={(e) => setNewProjectName(e.target.value)}
                placeholder="Tên đề tài mới..."
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={loading}
                className="rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                Tạo
              </button>
            </form>

            <ul className="mt-4 space-y-2">
              {projects.length === 0 ? (
                <li className="text-xs text-slate-500">Chưa có project nào.</li>
              ) : (
                projects.map((proj) => (
                  <li key={proj.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedId(proj.id)}
                      className={`w-full rounded-xl border px-3 py-2.5 text-left text-sm transition ${
                        proj.id === selectedId
                          ? "border-indigo-500 bg-indigo-50 font-semibold text-indigo-900"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <div className="truncate">{proj.name}</div>
                      <div className="mt-0.5 text-xs font-normal text-slate-500">
                        {proj.resources.length} tài liệu • {proj.topics.length} chủ đề NMF
                      </div>
                    </button>
                  </li>
                ))
              )}
            </ul>
          </section>

          {activeProject && (
            <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-800">
                Flow 1: Nạp tài nguyên (Ingestion)
              </h2>

              <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-slate-300 px-4 py-3 text-sm text-slate-700 hover:border-indigo-400 hover:bg-indigo-50/40">
                <FileUp className="h-4 w-4 text-indigo-600" />
                <span>Upload tài liệu PDF</span>
                <input
                  type="file"
                  accept="application/pdf"
                  onChange={handlePdfUpload}
                  className="hidden"
                />
              </label>

              <form onSubmit={handleWebSearch} className="space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-medium text-slate-600">
                  <Globe className="h-3.5 w-3.5" />
                  Thu thập qua Google Search (Serper + Trafilatura)
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Ví dụ: NMF topic modeling RAG..."
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={loading}
                    className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                  >
                    Cào
                  </button>
                </div>
              </form>
            </section>
          )}
        </aside>

        {/* Main Workspace: NMF Topics & Topic-Guided Query */}
        <section className="space-y-6 lg:col-span-8">
          {/* NMF Topics Overview */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Sparkles className="h-4 w-4 text-indigo-600" />
              Chủ đề ẩn NMF (Ma trận H & Tỷ trọng W)
            </h2>

            {!activeProject || activeProject.topics.length === 0 ? (
              <p className="mt-3 text-sm text-slate-500">
                Chưa có chủ đề NMF nào. Hãy chọn project và nạp PDF hoặc Google Search để worker phân rã ma trận.
              </p>
            ) : (
              <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
                {activeProject.topics.map((topic) => (
                  <div
                    key={topic.id}
                    className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5"
                  >
                    <div className="flex items-center justify-between text-xs font-semibold text-slate-700">
                      <span>Topic #{topic.topic_index + 1}</span>
                      <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-indigo-700">
                        {topic.weight_percentage.toFixed(1)}%
                      </span>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {topic.top_keywords.map((kw) => (
                        <span
                          key={kw}
                          className="rounded-md bg-white px-2 py-0.5 text-xs text-slate-700 ring-1 ring-slate-200"
                        >
                          {kw}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Flow 2: Topic-Guided Query & SSE Synthesis */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900">
              Flow 2: Truy vấn RAG định hướng chủ đề (SSE)
            </h2>

            <form onSubmit={handleAsk} className="mt-3 flex gap-2">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                disabled={!activeProject}
                placeholder={
                  activeProject
                    ? "Đặt câu hỏi nghiên cứu cho project đang chọn..."
                    : "Hãy tạo hoặc chọn một project trước..."
                }
                className="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 text-sm focus:border-indigo-500 focus:outline-none disabled:bg-slate-100"
              />
              <button
                type="submit"
                disabled={loading || !activeProject}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Send className="h-4 w-4" />
                )}
                Hỏi AI
              </button>
            </form>

            {retrievalMode && (
              <div className="mt-3 text-xs text-slate-500">
                Retrieval mode:{" "}
                <span className="font-mono font-semibold text-slate-700">
                  {retrievalMode}
                </span>
              </div>
            )}

            {answer && (
              <div className="mt-4 whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-800">
                {answer}
              </div>
            )}

            {citations.length > 0 && (
              <div className="mt-5 space-y-2">
                <h3 className="text-xs font-semibold tracking-wide text-slate-500 uppercase">
                  Trích dẫn đa dạng hóa chủ đề (Top {citations.length})
                </h3>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {citations.map((c) => (
                    <div
                      key={c.chunk_id}
                      className="rounded-xl border border-slate-200 p-3 text-xs"
                    >
                      <div className="font-semibold text-slate-800">
                        [{c.citation_index}] {c.title}
                        {c.page_number ? ` (tr.${c.page_number})` : ""}
                      </div>
                      <p className="mt-1 line-clamp-3 text-slate-600">{c.excerpt}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}

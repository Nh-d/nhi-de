import ResearchWorkspace from "@/components/ResearchWorkspace";
import { fetchProjects } from "@/lib/api";
import type { Project } from "@/types/research";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  let initialProjects: Project[] = [];
  let backendOnline = true;

  try {
    initialProjects = await fetchProjects();
  } catch {
    backendOnline = false;
  }

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <ResearchWorkspace
        initialProjects={initialProjects}
        initialBackendOnline={backendOnline}
      />
    </main>
  );
}

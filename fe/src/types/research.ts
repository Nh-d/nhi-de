export interface ProjectTopic {
  id: number;
  topic_index: number;
  top_keywords: string[];
  weight_percentage: number;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface ResearchResource {
  id: number;
  project_id: number;
  source_type: "FILE" | "WEB_SEARCH" | string;
  title: string;
  source_uri: string;
  status: string;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface Project {
  id: number;
  name: string;
  description: string;
  created_at?: string | null;
  updated_at?: string | null;
  deleted_at?: string | null;
  topics: ProjectTopic[];
  resources: ResearchResource[];
}

export interface CitationChunk {
  citation_index: number;
  chunk_id: number;
  resource_id: number;
  title: string;
  source_uri: string;
  page_number: number | null;
  dominant_topic_id: number | null;
  topic_keywords: string[];
  similarity: number;
  excerpt: string;
}

export interface IngestTaskResponse {
  task_id: string;
  project_id: number;
  status: string;
  message: string;
}

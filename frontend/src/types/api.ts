export interface LLMRequest {
  user_id: string;
  message: string;
  context: string;
  conversation_id?: string;
}

export interface LLMResponse {
  message: string;
  answer: string;
  conversation_id: string;
  title?: string;
}

export interface Conversation {
  id: string;
  user_id: string;
  title: string;
  is_favourite: boolean;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: string; // 'user' or 'assistant'
  content: string;
  created_at: string;
}

export interface MemoryFact {
  id: string;
  user_id: string;
  category: "personal" | "preference" | "project" | "project_milestone" | "ephemeral";
  importance: number;
  key: string;
  value: string;
  context?: string;
  created_at: string;
  updated_at: string;
}

export type ProofOfWorkFormat = "weekly_recap" | "review_notes" | "cv_bullets" | "linkedin_post";

export interface ProofOfWorkRequest {
  format: ProofOfWorkFormat;
  start_date?: string; // YYYY-MM-DD, inclusive
  end_date?: string; // YYYY-MM-DD, inclusive
}

export interface ProofOfWorkSource {
  fact_id?: string;
  kind: "milestone" | "project" | "skill";
  project?: string;
  value: string;
  happened_on?: string;
}

export interface ProofOfWorkItem {
  text: string;
  sources: ProofOfWorkSource[];
}

export interface ProofOfWorkDraft {
  format: ProofOfWorkFormat;
  title: string;
  items: ProofOfWorkItem[];
  text: string;
  memories_used: number;
  dropped_items: number;
}

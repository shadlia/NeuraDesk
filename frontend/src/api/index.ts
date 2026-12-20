import { client } from "./client";
import {
  LLMRequest,
  LLMResponse,
  Conversation,
  Message,
  MemoryFact,
  ProofOfWorkDraft,
  ProofOfWorkRequest,
} from "../types/api";

/**
 * Every call the app makes to the NeuraDesk backend.
 * All of them act on the signed-in user (see ./client.ts).
 */
export const api = {
  // ── Chat ──────────────────────────────────────────────────────────
  askLLM: (data: LLMRequest) =>
    client<LLMResponse>("/api/v1/chat", { method: "POST", body: JSON.stringify(data) }),

  // ── Conversations ─────────────────────────────────────────────────
  getConversations: () => client<Conversation[]>("/api/v1/conversations"),

  getConversation: (conversationId: string) =>
    client<Conversation>(`/api/v1/conversations/${conversationId}`),

  getMessages: (conversationId: string) =>
    client<Message[]>(`/api/v1/conversations/${conversationId}/messages`),

  updateConversation: (
    conversationId: string,
    updates: Partial<Pick<Conversation, "title" | "is_favourite">>,
  ) =>
    client<void>(`/api/v1/conversations/${conversationId}`, {
      method: "PATCH",
      body: JSON.stringify(updates),
    }),

  deleteConversation: (conversationId: string) =>
    client<void>(`/api/v1/conversations/${conversationId}`, { method: "DELETE" }),

  // ── Memory ────────────────────────────────────────────────────────
  getMemories: () => client<MemoryFact[]>("/api/v1/memory"),

  deleteMemory: (factId: string) =>
    client<void>(`/api/v1/memory/${factId}`, { method: "DELETE" }),

  // ── Proof of work ─────────────────────────────────────────────────
  generateProofOfWork: (data: ProofOfWorkRequest) =>
    client<ProofOfWorkDraft>("/api/v1/proof-of-work/generate", {
      method: "POST",
      body: JSON.stringify(data),
    }),
};

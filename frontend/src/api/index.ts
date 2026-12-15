import { client } from "./client";
import { supabase } from "@/integrations/supabase/client";
import {
  LLMRequest,
  LLMResponse,
  Conversation,
  Message,
  MemoryFact,
  ProofOfWorkDraft,
  ProofOfWorkRequest,
} from "../types/api";

export const api = {
  askLLM: async (data: LLMRequest): Promise<LLMResponse> => {
    console.log("askLLM", data);
    return client<LLMResponse>("/api/v1/chat", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  getConversations: async (userId: string): Promise<Conversation[]> => {
    return client<Conversation[]>(`/api/v1/conversations/${userId}`, {
      method: "GET",
    });
  },

  getMessages: async (conversationId: string): Promise<Message[]> => {
    return client<Message[]>(`/api/v1/conversations/${conversationId}/messages`, {
      method: "GET",
    });
  },

  getConversation: async (conversationId: string): Promise<Conversation> => {
    return client<Conversation>(`/api/v1/conversation/${conversationId}`, {
      method: "GET",
    });
  },

  updateConversation: async (conversationId: string, updates: Partial<Conversation>): Promise<void> => {
    return client<void>(`/api/v1/conversations/${conversationId}`, {
      method: "PATCH",
      body: JSON.stringify(updates),
    });
  },

  deleteConversation: async (conversationId: string): Promise<void> => {
    return client<void>(`/api/v1/conversations/${conversationId}`, {
      method: "DELETE",
    });
  },

  getMemories: async (userId: string): Promise<MemoryFact[]> => {
    return client<MemoryFact[]>(`/api/v1/memory/${userId}`, {
      method: "GET",
    });
  },

  deleteMemory: async (factId: string, userId: string): Promise<void> => {
    return client<void>(`/api/v1/memory/${factId}?user_id=${userId}`, {
      method: "DELETE",
    });
  },

  // Sends the login token instead of a user id: the backend reads the user from it.
  generateProofOfWork: async (data: ProofOfWorkRequest): Promise<ProofOfWorkDraft> => {
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (!session) throw new Error("Please sign in again.");

    return client<ProofOfWorkDraft>("/api/v1/proof-of-work/generate", {
      method: "POST",
      headers: { Authorization: `Bearer ${session.access_token}` },
      body: JSON.stringify(data),
    });
  },
};

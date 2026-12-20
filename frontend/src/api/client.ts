import { supabase } from "@/integrations/supabase/client";

const API_URL = import.meta.env.VITE_BACKEND_URL || "http://localhost:8000";

/**
 * Calls the NeuraDesk backend and returns the JSON answer.
 *
 * The signed-in user's login token is attached to every request. The backend
 * reads the user from that token, so callers never pass a user id.
 */
export const client = async <T>(endpoint: string, options: RequestInit = {}): Promise<T> => {
  const {
    data: { session },
  } = await supabase.auth.getSession();

  const response = await fetch(`${API_URL}${endpoint}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(session ? { Authorization: `Bearer ${session.access_token}` } : {}),
      ...options.headers,
    },
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    const message =
      response.status === 401
        ? "Please sign in again."
        : errorData.detail || `API Error: ${response.statusText}`;
    console.error("API request failed:", endpoint, message);
    throw new Error(message);
  }

  return response.json();
};

/**
 * API client for Continuum FastAPI backend
 */

import { createClient } from "@supabase/supabase-js";

// Supabase client for auth
const supabaseUrl = import.meta.env.VITE_SUPABASE_URL || "";
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY || "";

export const supabase = createClient(supabaseUrl, supabaseAnonKey);

// API base URL (proxied through Vite in dev, same origin in prod)
const API_BASE = "/api/v1";

/**
 * Get the current auth token from Supabase
 */
async function getAuthToken(): Promise<string | null> {
  const {
    data: { session },
  } = await supabase.auth.getSession();
  return session?.access_token || null;
}

/**
 * Make an authenticated API request
 *
 * Handles 401 errors by attempting token refresh once, then logging out.
 * The isRetry flag prevents infinite loops - we only retry ONCE.
 */
async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {},
  isRetry: boolean = false,
): Promise<T> {
  const token = await getAuthToken();

  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...options.headers,
  };

  if (token) {
    (headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  // Handle 401 - only attempt recovery ONCE (isRetry prevents infinite loop)
  if (response.status === 401) {
    if (!isRetry) {
      // First 401 - try to refresh token
      const { data, error } = await supabase.auth.refreshSession();

      if (data?.session && !error) {
        // Refresh succeeded - retry request ONE TIME (isRetry=true prevents further retries)
        return apiRequest<T>(endpoint, options, true);
      }
    }

    // Either refresh failed OR this is already a retry - GIVE UP, don't loop
    localStorage.clear();
    await supabase.auth.signOut();
    window.location.href = "/";
    throw new Error("Session expired");
  }

  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: "Unknown error" }));
    throw new Error(error.detail || `API error: ${response.status}`);
  }

  return response.json();
}

// Auth API
export const authApi = {
  me: () => apiRequest<import("@/types").User>("/auth/me"),
};

// Facts API
export const factsApi = {
  list: (search?: string, page = 1, pageSize = 100) => {
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    params.set("page", page.toString());
    params.set("page_size", pageSize.toString());
    return apiRequest<
      import("@/types").PaginatedResponse<import("@/types").FactWithSource>
    >(`/facts?${params.toString()}`);
  },
  delete: (id: string) =>
    apiRequest<void>(`/facts/${id}`, { method: "DELETE" }),
};

// Entities API
export const entitiesApi = {
  list: (params?: { entityType?: string; search?: string }) => {
    const query = new URLSearchParams();
    if (params?.entityType) query.set("entity_type", params.entityType);
    if (params?.search) query.set("search", params.search);
    const queryString = query.toString();
    return apiRequest<
      import("@/types").PaginatedResponse<import("@/types").Entity>
    >(`/entities${queryString ? `?${queryString}` : ""}`);
  },
  get: (id: string) => apiRequest<import("@/types").Entity>(`/entities/${id}`),
  getEvidence: (id: string, page = 1, pageSize = 20) =>
    apiRequest<import("@/types").EvidenceListResponse>(
      `/entities/${id}/evidence?page=${page}&page_size=${pageSize}`,
    ),
  getRelationships: (
    id: string,
    page = 1,
    pageSize = 20,
    relationshipType?: string,
    includeInferred = true,
  ) => {
    const params = new URLSearchParams();
    params.set("page", page.toString());
    params.set("page_size", pageSize.toString());
    if (relationshipType) params.set("relationship_type", relationshipType);
    params.set("include_inferred", includeInferred.toString());
    return apiRequest<import("@/types").RelationshipListResponse>(
      `/entities/${id}/relationships?${params.toString()}`,
    );
  },
};

// Sources API (uses integrations endpoint)
export const sourcesApi = {
  list: () =>
    apiRequest<{ items: import("@/types").DataSource[] }>("/integrations").then(
      (r) => r.items,
    ),
};

// Evidence API
export const evidenceApi = {
  get: (id: string) =>
    apiRequest<import("@/types").EvidenceLink>(`/evidence/${id}`),
  getByArtifact: (artifactId: string, page = 1, pageSize = 20) =>
    apiRequest<import("@/types").EvidenceListResponse>(
      `/evidence/artifact/${artifactId}?page=${page}&page_size=${pageSize}`,
    ),
};

// Ingest API
export const ingestApi = {
  ingest: (data: import("@/types").IngestRequest) =>
    apiRequest<import("@/types").IngestResponse>("/ingest", {
      method: "POST",
      body: JSON.stringify(data),
    }),
};

// Chat API - Raw conversation from backend (snake_case)
interface RawConversation {
  id: string;
  user_id: string;
  title?: string | null;
  message_count?: number;
  last_message_snippet?: string | null;
  created_at: string;
  updated_at: string;
  messages?: RawMessage[];
}

interface RawMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  evidence_ids?: string[] | null;
  entity_ids?: string[] | null;
  feedback?: string | null;
  evidence?: RawEvidenceItem[] | null;
  created_at: string;
}

interface RawConversationListResponse {
  items: RawConversation[];
  pagination: import("@/types").PaginationMetadata;
}

// Chat API - Conversation list response type
interface ConversationListResponse {
  items: import("@/types").Conversation[];
  pagination: import("@/types").PaginationMetadata;
}

function transformConversation(raw: RawConversation): import("@/types").Conversation {
  return {
    id: raw.id,
    userId: raw.user_id,
    title: raw.title,
    messageCount: raw.message_count,
    lastMessageSnippet: raw.last_message_snippet,
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
  };
}

function transformMessage(raw: RawMessage): import("@/types").Message {
  return {
    id: raw.id,
    conversationId: raw.conversation_id,
    role: raw.role,
    content: raw.content,
    evidenceIds: raw.evidence_ids,
    entityIds: raw.entity_ids,
    feedback: raw.feedback as "up" | "down" | null | undefined,
    evidence: raw.evidence
      ? raw.evidence.map((e) => ({
          id: e.id,
          claim: e.claim,
          sourceType: e.source_type,
          sourceDate: e.source_date,
          sourceSnippet: e.source_snippet,
          confidence: e.confidence,
          extractionMethod: e.extraction_method,
        }))
      : undefined,
    createdAt: raw.created_at,
  };
}

// Raw API types for suggested prompts (snake_case from backend)
interface RawSuggestedPromptOption {
  value: string;
  label: string;
}

interface RawSuggestedPrompt {
  prompt_type: string;
  question: string;
  entity_id?: string | null;
  entity_name?: string | null;
  options: RawSuggestedPromptOption[];
}

// Raw evidence item from backend (snake_case)
interface RawEvidenceItem {
  id: string;
  claim: string;
  source_type: string;
  source_date: string;
  source_snippet: string;
  confidence: number;
  extraction_method: string;
}

// Stream chunk type for NDJSON parsing
export interface StreamChunk {
  token: string;
  done: boolean;
  error?: boolean;  // True if this chunk represents an error
  conversation_id?: string;
  entities?: Array<{ name: string; type: string; confidence: number }>;
  confidence?: number;
  suggested_prompts?: RawSuggestedPrompt[];
  evidence?: RawEvidenceItem[];  // Evidence supporting the response (final chunk only)
  user_message_id?: string;
  assistant_message_id?: string;
}

/**
 * Stream chat response from the API.
 * Yields StreamChunk objects as they arrive via NDJSON.
 */
export async function* streamChatResponse(
  data: import("@/types").ChatRequest,
  signal?: AbortSignal,
): AsyncGenerator<StreamChunk, void, unknown> {
  const token = await getAuthToken();

  const headers: HeadersInit = {
    "Content-Type": "application/json",
  };

  if (token) {
    (headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
  }

  // Convert camelCase to snake_case for backend API
  const requestBody: Record<string, unknown> = {
    message: data.message,
    conversation_id: data.conversationId || null,
    include_evidence: data.includeEvidence ?? true,
  };
  if (data.attachmentIds?.length) {
    requestBody.attachment_ids = data.attachmentIds;
  }

  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: "POST",
    headers,
    body: JSON.stringify(requestBody),
    signal,
  });

  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: "Unknown error" }));
    throw new Error(error.detail || `API error: ${response.status}`);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error("No response body");
  }

  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();

      if (done) {
        // Process any remaining data in buffer
        if (buffer.trim()) {
          try {
            const chunk = JSON.parse(buffer) as StreamChunk;
            yield chunk;
          } catch (parseError) {
            console.warn("Failed to parse final stream chunk:", parseError);
          }
        }
        break;
      }

      buffer += decoder.decode(value, { stream: true });

      // Process complete lines (NDJSON format)
      const lines = buffer.split("\n");
      buffer = lines.pop() || ""; // Keep incomplete line in buffer

      for (const line of lines) {
        if (line.trim()) {
          try {
            const chunk = JSON.parse(line) as StreamChunk;
            yield chunk;
          } catch (parseError) {
            console.warn("Failed to parse stream chunk:", parseError, line);
            // Continue processing other lines instead of failing entirely
          }
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export const chatApi = {
  send: (data: import("@/types").ChatRequest) =>
    apiRequest<import("@/types").ChatResponse>("/chat", {
      method: "POST",
      // Convert camelCase to snake_case for backend API
      body: JSON.stringify({
        message: data.message,
        conversation_id: data.conversationId || null,
        include_evidence: data.includeEvidence ?? true,
      }),
    }),
  stream: streamChatResponse,
  listConversations: async (page = 1, pageSize = 20): Promise<ConversationListResponse> => {
    const raw = await apiRequest<RawConversationListResponse>(
      `/chat/conversations?page=${page}&page_size=${pageSize}`,
    );
    return {
      items: raw.items.map(transformConversation),
      pagination: raw.pagination,
    };
  },
  getConversation: async (id: string): Promise<import("@/types").Conversation & { messages: import("@/types").Message[] }> => {
    const raw = await apiRequest<RawConversation>(`/chat/conversations/${id}`);
    return {
      ...transformConversation(raw),
      messages: (raw.messages ?? []).map(transformMessage),
    };
  },
  deleteConversation: (id: string) =>
    apiRequest<{ success: boolean }>(`/chat/conversations/${id}`, {
      method: "DELETE",
    }),
  submitFeedback: (messageId: string, data: { rating: string; comment?: string }) =>
    apiRequest<{ id: string; message_id: string; rating: string }>(
      `/chat/messages/${messageId}/feedback`,
      {
        method: "POST",
        body: JSON.stringify(data),
      },
    ),
  removeFeedback: (messageId: string) =>
    apiRequest<{ success: boolean }>(`/chat/messages/${messageId}/feedback`, {
      method: "DELETE",
    }),
  editMessage: async (messageId: string, content: string): Promise<import("@/types").Message> => {
    const raw = await apiRequest<RawMessage>(`/chat/messages/${messageId}`, {
      method: "PATCH",
      body: JSON.stringify({ content }),
    });
    return transformMessage(raw);
  },
  deleteMessage: (messageId: string) =>
    apiRequest<{ success: boolean }>(`/chat/messages/${messageId}`, {
      method: "DELETE",
    }),
  uploadAttachment: async (file: File): Promise<import("@/types").AttachmentResponse> => {
    const token = await getAuthToken();
    const formData = new FormData();
    formData.append("file", file);

    const headers: Record<string, string> = {};
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    // Do NOT set Content-Type - browser sets it with boundary for multipart

    const response = await fetch(`${API_BASE}/chat/attachments`, {
      method: "POST",
      headers,
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Upload failed" }));
      throw new Error(error.detail || `Upload failed: ${response.status}`);
    }

    const data = await response.json();
    // Transform snake_case backend response to camelCase frontend types
    return {
      id: data.id,
      filename: data.filename,
      mimeType: data.mime_type,
      sizeBytes: data.size_bytes,
    };
  },
};

// Onboarding API
export const onboardingApi = {
  getStatus: () =>
    apiRequest<import("@/types").OnboardingStatus>("/onboarding/status"),
  complete: () =>
    apiRequest<import("@/types").OnboardingCompleteResponse>(
      "/onboarding/completions",
      {
        method: "POST",
      },
    ),
  // Onboarding chat endpoints
  startChat: () =>
    apiRequest<import("@/types").OnboardingChatStartResponse>(
      "/onboarding/chat/start",
    ),
  sendChatMessage: (data: import("@/types").OnboardingChatRequest) =>
    apiRequest<import("@/types").OnboardingChatResponse>("/onboarding/chat", {
      method: "POST",
      body: JSON.stringify(data),
    }),
};

// Integrations API
export const integrationsApi = {
  list: async () => {
    const response = await apiRequest<{
      items: import("@/types").DataSource[];
    }>("/integrations");
    return response.items;
  },
  getGoogleAuthUrl: (services: string[] = ["gmail", "calendar", "contacts"]) =>
    apiRequest<import("@/types").GoogleAuthUrlResponse>(
      `/integrations/google/auth-url?services=${services.join("&services=")}`,
    ),
  importLinkedIn: (content: string, importType: string = "profile") =>
    apiRequest<import("@/types").DataSource>("/integrations/linkedin/import", {
      method: "POST",
      body: JSON.stringify({ content, import_type: importType }),
    }),
  addManualNotes: (content: string) =>
    apiRequest<import("@/types").DataSource>("/integrations/manual-notes", {
      method: "POST",
      body: JSON.stringify({ content }),
    }),
  disconnect: (sourceId: string, deleteData: boolean = false) =>
    apiRequest<{ deleted_id: string; data_deleted: boolean }>(
      `/integrations/${sourceId}?delete_data=${deleteData}`,
      { method: "DELETE" },
    ),
  syncSource: (sourceId: string) =>
    apiRequest<import("@/types").SyncTriggerResponse>(
      `/integrations/${sourceId}/sync`,
      { method: "POST" },
    ),
};

// Sync API
export const syncApi = {
  getProgress: () =>
    apiRequest<import("@/types").SyncProgress>("/sync/progress"),
  syncAll: (force: boolean = false) =>
    apiRequest<import("@/types").SyncTriggerResponse>("/sync", {
      method: "POST",
      body: JSON.stringify({ scope: "all", force }),
    }),
};

// Prompt create request type
export interface PromptCreateRequest {
  promptType: string;
  question: string;
  context?: string | null;
  entityId?: string | null;
  entityType?: string | null;
  entityName?: string | null;
  options?: Array<{ value: string; label: string }> | null;
  allowCustom?: boolean;
  priority?: number;
  expiresInDays?: number | null;
}

// Prompts API
export const promptsApi = {
  list: (params?: {
    promptType?: string;
    page?: number;
    pageSize?: number;
  }) => {
    const query = new URLSearchParams();
    if (params?.promptType) query.set("prompt_type", params.promptType);
    query.set("page", (params?.page ?? 1).toString());
    query.set("page_size", (params?.pageSize ?? 10).toString());
    const queryString = query.toString();
    return apiRequest<import("@/types").PromptListResponse>(
      `/prompts${queryString ? `?${queryString}` : ""}`,
    );
  },
  get: (id: string) => apiRequest<import("@/types").Prompt>(`/prompts/${id}`),
  getStats: () => apiRequest<import("@/types").PromptStats>("/prompts/stats"),
  create: (data: PromptCreateRequest) =>
    apiRequest<import("@/types").Prompt>("/prompts", {
      method: "POST",
      body: JSON.stringify({
        prompt_type: data.promptType,
        question: data.question,
        context: data.context,
        entity_id: data.entityId,
        entity_type: data.entityType,
        entity_name: data.entityName,
        options: data.options,
        allow_custom: data.allowCustom ?? true,
        priority: data.priority ?? 0,
        expires_in_days: data.expiresInDays ?? 30,
      }),
    }),
  respond: (id: string, data: import("@/types").PromptRespondRequest) =>
    apiRequest<import("@/types").ApplyAnswerResponse>(
      `/prompts/${id}/respond`,
      {
        method: "POST",
        body: JSON.stringify(data),
      },
    ),
  skip: (id: string, showAfterHours: number = 24) =>
    apiRequest<import("@/types").Prompt>(`/prompts/${id}/skip`, {
      method: "POST",
      body: JSON.stringify({ show_after_hours: showAfterHours }),
    }),
  dismiss: (id: string) =>
    apiRequest<import("@/types").Prompt>(`/prompts/${id}/dismiss`, {
      method: "POST",
    }),
  batch: (maxPrompts: number = 20) =>
    apiRequest<import("@/types").GeneratePromptsResponse>("/prompts/batch", {
      method: "POST",
      body: JSON.stringify({ max_prompts: maxPrompts }),
    }),
};

// Memory API (dashboard stats, people, episodes, health)
export const memoryApi = {
  getStats: () =>
    apiRequest<import("@/types").MemoryStats>("/memory/stats"),
  getHealth: () =>
    apiRequest<import("@/types").DataHealth>("/memory/health"),
  listPeople: (params?: { search?: string; page?: number; pageSize?: number }) => {
    const query = new URLSearchParams();
    if (params?.search) query.set("search", params.search);
    query.set("page", (params?.page ?? 1).toString());
    query.set("page_size", (params?.pageSize ?? 50).toString());
    return apiRequest<import("@/types").PersonListResponse>(
      `/memory/people?${query.toString()}`,
    );
  },
  getPerson: (id: string) =>
    apiRequest<import("@/types").PersonDetail>(`/memory/people/${id}`),
  verifyPerson: (id: string, data: import("@/types").PersonVerifyRequest) =>
    apiRequest<import("@/types").PersonVerifyResponse>(
      `/memory/people/${id}/verify`,
      {
        method: "PUT",
        body: JSON.stringify(data),
      },
    ),
  listEpisodes: (params?: { episodeType?: string; page?: number; pageSize?: number }) => {
    const query = new URLSearchParams();
    if (params?.episodeType) query.set("episode_type", params.episodeType);
    query.set("page", (params?.page ?? 1).toString());
    query.set("page_size", (params?.pageSize ?? 50).toString());
    return apiRequest<import("@/types").EpisodeListResponse>(
      `/memory/episodes?${query.toString()}`,
    );
  },
  getKnowledge: () =>
    apiRequest<import("@/types").MemoryTypeExport>("/export/memories/knowledge"),
};

// Export all APIs
export const api = {
  auth: authApi,
  facts: factsApi,
  entities: entitiesApi,
  sources: sourcesApi,
  evidence: evidenceApi,
  ingest: ingestApi,
  chat: chatApi,
  onboarding: onboardingApi,
  integrations: integrationsApi,
  sync: syncApi,
  prompts: promptsApi,
  memory: memoryApi,
};

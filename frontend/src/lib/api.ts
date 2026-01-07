/**
 * API client for Continuum FastAPI backend
 */

import { createClient } from '@supabase/supabase-js';

// Supabase client for auth
const supabaseUrl = import.meta.env.VITE_SUPABASE_URL || '';
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY || '';

export const supabase = createClient(supabaseUrl, supabaseAnonKey);

// API base URL (proxied through Vite in dev, same origin in prod)
const API_BASE = '/api/v1';

/**
 * Get the current auth token from Supabase
 */
async function getAuthToken(): Promise<string | null> {
  const { data: { session } } = await supabase.auth.getSession();
  return session?.access_token || null;
}

/**
 * Make an authenticated API request
 */
async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token = await getAuthToken();

  const headers: HeadersInit = {
    'Content-Type': 'application/json',
    ...options.headers,
  };

  if (token) {
    (headers as Record<string, string>)['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || `API error: ${response.status}`);
  }

  return response.json();
}

// Auth API
export const authApi = {
  me: () => apiRequest<import('@/types').User>('/auth/me'),
};

// Facts API
export const factsApi = {
  list: (search?: string) =>
    apiRequest<import('@/types').FactWithSource[]>(
      `/facts${search ? `?search=${encodeURIComponent(search)}` : ''}`
    ),
  delete: (id: number) =>
    apiRequest<void>(`/facts/${id}`, { method: 'DELETE' }),
};

// Entities API
export const entitiesApi = {
  list: (params?: { entityType?: string; search?: string }) => {
    const query = new URLSearchParams();
    if (params?.entityType) query.set('entity_type', params.entityType);
    if (params?.search) query.set('search', params.search);
    const queryString = query.toString();
    return apiRequest<import('@/types').PaginatedResponse<import('@/types').Entity>>(
      `/entities${queryString ? `?${queryString}` : ''}`
    );
  },
  get: (id: string) =>
    apiRequest<import('@/types').Entity>(`/entities/${id}`),
  getEvidence: (id: string) =>
    apiRequest<import('@/types').EvidenceLink[]>(`/entities/${id}/evidence`),
};

// Sources API
export const sourcesApi = {
  list: () => apiRequest<import('@/types').Source[]>('/sources'),
};

// Ingest API
export const ingestApi = {
  ingest: (data: import('@/types').IngestRequest) =>
    apiRequest<import('@/types').IngestResponse>('/ingest', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
};

// Chat API
export const chatApi = {
  send: (data: import('@/types').ChatRequest) =>
    apiRequest<import('@/types').ChatResponse>('/chat', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  listConversations: () =>
    apiRequest<import('@/types').Conversation[]>('/chat/conversations'),
  getConversation: (id: string) =>
    apiRequest<import('@/types').Conversation & { messages: import('@/types').Message[] }>(
      `/chat/conversations/${id}`
    ),
};

// Onboarding API
export const onboardingApi = {
  getStatus: () =>
    apiRequest<import('@/types').OnboardingStatus>('/onboarding/status'),
  complete: () =>
    apiRequest<import('@/types').OnboardingCompleteResponse>('/onboarding/complete', {
      method: 'POST',
    }),
};

// Integrations API
export const integrationsApi = {
  list: () =>
    apiRequest<import('@/types').DataSource[]>('/integrations'),
  getGoogleAuthUrl: (services: string[] = ['gmail', 'calendar', 'contacts']) =>
    apiRequest<import('@/types').GoogleAuthUrlResponse>(
      `/integrations/google/auth-url?services=${services.join('&services=')}`
    ),
  importLinkedIn: (content: string, importType: string = 'profile') =>
    apiRequest<import('@/types').DataSource>('/integrations/linkedin/import', {
      method: 'POST',
      body: JSON.stringify({ content, import_type: importType }),
    }),
  addManualNotes: (content: string) =>
    apiRequest<import('@/types').DataSource>('/integrations/manual-notes', {
      method: 'POST',
      body: JSON.stringify({ content }),
    }),
};

// Export all APIs
export const api = {
  auth: authApi,
  facts: factsApi,
  entities: entitiesApi,
  sources: sourcesApi,
  ingest: ingestApi,
  chat: chatApi,
  onboarding: onboardingApi,
  integrations: integrationsApi,
};

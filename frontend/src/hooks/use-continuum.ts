import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { IngestRequest, ChatRequest, FactWithSource, Source, Entity, ChatResponse, DataSource } from "@/types";

// ============================================
// FACTS (MEMORY) HOOKS
// ============================================

export function useFacts(filters?: { search?: string; category?: string }) {
  return useQuery({
    queryKey: ["facts", filters],
    queryFn: async () => {
      const response = await api.facts.list(filters?.search);
      return response.items;
    },
  });
}

export function useDeleteFact() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      return api.facts.delete(id);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["facts"] });
    },
  });
}

// ============================================
// ENTITIES HOOKS
// ============================================

export function useEntities(filters?: { entityType?: string; search?: string }) {
  return useQuery({
    queryKey: ["entities", filters],
    queryFn: async () => {
      const response = await api.entities.list(filters);
      return response.items;
    },
  });
}

export function useEntity(id: string) {
  return useQuery({
    queryKey: ["entities", id],
    queryFn: async () => {
      return api.entities.get(id);
    },
    enabled: !!id,
  });
}

export function useEntityEvidence(id: string) {
  return useQuery({
    queryKey: ["entities", id, "evidence"],
    queryFn: async () => {
      return api.entities.getEvidence(id);
    },
    enabled: !!id,
  });
}

// ============================================
// SOURCES (DATA) HOOKS
// ============================================

export function useSources() {
  return useQuery({
    queryKey: ["sources"],
    queryFn: async (): Promise<DataSource[]> => {
      return api.sources.list();
    },
  });
}

export function useDisconnectSource() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ sourceId, deleteData }: { sourceId: string; deleteData: boolean }) => {
      return api.integrations.disconnect(sourceId, deleteData);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sources"] });
    },
  });
}

export function useIngestSource() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: IngestRequest) => {
      return api.ingest.ingest(data);
    },
    onSuccess: () => {
      // Invalidate both sources and facts since ingestion creates both
      queryClient.invalidateQueries({ queryKey: ["sources"] });
      queryClient.invalidateQueries({ queryKey: ["facts"] });
      queryClient.invalidateQueries({ queryKey: ["entities"] });
    },
  });
}

// ============================================
// CHAT HOOKS
// ============================================

export function useChatMutation() {
  return useMutation({
    mutationFn: async (data: ChatRequest) => {
      return api.chat.send(data);
    },
  });
}

export function useConversations() {
  return useQuery({
    queryKey: ["conversations"],
    queryFn: async () => {
      const response = await api.chat.listConversations();
      return response.items;
    },
  });
}

export function useConversation(id: string) {
  return useQuery({
    queryKey: ["conversations", id],
    queryFn: async () => {
      return api.chat.getConversation(id);
    },
    enabled: !!id,
  });
}

export function useDeleteConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      return api.chat.deleteConversation(id);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
    },
  });
}

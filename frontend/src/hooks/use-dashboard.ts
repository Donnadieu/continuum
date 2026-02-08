import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { MemoryStats, DataHealth, Conversation } from "@/types";

export function useMemoryStats() {
  return useQuery<MemoryStats>({
    queryKey: ["memory", "stats"],
    queryFn: () => api.memory.getStats(),
  });
}

export function useDataHealth() {
  return useQuery<DataHealth>({
    queryKey: ["memory", "health"],
    queryFn: () => api.memory.getHealth(),
  });
}

export function useRecentConversations(limit: number = 4) {
  return useQuery<Conversation[]>({
    queryKey: ["conversations", "recent", limit],
    queryFn: async () => {
      const response = await api.chat.listConversations(1, limit);
      return response.items;
    },
  });
}

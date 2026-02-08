import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

// Re-export useMemoryStats from use-dashboard to avoid duplication
export { useMemoryStats } from "@/hooks/use-dashboard";

export function useEpisodes(filters?: {
  episodeType?: string;
  page?: number;
}) {
  return useQuery({
    queryKey: ["memory", "episodes", filters],
    queryFn: () =>
      api.memory.listEpisodes({
        episodeType: filters?.episodeType,
        page: filters?.page,
      }),
  });
}

export function useKnowledge() {
  return useQuery({
    queryKey: ["memory", "knowledge"],
    queryFn: () => api.memory.getKnowledge(),
  });
}

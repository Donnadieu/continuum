import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { PersonVerifyRequest } from "@/types";

export function usePeople(filters?: { search?: string; page?: number }) {
  return useQuery({
    queryKey: ["people", filters],
    queryFn: () => api.memory.listPeople(filters),
  });
}

export function usePerson(id: string | null) {
  return useQuery({
    queryKey: ["people", id],
    queryFn: () => api.memory.getPerson(id!),
    enabled: !!id,
  });
}

export function useVerifyPerson() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: PersonVerifyRequest }) =>
      api.memory.verifyPerson(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["people"] });
    },
  });
}

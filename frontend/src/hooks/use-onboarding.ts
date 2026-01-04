/**
 * Hook for managing user onboarding state and actions.
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { onboardingApi, integrationsApi } from "@/lib/api";
import { useAuth } from "@/hooks/use-auth";
import type { OnboardingStatus, DataSource } from "@/types";

/**
 * Hook for managing onboarding state.
 */
export function useOnboarding() {
  const queryClient = useQueryClient();
  const { user } = useAuth();

  // Query onboarding status - only when user is authenticated
  const {
    data: status,
    isLoading,
    error,
    refetch,
  } = useQuery<OnboardingStatus>({
    queryKey: ["onboarding", "status"],
    queryFn: onboardingApi.getStatus,
    staleTime: 30000, // 30 seconds
    enabled: !!user, // Only fetch when user is logged in
  });

  // Mutation to complete onboarding
  const completeMutation = useMutation({
    mutationFn: onboardingApi.complete,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["onboarding"] });
    },
  });

  // If there's an error or no data yet, assume not onboarded
  // This ensures the onboarding flow shows when API fails
  const isOnboarded = status?.onboardingCompleted === true;

  return {
    isOnboarded,
    completedAt: status?.completedAt ?? null,
    connectedSources: status?.connectedSources ?? [],
    isLoading,
    error,
    refetch,
    completeOnboarding: completeMutation.mutate,
    isCompleting: completeMutation.isPending,
    completeError: completeMutation.error,
  };
}

/**
 * Hook for managing data source integrations.
 */
export function useIntegrations() {
  const queryClient = useQueryClient();
  const { user } = useAuth();

  // Query connected integrations - only when user is authenticated
  const {
    data: integrations,
    isLoading,
    error,
    refetch,
  } = useQuery<DataSource[]>({
    queryKey: ["integrations"],
    queryFn: integrationsApi.list,
    staleTime: 30000,
    enabled: !!user,
  });

  return {
    integrations: integrations ?? [],
    isLoading,
    error,
    refetch,
  };
}

/**
 * Hook for Google OAuth flow.
 */
export function useGoogleOAuth() {
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: async (services: string[] = ["gmail", "calendar", "contacts"]) => {
      const response = await integrationsApi.getGoogleAuthUrl(services);
      // Redirect to Google OAuth
      window.location.href = response.authUrl;
    },
    onSuccess: () => {
      // Will redirect, but invalidate for when user returns
      queryClient.invalidateQueries({ queryKey: ["integrations"] });
      queryClient.invalidateQueries({ queryKey: ["onboarding"] });
    },
  });

  return {
    startOAuth: mutation.mutate,
    isRedirecting: mutation.isPending,
    error: mutation.error,
  };
}

/**
 * Hook for LinkedIn import.
 */
export function useLinkedInImport() {
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: ({
      content,
      importType = "profile",
    }: {
      content: string;
      importType?: string;
    }) => integrationsApi.importLinkedIn(content, importType),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integrations"] });
      queryClient.invalidateQueries({ queryKey: ["onboarding"] });
    },
  });

  return {
    importLinkedIn: mutation.mutate,
    isImporting: mutation.isPending,
    error: mutation.error,
    data: mutation.data,
  };
}

/**
 * Hook for manual notes.
 */
export function useManualNotes() {
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: (content: string) => integrationsApi.addManualNotes(content),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["integrations"] });
      queryClient.invalidateQueries({ queryKey: ["onboarding"] });
    },
  });

  return {
    addNotes: mutation.mutate,
    isAdding: mutation.isPending,
    error: mutation.error,
    data: mutation.data,
  };
}

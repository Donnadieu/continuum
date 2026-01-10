/**
 * Hook for polling sync progress during onboarding.
 * Provides real-time sync status with automatic polling that stops when complete.
 */

import { useEffect, useState, useCallback, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { syncApi } from "@/lib/api";
import { useAuth } from "@/hooks/use-auth";
import type { SyncProgress } from "@/types";

const DEFAULT_POLL_INTERVAL = 3000; // 3 seconds

interface UseSyncProgressOptions {
  /** Polling interval in milliseconds. Default: 3000ms */
  pollInterval?: number;
  /** Whether polling is enabled. Default: true */
  enabled?: boolean;
  /** Callback when sync completes successfully */
  onComplete?: () => void;
  /** Callback when sync has errors */
  onError?: () => void;
}

interface UseSyncProgressReturn {
  /** Current sync progress data */
  progress: SyncProgress | null;
  /** Whether sync is currently in progress (pending or syncing sources) */
  isSyncing: boolean;
  /** Whether all sources have completed */
  isComplete: boolean;
  /** Whether any source has errors */
  hasErrors: boolean;
  /** Total number of sources */
  totalSources: number;
  /** Whether the query is loading */
  isLoading: boolean;
  /** Any error from the query */
  error: Error | null;
  /** Manually refetch the progress */
  refetch: () => void;
}

/**
 * Hook for polling sync progress during onboarding.
 * Automatically stops polling when all sources complete.
 */
export function useSyncProgress(
  options: UseSyncProgressOptions = {}
): UseSyncProgressReturn {
  const {
    pollInterval = DEFAULT_POLL_INTERVAL,
    enabled = true,
    onComplete,
    onError,
  } = options;

  const { user } = useAuth();
  const [shouldPoll, setShouldPoll] = useState(true);
  const completedRef = useRef(false);
  const errorNotifiedRef = useRef(false);

  const {
    data: progress,
    isLoading,
    error,
    refetch,
  } = useQuery<SyncProgress>({
    queryKey: ["sync", "progress"],
    queryFn: syncApi.getProgress,
    refetchInterval: shouldPoll && enabled ? pollInterval : false,
    enabled: !!user && enabled,
    staleTime: 1000, // Consider data stale after 1 second
  });

  // Calculate derived states
  const isSyncing =
    progress !== undefined &&
    progress !== null &&
    (progress.sourcesPending > 0 || progress.sourcesSyncing > 0);

  const isComplete = progress?.allComplete ?? false;

  const hasErrors =
    progress !== undefined &&
    progress !== null &&
    progress.sourcesError > 0;

  const totalSources =
    progress !== undefined && progress !== null
      ? progress.sourcesPending +
        progress.sourcesSyncing +
        progress.sourcesCompleted +
        progress.sourcesError
      : 0;

  // Stop polling when complete
  useEffect(() => {
    if (isComplete && !completedRef.current) {
      setShouldPoll(false);
      completedRef.current = true;
      onComplete?.();
    }
  }, [isComplete, onComplete]);

  // Notify on errors (only once)
  useEffect(() => {
    if (hasErrors && !errorNotifiedRef.current) {
      errorNotifiedRef.current = true;
      onError?.();
    }
  }, [hasErrors, onError]);

  // Reset refs when component re-mounts with new options
  useEffect(() => {
    return () => {
      completedRef.current = false;
      errorNotifiedRef.current = false;
    };
  }, []);

  const handleRefetch = useCallback(() => {
    refetch();
  }, [refetch]);

  return {
    progress: progress ?? null,
    isSyncing,
    isComplete,
    hasErrors,
    totalSources,
    isLoading,
    error: error as Error | null,
    refetch: handleRefetch,
  };
}

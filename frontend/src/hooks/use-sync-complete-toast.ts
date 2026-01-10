/**
 * Hook to show a toast notification when sync completes.
 * Designed to work with useSyncProgress hook.
 *
 * @example
 * ```tsx
 * import { useSyncProgress } from '@/hooks/use-sync-progress';
 * import { useSyncCompleteToast } from '@/hooks/use-sync-complete-toast';
 *
 * function MyComponent() {
 *   const { showSyncCompleteToast, showSyncErrorToast } = useSyncCompleteToast();
 *   const { isSyncing, isComplete, hasErrors } = useSyncProgress({
 *     onComplete: showSyncCompleteToast,
 *     onError: showSyncErrorToast,
 *   });
 *   // ...
 * }
 * ```
 */

import { useCallback } from "react";
import { toast } from "@/hooks/use-toast";

/** Duration for sync complete toast in milliseconds (5 seconds) */
const TOAST_DURATION = 5000;

interface UseSyncCompleteToastReturn {
  /** Show a success toast when sync completes */
  showSyncCompleteToast: () => void;
  /** Show a warning toast when sync has errors */
  showSyncErrorToast: () => void;
}

/**
 * Hook to show toast notifications for sync completion.
 * Returns callback functions suitable for useSyncProgress onComplete/onError options.
 */
export function useSyncCompleteToast(): UseSyncCompleteToastReturn {
  const showSyncCompleteToast = useCallback(() => {
    toast({
      title: "Your data is ready!",
      description: "All your sources have been synced successfully.",
      duration: TOAST_DURATION,
    });
  }, []);

  const showSyncErrorToast = useCallback(() => {
    toast({
      title: "Sync completed with issues",
      description: "Some sources encountered errors during sync.",
      variant: "destructive",
      duration: TOAST_DURATION,
    });
  }, []);

  return {
    showSyncCompleteToast,
    showSyncErrorToast,
  };
}

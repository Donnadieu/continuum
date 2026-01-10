/**
 * SyncProgressIndicator component for displaying sync status during onboarding.
 * Shows loading state while syncing, checkmark when complete, warning on errors.
 */

import { Loader2, Check, AlertTriangle } from "lucide-react";
import { cn } from "@/lib/utils";

interface SyncProgressIndicatorProps {
  /** Whether sync is currently in progress */
  isSyncing: boolean;
  /** Whether all sources have completed syncing */
  isComplete: boolean;
  /** Whether any source has sync errors */
  hasErrors: boolean;
  /** Total number of sources being synced */
  totalSources: number;
  /** Number of sources completed */
  sourcesCompleted: number;
  /** Number of sources with errors */
  sourcesError: number;
  /** Optional className for styling */
  className?: string;
}

/**
 * A visual indicator showing the current sync status.
 * - Shows spinner while syncing
 * - Shows checkmark when complete
 * - Shows warning icon if there are errors
 */
export function SyncProgressIndicator({
  isSyncing,
  isComplete,
  hasErrors,
  totalSources,
  sourcesCompleted,
  sourcesError,
  className,
}: SyncProgressIndicatorProps) {
  // No sources connected yet
  if (totalSources === 0) {
    return (
      <div className={cn("flex items-center gap-3", className)}>
        <div className="w-10 h-10 rounded-full bg-muted flex items-center justify-center">
          <Loader2 className="w-5 h-5 text-muted-foreground animate-spin" />
        </div>
        <div>
          <p className="text-sm font-medium text-muted-foreground">
            Waiting for data sources...
          </p>
          <p className="text-xs text-muted-foreground">
            Connect a source to start syncing
          </p>
        </div>
      </div>
    );
  }

  // Syncing in progress
  if (isSyncing) {
    return (
      <div className={cn("flex items-center gap-3", className)}>
        <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center">
          <Loader2 className="w-5 h-5 text-primary animate-spin" />
        </div>
        <div>
          <p className="text-sm font-medium">Syncing your data...</p>
          <p className="text-xs text-muted-foreground">
            {sourcesCompleted} of {totalSources} source
            {totalSources !== 1 ? "s" : ""} complete
          </p>
        </div>
      </div>
    );
  }

  // Complete with errors
  if (hasErrors) {
    const successCount = sourcesCompleted;
    return (
      <div className={cn("flex items-center gap-3", className)}>
        <div className="w-10 h-10 rounded-full bg-yellow-500/10 flex items-center justify-center">
          <AlertTriangle className="w-5 h-5 text-yellow-500" />
        </div>
        <div>
          <p className="text-sm font-medium">Sync completed with issues</p>
          <p className="text-xs text-muted-foreground">
            {successCount} source{successCount !== 1 ? "s" : ""} synced,{" "}
            {sourcesError} had errors
          </p>
        </div>
      </div>
    );
  }

  // All complete successfully
  if (isComplete) {
    return (
      <div className={cn("flex items-center gap-3", className)}>
        <div className="w-10 h-10 rounded-full bg-green-500/10 flex items-center justify-center">
          <Check className="w-5 h-5 text-green-500" />
        </div>
        <div>
          <p className="text-sm font-medium text-green-600 dark:text-green-400">
            Sync complete!
          </p>
          <p className="text-xs text-muted-foreground">
            {totalSources} source{totalSources !== 1 ? "s" : ""} synced
            successfully
          </p>
        </div>
      </div>
    );
  }

  // Fallback - shouldn't reach here normally
  return (
    <div className={cn("flex items-center gap-3", className)}>
      <div className="w-10 h-10 rounded-full bg-muted flex items-center justify-center">
        <Loader2 className="w-5 h-5 text-muted-foreground" />
      </div>
      <div>
        <p className="text-sm font-medium text-muted-foreground">
          Checking sync status...
        </p>
      </div>
    </div>
  );
}

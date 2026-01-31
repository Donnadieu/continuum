/**
 * ConnectedSourcesList component displays a summary of all connected data sources.
 * Shows icon, name, connection date, last sync time, sync status badge, and disconnect button.
 */

import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { getSourceIcon } from "./SourceIcons";
import { getSourceByType, type SourceConfig } from "@/config/sources";
import type { DataSource } from "@/types";
import {
  Loader2,
  CheckCircle2,
  AlertCircle,
  Clock,
  Unplug,
  RefreshCw,
} from "lucide-react";
import { format, formatDistanceToNow } from "date-fns";

export interface ConnectedSourcesListProps {
  /** Connected data sources from the API */
  connectedSources: DataSource[] | undefined;
  /** Whether the sources are currently loading */
  isLoading?: boolean;
  /** Callback when user clicks Disconnect on a source */
  onDisconnect?: (source: SourceConfig, dataSource: DataSource) => void;
  /** Callback when user clicks Sync on a source */
  onSync?: (source: SourceConfig, dataSource: DataSource) => void;
  /** Set of source IDs currently syncing */
  syncingSourceIds?: Set<string>;
  /** Additional className for the container */
  className?: string;
}

/**
 * Get sync status badge based on DataSource sync status.
 */
function SyncStatusBadge({ status }: { status: DataSource["syncStatus"] }) {
  switch (status) {
    case "completed":
      return (
        <Badge
          variant="outline"
          className="text-[10px] border-green-500/30 text-green-600 dark:text-green-400 bg-green-500/10"
        >
          <CheckCircle2 className="w-3 h-3 mr-1" />
          Synced
        </Badge>
      );
    case "syncing":
      return (
        <Badge
          variant="outline"
          className="text-[10px] border-blue-500/30 text-blue-600 dark:text-blue-400 bg-blue-500/10"
        >
          <Loader2 className="w-3 h-3 mr-1 animate-spin" />
          Syncing
        </Badge>
      );
    case "error":
      return (
        <Badge
          variant="outline"
          className="text-[10px] border-red-500/30 text-red-600 dark:text-red-400 bg-red-500/10"
        >
          <AlertCircle className="w-3 h-3 mr-1" />
          Error
        </Badge>
      );
    default:
      return (
        <Badge
          variant="outline"
          className="text-[10px] border-yellow-500/30 text-yellow-600 dark:text-yellow-400 bg-yellow-500/10"
        >
          <Clock className="w-3 h-3 mr-1" />
          Pending
        </Badge>
      );
  }
}

/**
 * Single row in the connected sources list.
 */
function ConnectedSourceRow({
  dataSource,
  sourceConfig,
  onDisconnect,
  onSync,
  isSyncing,
}: {
  dataSource: DataSource;
  sourceConfig: SourceConfig;
  onDisconnect?: (source: SourceConfig, dataSource: DataSource) => void;
  onSync?: (source: SourceConfig, dataSource: DataSource) => void;
  isSyncing?: boolean;
}) {
  const Icon = getSourceIcon(sourceConfig.provider);

  const handleDisconnect = () => {
    if (onDisconnect) {
      onDisconnect(sourceConfig, dataSource);
    }
  };

  const handleSync = () => {
    if (onSync && !isSyncing) {
      onSync(sourceConfig, dataSource);
    }
  };

  // Show syncing status if currently syncing or if dataSource says syncing
  const showSyncing = isSyncing || dataSource.syncStatus === "syncing";

  return (
    <div className="group flex items-center gap-3 sm:gap-4 p-3 rounded-lg border bg-card hover:bg-accent/50 transition-colors min-w-[320px]">
      {/* Icon */}
      <div className="w-9 h-9 rounded-lg bg-secondary flex items-center justify-center shrink-0">
        <Icon className="w-4 h-4" />
      </div>

      {/* Source info */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="font-medium text-sm truncate">
            {sourceConfig.name}
          </span>
          <SyncStatusBadge status={showSyncing ? "syncing" : dataSource.syncStatus} />
        </div>
        <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted-foreground mt-0.5">
          <span className="whitespace-nowrap">
            Connected {format(new Date(dataSource.createdAt), "MMM d, yyyy")}
          </span>
          {dataSource.lastSyncAt && (
            <>
              <span className="text-muted-foreground/50 hidden sm:inline">•</span>
              <span className="whitespace-nowrap">
                Last synced{" "}
                {formatDistanceToNow(new Date(dataSource.lastSyncAt), {
                  addSuffix: true,
                })}
              </span>
            </>
          )}
        </div>
      </div>

      {/* Action buttons - always visible */}
      <div className="flex items-center gap-1 shrink-0">
        {/* Sync button */}
        <Button
          variant="outline"
          size="sm"
          className="text-xs"
          onClick={handleSync}
          disabled={showSyncing}
        >
          <RefreshCw className={cn("w-4 h-4 sm:mr-1", showSyncing && "animate-spin")} />
          <span className="hidden sm:inline">{showSyncing ? "Syncing" : "Sync"}</span>
        </Button>

        {/* Disconnect button */}
        <Button
          variant="ghost"
          size="sm"
          className="text-xs text-muted-foreground hover:text-destructive"
          onClick={handleDisconnect}
          disabled={showSyncing}
        >
          <Unplug className="w-4 h-4 sm:mr-1" />
          <span className="hidden sm:inline">Disconnect</span>
        </Button>
      </div>
    </div>
  );
}

/**
 * ConnectedSourcesList displays all connected data sources in a summary list.
 */
export function ConnectedSourcesList({
  connectedSources,
  isLoading,
  onDisconnect,
  onSync,
  syncingSourceIds,
  className,
}: ConnectedSourcesListProps) {
  // Loading state
  if (isLoading) {
    return (
      <div className={cn("space-y-4", className)}>
        <h2 className="text-lg font-semibold">Connected Sources</h2>
        <div className="flex items-center justify-center py-8 text-muted-foreground">
          <Loader2 className="w-5 h-5 mr-2 animate-spin" />
          Loading connected sources...
        </div>
      </div>
    );
  }

  // Filter out sources without matching config and map to pairs
  const sourcePairs: { dataSource: DataSource; sourceConfig: SourceConfig }[] =
    [];

  if (connectedSources) {
    for (const dataSource of connectedSources) {
      const sourceConfig = getSourceByType(dataSource.sourceType);
      if (sourceConfig) {
        sourcePairs.push({ dataSource, sourceConfig });
      }
    }
  }

  // Empty state
  if (sourcePairs.length === 0) {
    return (
      <div className={cn("space-y-4", className)}>
        <h2 className="text-lg font-semibold">Connected Sources</h2>
        <div className="rounded-lg border border-dashed p-8 text-center">
          <p className="text-muted-foreground">
            No sources connected yet. Connect your first data source above to
            start building your personal context.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className={cn("space-y-4", className)}>
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Connected Sources</h2>
        <Badge variant="secondary" className="text-xs">
          {sourcePairs.length} connected
        </Badge>
      </div>

      <div className="space-y-2 overflow-x-auto">
        {sourcePairs.map(({ dataSource, sourceConfig }) => (
          <ConnectedSourceRow
            key={dataSource.id}
            dataSource={dataSource}
            sourceConfig={sourceConfig}
            onDisconnect={onDisconnect}
            onSync={onSync}
            isSyncing={syncingSourceIds?.has(dataSource.id)}
          />
        ))}
      </div>
    </div>
  );
}

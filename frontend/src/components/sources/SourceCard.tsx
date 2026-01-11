/**
 * SourceCard component for displaying data source cards.
 * Supports three visual states: available, connected, and coming_soon.
 */

import { cn } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { getSourceIcon } from "./SourceIcons";
import type { SourceConfig } from "@/config/sources";
import type { DataSource } from "@/types";
import { Loader2, CheckCircle2, AlertCircle, Clock } from "lucide-react";
import { format, formatDistanceToNow } from "date-fns";

export type SourceCardState = "available" | "connected" | "coming_soon";

export interface SourceCardProps {
  /** Source configuration from sources.ts */
  source: SourceConfig;
  /** Optional connected data source from the API */
  connectedSource?: DataSource | null;
  /** Callback when user clicks Connect */
  onConnect?: (source: SourceConfig) => void;
  /** Callback when user clicks Disconnect */
  onDisconnect?: (source: SourceConfig, dataSource: DataSource) => void;
  /** Override the card state (useful for testing) */
  stateOverride?: SourceCardState;
  /** Additional className for the card */
  className?: string;
}

/**
 * Determine the visual state of the card based on source config and connection status.
 */
function getCardState(
  source: SourceConfig,
  connectedSource?: DataSource | null,
  stateOverride?: SourceCardState
): SourceCardState {
  if (stateOverride) return stateOverride;
  if (connectedSource) return "connected";
  if (!source.available) return "coming_soon";
  return "available";
}

/**
 * Get sync status badge based on DataSource sync status.
 */
function SyncStatusBadge({ status }: { status: DataSource["syncStatus"] }) {
  switch (status) {
    case "completed":
      return (
        <div className="flex items-center gap-1 text-[10px] text-green-600 dark:text-green-400 bg-green-500/10 px-2 py-0.5 rounded-full border border-green-500/20">
          <CheckCircle2 className="w-3 h-3" />
          Synced
        </div>
      );
    case "syncing":
      return (
        <div className="flex items-center gap-1 text-[10px] text-blue-600 dark:text-blue-400 bg-blue-500/10 px-2 py-0.5 rounded-full border border-blue-500/20">
          <Loader2 className="w-3 h-3 animate-spin" />
          Syncing
        </div>
      );
    case "error":
      return (
        <div className="flex items-center gap-1 text-[10px] text-red-600 dark:text-red-400 bg-red-500/10 px-2 py-0.5 rounded-full border border-red-500/20">
          <AlertCircle className="w-3 h-3" />
          Error
        </div>
      );
    default:
      return (
        <div className="flex items-center gap-1 text-[10px] text-yellow-600 dark:text-yellow-400 bg-yellow-500/10 px-2 py-0.5 rounded-full border border-yellow-500/20">
          <Clock className="w-3 h-3" />
          Pending
        </div>
      );
  }
}

/**
 * SourceCard component displays a data source with connection status.
 */
export function SourceCard({
  source,
  connectedSource,
  onConnect,
  onDisconnect,
  stateOverride,
  className,
}: SourceCardProps) {
  const state = getCardState(source, connectedSource, stateOverride);
  const Icon = getSourceIcon(source.provider);

  const handleClick = () => {
    if (state === "available" && onConnect) {
      onConnect(source);
    }
  };

  const handleDisconnect = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (connectedSource && onDisconnect) {
      onDisconnect(source, connectedSource);
    }
  };

  return (
    <Card
      className={cn(
        "relative transition-all duration-200 flex flex-col h-full",
        // Available state - interactive with hover
        state === "available" && [
          "cursor-pointer",
          "hover:border-primary/50 hover:shadow-md",
          "active:scale-[0.98]",
        ],
        // Connected state
        state === "connected" && "border-green-500/30 bg-green-500/5",
        // Coming soon state - muted and non-interactive
        state === "coming_soon" && [
          "opacity-60 cursor-not-allowed",
          "bg-muted/30",
        ],
        className
      )}
      onClick={state === "available" ? handleClick : undefined}
    >
      <CardHeader className="pb-3 flex-1">
        <div className="flex items-start justify-between gap-2">
          {/* Icon */}
          <div
            className={cn(
              "w-10 h-10 rounded-lg flex items-center justify-center shrink-0",
              state === "coming_soon"
                ? "bg-muted text-muted-foreground"
                : "bg-secondary"
            )}
          >
            <Icon className="w-5 h-5" />
          </div>

          {/* Status badges */}
          <div className="flex flex-col items-end gap-1">
            {state === "connected" && (
              <Badge
                variant="outline"
                className="text-[10px] border-green-500/30 text-green-600 dark:text-green-400 bg-green-500/10"
              >
                <CheckCircle2 className="w-3 h-3 mr-1" />
                Connected
              </Badge>
            )}
            {state === "coming_soon" && (
              <Badge variant="secondary" className="text-[10px]">
                Coming Soon
              </Badge>
            )}
          </div>
        </div>

        <CardTitle className="text-base mt-2">{source.name}</CardTitle>
        <CardDescription
          className={cn(
            "text-xs line-clamp-2",
            state === "coming_soon" && "text-muted-foreground/70"
          )}
        >
          {source.description}
        </CardDescription>
      </CardHeader>

      <CardContent className="pt-0">
        {/* Connected state - show sync info and disconnect */}
        {state === "connected" && connectedSource && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <SyncStatusBadge status={connectedSource.syncStatus} />
              {connectedSource.lastSyncAt && (
                <span className="text-[10px] text-muted-foreground">
                  {formatDistanceToNow(new Date(connectedSource.lastSyncAt), {
                    addSuffix: true,
                  })}
                </span>
              )}
            </div>
            <Button
              variant="outline"
              size="sm"
              className="w-full text-xs text-muted-foreground hover:text-destructive hover:border-destructive/50"
              onClick={handleDisconnect}
            >
              Disconnect
            </Button>
          </div>
        )}

        {/* Available state - show connect button */}
        {state === "available" && (
          <Button variant="secondary" size="sm" className="w-full text-xs">
            Connect
          </Button>
        )}

        {/* Coming soon state - disabled button */}
        {state === "coming_soon" && (
          <Button
            variant="secondary"
            size="sm"
            className="w-full text-xs"
            disabled
          >
            Coming Soon
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

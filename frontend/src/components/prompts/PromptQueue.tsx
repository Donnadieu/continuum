import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  Sparkles,
  RefreshCw,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { PromptCard } from "./PromptCard";
import { promptsApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { Prompt, PromptStats } from "@/types";

export interface PromptQueueProps {
  /** Maximum prompts to display at once */
  maxDisplay?: number;
  /** Whether to show the queue in collapsed mode initially */
  defaultCollapsed?: boolean;
  /** Callback when all prompts are completed */
  onAllComplete?: () => void;
}

export function PromptQueue({
  maxDisplay = 5,
  defaultCollapsed = false,
  onAllComplete,
}: PromptQueueProps) {
  const [isOpen, setIsOpen] = useState(!defaultCollapsed);
  const queryClient = useQueryClient();

  // Fetch prompts
  const {
    data: promptsData,
    isLoading: promptsLoading,
    error: promptsError,
    refetch: refetchPrompts,
  } = useQuery({
    queryKey: ["prompts", maxDisplay],
    queryFn: () => promptsApi.list({ pageSize: maxDisplay }),
    refetchInterval: 30000, // Refresh every 30 seconds
  });

  // Fetch stats
  const { data: statsData } = useQuery({
    queryKey: ["prompts-stats"],
    queryFn: () => promptsApi.getStats(),
    refetchInterval: 60000, // Refresh every minute
  });

  // Respond mutation
  const respondMutation = useMutation({
    mutationFn: ({
      promptId,
      answer,
      customInput,
    }: {
      promptId: string;
      answer: string;
      customInput?: string;
    }) =>
      promptsApi.respond(promptId, { answer, customInput }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prompts"] });
      queryClient.invalidateQueries({ queryKey: ["prompts-stats"] });
    },
  });

  // Skip mutation
  const skipMutation = useMutation({
    mutationFn: (promptId: string) => promptsApi.skip(promptId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prompts"] });
      queryClient.invalidateQueries({ queryKey: ["prompts-stats"] });
    },
  });

  // Dismiss mutation
  const dismissMutation = useMutation({
    mutationFn: (promptId: string) => promptsApi.dismiss(promptId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prompts"] });
      queryClient.invalidateQueries({ queryKey: ["prompts-stats"] });
    },
  });

  // Batch create prompts mutation
  const generateMutation = useMutation({
    mutationFn: () => promptsApi.batch(20),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prompts"] });
      queryClient.invalidateQueries({ queryKey: ["prompts-stats"] });
    },
  });

  const prompts = promptsData?.items || [];
  const stats: PromptStats | undefined = statsData;
  const pendingCount = stats?.totalPending || prompts.length;
  const isAnyLoading =
    respondMutation.isPending ||
    skipMutation.isPending ||
    dismissMutation.isPending ||
    generateMutation.isPending;

  // Check if all prompts are done
  const allComplete = !promptsLoading && prompts.length === 0 && pendingCount === 0;

  // Call onAllComplete when everything is done
  if (allComplete && onAllComplete) {
    onAllComplete();
  }

  const handleRespond = async (
    promptId: string,
    answer: string,
    customInput?: string
  ) => {
    await respondMutation.mutateAsync({ promptId, answer, customInput });
  };

  const handleSkip = async (promptId: string) => {
    await skipMutation.mutateAsync(promptId);
  };

  const handleDismiss = async (promptId: string) => {
    await dismissMutation.mutateAsync(promptId);
  };

  const handleGenerate = () => {
    generateMutation.mutate();
  };

  // Loading skeleton
  if (promptsLoading) {
    return (
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center gap-2">
            <Skeleton className="h-5 w-5 rounded" />
            <Skeleton className="h-5 w-32" />
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          <Skeleton className="h-32 w-full rounded-lg" />
          <Skeleton className="h-32 w-full rounded-lg" />
        </CardContent>
      </Card>
    );
  }

  // Error state
  if (promptsError) {
    return (
      <Card className="border-destructive/50">
        <CardContent className="pt-6">
          <p className="text-sm text-destructive">
            Failed to load prompts. Please try again.
          </p>
          <Button
            variant="outline"
            size="sm"
            onClick={() => refetchPrompts()}
            className="mt-3"
          >
            <RefreshCw className="h-4 w-4 mr-2" />
            Retry
          </Button>
        </CardContent>
      </Card>
    );
  }

  // All complete state
  if (allComplete) {
    return (
      <Card className="border-green-500/30 bg-green-500/5">
        <CardContent className="pt-6 text-center">
          <div className="flex flex-col items-center gap-3">
            <div className="w-12 h-12 rounded-full bg-green-500/20 flex items-center justify-center">
              <CheckCircle2 className="w-6 h-6 text-green-500" />
            </div>
            <div>
              <h3 className="font-medium">All caught up!</h3>
              <p className="text-sm text-muted-foreground mt-1">
                No pending prompts. Your knowledge graph is verified.
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={handleGenerate}
              disabled={generateMutation.isPending}
              className="mt-2"
            >
              {generateMutation.isPending ? (
                <RefreshCw className="h-4 w-4 mr-2 animate-spin" />
              ) : (
                <Sparkles className="h-4 w-4 mr-2" />
              )}
              Check for new items
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Collapsible open={isOpen} onOpenChange={setIsOpen}>
      <Card>
        <CollapsibleTrigger asChild>
          <CardHeader className="pb-3 cursor-pointer hover:bg-muted/30 transition-colors">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-primary/10 flex items-center justify-center">
                  <Sparkles className="w-4 h-4 text-primary" />
                </div>
                <div>
                  <CardTitle className="text-base">Help Us Learn</CardTitle>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    Answer a few questions to improve your memory
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                {pendingCount > 0 && (
                  <Badge variant="secondary" className="text-xs">
                    {pendingCount} pending
                  </Badge>
                )}
                {isOpen ? (
                  <ChevronUp className="h-4 w-4 text-muted-foreground" />
                ) : (
                  <ChevronDown className="h-4 w-4 text-muted-foreground" />
                )}
              </div>
            </div>
          </CardHeader>
        </CollapsibleTrigger>

        <CollapsibleContent>
          <CardContent className="pt-0">
            {/* Stats bar */}
            {stats && (
              <div className="flex items-center gap-4 text-xs text-muted-foreground mb-4 pb-4 border-b">
                <span>
                  <span className="font-medium text-foreground">
                    {stats.totalAnswered}
                  </span>{" "}
                  answered
                </span>
                <span>
                  <span className="font-medium text-foreground">
                    {stats.totalSkipped}
                  </span>{" "}
                  skipped
                </span>
                <span>
                  <span className="font-medium text-foreground">
                    {stats.totalDismissed}
                  </span>{" "}
                  dismissed
                </span>
              </div>
            )}

            {/* Prompt cards */}
            <div className="space-y-4">
              <AnimatePresence mode="popLayout">
                {prompts.map((prompt: Prompt) => (
                  <PromptCard
                    key={prompt.id}
                    prompt={prompt}
                    onRespond={(answer, customInput) =>
                      handleRespond(prompt.id, answer, customInput)
                    }
                    onSkip={() => handleSkip(prompt.id)}
                    onDismiss={() => handleDismiss(prompt.id)}
                    isLoading={isAnyLoading}
                  />
                ))}
              </AnimatePresence>
            </div>

            {/* Footer actions */}
            <div className="flex items-center justify-between mt-4 pt-4 border-t">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => refetchPrompts()}
                disabled={promptsLoading}
                className="text-muted-foreground"
              >
                <RefreshCw
                  className={cn(
                    "h-3.5 w-3.5 mr-1.5",
                    promptsLoading && "animate-spin"
                  )}
                />
                Refresh
              </Button>

              {pendingCount > maxDisplay && (
                <p className="text-xs text-muted-foreground">
                  Showing {prompts.length} of {pendingCount}
                </p>
              )}
            </div>
          </CardContent>
        </CollapsibleContent>
      </Card>
    </Collapsible>
  );
}

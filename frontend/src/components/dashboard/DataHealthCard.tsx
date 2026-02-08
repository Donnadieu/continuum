import { useMutation, useQueryClient } from "@tanstack/react-query";
import { promptsApi } from "@/lib/api";
import { useDataHealth } from "@/hooks/use-dashboard";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { AlertTriangle, Link2, Copy, CheckCircle2, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

export function DataHealthCard() {
  const { data: health, isLoading } = useDataHealth();
  const queryClient = useQueryClient();

  const scanMutation = useMutation({
    mutationFn: () => promptsApi.batch(20),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["memory", "health"] });
      queryClient.invalidateQueries({ queryKey: ["prompts"] });
    },
  });

  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Data Health</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-3 w-full" />
          <div className="space-y-3 pt-2">
            <Skeleton className="h-4 w-48" />
            <Skeleton className="h-4 w-44" />
            <Skeleton className="h-4 w-40" />
          </div>
        </CardContent>
      </Card>
    );
  }

  if (!health) return null;

  const scorePercent = Math.round(health.overallScore * 100);
  const totalIssues =
    health.lowConfidenceCount +
    health.untypedRelationshipsCount +
    health.potentialDuplicatesCount;
  const allClear = totalIssues === 0;

  function getHealthColors(score: number): { text: string; progress: string } {
    if (score >= 0.8) {
      return { text: "text-green-600", progress: "[&>div]:bg-green-500" };
    }
    if (score >= 0.5) {
      return { text: "text-amber-600", progress: "[&>div]:bg-amber-500" };
    }
    return { text: "text-red-600", progress: "[&>div]:bg-red-500" };
  }

  const { text: scoreColor, progress: progressColor } = getHealthColors(health.overallScore);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Data Health</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex items-center gap-4">
          <span className={cn("text-3xl font-bold", scoreColor)}>
            {scorePercent}%
          </span>
          <Progress
            value={scorePercent}
            className={cn("flex-1", progressColor)}
          />
        </div>

        {allClear ? (
          <div className="flex items-center gap-2 text-green-600 py-2">
            <CheckCircle2 className="h-5 w-5" />
            <span className="text-sm font-medium">
              All clear! Your data looks healthy.
            </span>
          </div>
        ) : (
          <div className="space-y-2 pt-1">
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-500" />
              <span>{health.lowConfidenceCount} low-confidence items</span>
            </div>
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Link2 className="h-4 w-4 shrink-0 text-amber-500" />
              <span>{health.untypedRelationshipsCount} untyped relationships</span>
            </div>
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Copy className="h-4 w-4 shrink-0 text-amber-500" />
              <span>{health.potentialDuplicatesCount} potential duplicates</span>
            </div>
          </div>
        )}

        {!allClear && (
          <Button
            variant="outline"
            size="sm"
            className="w-full"
            onClick={() => scanMutation.mutate()}
            disabled={scanMutation.isPending}
          >
            {scanMutation.isPending ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Scanning...
              </>
            ) : (
              "Scan for Issues"
            )}
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

/**
 * Personalize step component for onboarding.
 */

import { Button } from "@/components/ui/button";
import { Loader2 } from "lucide-react";
import { OnboardingChat } from "@/components/onboarding/OnboardingChat";
import { SyncProgressIndicator } from "@/components/onboarding/SyncProgressIndicator";
import type { SyncProgress } from "@/types";

interface PersonalizeStepProps {
  isSyncing: boolean;
  isSyncComplete: boolean;
  hasSyncErrors: boolean;
  totalSources: number;
  syncProgress: SyncProgress | null;
  onChatComplete: () => void;
  isCompleting: boolean;
}

export function PersonalizeStep({
  isSyncing,
  isSyncComplete,
  hasSyncErrors,
  totalSources,
  syncProgress,
  onChatComplete,
  isCompleting,
}: PersonalizeStepProps) {
  return (
    <div className="space-y-4">
      {/* Sync Progress Card */}
      <div className="bg-card border border-border rounded-2xl p-6">
        <h2 className="text-xl font-bold mb-4">Data Sync Status</h2>
        <SyncProgressIndicator
          isSyncing={isSyncing}
          isComplete={isSyncComplete}
          hasErrors={hasSyncErrors}
          totalSources={totalSources}
          sourcesCompleted={syncProgress?.sourcesCompleted ?? 0}
          sourcesError={syncProgress?.sourcesError ?? 0}
        />
      </div>

      {/* Onboarding Chat Card */}
      <div className="bg-card border border-border rounded-2xl overflow-hidden h-[500px]">
        <OnboardingChat onComplete={onChatComplete} />
      </div>

      {/* Skip button */}
      <div className="flex justify-end">
        <Button
          variant="ghost"
          size="sm"
          onClick={onChatComplete}
          disabled={isCompleting}
          className="text-muted-foreground hover:text-foreground"
        >
          {isCompleting ? (
            <>
              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              Completing...
            </>
          ) : (
            <>Skip for now</>
          )}
        </Button>
      </div>
    </div>
  );
}

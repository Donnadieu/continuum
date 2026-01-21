/**
 * Complete step component for onboarding.
 */

import { Check } from "lucide-react";

export function CompleteStep() {
  return (
    <div className="bg-card border border-border rounded-2xl p-8 text-center">
      <div className="w-16 h-16 bg-green-500/20 rounded-full flex items-center justify-center mx-auto mb-4">
        <Check className="w-8 h-8 text-green-500" />
      </div>
      <h2 className="text-2xl font-bold mb-2">You're All Set!</h2>
      <p className="text-muted-foreground mb-4">
        Continuum is now learning from your connected sources. This may take a
        few minutes.
      </p>
      <p className="text-muted-foreground text-sm">
        Redirecting to dashboard...
      </p>
    </div>
  );
}

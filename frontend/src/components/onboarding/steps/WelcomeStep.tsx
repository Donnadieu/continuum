/**
 * Welcome step component for onboarding.
 */

import { Button } from "@/components/ui/button";
import { ArrowRight } from "lucide-react";

interface WelcomeStepProps {
  onContinue: () => void;
}

export function WelcomeStep({ onContinue }: WelcomeStepProps) {
  return (
    <div className="bg-card border border-border rounded-2xl p-8 text-center">
      <h1 className="text-3xl font-bold mb-4">Welcome to Continuum</h1>
      <p className="text-muted-foreground mb-6">
        Continuum is your personal knowledge assistant. It learns from your data
        to help you recall important information about the people and
        organizations in your life.
      </p>
      <p className="text-muted-foreground mb-8">
        To get started, connect at least one data source so Continuum can begin
        learning about your world.
      </p>
      <Button size="lg" className="rounded-full px-8" onClick={onContinue}>
        Get Started <ArrowRight className="ml-2 w-4 h-4" />
      </Button>
    </div>
  );
}

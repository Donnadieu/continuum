import { useState } from "react";
import { motion } from "framer-motion";
import {
  Users,
  Calendar,
  HelpCircle,
  GitMerge,
  CheckCircle,
  X,
  Clock,
  ChevronRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader } from "@/components/ui/card";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { Prompt, PromptOption } from "@/types";

export interface PromptCardProps {
  prompt: Prompt;
  onRespond: (answer: string, customInput?: string) => Promise<void>;
  onSkip: () => Promise<void>;
  onDismiss: () => Promise<void>;
  isLoading?: boolean;
}

// Icon mapping for prompt types
const promptTypeIcons: Record<string, React.ElementType> = {
  relationship: Users,
  significance: Calendar,
  confirmation: CheckCircle,
  disambiguation: GitMerge,
  preference: HelpCircle,
};

// Color mapping for prompt types
const promptTypeColors: Record<string, string> = {
  relationship: "text-blue-500 bg-blue-500/10",
  significance: "text-purple-500 bg-purple-500/10",
  confirmation: "text-green-500 bg-green-500/10",
  disambiguation: "text-orange-500 bg-orange-500/10",
  preference: "text-pink-500 bg-pink-500/10",
};

export function PromptCard({
  prompt,
  onRespond,
  onSkip,
  onDismiss,
  isLoading = false,
}: PromptCardProps) {
  const [selectedAnswer, setSelectedAnswer] = useState<string>("");
  const [customInput, setCustomInput] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const Icon = promptTypeIcons[prompt.promptType] || HelpCircle;
  const colorClass = promptTypeColors[prompt.promptType] || "text-gray-500 bg-gray-500/10";

  const handleSubmit = async () => {
    if (!selectedAnswer) return;

    setIsSubmitting(true);
    try {
      await onRespond(
        selectedAnswer,
        selectedAnswer === "other" ? customInput : undefined
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSkip = async () => {
    setIsSubmitting(true);
    try {
      await onSkip();
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDismiss = async () => {
    setIsSubmitting(true);
    try {
      await onDismiss();
    } finally {
      setIsSubmitting(false);
    }
  };

  const disabled = isLoading || isSubmitting;

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      layout
    >
      <Card className="overflow-hidden hover:shadow-md transition-shadow">
        <CardHeader className="pb-3">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-start gap-3">
              {/* Icon */}
              <div className={cn("w-10 h-10 rounded-lg flex items-center justify-center shrink-0", colorClass)}>
                <Icon className="w-5 h-5" />
              </div>

              {/* Question and context */}
              <div className="space-y-1">
                <h3 className="font-medium text-sm leading-snug">
                  {prompt.question}
                </h3>
                {prompt.context && (
                  <p className="text-xs text-muted-foreground">
                    {prompt.context}
                  </p>
                )}
              </div>
            </div>

            {/* Dismiss button */}
            <Button
              variant="ghost"
              size="icon"
              className="h-7 w-7 shrink-0 text-muted-foreground hover:text-foreground"
              onClick={handleDismiss}
              disabled={disabled}
              title="Dismiss permanently"
            >
              <X className="h-4 w-4" />
            </Button>
          </div>

          {/* Entity badge */}
          {prompt.entityName && (
            <Badge variant="secondary" className="mt-2 w-fit text-xs">
              {prompt.entityType}: {prompt.entityName}
            </Badge>
          )}
        </CardHeader>

        <CardContent className="pb-3">
          {/* Answer options */}
          {prompt.options && prompt.options.length > 0 && (
            <RadioGroup
              value={selectedAnswer}
              onValueChange={setSelectedAnswer}
              disabled={disabled}
              className="space-y-2"
            >
              {prompt.options.map((option: PromptOption) => (
                <div
                  key={option.value}
                  className={cn(
                    "flex items-center space-x-3 rounded-lg border p-3 cursor-pointer transition-colors",
                    selectedAnswer === option.value
                      ? "border-primary bg-primary/5"
                      : "border-border hover:bg-muted/50"
                  )}
                  onClick={() => !disabled && setSelectedAnswer(option.value)}
                >
                  <RadioGroupItem
                    value={option.value}
                    id={`${prompt.id}-${option.value}`}
                    disabled={disabled}
                  />
                  <Label
                    htmlFor={`${prompt.id}-${option.value}`}
                    className="flex-1 cursor-pointer text-sm"
                  >
                    {option.label}
                  </Label>
                </div>
              ))}

              {/* Custom input option */}
              {prompt.allowCustom && (
                <div
                  className={cn(
                    "flex items-center space-x-3 rounded-lg border p-3 cursor-pointer transition-colors",
                    selectedAnswer === "other"
                      ? "border-primary bg-primary/5"
                      : "border-border hover:bg-muted/50"
                  )}
                  onClick={() => !disabled && setSelectedAnswer("other")}
                >
                  <RadioGroupItem
                    value="other"
                    id={`${prompt.id}-other`}
                    disabled={disabled}
                  />
                  <Label
                    htmlFor={`${prompt.id}-other`}
                    className="flex-1 cursor-pointer text-sm"
                  >
                    Other
                  </Label>
                </div>
              )}
            </RadioGroup>
          )}

          {/* Custom input field */}
          {selectedAnswer === "other" && prompt.allowCustom && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="mt-3"
            >
              <Input
                placeholder="Enter your answer..."
                value={customInput}
                onChange={(e) => setCustomInput(e.target.value)}
                disabled={disabled}
                className="text-sm"
              />
            </motion.div>
          )}
        </CardContent>

        <CardFooter className="flex justify-between pt-3 border-t">
          {/* Skip button */}
          <Button
            variant="ghost"
            size="sm"
            onClick={handleSkip}
            disabled={disabled}
            className="text-muted-foreground gap-1"
          >
            <Clock className="h-3.5 w-3.5" />
            Skip for now
          </Button>

          {/* Submit button */}
          <Button
            size="sm"
            onClick={handleSubmit}
            disabled={disabled || !selectedAnswer || (selectedAnswer === "other" && !customInput.trim())}
            className="gap-1"
          >
            Submit
            <ChevronRight className="h-3.5 w-3.5" />
          </Button>
        </CardFooter>
      </Card>
    </motion.div>
  );
}

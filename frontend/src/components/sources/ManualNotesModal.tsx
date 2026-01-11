/**
 * Manual notes input modal.
 * Allows users to add personal notes and context manually.
 */

import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Loader2, FileText } from "lucide-react";
import { useManualNotes } from "@/hooks/use-onboarding";

interface ManualNotesModalProps {
  /** Whether the modal is open */
  open: boolean;
  /** Callback when modal should close */
  onOpenChange: (open: boolean) => void;
  /** Callback on successful note addition */
  onSuccess?: () => void;
}

/**
 * Modal for adding manual notes to Continuum.
 * Allows users to add personal context that isn't in their connected services.
 */
export function ManualNotesModal({
  open,
  onOpenChange,
  onSuccess,
}: ManualNotesModalProps) {
  const { addNotes, isAdding, error } = useManualNotes();
  const [content, setContent] = useState("");

  const handleAddNotes = () => {
    if (!content.trim()) return;

    addNotes(content.trim(), {
      onSuccess: () => {
        setContent("");
        onOpenChange(false);
        onSuccess?.();
      },
    });
  };

  const handleOpenChange = (newOpen: boolean) => {
    if (!newOpen) {
      // Reset state when closing
      setContent("");
    }
    onOpenChange(newOpen);
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-lg max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <FileText className="h-5 w-5" />
            Add Manual Notes
          </DialogTitle>
          <DialogDescription>
            Add personal context, preferences, or background information that
            Continuum should know about you.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="rounded-lg border bg-muted/50 p-4 space-y-2">
            <div className="text-sm font-medium">
              What kind of notes can you add?
            </div>
            <ul className="text-sm text-muted-foreground space-y-1 list-disc list-inside">
              <li>Personal background and life story</li>
              <li>Preferences and values that matter to you</li>
              <li>Goals, aspirations, and things you're working towards</li>
              <li>Hobbies, interests, and things you enjoy</li>
              <li>Important relationships and people in your life</li>
              <li>Any context you want Continuum to remember</li>
            </ul>
          </div>

          <div className="space-y-2">
            <label
              htmlFor="notes-content"
              className="text-sm font-medium leading-none"
            >
              Your Notes
            </label>
            <Textarea
              id="notes-content"
              placeholder="Share anything you'd like Continuum to know about you...

Example:
I'm a software engineer living in San Francisco. I moved here
from Chicago in 2019 for work. I love hiking, photography,
and trying new restaurants.

I'm currently focused on learning machine learning and
hoping to transition into an AI-focused role in the next
couple of years.

My partner's name is Alex and we have a dog named Luna."
              value={content}
              onChange={(e) => setContent(e.target.value)}
              rows={10}
              disabled={isAdding}
              className="resize-none"
            />
          </div>
        </div>

        {error && (
          <p className="text-sm text-destructive">
            Failed to add notes: {error.message || "Unknown error occurred"}
          </p>
        )}

        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => handleOpenChange(false)}
            disabled={isAdding}
          >
            Cancel
          </Button>
          <Button
            onClick={handleAddNotes}
            disabled={!content.trim() || isAdding}
          >
            {isAdding ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Adding Notes...
              </>
            ) : (
              "Add Notes"
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

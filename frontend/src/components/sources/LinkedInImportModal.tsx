/**
 * LinkedIn import modal.
 * Allows users to paste their LinkedIn data export for import.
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
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Loader2, Download, FileText, Users } from "lucide-react";
import { useLinkedInImport } from "@/hooks/use-onboarding";

interface LinkedInImportModalProps {
  /** Whether the modal is open */
  open: boolean;
  /** Callback when modal should close */
  onOpenChange: (open: boolean) => void;
  /** Callback on successful import */
  onSuccess?: () => void;
}

/**
 * Modal for importing LinkedIn data.
 * Supports both Profile and Connections data types.
 */
export function LinkedInImportModal({
  open,
  onOpenChange,
  onSuccess,
}: LinkedInImportModalProps) {
  const { importLinkedIn, isImporting, error } = useLinkedInImport();
  const [importType, setImportType] = useState<"profile" | "connections">(
    "profile"
  );
  const [content, setContent] = useState("");

  const handleImport = () => {
    if (!content.trim()) return;

    importLinkedIn(
      { content: content.trim(), importType },
      {
        onSuccess: () => {
          setContent("");
          setImportType("profile");
          onOpenChange(false);
          onSuccess?.();
        },
      }
    );
  };

  const handleOpenChange = (newOpen: boolean) => {
    if (!newOpen) {
      // Reset state when closing
      setContent("");
      setImportType("profile");
    }
    onOpenChange(newOpen);
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-lg max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Import LinkedIn Data</DialogTitle>
          <DialogDescription>
            Paste your LinkedIn data export to add your professional background
            to Continuum.
          </DialogDescription>
        </DialogHeader>

        <Tabs
          value={importType}
          onValueChange={(v) => setImportType(v as "profile" | "connections")}
        >
          <TabsList className="grid w-full grid-cols-2">
            <TabsTrigger value="profile" className="gap-2">
              <FileText className="h-4 w-4" />
              Profile
            </TabsTrigger>
            <TabsTrigger value="connections" className="gap-2">
              <Users className="h-4 w-4" />
              Connections
            </TabsTrigger>
          </TabsList>

          <TabsContent value="profile" className="space-y-4">
            <div className="rounded-lg border bg-muted/50 p-4 space-y-2">
              <div className="flex items-center gap-2 text-sm font-medium">
                <Download className="h-4 w-4" />
                How to export your LinkedIn profile:
              </div>
              <ol className="text-sm text-muted-foreground space-y-1 list-decimal list-inside">
                <li>Go to your LinkedIn profile page</li>
                <li>
                  Click "More" → "Save to PDF" or use Settings → Data Privacy →
                  Get a copy of your data
                </li>
                <li>Copy the text content and paste it below</li>
              </ol>
            </div>

            <div className="space-y-2">
              <label
                htmlFor="profile-content"
                className="text-sm font-medium leading-none"
              >
                Profile Content
              </label>
              <Textarea
                id="profile-content"
                placeholder="Paste your LinkedIn profile text here...

Example:
John Doe
Software Engineer at Acme Corp

Experience
- Software Engineer at Acme Corp (2020-Present)
- Junior Developer at StartupX (2018-2020)

Education
- B.S. Computer Science, University Name"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                rows={8}
                disabled={isImporting}
                className="resize-none"
              />
            </div>
          </TabsContent>

          <TabsContent value="connections" className="space-y-4">
            <div className="rounded-lg border bg-muted/50 p-4 space-y-2">
              <div className="flex items-center gap-2 text-sm font-medium">
                <Download className="h-4 w-4" />
                How to export your LinkedIn connections:
              </div>
              <ol className="text-sm text-muted-foreground space-y-1 list-decimal list-inside">
                <li>Go to LinkedIn Settings → Data Privacy</li>
                <li>Select "Get a copy of your data"</li>
                <li>Request your connections data (CSV format)</li>
                <li>Open the CSV and paste the content below</li>
              </ol>
            </div>

            <div className="space-y-2">
              <label
                htmlFor="connections-content"
                className="text-sm font-medium leading-none"
              >
                Connections Data
              </label>
              <Textarea
                id="connections-content"
                placeholder="Paste your LinkedIn connections CSV data here...

Example:
First Name,Last Name,Email Address,Company,Position
Jane,Smith,jane@example.com,Tech Corp,CEO
Bob,Johnson,bob@example.com,StartupY,CTO"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                rows={8}
                disabled={isImporting}
                className="resize-none"
              />
            </div>
          </TabsContent>
        </Tabs>

        {error && (
          <p className="text-sm text-destructive">
            Failed to import: {error.message || "Unknown error occurred"}
          </p>
        )}

        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => handleOpenChange(false)}
            disabled={isImporting}
          >
            Cancel
          </Button>
          <Button
            onClick={handleImport}
            disabled={!content.trim() || isImporting}
          >
            {isImporting ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Importing...
              </>
            ) : (
              `Import ${importType === "profile" ? "Profile" : "Connections"}`
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

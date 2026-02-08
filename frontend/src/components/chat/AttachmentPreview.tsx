import { cn } from "@/lib/utils";
import { FileText, Image, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

export interface AttachmentData {
  id: string;
  filename: string;
  mimeType: string;
  sizeBytes: number;
  url: string;
}

interface AttachmentPreviewProps {
  attachment: AttachmentData;
  onRemove?: () => void;
  variant: "input" | "message";
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function isImageMime(mimeType: string): boolean {
  return mimeType.startsWith("image/");
}

function isPdfMime(mimeType: string): boolean {
  return mimeType === "application/pdf";
}

export function AttachmentPreview({
  attachment,
  onRemove,
  variant,
}: AttachmentPreviewProps) {
  const isImage = isImageMime(attachment.mimeType);
  const isPdf = isPdfMime(attachment.mimeType);

  return (
    <div
      className={cn(
        "relative inline-flex items-center gap-2 rounded-lg border border-border bg-secondary/30 transition-colors",
        variant === "input" ? "p-1.5 pr-7" : "p-1.5",
        variant === "message" && "hover:bg-secondary/50"
      )}
    >
      {/* Image thumbnail */}
      {isImage && (
        <img
          src={attachment.url}
          alt={attachment.filename}
          className="max-h-20 rounded object-cover"
        />
      )}

      {/* PDF icon + filename + size */}
      {isPdf && (
        <div className="flex items-center gap-2 px-1">
          <FileText className="w-5 h-5 text-muted-foreground shrink-0" />
          <div className="flex flex-col min-w-0">
            <span className="text-xs text-foreground truncate max-w-[140px]">
              {attachment.filename}
            </span>
            <Badge variant="secondary" className="text-[10px] w-fit mt-0.5">
              {formatFileSize(attachment.sizeBytes)}
            </Badge>
          </div>
        </div>
      )}

      {/* Other file types: icon + filename */}
      {!isImage && !isPdf && (
        <div className="flex items-center gap-2 px-1">
          <FileText className="w-5 h-5 text-muted-foreground shrink-0" />
          <span className="text-xs text-foreground truncate max-w-[140px]">
            {attachment.filename}
          </span>
        </div>
      )}

      {/* Remove button (input variant only) */}
      {variant === "input" && onRemove && (
        <Button
          variant="ghost"
          size="icon"
          className="absolute -top-1.5 -right-1.5 h-5 w-5 rounded-full bg-destructive text-destructive-foreground hover:bg-destructive/90 shadow-sm"
          onClick={onRemove}
          aria-label={`Remove ${attachment.filename}`}
        >
          <X className="w-3 h-3" />
        </Button>
      )}
    </div>
  );
}

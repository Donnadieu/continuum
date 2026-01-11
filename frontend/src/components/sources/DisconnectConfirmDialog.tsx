/**
 * DisconnectConfirmDialog component displays a confirmation dialog before disconnecting a data source.
 */

import { useState } from "react";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { AlertTriangle, Loader2 } from "lucide-react";

export interface DisconnectConfirmDialogProps {
  /** Whether the dialog is open */
  open: boolean;
  /** Callback to change the open state */
  onOpenChange: (open: boolean) => void;
  /** Name of the source being disconnected */
  sourceName: string;
  /** Callback when user confirms disconnect, with flag indicating if data should be deleted */
  onConfirm: (deleteData: boolean) => void;
  /** Whether the disconnect operation is in progress */
  isDisconnecting?: boolean;
}

/**
 * DisconnectConfirmDialog shows a confirmation before disconnecting a data source.
 * Includes an option to also delete all related data from the source.
 */
export function DisconnectConfirmDialog({
  open,
  onOpenChange,
  sourceName,
  onConfirm,
  isDisconnecting,
}: DisconnectConfirmDialogProps) {
  const [deleteData, setDeleteData] = useState(false);

  const handleConfirm = () => {
    onConfirm(deleteData);
  };

  // Reset checkbox when dialog closes
  const handleOpenChange = (newOpen: boolean) => {
    if (!newOpen) {
      setDeleteData(false);
    }
    onOpenChange(newOpen);
  };

  return (
    <AlertDialog open={open} onOpenChange={handleOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Disconnect {sourceName}?</AlertDialogTitle>
          <AlertDialogDescription>
            This will remove access to this data source. You can reconnect at
            any time.
          </AlertDialogDescription>
        </AlertDialogHeader>

        <div className="py-4">
          <div className="flex items-start space-x-3">
            <Checkbox
              id="delete-data"
              checked={deleteData}
              onCheckedChange={(checked) => setDeleteData(checked === true)}
              disabled={isDisconnecting}
            />
            <div className="grid gap-1.5 leading-none">
              <Label
                htmlFor="delete-data"
                className="text-sm font-medium cursor-pointer"
              >
                Also delete all data from this source
              </Label>
              {deleteData && (
                <div className="flex items-start gap-2 mt-2 p-3 bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 rounded-md">
                  <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-500 mt-0.5 flex-shrink-0" />
                  <p className="text-xs text-amber-700 dark:text-amber-400">
                    This will permanently delete all memories, facts, and context
                    learned from {sourceName}. This may decrease the assistant's
                    performance and personalization until new data is connected.
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>

        <AlertDialogFooter>
          <AlertDialogCancel disabled={isDisconnecting}>
            Cancel
          </AlertDialogCancel>
          <AlertDialogAction
            onClick={handleConfirm}
            disabled={isDisconnecting}
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
          >
            {isDisconnecting ? (
              <>
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                Disconnecting...
              </>
            ) : (
              "Disconnect"
            )}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

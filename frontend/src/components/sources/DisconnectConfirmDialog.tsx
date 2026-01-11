/**
 * DisconnectConfirmDialog component displays a confirmation dialog before disconnecting a data source.
 */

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
import { Loader2 } from "lucide-react";

export interface DisconnectConfirmDialogProps {
  /** Whether the dialog is open */
  open: boolean;
  /** Callback to change the open state */
  onOpenChange: (open: boolean) => void;
  /** Name of the source being disconnected */
  sourceName: string;
  /** Callback when user confirms disconnect */
  onConfirm: () => void;
  /** Whether the disconnect operation is in progress */
  isDisconnecting?: boolean;
}

/**
 * DisconnectConfirmDialog shows a confirmation before disconnecting a data source.
 */
export function DisconnectConfirmDialog({
  open,
  onOpenChange,
  sourceName,
  onConfirm,
  isDisconnecting,
}: DisconnectConfirmDialogProps) {
  const handleConfirm = () => {
    onConfirm();
  };

  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Disconnect {sourceName}?</AlertDialogTitle>
          <AlertDialogDescription>
            This will remove access to this data source. You can reconnect at
            any time.
          </AlertDialogDescription>
        </AlertDialogHeader>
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

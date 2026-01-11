/**
 * Google Services selection modal.
 * Allows users to choose which Google services to connect before OAuth.
 */

import { useState, useEffect } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Loader2, Mail, Calendar, Users } from "lucide-react";
import { cn } from "@/lib/utils";
import { useGoogleOAuth } from "@/hooks/use-onboarding";
import type { DataSource } from "@/types";

/** Google service configuration for the modal */
interface GoogleService {
  id: string;
  name: string;
  description: string;
  icon: React.ReactNode;
  sourceType: string;
}

/** Google services available for connection */
const GOOGLE_SERVICES: GoogleService[] = [
  {
    id: "gmail",
    name: "Gmail",
    description: "Import emails, contacts, and communication patterns",
    icon: <Mail className="h-5 w-5 text-red-500" />,
    sourceType: "google_gmail",
  },
  {
    id: "calendar",
    name: "Google Calendar",
    description: "Sync events, meetings, and scheduling data",
    icon: <Calendar className="h-5 w-5 text-blue-500" />,
    sourceType: "google_calendar",
  },
  {
    id: "contacts",
    name: "Google Contacts",
    description: "Import your contact list and relationships",
    icon: <Users className="h-5 w-5 text-green-500" />,
    sourceType: "google_contacts",
  },
];

interface GoogleServicesModalProps {
  /** Whether the modal is open */
  open: boolean;
  /** Callback when modal should close */
  onOpenChange: (open: boolean) => void;
  /** Pre-select a specific service when opening */
  preSelectedService?: string;
  /** Already connected data sources to show as disabled */
  connectedSources?: DataSource[];
}

/**
 * Modal for selecting Google services to connect.
 * Shows checkboxes for Gmail, Calendar, and Contacts.
 * Already-connected services appear checked and disabled.
 */
export function GoogleServicesModal({
  open,
  onOpenChange,
  preSelectedService,
  connectedSources = [],
}: GoogleServicesModalProps) {
  const { startOAuth, isRedirecting, error } = useGoogleOAuth();
  const [selectedServices, setSelectedServices] = useState<Set<string>>(
    new Set()
  );

  // Determine which services are already connected
  const connectedServiceTypes = new Set(
    connectedSources.map((s) => s.sourceType)
  );

  // Map source types to service IDs for checking connected status
  const sourceTypeToServiceId: Record<string, string> = {
    google_gmail: "gmail",
    google_calendar: "calendar",
    google_contacts: "contacts",
  };

  const connectedServiceIds = new Set(
    Array.from(connectedServiceTypes)
      .map((type) => sourceTypeToServiceId[type])
      .filter(Boolean)
  );

  // Reset and pre-select service when modal opens
  useEffect(() => {
    if (open) {
      const initialSelection = new Set<string>();
      if (
        preSelectedService &&
        !connectedServiceIds.has(preSelectedService)
      ) {
        initialSelection.add(preSelectedService);
      }
      setSelectedServices(initialSelection);
    }
  }, [open, preSelectedService]);

  const handleServiceToggle = (serviceId: string) => {
    // Don't toggle if already connected
    if (connectedServiceIds.has(serviceId)) return;

    setSelectedServices((prev) => {
      const newSet = new Set(prev);
      if (newSet.has(serviceId)) {
        newSet.delete(serviceId);
      } else {
        newSet.add(serviceId);
      }
      return newSet;
    });
  };

  const handleConnect = () => {
    if (selectedServices.size === 0) return;
    startOAuth(Array.from(selectedServices));
  };

  // Check if there are any new services to connect
  const hasNewServicesSelected = selectedServices.size > 0;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Connect Google Services</DialogTitle>
          <DialogDescription>
            Choose which Google services you'd like to connect. You can always
            add more later.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4 py-4">
          {GOOGLE_SERVICES.map((service) => {
            const isConnected = connectedServiceIds.has(service.id);
            const isSelected =
              isConnected || selectedServices.has(service.id);

            return (
              <label
                key={service.id}
                className={cn(
                  "flex items-start gap-4 p-4 rounded-lg border cursor-pointer transition-colors",
                  isConnected
                    ? "bg-muted/50 cursor-not-allowed opacity-60"
                    : isSelected
                      ? "border-primary bg-primary/5"
                      : "hover:bg-muted/50"
                )}
              >
                <Checkbox
                  checked={isSelected}
                  disabled={isConnected || isRedirecting}
                  onCheckedChange={() => handleServiceToggle(service.id)}
                  className="mt-0.5"
                />
                <div className="flex-1 space-y-1">
                  <div className="flex items-center gap-2">
                    {service.icon}
                    <span className="font-medium">{service.name}</span>
                    {isConnected && (
                      <span className="text-xs bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400 px-2 py-0.5 rounded-full">
                        Connected
                      </span>
                    )}
                  </div>
                  <p className="text-sm text-muted-foreground">
                    {service.description}
                  </p>
                </div>
              </label>
            );
          })}
        </div>

        {error && (
          <p className="text-sm text-destructive px-4">
            Failed to start OAuth: {error.message || "Unknown error"}
          </p>
        )}

        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={isRedirecting}
          >
            Cancel
          </Button>
          <Button
            onClick={handleConnect}
            disabled={!hasNewServicesSelected || isRedirecting}
          >
            {isRedirecting ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Redirecting to Google...
              </>
            ) : (
              "Connect with Google"
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

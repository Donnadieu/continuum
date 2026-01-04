/**
 * Google services connection card for onboarding.
 */

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ChevronDown, Check, Loader2 } from "lucide-react";

interface GoogleSourceCardProps {
  selectedServices: string[];
  onServicesChange: (services: string[]) => void;
  onConnect: () => void;
  isConnecting: boolean;
  connectedServices: string[];
}

const GOOGLE_SERVICES = [
  {
    id: "gmail",
    label: "Gmail",
    description: "Email messages and contacts",
  },
  {
    id: "calendar",
    label: "Calendar",
    description: "Events and meetings",
  },
  {
    id: "contacts",
    label: "Contacts",
    description: "Contact information",
  },
];

export function GoogleSourceCard({
  selectedServices,
  onServicesChange,
  onConnect,
  isConnecting,
  connectedServices,
}: GoogleSourceCardProps) {
  const [expanded, setExpanded] = useState(false);

  const toggleService = (serviceId: string) => {
    if (selectedServices.includes(serviceId)) {
      onServicesChange(selectedServices.filter((s) => s !== serviceId));
    } else {
      onServicesChange([...selectedServices, serviceId]);
    }
  };

  const allConnected = GOOGLE_SERVICES.every((s) =>
    connectedServices.includes(s.id)
  );
  const someConnected = connectedServices.length > 0;

  return (
    <div className="border border-border rounded-xl p-4 mb-4 bg-card/50">
      <div
        className="flex items-center justify-between cursor-pointer"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center">
          {/* Google logo */}
          <div className="w-10 h-10 bg-white rounded-lg flex items-center justify-center mr-3">
            <svg className="w-6 h-6" viewBox="0 0 24 24">
              <path
                fill="#4285F4"
                d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
              />
              <path
                fill="#34A853"
                d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
              />
              <path
                fill="#FBBC05"
                d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
              />
              <path
                fill="#EA4335"
                d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
              />
            </svg>
          </div>
          <div>
            <h3 className="text-foreground font-medium">Google</h3>
            <p className="text-muted-foreground text-sm">
              {allConnected
                ? "All services connected"
                : someConnected
                ? `${connectedServices.length} service(s) connected`
                : "Gmail, Calendar, Contacts"}
            </p>
          </div>
        </div>
        <div className="flex items-center">
          {someConnected && (
            <span className="text-green-500 text-sm mr-3">Connected</span>
          )}
          <ChevronDown
            className={`w-5 h-5 text-muted-foreground transition-transform ${
              expanded ? "rotate-180" : ""
            }`}
          />
        </div>
      </div>

      {expanded && (
        <div className="mt-4 pt-4 border-t border-border">
          <p className="text-muted-foreground text-sm mb-4">
            Select which Google services to connect:
          </p>

          <div className="space-y-2 mb-4">
            {GOOGLE_SERVICES.map((service) => {
              const isConnected = connectedServices.includes(service.id);
              const isSelected = selectedServices.includes(service.id);

              return (
                <label
                  key={service.id}
                  className={`flex items-center p-3 rounded-lg cursor-pointer transition-colors ${
                    isConnected
                      ? "bg-green-500/10 border border-green-500/30"
                      : isSelected
                      ? "bg-primary/10 border border-primary/30"
                      : "bg-secondary/50 border border-transparent hover:bg-secondary"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={isSelected || isConnected}
                    disabled={isConnected}
                    onChange={() => !isConnected && toggleService(service.id)}
                    className="sr-only"
                  />
                  <div
                    className={`w-5 h-5 rounded border flex items-center justify-center mr-3 ${
                      isConnected
                        ? "bg-green-500 border-green-500"
                        : isSelected
                        ? "bg-primary border-primary"
                        : "border-muted-foreground"
                    }`}
                  >
                    {(isSelected || isConnected) && (
                      <Check className="w-3 h-3 text-white" />
                    )}
                  </div>
                  <div className="flex-1">
                    <span className="text-foreground">{service.label}</span>
                    <span className="text-muted-foreground text-sm ml-2">
                      {service.description}
                    </span>
                  </div>
                  {isConnected && (
                    <span className="text-green-500 text-xs">Connected</span>
                  )}
                </label>
              );
            })}
          </div>

          {!allConnected && (
            <Button
              onClick={onConnect}
              disabled={
                isConnecting ||
                selectedServices.filter((s) => !connectedServices.includes(s))
                  .length === 0
              }
              className="w-full"
            >
              {isConnecting ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Redirecting to Google...
                </>
              ) : (
                "Connect with Google"
              )}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * Google services connection card for onboarding.
 */

import { useState } from "react";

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
    icon: (
      <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
        <path d="M24 5.457v13.909c0 .904-.732 1.636-1.636 1.636h-3.819V11.73L12 16.64l-6.545-4.91v9.273H1.636A1.636 1.636 0 0 1 0 19.366V5.457c0-2.023 2.309-3.178 3.927-1.964L5.455 4.64 12 9.548l6.545-4.91 1.528-1.145C21.69 2.28 24 3.434 24 5.457z" />
      </svg>
    ),
  },
  {
    id: "calendar",
    label: "Calendar",
    description: "Events and meetings",
    icon: (
      <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
        <path d="M19 3h-1V1h-2v2H8V1H6v2H5c-1.11 0-1.99.9-1.99 2L3 19c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm0 16H5V8h14v11zM9 10H7v2h2v-2zm4 0h-2v2h2v-2zm4 0h-2v2h2v-2zm-8 4H7v2h2v-2zm4 0h-2v2h2v-2zm4 0h-2v2h2v-2z" />
      </svg>
    ),
  },
  {
    id: "contacts",
    label: "Contacts",
    description: "Contact information",
    icon: (
      <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
        <path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z" />
      </svg>
    ),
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
    <div className="border border-gray-700 rounded-lg p-4 mb-4">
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
            <h3 className="text-white font-medium">Google</h3>
            <p className="text-gray-400 text-sm">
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
            <span className="text-green-400 text-sm mr-3">Connected</span>
          )}
          <svg
            className={`w-5 h-5 text-gray-400 transition-transform ${
              expanded ? "rotate-180" : ""
            }`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M19 9l-7 7-7-7"
            />
          </svg>
        </div>
      </div>

      {expanded && (
        <div className="mt-4 pt-4 border-t border-gray-700">
          <p className="text-gray-400 text-sm mb-4">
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
                      ? "bg-green-900/20 border border-green-700"
                      : isSelected
                      ? "bg-blue-900/20 border border-blue-700"
                      : "bg-gray-700/50 border border-transparent hover:bg-gray-700"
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
                        ? "bg-green-600 border-green-600"
                        : isSelected
                        ? "bg-blue-600 border-blue-600"
                        : "border-gray-500"
                    }`}
                  >
                    {(isSelected || isConnected) && (
                      <svg
                        className="w-3 h-3 text-white"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                      >
                        <path
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          strokeWidth={2}
                          d="M5 13l4 4L19 7"
                        />
                      </svg>
                    )}
                  </div>
                  <span className="text-gray-300 mr-2">{service.icon}</span>
                  <div>
                    <span className="text-white">{service.label}</span>
                    <span className="text-gray-500 text-sm ml-2">
                      {service.description}
                    </span>
                  </div>
                  {isConnected && (
                    <span className="ml-auto text-green-400 text-xs">
                      Connected
                    </span>
                  )}
                </label>
              );
            })}
          </div>

          {!allConnected && (
            <button
              onClick={onConnect}
              disabled={
                isConnecting ||
                selectedServices.filter((s) => !connectedServices.includes(s))
                  .length === 0
              }
              className="w-full py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-700 disabled:text-gray-400 text-white rounded-lg font-medium transition-colors flex items-center justify-center"
            >
              {isConnecting ? (
                <>
                  <svg
                    className="animate-spin -ml-1 mr-2 h-4 w-4 text-white"
                    fill="none"
                    viewBox="0 0 24 24"
                  >
                    <circle
                      className="opacity-25"
                      cx="12"
                      cy="12"
                      r="10"
                      stroke="currentColor"
                      strokeWidth="4"
                    />
                    <path
                      className="opacity-75"
                      fill="currentColor"
                      d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                    />
                  </svg>
                  Redirecting to Google...
                </>
              ) : (
                "Connect with Google"
              )}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

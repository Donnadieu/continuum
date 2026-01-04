/**
 * LinkedIn data import card for onboarding.
 */

import { useState } from "react";

interface LinkedInSourceCardProps {
  onImport: (content: string, importType: string) => void;
  isImporting: boolean;
  isConnected: boolean;
  error?: string;
}

export function LinkedInSourceCard({
  onImport,
  isImporting,
  isConnected,
  error,
}: LinkedInSourceCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [content, setContent] = useState("");
  const [importType, setImportType] = useState<"profile" | "connections">(
    "profile"
  );

  const handleImport = () => {
    if (content.trim()) {
      onImport(content.trim(), importType);
      setContent("");
    }
  };

  return (
    <div className="border border-gray-700 rounded-lg p-4 mb-4">
      <div
        className="flex items-center justify-between cursor-pointer"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center">
          {/* LinkedIn logo */}
          <div className="w-10 h-10 bg-[#0A66C2] rounded-lg flex items-center justify-center mr-3">
            <svg className="w-6 h-6 text-white" viewBox="0 0 24 24" fill="currentColor">
              <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" />
            </svg>
          </div>
          <div>
            <h3 className="text-white font-medium">LinkedIn</h3>
            <p className="text-gray-400 text-sm">
              {isConnected ? "Data imported" : "Import profile or connections"}
            </p>
          </div>
        </div>
        <div className="flex items-center">
          {isConnected && (
            <span className="text-green-400 text-sm mr-3">Imported</span>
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
            Copy and paste your LinkedIn profile information or exported
            connections data.
          </p>

          {/* Import type toggle */}
          <div className="flex mb-4 bg-gray-700 rounded-lg p-1">
            <button
              onClick={() => setImportType("profile")}
              className={`flex-1 py-2 px-3 rounded-md text-sm font-medium transition-colors ${
                importType === "profile"
                  ? "bg-blue-600 text-white"
                  : "text-gray-400 hover:text-white"
              }`}
            >
              Profile
            </button>
            <button
              onClick={() => setImportType("connections")}
              className={`flex-1 py-2 px-3 rounded-md text-sm font-medium transition-colors ${
                importType === "connections"
                  ? "bg-blue-600 text-white"
                  : "text-gray-400 hover:text-white"
              }`}
            >
              Connections
            </button>
          </div>

          {/* Instructions */}
          <div className="bg-gray-700/50 rounded-lg p-3 mb-4">
            <h4 className="text-white text-sm font-medium mb-2">
              How to export from LinkedIn:
            </h4>
            {importType === "profile" ? (
              <ol className="text-gray-400 text-xs space-y-1 list-decimal list-inside">
                <li>Go to your LinkedIn profile page</li>
                <li>Select all the text on your profile (Ctrl/Cmd + A)</li>
                <li>Copy the selection (Ctrl/Cmd + C)</li>
                <li>Paste it in the box below</li>
              </ol>
            ) : (
              <ol className="text-gray-400 text-xs space-y-1 list-decimal list-inside">
                <li>Go to Settings &gt; Data Privacy &gt; Get a copy of your data</li>
                <li>Select "Connections" and request archive</li>
                <li>Download and open the CSV file</li>
                <li>Copy the contents and paste below</li>
              </ol>
            )}
          </div>

          {/* Text area */}
          <textarea
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder={
              importType === "profile"
                ? "Paste your LinkedIn profile text here..."
                : "Paste your LinkedIn connections CSV here..."
            }
            className="w-full h-32 bg-gray-700 border border-gray-600 rounded-lg p-3 text-white placeholder-gray-500 resize-none focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          />

          {error && (
            <p className="text-red-400 text-sm mt-2">{error}</p>
          )}

          <button
            onClick={handleImport}
            disabled={!content.trim() || isImporting}
            className="w-full mt-3 py-2 bg-[#0A66C2] hover:bg-[#004182] disabled:bg-gray-700 disabled:text-gray-400 text-white rounded-lg font-medium transition-colors flex items-center justify-center"
          >
            {isImporting ? (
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
                Importing...
              </>
            ) : (
              `Import ${importType === "profile" ? "Profile" : "Connections"}`
            )}
          </button>
        </div>
      )}
    </div>
  );
}

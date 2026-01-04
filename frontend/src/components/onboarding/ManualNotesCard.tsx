/**
 * Manual notes input card for onboarding.
 */

import { useState } from "react";

interface ManualNotesCardProps {
  onAdd: (content: string) => void;
  isAdding: boolean;
  isConnected: boolean;
  error?: string;
}

export function ManualNotesCard({
  onAdd,
  isAdding,
  isConnected,
  error,
}: ManualNotesCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [content, setContent] = useState("");

  const handleAdd = () => {
    if (content.trim()) {
      onAdd(content.trim());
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
          {/* Notes icon */}
          <div className="w-10 h-10 bg-purple-600 rounded-lg flex items-center justify-center mr-3">
            <svg
              className="w-6 h-6 text-white"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"
              />
            </svg>
          </div>
          <div>
            <h3 className="text-white font-medium">Manual Notes</h3>
            <p className="text-gray-400 text-sm">
              {isConnected ? "Notes added" : "Add personal context"}
            </p>
          </div>
        </div>
        <div className="flex items-center">
          {isConnected && (
            <span className="text-green-400 text-sm mr-3">Added</span>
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
            Add any personal notes or context about people, companies, or
            relationships you want Continuum to know about.
          </p>

          {/* Suggestions */}
          <div className="bg-gray-700/50 rounded-lg p-3 mb-4">
            <h4 className="text-white text-sm font-medium mb-2">
              Ideas for what to include:
            </h4>
            <ul className="text-gray-400 text-xs space-y-1">
              <li>• Important people in your life and how you know them</li>
              <li>• Companies you've worked with or are interested in</li>
              <li>• Key relationships between people you know</li>
              <li>• Personal preferences or important dates</li>
              <li>• Any context that would help Continuum assist you</li>
            </ul>
          </div>

          {/* Text area */}
          <textarea
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Example: John Smith is my colleague at Acme Corp. We work on the marketing team together. His birthday is in March..."
            className="w-full h-32 bg-gray-700 border border-gray-600 rounded-lg p-3 text-white placeholder-gray-500 resize-none focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent"
          />

          {error && <p className="text-red-400 text-sm mt-2">{error}</p>}

          <button
            onClick={handleAdd}
            disabled={!content.trim() || isAdding}
            className="w-full mt-3 py-2 bg-purple-600 hover:bg-purple-700 disabled:bg-gray-700 disabled:text-gray-400 text-white rounded-lg font-medium transition-colors flex items-center justify-center"
          >
            {isAdding ? (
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
                Adding...
              </>
            ) : (
              "Add Notes"
            )}
          </button>
        </div>
      )}
    </div>
  );
}

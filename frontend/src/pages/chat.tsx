import { useState } from "react";
import { SidebarLayout } from "@/components/layout";
import { ChatMessage, EvidenceCard, ChatInput } from "@/components/chat";
import { AnimatePresence } from "framer-motion";
import type { EvidenceItem } from "@/types";

// TODO: Replace MOCK_MESSAGES with real API calls to /api/v1/conversations/{id}/messages
// This mock data is for UI development only. In production, messages should be fetched
// from the chat API and new messages should be sent via POST /api/v1/chat
const MOCK_MESSAGES: Array<{
  role: "user" | "assistant";
  content: string;
  evidence?: EvidenceItem[];
}> = [
  {
    role: "assistant",
    content: "Hello! I'm Continuum, your personal knowledge assistant. I have access to your connected notes, emails, and calendar. How can I help you today?"
  },
  {
    role: "user",
    content: "What projects am I currently working on?"
  },
  {
    role: "assistant",
    content: "Based on your recent notes and emails, you're currently working on three main projects:\n\n1. **Continuum AI Platform** [1] - A personal knowledge management system with RAG capabilities\n\n2. **Q4 Marketing Campaign** [2] - Planning for the upcoming product launch\n\n3. **Team Onboarding Documentation** [3] - Creating onboarding guides for new team members",
    evidence: [
      {
        id: "ev-1",
        claim: "Working on Continuum AI Platform with RAG capabilities",
        sourceType: "note",
        sourceDate: "2024-01-10T10:00:00Z",
        sourceSnippet: "Started working on the Continuum project today. The main goal is to build a personal AI that actually knows me - with proper citations and evidence for everything it says.",
        confidence: 0.95,
        extractionMethod: "llm_extraction"
      },
      {
        id: "ev-2",
        claim: "Q4 Marketing Campaign planning underway",
        sourceType: "email",
        sourceDate: "2024-01-08T14:30:00Z",
        sourceSnippet: "Hi team, let's sync on the Q4 marketing campaign next week. We need to finalize the product launch timeline and budget allocation.",
        confidence: 0.88,
        extractionMethod: "llm_extraction"
      },
      {
        id: "ev-3",
        claim: "Creating team onboarding documentation",
        sourceType: "calendar",
        sourceDate: "2024-01-05T09:00:00Z",
        sourceSnippet: "Meeting: Onboarding docs review with Sarah and Mike. Action items: Complete engineering onboarding guide by EOW.",
        confidence: 0.72,
        extractionMethod: "direct"
      }
    ]
  },
  {
    role: "user",
    content: "Tell me more about the Continuum project"
  },
  {
    role: "assistant",
    content: "The **Continuum AI Platform** is your most active project right now. Here's what I know:\n\n**Overview** [1]\nIt's a personal knowledge management system designed to act as an AI that truly knows you. The key differentiator is its provenance-first approach - every fact has evidence.\n\n**Tech Stack** [2]\n- Backend: FastAPI with async/await\n- Database: Supabase PostgreSQL + pgvector\n- Frontend: React 18 + Vite with Tailwind CSS\n\n**Recent Progress**\n- Completed the RAG chat endpoint with citation support\n- Working on cognitive memory extraction agents\n- Gmail and Google Calendar integrations in progress",
    evidence: [
      {
        id: "ev-4",
        claim: "Continuum is a personal knowledge management system with provenance-first approach",
        sourceType: "note",
        sourceDate: "2024-01-10T10:00:00Z",
        sourceSnippet: "The core philosophy: every piece of information needs a source. No hallucinations. The AI should be able to show exactly where it learned something from.",
        confidence: 0.92,
        extractionMethod: "llm_extraction"
      },
      {
        id: "ev-5",
        claim: "Tech stack includes FastAPI, Supabase, React 18, and Vite",
        sourceType: "note",
        sourceDate: "2024-01-09T16:45:00Z",
        sourceSnippet: "Tech decisions finalized:\n- FastAPI for the backend (async all the way)\n- Supabase for auth + DB + vectors\n- React 18 with Vite for fast dev experience\n- Tailwind + shadcn/ui for components",
        confidence: 0.98,
        extractionMethod: "direct"
      }
    ]
  }
];

export default function ChatPage() {
  const [messages, setMessages] = useState(MOCK_MESSAGES);
  const [selectedEvidence, setSelectedEvidence] = useState<EvidenceItem | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);

  const handleSendMessage = async (message: string) => {
    // Add user message
    setMessages(prev => [...prev, { role: "user", content: message }]);

    // Simulate streaming response
    setIsStreaming(true);

    // TODO: Replace setTimeout mock with real POST /api/v1/chat API call
    // Should use streaming response for real-time updates and include evidence from RAG
    setTimeout(() => {
      setMessages(prev => [...prev, {
        role: "assistant",
        content: "I'm searching through your connected sources to find relevant information about that topic. In a production environment, this would use RAG to retrieve facts and generate a response with citations.\n\nFor now, this is a mock response to demonstrate the UI.",
        evidence: [
          {
            id: "ev-mock",
            claim: "Mock evidence for demonstration",
            sourceType: "note",
            sourceDate: new Date().toISOString(),
            sourceSnippet: "This is placeholder evidence to show how citations work in the UI.",
            confidence: 0.85,
            extractionMethod: "llm_extraction"
          }
        ]
      }]);
      setIsStreaming(false);
    }, 1500);
  };

  return (
    <SidebarLayout>
      <div className="relative flex-1 h-full flex overflow-hidden">
        {/* Main Chat Area */}
        <div className="flex-1 flex flex-col h-full bg-background transition-all duration-300">
          {/* Messages Container */}
          <div className="flex-1 overflow-y-auto">
            <div className="max-w-3xl mx-auto w-full p-4 md:p-6 space-y-8">
              <AnimatePresence initial={false}>
                {messages.map((msg, i) => (
                  <ChatMessage
                    key={i}
                    role={msg.role}
                    content={msg.content}
                    evidence={msg.evidence}
                    onEvidenceClick={setSelectedEvidence}
                  />
                ))}

                {/* Streaming indicator */}
                {isStreaming && (
                  <ChatMessage
                    role="assistant"
                    content=""
                    isStreaming={true}
                  />
                )}
              </AnimatePresence>
            </div>
          </div>

          {/* Chat Input */}
          <ChatInput
            onSend={handleSendMessage}
            disabled={isStreaming}
          />
        </div>

        {/* Evidence Panel */}
        {selectedEvidence && (
          <EvidenceCard
            evidence={selectedEvidence}
            onClose={() => setSelectedEvidence(null)}
          />
        )}
      </div>
    </SidebarLayout>
  );
}

import { SidebarLayout } from "@/components/layout";
import { ChatInterface } from "@/components/chat-interface";
import { CitationPanel } from "@/components/citation-panel";
import { useState } from "react";
import type { FactWithSource } from "@/types";

export default function HomePage() {
  const [selectedCitation, setSelectedCitation] = useState<FactWithSource | null>(null);

  return (
    <SidebarLayout>
      <div className="relative flex-1 h-full flex overflow-hidden">
        {/* Main Chat Area */}
        <div className="flex-1 flex flex-col h-full bg-background transition-all duration-300">
          <ChatInterface onCitationClick={setSelectedCitation} />
        </div>

        {/* Right Sidebar for Provenance */}
        {selectedCitation && (
          <CitationPanel 
            citation={selectedCitation} 
            onClose={() => setSelectedCitation(null)} 
          />
        )}
      </div>
    </SidebarLayout>
  );
}

import { useState, useRef, useEffect } from "react";
import { useChatMutation } from "@/hooks/use-continuum";
import { Send, Sparkles, FileText, ArrowRight } from "lucide-react";
import { Button } from "./ui/button";
import { Textarea } from "./ui/textarea";
import { ScrollArea } from "./ui/scroll-area";
import { cn } from "@/lib/utils";
import { motion, AnimatePresence } from "framer-motion";
import type { FactWithSource } from "@/types";

interface Message {
  role: "user" | "assistant";
  content: string;
  citations?: FactWithSource[];
}

interface ChatInterfaceProps {
  onCitationClick: (citation: FactWithSource) => void;
}

export function ChatInterface({ onCitationClick }: ChatInterfaceProps) {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<Message[]>([
    { 
      role: "assistant", 
      content: "Hello. I'm Continuum. I can access your connected notes, emails, and facts to answer your questions. How can I help you today?" 
    }
  ]);
  const scrollRef = useRef<HTMLDivElement>(null);
  const chatMutation = useChatMutation();

  const handleSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!input.trim() || chatMutation.isPending) return;

    const userMessage = input.trim();
    setInput("");
    setMessages(prev => [...prev, { role: "user", content: userMessage }]);

    try {
      const response = await chatMutation.mutateAsync({ message: userMessage });
      setMessages(prev => [...prev, {
        role: "assistant",
        content: response.message,
        citations: response.evidence as unknown as FactWithSource[]
      }]);
    } catch (error) {
      setMessages(prev => [...prev, { 
        role: "assistant", 
        content: "I encountered an error processing your request. Please try again." 
      }]);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  // Function to render text with citation links like [1]
  const renderContent = (content: string, citations?: FactWithSource[]) => {
    if (!citations || citations.length === 0) return <p className="whitespace-pre-wrap">{content}</p>;

    // Simple regex to find [n] patterns, this assumes the backend returns them like that
    // In a real app, you might parse this more robustly
    const parts = content.split(/(\[\d+\])/g);
    
    return (
      <p className="whitespace-pre-wrap">
        {parts.map((part, i) => {
          const match = part.match(/\[(\d+)\]/);
          if (match) {
            const index = parseInt(match[1]) - 1;
            const citation = citations[index];
            if (citation) {
              return (
                <button
                  key={i}
                  onClick={() => onCitationClick(citation)}
                  className="inline-flex items-center justify-center min-w-[1.2rem] h-4.5 px-1 mx-0.5 text-[10px] font-bold text-primary bg-primary/10 hover:bg-primary/20 border border-primary/20 rounded cursor-pointer align-super transition-colors"
                  title={citation.source?.type || "Source"}
                  aria-label={`View citation ${match[1]} from ${citation.source?.type || 'source'}`}
                >
                  {match[1]}
                </button>
              );
            }
          }
          return part;
        })}
      </p>
    );
  };

  return (
    <div className="flex flex-col h-full max-w-3xl mx-auto w-full">
      <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-8" ref={scrollRef}>
        <AnimatePresence initial={false}>
          {messages.map((msg, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className={cn(
                "flex gap-4 group",
                msg.role === "user" ? "flex-row-reverse" : "flex-row"
              )}
            >
              <div className={cn(
                "w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border",
                msg.role === "assistant" 
                  ? "bg-primary/10 border-primary/20 text-primary" 
                  : "bg-secondary border-secondary-foreground/10 text-secondary-foreground"
              )}>
                {msg.role === "assistant" ? <Sparkles className="w-4 h-4" /> : <div className="w-4 h-4 bg-foreground/20 rounded-full" />}
              </div>
              
              <div className={cn(
                "flex-1 max-w-[80%]",
                msg.role === "user" ? "text-right" : "text-left"
              )}>
                <div className={cn(
                  "inline-block rounded-2xl p-4 text-sm leading-relaxed shadow-sm",
                  msg.role === "user" 
                    ? "bg-primary text-primary-foreground" 
                    : "bg-card border border-border"
                )}>
                  {renderContent(msg.content, msg.citations)}
                </div>
                
                {/* Citations Footer */}
                {msg.citations && msg.citations.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-2 justify-start">
                    {msg.citations.map((cite, idx) => (
                      <button
                        key={idx}
                        onClick={() => onCitationClick(cite)}
                        className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground bg-secondary/30 hover:bg-secondary/50 px-2 py-1 rounded transition-colors"
                        aria-label={`View source citation ${idx + 1}: ${cite.category} from ${cite.source?.type || 'unknown source'}`}
                      >
                        <span className="font-mono text-[10px] bg-background/50 px-1 rounded border border-border">{idx + 1}</span>
                        <span className="truncate max-w-[150px]">{cite.source?.type}: {cite.category}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </motion.div>
          ))}
          
          {chatMutation.isPending && (
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex gap-4">
              <div className="w-8 h-8 rounded-lg bg-primary/10 border border-primary/20 flex items-center justify-center shrink-0">
                <Sparkles className="w-4 h-4 text-primary animate-pulse" />
              </div>
              <div className="bg-card border border-border rounded-2xl p-4 flex items-center gap-1">
                <span className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
                <span className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
                <span className="w-1.5 h-1.5 bg-foreground/40 rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <div className="p-4 md:p-6 border-t border-border/50 bg-background/50 backdrop-blur-sm">
        <form 
          onSubmit={handleSubmit}
          className="relative flex items-end gap-2 p-2 rounded-xl border border-input bg-card shadow-sm focus-within:ring-1 focus-within:ring-ring focus-within:border-ring transition-all"
        >
          <Textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about your projects, people, or notes..."
            className="min-h-[50px] max-h-[200px] w-full resize-none bg-transparent border-0 focus-visible:ring-0 p-3 text-sm"
          />
          <Button
            type="submit"
            size="icon"
            disabled={!input.trim() || chatMutation.isPending}
            className="mb-1 shrink-0"
            aria-label="Send message"
          >
            <ArrowRight className="w-4 h-4" />
          </Button>
        </form>
        <p className="text-[10px] text-muted-foreground text-center mt-2">
          Continuum AI can make mistakes. Verify important information.
        </p>
      </div>
    </div>
  );
}

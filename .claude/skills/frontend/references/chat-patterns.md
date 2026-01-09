# Continuum Chat Interface Patterns

**Read this file when:** Building chat UI, handling citations, implementing
streaming responses, creating message components

## Overview

Continuum's chat interface provides RAG-powered conversations with:
- Real-time message display
- Citation support with provenance
- Streaming response handling
- Conversation management

## Chat Component Structure

```
src/components/chat/
├── chat-interface.tsx    # Main chat wrapper
├── chat-header.tsx       # Conversation title, actions
├── chat-input.tsx        # Message input with send button
├── message-list.tsx      # Scrollable message container
├── message-item.tsx      # Individual message bubble
├── citation-list.tsx     # Citations for a response
└── citation-card.tsx     # Individual citation display
```

## Core Components

### ChatInterface

Main container managing conversation state:

```tsx
import { useState, useRef, useEffect } from 'react';
import { useSendMessage } from '@/hooks/use-chat';
import { ChatHeader } from './chat-header';
import { MessageList } from './message-list';
import { ChatInput } from './chat-input';

interface ChatInterfaceProps {
  conversationId?: string;
}

export function ChatInterface({ conversationId }: ChatInterfaceProps) {
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const sendMessage = useSendMessage();

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSend = (content: string) => {
    sendMessage.mutate(
      { message: content, conversationId },
      { onSuccess: scrollToBottom }
    );
  };

  return (
    <div className="flex h-full flex-col">
      <ChatHeader conversationId={conversationId} />
      <MessageList
        conversationId={conversationId}
        messagesEndRef={messagesEndRef}
      />
      <ChatInput
        onSend={handleSend}
        disabled={sendMessage.isPending}
      />
    </div>
  );
}
```

### MessageItem

Individual message with citation support:

```tsx
import { cn } from '@/lib/utils';
import { CitationList } from './citation-list';
import type { Message, Citation } from '@/types';

interface MessageItemProps {
  message: Message;
  citations?: Citation[];
}

export function MessageItem({ message, citations }: MessageItemProps) {
  const isUser = message.role === 'user';

  return (
    <div
      className={cn(
        'flex w-full',
        isUser ? 'justify-end' : 'justify-start'
      )}
    >
      <div
        className={cn(
          'max-w-[80%] rounded-lg px-4 py-2',
          isUser
            ? 'bg-primary text-primary-foreground'
            : 'bg-muted text-foreground'
        )}
      >
        <p className="whitespace-pre-wrap">{message.content}</p>

        {citations && citations.length > 0 && (
          <CitationList citations={citations} />
        )}
      </div>
    </div>
  );
}
```

### ChatInput

Message input with keyboard handling:

```tsx
import { useState, KeyboardEvent } from 'react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { Send } from 'lucide-react';

interface ChatInputProps {
  onSend: (content: string) => void;
  disabled?: boolean;
  placeholder?: string;
}

export function ChatInput({
  onSend,
  disabled,
  placeholder = 'Ask me anything...'
}: ChatInputProps) {
  const [content, setContent] = useState('');

  const handleSend = () => {
    if (!content.trim() || disabled) return;
    onSend(content.trim());
    setContent('');
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="border-t p-4">
      <div className="flex gap-2">
        <Textarea
          value={content}
          onChange={(e) => setContent(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          className="min-h-[60px] resize-none"
          rows={2}
        />
        <Button
          onClick={handleSend}
          disabled={disabled || !content.trim()}
          size="icon"
        >
          <Send className="h-4 w-4" />
        </Button>
      </div>
    </div>
  );
}
```

## Citation Handling

### Citation Types

```tsx
// src/types/chat.ts
export interface Citation {
  id: string;
  source: string;           // Source name (email, calendar, etc.)
  excerpt: string;          // Relevant text excerpt
  confidence: number;       // 0-1 confidence score
  sourceDate?: string;      // When source was created
  sourceUrl?: string;       // Link to original if available
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  createdAt: string;
}
```

### CitationList Component

```tsx
import { useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import { CitationCard } from './citation-card';
import type { Citation } from '@/types';

interface CitationListProps {
  citations: Citation[];
}

export function CitationList({ citations }: CitationListProps) {
  const [expanded, setExpanded] = useState(false);

  if (citations.length === 0) return null;

  return (
    <div className="mt-3 border-t border-border/50 pt-2">
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
      >
        {citations.length} source{citations.length > 1 ? 's' : ''}
        {expanded ? (
          <ChevronUp className="h-3 w-3" />
        ) : (
          <ChevronDown className="h-3 w-3" />
        )}
      </button>

      {expanded && (
        <div className="mt-2 space-y-2">
          {citations.map((citation) => (
            <CitationCard key={citation.id} citation={citation} />
          ))}
        </div>
      )}
    </div>
  );
}
```

### CitationCard Component

```tsx
import { cn } from '@/lib/utils';
import { Mail, Calendar, FileText } from 'lucide-react';
import type { Citation } from '@/types';

interface CitationCardProps {
  citation: Citation;
}

const sourceIcons = {
  email: Mail,
  calendar: Calendar,
  document: FileText,
};

export function CitationCard({ citation }: CitationCardProps) {
  const Icon = sourceIcons[citation.source as keyof typeof sourceIcons] || FileText;

  return (
    <div className="rounded-md bg-background/50 p-2 text-xs">
      <div className="flex items-center gap-2 text-muted-foreground">
        <Icon className="h-3 w-3" />
        <span className="font-medium">{citation.source}</span>
        <span className="ml-auto">
          {Math.round(citation.confidence * 100)}% confidence
        </span>
      </div>
      <p className="mt-1 line-clamp-2 text-foreground">
        "{citation.excerpt}"
      </p>
    </div>
  );
}
```

## React Query Hooks

### useSendMessage

```tsx
// src/hooks/use-chat.ts
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import type { Message, ChatResponse } from '@/types';

interface SendMessageInput {
  message: string;
  conversationId?: string;
}

export function useSendMessage() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (input: SendMessageInput) => {
      return api.post<ChatResponse>('/api/v1/chat', input);
    },
    onSuccess: (response, variables) => {
      // Invalidate conversation messages
      if (variables.conversationId) {
        queryClient.invalidateQueries({
          queryKey: ['conversations', variables.conversationId, 'messages'],
        });
      }
      // Invalidate conversation list
      queryClient.invalidateQueries({
        queryKey: ['conversations'],
      });
    },
  });
}
```

### useConversationMessages

```tsx
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import type { Message } from '@/types';

export function useConversationMessages(conversationId: string | undefined) {
  return useQuery({
    queryKey: ['conversations', conversationId, 'messages'],
    queryFn: () =>
      api.get<Message[]>(`/api/v1/chat/conversations/${conversationId}`),
    enabled: !!conversationId,
  });
}
```

### useConversations

```tsx
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import type { Conversation } from '@/types';

export function useConversations() {
  return useQuery({
    queryKey: ['conversations'],
    queryFn: () => api.get<Conversation[]>('/api/v1/chat/conversations'),
  });
}
```

## Streaming Responses (Optional)

For real-time streaming responses:

```tsx
import { useState, useCallback } from 'react';

export function useStreamingMessage() {
  const [streamingContent, setStreamingContent] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);

  const startStream = useCallback(async (message: string) => {
    setIsStreaming(true);
    setStreamingContent('');

    const response = await fetch('/api/v1/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    });

    const reader = response.body?.getReader();
    const decoder = new TextDecoder();

    if (!reader) return;

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value);
      setStreamingContent((prev) => prev + chunk);
    }

    setIsStreaming(false);
  }, []);

  return { streamingContent, isStreaming, startStream };
}
```

## Loading States

### Message Skeleton

```tsx
import { Skeleton } from '@/components/ui/skeleton';

export function MessageSkeleton() {
  return (
    <div className="flex gap-3 p-4">
      <Skeleton className="h-8 w-8 rounded-full" />
      <div className="space-y-2">
        <Skeleton className="h-4 w-[250px]" />
        <Skeleton className="h-4 w-[200px]" />
      </div>
    </div>
  );
}
```

### Typing Indicator

```tsx
export function TypingIndicator() {
  return (
    <div className="flex items-center gap-1 p-2">
      <div className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground [animation-delay:-0.3s]" />
      <div className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground [animation-delay:-0.15s]" />
      <div className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground" />
    </div>
  );
}
```

## Empty States

### No Conversations

```tsx
import { MessageSquare } from 'lucide-react';

export function EmptyConversations() {
  return (
    <div className="flex h-full flex-col items-center justify-center text-center">
      <MessageSquare className="h-12 w-12 text-muted-foreground" />
      <h3 className="mt-4 text-lg font-semibold">No conversations yet</h3>
      <p className="mt-2 text-sm text-muted-foreground">
        Start a conversation to explore your personal knowledge base.
      </p>
    </div>
  );
}
```

## Best Practices

1. **Always show citation sources** - Provenance is core to Continuum
2. **Handle loading states** - Show skeletons during data fetch
3. **Support keyboard navigation** - Enter to send, Shift+Enter for newline
4. **Auto-scroll to new messages** - Keep latest message visible
5. **Show confidence scores** - Help users gauge response reliability
6. **Expandable citations** - Don't overwhelm with sources by default
7. **Optimistic updates** - Show user message immediately
8. **Error boundaries** - Gracefully handle API failures

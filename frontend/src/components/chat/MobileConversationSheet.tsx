import type { Conversation } from "@/types";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { ConversationSidebar } from "./ConversationSidebar";

interface MobileConversationSheetProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  conversations: Conversation[];
  isLoading: boolean;
  activeConversationId: string | null;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onDeleteConversation: (id: string) => void;
}

export function MobileConversationSheet({
  open,
  onOpenChange,
  conversations,
  isLoading,
  activeConversationId,
  onSelectConversation,
  onNewChat,
  onDeleteConversation,
}: MobileConversationSheetProps) {
  const handleSelectConversation = (id: string) => {
    onSelectConversation(id);
    onOpenChange(false);
  };

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="left" className="p-0 w-80">
        <SheetHeader className="px-4 pt-4 pb-0">
          <SheetTitle>Conversations</SheetTitle>
        </SheetHeader>
        <ConversationSidebar
          conversations={conversations}
          isLoading={isLoading}
          activeConversationId={activeConversationId}
          onSelectConversation={handleSelectConversation}
          onNewChat={onNewChat}
          onDeleteConversation={onDeleteConversation}
        />
      </SheetContent>
    </Sheet>
  );
}

/**
 * Tests for ConversationSidebar component.
 */

import "@testing-library/jest-dom";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Conversation } from "../../types";
import { ConversationSidebar } from "./ConversationSidebar";

// Mock shadcn/ui components that require provider context
vi.mock("@/components/ui/scroll-area", () => ({
  ScrollArea: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

const mockConversations: Conversation[] = [
  {
    id: "conv-1",
    userId: "user-1",
    title: "First conversation",
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
  },
  {
    id: "conv-2",
    userId: "user-1",
    title: "Second conversation",
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
  },
];

describe("ConversationSidebar", () => {
  const defaultProps = {
    conversations: mockConversations,
    isLoading: false,
    activeConversationId: null,
    onSelectConversation: vi.fn(),
    onNewChat: vi.fn(),
    onDeleteConversation: vi.fn(),
  };

  describe("rendering", () => {
    it("should render the new chat button", () => {
      render(<ConversationSidebar {...defaultProps} />);

      expect(screen.getByLabelText("New chat")).toBeInTheDocument();
    });

    it("should render loading skeletons when isLoading is true", () => {
      render(
        <ConversationSidebar {...defaultProps} isLoading={true} conversations={[]} />
      );

      // Should not show conversation items or empty message
      expect(screen.queryByText("First conversation")).not.toBeInTheDocument();
      expect(screen.queryByText("No conversations yet")).not.toBeInTheDocument();
    });

    it("should render empty state when no conversations and not loading", () => {
      render(
        <ConversationSidebar {...defaultProps} conversations={[]} />
      );

      expect(screen.getByText("No conversations yet")).toBeInTheDocument();
    });

    it("should render conversation list items", () => {
      render(<ConversationSidebar {...defaultProps} />);

      expect(screen.getByText("First conversation")).toBeInTheDocument();
      expect(screen.getByText("Second conversation")).toBeInTheDocument();
    });
  });

  describe("active conversation", () => {
    it("should highlight the active conversation with aria-current", () => {
      render(
        <ConversationSidebar {...defaultProps} activeConversationId="conv-1" />
      );

      const activeButton = screen.getByLabelText("Open conversation: First conversation");
      expect(activeButton).toHaveAttribute("aria-current", "true");
    });

    it("should not set aria-current on inactive conversations", () => {
      render(
        <ConversationSidebar {...defaultProps} activeConversationId="conv-1" />
      );

      const inactiveButton = screen.getByLabelText("Open conversation: Second conversation");
      expect(inactiveButton).not.toHaveAttribute("aria-current");
    });
  });

  describe("interactions", () => {
    it("should call onSelectConversation when a conversation is clicked", () => {
      const onSelectConversation = vi.fn();
      render(
        <ConversationSidebar {...defaultProps} onSelectConversation={onSelectConversation} />
      );

      fireEvent.click(screen.getByLabelText("Open conversation: First conversation"));

      expect(onSelectConversation).toHaveBeenCalledWith("conv-1");
    });

    it("should call onNewChat when new chat button is clicked", () => {
      const onNewChat = vi.fn();
      render(<ConversationSidebar {...defaultProps} onNewChat={onNewChat} />);

      fireEvent.click(screen.getByLabelText("New chat"));

      expect(onNewChat).toHaveBeenCalled();
    });

    it("should call onDeleteConversation when delete button is clicked", () => {
      const onDeleteConversation = vi.fn();
      const onSelectConversation = vi.fn();
      render(
        <ConversationSidebar
          {...defaultProps}
          onDeleteConversation={onDeleteConversation}
          onSelectConversation={onSelectConversation}
        />
      );

      const deleteButton = screen.getByLabelText("Delete conversation: First conversation");
      fireEvent.click(deleteButton);

      expect(onDeleteConversation).toHaveBeenCalledWith("conv-1");
      // stopPropagation should prevent onSelectConversation from firing
      expect(onSelectConversation).not.toHaveBeenCalled();
    });
  });
});

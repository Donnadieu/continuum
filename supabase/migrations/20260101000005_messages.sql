-- ============================================
-- Migration: Messages Table
-- Created: 2026-01-01 (Foundational migration)
-- Description: Creates the messages table for chat message history.
--              Messages are linked to conversations and track evidence/entity references.
-- ============================================

-- Create messages table
CREATE TABLE IF NOT EXISTS public.messages (
    -- Primary key - auto-generated UUID
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    -- Foreign key to conversations table
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,

    -- Who sent this message? ('user' or 'assistant')
    role VARCHAR(20) NOT NULL,

    -- Message content
    content TEXT NOT NULL,

    -- Evidence IDs used in this message (for assistant messages with citations)
    evidence_ids UUID[],

    -- Entity IDs mentioned in this message
    entity_ids UUID[],

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

-- ============================================
-- Indexes
-- ============================================

-- Index on conversation_id for fast lookups by conversation
CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON public.messages(conversation_id);

-- Index on created_at for ordering messages chronologically
CREATE INDEX IF NOT EXISTS idx_messages_created_at ON public.messages(created_at);

-- Composite index for common query: messages in a conversation ordered by time
CREATE INDEX IF NOT EXISTS idx_messages_conversation_time
    ON public.messages(conversation_id, created_at);

-- ============================================
-- Row Level Security (RLS)
-- ============================================

-- Enable RLS on the messages table
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only view and modify messages in their own conversations
-- This requires a subquery to check the conversation's user_id
DROP POLICY IF EXISTS messages_isolation ON public.messages;
CREATE POLICY messages_isolation ON public.messages
    FOR ALL
    USING (
        EXISTS (
            SELECT 1 FROM public.conversations
            WHERE conversations.id = messages.conversation_id
            AND conversations.user_id = auth.uid()
        )
    );

-- ============================================
-- Triggers
-- ============================================

-- Automatically update updated_at timestamp on any modification
DROP TRIGGER IF EXISTS update_messages_updated_at ON public.messages;
CREATE TRIGGER update_messages_updated_at
    BEFORE UPDATE ON public.messages
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();

-- ============================================
-- Permissions
-- ============================================

-- Grant all permissions to authenticated users (RLS will restrict access)
GRANT ALL ON public.messages TO authenticated;

-- ============================================
-- Verification
-- ============================================
-- To verify the table was created:
-- SELECT * FROM information_schema.tables WHERE table_name = 'messages';
--
-- To verify RLS is enabled:
-- SELECT * FROM pg_policies WHERE tablename = 'messages';
--
-- To verify the trigger exists:
-- SELECT * FROM pg_trigger WHERE tgname = 'update_messages_updated_at';
--
-- To verify the RLS policy works correctly:
-- The policy checks ownership via conversation_id -> conversations.user_id

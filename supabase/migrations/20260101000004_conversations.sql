-- ============================================
-- Migration: Conversations Table
-- Created: 2026-01-01 (Foundational migration)
-- Description: Creates the conversations table for chat sessions.
--              Stores chat conversation metadata with messages in a separate table.
-- ============================================

-- Create conversations table
CREATE TABLE IF NOT EXISTS public.conversations (
    -- Primary key - auto-generated UUID
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    -- Foreign key to users table
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,

    -- Optional title (auto-generated or user-provided)
    title VARCHAR(500),

    -- Conversation type for categorizing (e.g., 'general', 'onboarding')
    conversation_type VARCHAR(50) NOT NULL DEFAULT 'general',

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

-- ============================================
-- Indexes
-- ============================================

-- Index on user_id for fast lookups by user
CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON public.conversations(user_id);

-- Index on conversation_type for filtering by type
CREATE INDEX IF NOT EXISTS idx_conversations_type ON public.conversations(conversation_type);

-- Composite index for common query: user's conversations of a specific type
CREATE INDEX IF NOT EXISTS idx_conversations_user_type
    ON public.conversations(user_id, conversation_type);

-- Index on created_at for ordering recent conversations
CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON public.conversations(created_at DESC);

-- ============================================
-- Row Level Security (RLS)
-- ============================================

-- Enable RLS on the conversations table
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only view and modify their own conversations
-- The auth.uid() function returns the current user's ID from the JWT
DROP POLICY IF EXISTS conversations_isolation ON public.conversations;
CREATE POLICY conversations_isolation ON public.conversations
    FOR ALL
    USING (auth.uid() = user_id);

-- ============================================
-- Triggers
-- ============================================

-- Automatically update updated_at timestamp on any modification
DROP TRIGGER IF EXISTS update_conversations_updated_at ON public.conversations;
CREATE TRIGGER update_conversations_updated_at
    BEFORE UPDATE ON public.conversations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();

-- ============================================
-- Permissions
-- ============================================

-- Grant all permissions to authenticated users (RLS will restrict access)
GRANT ALL ON public.conversations TO authenticated;

-- ============================================
-- Verification
-- ============================================
-- To verify the table was created:
-- SELECT * FROM information_schema.tables WHERE table_name = 'conversations';
--
-- To verify RLS is enabled:
-- SELECT * FROM pg_policies WHERE tablename = 'conversations';
--
-- To verify the trigger exists:
-- SELECT * FROM pg_trigger WHERE tgname = 'update_conversations_updated_at';

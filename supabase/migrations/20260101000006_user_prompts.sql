-- ============================================
-- Migration: User Prompts Table
-- Created: 2026-01-01 (Foundational migration)
-- Description: Creates the user_prompts table for the progressive capture system.
--              Stores prompts that ask users to clarify or confirm information
--              about entities in their knowledge graph.
-- ============================================

-- Create user_prompts table
CREATE TABLE IF NOT EXISTS public.user_prompts (
    -- Primary key - auto-generated UUID
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    -- User reference
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,

    -- Prompt content
    prompt_type VARCHAR(50) NOT NULL,  -- relationship, preference, significance, disambiguation, confirmation
    question TEXT NOT NULL,
    context TEXT,  -- Additional context for the question

    -- Entity reference (URN-based, not FK since entities are in Storage)
    entity_id VARCHAR(255),  -- URN reference to the entity
    entity_type VARCHAR(50),  -- person, organization, place, episode, event
    entity_name VARCHAR(255),  -- Display name for the entity

    -- Answer options
    options JSONB,  -- Array of {value, label} answer options
    allow_custom BOOLEAN DEFAULT TRUE NOT NULL,  -- Whether to allow custom free-form answers

    -- Status tracking
    status VARCHAR(20) DEFAULT 'pending' NOT NULL,  -- pending, answered, skipped, dismissed, expired
    answer TEXT,  -- Selected answer value
    custom_input TEXT,  -- Custom input if user chose 'other'
    answered_at TIMESTAMPTZ,  -- When the prompt was answered

    -- Priority and scheduling
    priority INTEGER DEFAULT 0 NOT NULL,  -- Display priority - higher values shown first
    show_after TIMESTAMPTZ,  -- For skipped prompts, when to show again
    expires_at TIMESTAMPTZ,  -- Auto-expire after this time

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

-- ============================================
-- Indexes
-- ============================================

-- Index on user_id for efficient user-scoped queries
CREATE INDEX IF NOT EXISTS idx_user_prompts_user_id ON public.user_prompts(user_id);

-- Index on status for filtering prompts
CREATE INDEX IF NOT EXISTS idx_user_prompts_status ON public.user_prompts(status);

-- Index on entity_id for finding prompts about specific entities
CREATE INDEX IF NOT EXISTS idx_user_prompts_entity_id ON public.user_prompts(entity_id);

-- Composite index for common query pattern: pending prompts for a user, ordered by priority
CREATE INDEX IF NOT EXISTS idx_user_prompts_user_pending
    ON public.user_prompts(user_id, priority DESC, created_at DESC)
    WHERE status = 'pending';

-- Index for finding expired prompts that need cleanup
CREATE INDEX IF NOT EXISTS idx_user_prompts_expires_at
    ON public.user_prompts(expires_at)
    WHERE expires_at IS NOT NULL AND status = 'pending';

-- Index for finding skipped prompts ready to show again
CREATE INDEX IF NOT EXISTS idx_user_prompts_show_after
    ON public.user_prompts(show_after)
    WHERE show_after IS NOT NULL AND status = 'skipped';

-- ============================================
-- Row Level Security (RLS)
-- ============================================

-- Enable RLS on the user_prompts table
ALTER TABLE public.user_prompts ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only view and modify their own prompts
DROP POLICY IF EXISTS user_prompts_isolation ON public.user_prompts;
CREATE POLICY user_prompts_isolation ON public.user_prompts
    FOR ALL
    USING (auth.uid() = user_id);

-- ============================================
-- Triggers
-- ============================================

-- Automatically update updated_at timestamp on any modification
DROP TRIGGER IF EXISTS update_user_prompts_updated_at ON public.user_prompts;
CREATE TRIGGER update_user_prompts_updated_at
    BEFORE UPDATE ON public.user_prompts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();

-- ============================================
-- Permissions
-- ============================================

-- Grant all permissions to authenticated users (RLS will restrict access)
GRANT ALL ON public.user_prompts TO authenticated;

-- ============================================
-- Verification
-- ============================================
-- To verify the table was created:
-- SELECT * FROM information_schema.tables WHERE table_name = 'user_prompts';
--
-- To verify RLS is enabled:
-- SELECT * FROM pg_policies WHERE tablename = 'user_prompts';
--
-- To verify the trigger exists:
-- SELECT * FROM pg_trigger WHERE tgname = 'update_user_prompts_updated_at';
--
-- To get pending prompts for a user:
-- SELECT * FROM user_prompts
-- WHERE user_id = '...' AND status = 'pending'
-- ORDER BY priority DESC, created_at DESC;

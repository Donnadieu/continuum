-- ============================================
-- User Prompts Table for Progressive Capture
-- ============================================
-- Stores prompts for user-driven memory refinement
-- through intelligent questioning about low-confidence entities.
-- ============================================

CREATE TABLE IF NOT EXISTS public.user_prompts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,

    -- Prompt content
    prompt_type TEXT NOT NULL, -- 'relationship', 'preference', 'significance', 'disambiguation', 'confirmation'
    question TEXT NOT NULL,
    context TEXT, -- Additional context to display with the question

    -- Entity reference (what this prompt is about)
    entity_id TEXT, -- URN reference to the entity
    entity_type TEXT, -- 'person', 'organization', 'place', 'episode', 'event'
    entity_name TEXT, -- Display name for the entity

    -- Answer options
    options JSONB, -- Array of {value: string, label: string} objects
    allow_custom BOOLEAN NOT NULL DEFAULT true, -- Allow free-form custom answer

    -- Status tracking
    status TEXT NOT NULL DEFAULT 'pending', -- 'pending', 'answered', 'skipped', 'dismissed', 'expired'
    answer TEXT, -- Selected option value
    custom_input TEXT, -- User's custom input if they chose "other"
    answered_at TIMESTAMPTZ,

    -- Priority and scheduling
    priority INTEGER NOT NULL DEFAULT 0, -- Higher = more important
    show_after TIMESTAMPTZ, -- For skipped prompts, when to show again
    expires_at TIMESTAMPTZ, -- Auto-expire after this time

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

-- Indexes for efficient queries
CREATE INDEX IF NOT EXISTS idx_user_prompts_user_status ON public.user_prompts(user_id, status);
CREATE INDEX IF NOT EXISTS idx_user_prompts_user_pending ON public.user_prompts(user_id) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS idx_user_prompts_priority ON public.user_prompts(user_id, priority DESC) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS idx_user_prompts_entity ON public.user_prompts(entity_id) WHERE entity_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_user_prompts_show_after ON public.user_prompts(show_after) WHERE show_after IS NOT NULL;

-- Enable Row Level Security
ALTER TABLE public.user_prompts ENABLE ROW LEVEL SECURITY;

-- RLS Policy - users can only access their own prompts
CREATE POLICY user_prompts_isolation ON public.user_prompts
    FOR ALL USING (auth.uid() = user_id);

-- Updated_at trigger
CREATE TRIGGER update_user_prompts_updated_at
    BEFORE UPDATE ON public.user_prompts
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- Grant permissions
GRANT ALL ON public.user_prompts TO authenticated;

-- ============================================
-- Comments
-- ============================================
COMMENT ON TABLE public.user_prompts IS 'Stores prompts for progressive capture - user-driven memory refinement';
COMMENT ON COLUMN public.user_prompts.prompt_type IS 'Type of prompt: relationship, preference, significance, disambiguation, confirmation';
COMMENT ON COLUMN public.user_prompts.entity_id IS 'URN reference to the entity this prompt is about';
COMMENT ON COLUMN public.user_prompts.options IS 'Array of answer options as JSON: [{value: "manager", label: "Manager/Supervisor"}, ...]';
COMMENT ON COLUMN public.user_prompts.status IS 'Prompt lifecycle: pending, answered, skipped, dismissed, expired';
COMMENT ON COLUMN public.user_prompts.priority IS 'Display priority - higher values shown first';
COMMENT ON COLUMN public.user_prompts.show_after IS 'For skipped prompts, the time after which to show again';

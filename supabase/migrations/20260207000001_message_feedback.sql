-- Message feedback table for thumbs up/down on assistant messages
CREATE TABLE IF NOT EXISTS public.message_feedback (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    message_id UUID NOT NULL REFERENCES public.messages(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    rating VARCHAR(10) NOT NULL CHECK (rating IN ('up', 'down')),
    comment TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (message_id, user_id)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_message_feedback_message_id ON public.message_feedback(message_id);
CREATE INDEX IF NOT EXISTS idx_message_feedback_user_id ON public.message_feedback(user_id);

-- Enable RLS
ALTER TABLE public.message_feedback ENABLE ROW LEVEL SECURITY;

-- RLS policy: users can only manage their own feedback
CREATE POLICY "Users can manage their own feedback"
    ON public.message_feedback
    FOR ALL
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

-- Updated_at trigger
CREATE OR REPLACE TRIGGER update_message_feedback_updated_at
    BEFORE UPDATE ON public.message_feedback
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();

-- Grant access to authenticated users
GRANT ALL ON public.message_feedback TO authenticated;

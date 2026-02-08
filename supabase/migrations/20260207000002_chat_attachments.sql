-- Chat attachments table for file uploads in chat
CREATE TABLE IF NOT EXISTS public.chat_attachments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    filename VARCHAR(500) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    size_bytes BIGINT NOT NULL,
    storage_path TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_chat_attachments_user_id ON public.chat_attachments(user_id);
CREATE INDEX IF NOT EXISTS idx_chat_attachments_conversation_id ON public.chat_attachments(conversation_id);

-- Add attachment_ids column to messages table
ALTER TABLE public.messages ADD COLUMN IF NOT EXISTS attachment_ids UUID[] DEFAULT '{}';

-- Enable RLS
ALTER TABLE public.chat_attachments ENABLE ROW LEVEL SECURITY;

-- RLS policy: users can only manage their own attachments
CREATE POLICY "Users can manage their own attachments"
    ON public.chat_attachments
    FOR ALL
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

-- Grant access to authenticated users
GRANT ALL ON public.chat_attachments TO authenticated;

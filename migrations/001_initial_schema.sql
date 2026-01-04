-- ============================================
-- Continuum Initial Schema Migration
-- ============================================
-- Run this in the Supabase SQL Editor to set up
-- all tables, indexes, and Row Level Security
-- ============================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================
-- USERS TABLE
-- ============================================
-- Extends Supabase auth.users

CREATE TABLE IF NOT EXISTS public.users (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

-- Auto-create user record when they sign up
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.users (id, email, display_name)
    VALUES (
        NEW.id,
        NEW.email,
        COALESCE(NEW.raw_user_meta_data->>'full_name', NEW.raw_user_meta_data->>'name')
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Trigger for auto-creating user records
DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- ============================================
-- DATA SOURCES TABLE
-- ============================================
-- Connected integrations (Google, etc.)

CREATE TABLE IF NOT EXISTS public.data_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    source_type TEXT NOT NULL, -- 'google_gmail', 'google_calendar', 'google_contacts'
    credentials_encrypted BYTEA, -- Encrypted OAuth tokens
    last_sync_at TIMESTAMPTZ,
    sync_status TEXT DEFAULT 'pending' NOT NULL, -- 'pending', 'syncing', 'completed', 'error'
    sync_cursor TEXT, -- For incremental sync
    sync_error TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,

    UNIQUE(user_id, source_type)
);

CREATE INDEX IF NOT EXISTS idx_data_sources_user ON public.data_sources(user_id);

-- ============================================
-- RAW ARTIFACTS TABLE
-- ============================================
-- Original data from sources (emails, events, contacts)

CREATE TABLE IF NOT EXISTS public.raw_artifacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    data_source_id UUID NOT NULL REFERENCES public.data_sources(id) ON DELETE CASCADE,
    artifact_type TEXT NOT NULL, -- 'email', 'calendar_event', 'contact'
    external_id TEXT NOT NULL, -- Source system ID
    raw_content JSONB NOT NULL, -- Original API response
    content_hash TEXT NOT NULL, -- SHA-256 for deduplication
    artifact_date TIMESTAMPTZ, -- When the artifact occurred
    storage_path TEXT, -- Path in Supabase Storage
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,

    UNIQUE(data_source_id, external_id)
);

CREATE INDEX IF NOT EXISTS idx_raw_artifacts_user ON public.raw_artifacts(user_id);
CREATE INDEX IF NOT EXISTS idx_raw_artifacts_date ON public.raw_artifacts(artifact_date);
CREATE INDEX IF NOT EXISTS idx_raw_artifacts_type ON public.raw_artifacts(artifact_type);

-- ============================================
-- ENTITIES TABLE
-- ============================================
-- People, organizations, places

CREATE TABLE IF NOT EXISTS public.entities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    entity_type TEXT NOT NULL, -- 'person', 'organization', 'place'
    canonical_name TEXT NOT NULL,
    merged_from UUID[], -- IDs of entities merged into this one
    attributes JSONB DEFAULT '{}'::jsonb NOT NULL,
    confidence_score FLOAT DEFAULT 1.0 NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_entities_user ON public.entities(user_id);
CREATE INDEX IF NOT EXISTS idx_entities_type ON public.entities(user_id, entity_type);
CREATE INDEX IF NOT EXISTS idx_entities_name ON public.entities(canonical_name);

-- ============================================
-- ENTITY ALIASES TABLE
-- ============================================
-- Alternative names/identifiers for entities

CREATE TABLE IF NOT EXISTS public.entity_aliases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_id UUID NOT NULL REFERENCES public.entities(id) ON DELETE CASCADE,
    alias_type TEXT NOT NULL, -- 'name', 'email', 'phone', 'nickname'
    alias_value TEXT NOT NULL,
    source_artifact_id UUID REFERENCES public.raw_artifacts(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,

    UNIQUE(entity_id, alias_type, alias_value)
);

CREATE INDEX IF NOT EXISTS idx_entity_aliases_entity ON public.entity_aliases(entity_id);
CREATE INDEX IF NOT EXISTS idx_entity_aliases_value ON public.entity_aliases(alias_value);

-- ============================================
-- RELATIONSHIPS TABLE
-- ============================================
-- Connections between entities

CREATE TABLE IF NOT EXISTS public.relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    from_entity_id UUID NOT NULL REFERENCES public.entities(id) ON DELETE CASCADE,
    to_entity_id UUID NOT NULL REFERENCES public.entities(id) ON DELETE CASCADE,
    relationship_type TEXT NOT NULL, -- 'works_with', 'family', 'friend', 'reports_to'
    strength FLOAT DEFAULT 0.5 NOT NULL, -- 0-1 based on interaction frequency
    confidence_score FLOAT NOT NULL,
    is_inferred BOOLEAN DEFAULT FALSE NOT NULL,
    inference_reason TEXT,
    valid_from TIMESTAMPTZ,
    valid_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,

    UNIQUE(from_entity_id, to_entity_id, relationship_type)
);

CREATE INDEX IF NOT EXISTS idx_relationships_user ON public.relationships(user_id);
CREATE INDEX IF NOT EXISTS idx_relationships_from ON public.relationships(from_entity_id);
CREATE INDEX IF NOT EXISTS idx_relationships_to ON public.relationships(to_entity_id);

-- ============================================
-- EVENTS TABLE
-- ============================================
-- Calendar events, meetings, milestones

CREATE TABLE IF NOT EXISTS public.events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL, -- 'meeting', 'email_thread', 'milestone'
    title TEXT,
    description TEXT,
    start_time TIMESTAMPTZ,
    end_time TIMESTAMPTZ,
    location TEXT,
    participant_entity_ids UUID[],
    source_artifact_id UUID REFERENCES public.raw_artifacts(id) ON DELETE SET NULL,
    attributes JSONB DEFAULT '{}'::jsonb NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_user ON public.events(user_id);
CREATE INDEX IF NOT EXISTS idx_events_start ON public.events(start_time);
CREATE INDEX IF NOT EXISTS idx_events_type ON public.events(event_type);

-- ============================================
-- EVIDENCE LINKS TABLE
-- ============================================
-- The core of provenance tracking

CREATE TABLE IF NOT EXISTS public.evidence_links (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    claim_type TEXT NOT NULL, -- 'entity_attribute', 'relationship', 'event', 'fact'
    claim_id UUID NOT NULL,
    claim_field TEXT,
    source_artifact_id UUID NOT NULL REFERENCES public.raw_artifacts(id) ON DELETE CASCADE,
    extraction_method TEXT NOT NULL, -- 'direct', 'llm_extraction', 'inference'
    extraction_prompt TEXT,
    extracted_text TEXT NOT NULL,
    confidence_score FLOAT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_evidence_links_user ON public.evidence_links(user_id);
CREATE INDEX IF NOT EXISTS idx_evidence_links_claim ON public.evidence_links(claim_type, claim_id);
CREATE INDEX IF NOT EXISTS idx_evidence_links_artifact ON public.evidence_links(source_artifact_id);

-- ============================================
-- EMBEDDINGS TABLE
-- ============================================
-- Vector embeddings for semantic search

CREATE TABLE IF NOT EXISTS public.embeddings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    source_type TEXT NOT NULL, -- 'artifact', 'entity', 'event'
    source_id UUID NOT NULL,
    content_text TEXT NOT NULL,
    embedding vector(1536), -- OpenAI text-embedding-3-small
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_embeddings_user ON public.embeddings(user_id);
CREATE INDEX IF NOT EXISTS idx_embeddings_source ON public.embeddings(source_type, source_id);

-- Vector similarity search index (IVFFlat for performance)
CREATE INDEX IF NOT EXISTS idx_embeddings_vector ON public.embeddings
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- ============================================
-- CONVERSATIONS TABLE
-- ============================================
-- Chat history

CREATE TABLE IF NOT EXISTS public.conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    title TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_conversations_user ON public.conversations(user_id);

-- ============================================
-- MESSAGES TABLE
-- ============================================
-- Individual chat messages

CREATE TABLE IF NOT EXISTS public.messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL, -- 'user', 'assistant'
    content TEXT NOT NULL,
    evidence_ids UUID[],
    entity_ids UUID[],
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation ON public.messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_messages_created ON public.messages(created_at);

-- ============================================
-- ROW LEVEL SECURITY (RLS)
-- ============================================
-- Ensure users can only access their own data

-- Enable RLS on all tables
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.raw_artifacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.entities ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.entity_aliases ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.relationships ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evidence_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.embeddings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;

-- Users table: users can only see themselves
CREATE POLICY users_isolation ON public.users
    FOR ALL USING (auth.uid() = id);

-- Data sources: user isolation
CREATE POLICY data_sources_isolation ON public.data_sources
    FOR ALL USING (auth.uid() = user_id);

-- Raw artifacts: user isolation
CREATE POLICY raw_artifacts_isolation ON public.raw_artifacts
    FOR ALL USING (auth.uid() = user_id);

-- Entities: user isolation
CREATE POLICY entities_isolation ON public.entities
    FOR ALL USING (auth.uid() = user_id);

-- Entity aliases: via entity (join through entities table)
CREATE POLICY entity_aliases_isolation ON public.entity_aliases
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.entities
            WHERE entities.id = entity_aliases.entity_id
            AND entities.user_id = auth.uid()
        )
    );

-- Relationships: user isolation
CREATE POLICY relationships_isolation ON public.relationships
    FOR ALL USING (auth.uid() = user_id);

-- Events: user isolation
CREATE POLICY events_isolation ON public.events
    FOR ALL USING (auth.uid() = user_id);

-- Evidence links: user isolation
CREATE POLICY evidence_links_isolation ON public.evidence_links
    FOR ALL USING (auth.uid() = user_id);

-- Embeddings: user isolation
CREATE POLICY embeddings_isolation ON public.embeddings
    FOR ALL USING (auth.uid() = user_id);

-- Conversations: user isolation
CREATE POLICY conversations_isolation ON public.conversations
    FOR ALL USING (auth.uid() = user_id);

-- Messages: via conversation
CREATE POLICY messages_isolation ON public.messages
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.conversations
            WHERE conversations.id = messages.conversation_id
            AND conversations.user_id = auth.uid()
        )
    );

-- ============================================
-- UPDATED_AT TRIGGER
-- ============================================
-- Auto-update updated_at timestamp

CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply to all tables with updated_at
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON public.users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_data_sources_updated_at
    BEFORE UPDATE ON public.data_sources
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_raw_artifacts_updated_at
    BEFORE UPDATE ON public.raw_artifacts
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_entities_updated_at
    BEFORE UPDATE ON public.entities
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_relationships_updated_at
    BEFORE UPDATE ON public.relationships
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_events_updated_at
    BEFORE UPDATE ON public.events
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_conversations_updated_at
    BEFORE UPDATE ON public.conversations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- ============================================
-- HELPER FUNCTIONS
-- ============================================

-- Function to search embeddings by similarity
CREATE OR REPLACE FUNCTION search_embeddings(
    query_embedding vector(1536),
    match_user_id UUID,
    match_threshold FLOAT DEFAULT 0.7,
    match_count INT DEFAULT 10
)
RETURNS TABLE (
    id UUID,
    source_type TEXT,
    source_id UUID,
    content_text TEXT,
    similarity FLOAT
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        e.id,
        e.source_type,
        e.source_id,
        e.content_text,
        1 - (e.embedding <=> query_embedding) AS similarity
    FROM public.embeddings e
    WHERE e.user_id = match_user_id
    AND 1 - (e.embedding <=> query_embedding) > match_threshold
    ORDER BY e.embedding <=> query_embedding
    LIMIT match_count;
END;
$$;

-- ============================================
-- GRANTS
-- ============================================
-- Grant necessary permissions

GRANT USAGE ON SCHEMA public TO authenticated;
GRANT ALL ON ALL TABLES IN SCHEMA public TO authenticated;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO authenticated;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO authenticated;

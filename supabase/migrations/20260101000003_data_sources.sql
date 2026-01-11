-- ============================================
-- Migration: Data Sources Table
-- Created: 2026-01-01 (Foundational migration)
-- Description: Creates the data_sources table for connected integrations
--              (Google Gmail, Calendar, Contacts, etc.). Stores encrypted
--              OAuth tokens and sync state.
-- ============================================

-- Create data_sources table
CREATE TABLE IF NOT EXISTS public.data_sources (
    -- Primary key - auto-generated UUID
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    -- Foreign key to users table
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,

    -- Source type identifier: 'google_gmail', 'google_calendar', 'google_contacts'
    source_type VARCHAR(50) NOT NULL,

    -- Encrypted OAuth tokens (Fernet encryption)
    -- Stored as binary for security - never store raw tokens
    credentials_encrypted BYTEA,

    -- Sync state tracking
    last_sync_at TIMESTAMPTZ,
    sync_status VARCHAR(20) DEFAULT 'pending' NOT NULL,
    sync_cursor VARCHAR(500),  -- For incremental sync (e.g., Gmail historyId)
    sync_error VARCHAR(1000),  -- Error message if sync failed

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,

    -- Unique constraint: one source type per user
    CONSTRAINT uq_user_source_type UNIQUE (user_id, source_type)
);

-- ============================================
-- Indexes
-- ============================================

-- Index on user_id for fast lookups by user
CREATE INDEX IF NOT EXISTS idx_data_sources_user_id ON public.data_sources(user_id);

-- Index on sync_status for finding sources that need syncing
CREATE INDEX IF NOT EXISTS idx_data_sources_sync_status ON public.data_sources(sync_status);

-- Index for finding sources with errors
CREATE INDEX IF NOT EXISTS idx_data_sources_errors
    ON public.data_sources(sync_status)
    WHERE sync_status = 'error';

-- ============================================
-- Row Level Security (RLS)
-- ============================================

-- Enable RLS on the data_sources table
ALTER TABLE public.data_sources ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only view and modify their own data sources
-- The auth.uid() function returns the current user's ID from the JWT
DROP POLICY IF EXISTS data_sources_isolation ON public.data_sources;
CREATE POLICY data_sources_isolation ON public.data_sources
    FOR ALL
    USING (auth.uid() = user_id);

-- ============================================
-- Triggers
-- ============================================

-- Automatically update updated_at timestamp on any modification
DROP TRIGGER IF EXISTS update_data_sources_updated_at ON public.data_sources;
CREATE TRIGGER update_data_sources_updated_at
    BEFORE UPDATE ON public.data_sources
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();

-- ============================================
-- Permissions
-- ============================================

-- Grant all permissions to authenticated users (RLS will restrict access)
GRANT ALL ON public.data_sources TO authenticated;

-- ============================================
-- Verification
-- ============================================
-- To verify the table was created:
-- SELECT * FROM information_schema.tables WHERE table_name = 'data_sources';
--
-- To verify RLS is enabled:
-- SELECT * FROM pg_policies WHERE tablename = 'data_sources';
--
-- To verify the trigger exists:
-- SELECT * FROM pg_trigger WHERE tgname = 'update_data_sources_updated_at';
--
-- To verify unique constraint:
-- SELECT * FROM pg_constraint WHERE conname = 'uq_user_source_type';

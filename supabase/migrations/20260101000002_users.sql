-- ============================================
-- Migration: Users Table
-- Created: 2026-01-01 (Foundational migration)
-- Description: Creates the users table that extends Supabase Auth.
--              The id column matches auth.users(id) for seamless integration.
-- ============================================

-- Create users table
-- Note: id is NOT auto-generated - it comes from Supabase Auth (auth.users.id)
CREATE TABLE IF NOT EXISTS public.users (
    -- Primary key - matches Supabase Auth user ID
    id UUID PRIMARY KEY,

    -- Core user identification
    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(255),

    -- User profile fields (collected during onboarding chat)
    profession VARCHAR(255),
    location VARCHAR(255),
    about TEXT,

    -- Onboarding tracking - NULL means not completed
    onboarding_completed_at TIMESTAMPTZ,
    onboarding_chat_completed_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

-- ============================================
-- Indexes
-- ============================================

-- Index on email for fast lookups (UNIQUE already creates an index, but being explicit)
CREATE INDEX IF NOT EXISTS idx_users_email ON public.users(email);

-- Index for finding users who haven't completed onboarding
CREATE INDEX IF NOT EXISTS idx_users_onboarding_incomplete
    ON public.users(onboarding_completed_at)
    WHERE onboarding_completed_at IS NULL;

-- ============================================
-- Row Level Security (RLS)
-- ============================================

-- Enable RLS on the users table
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only view and modify their own row
-- The auth.uid() function returns the current user's ID from the JWT
DROP POLICY IF EXISTS users_isolation ON public.users;
CREATE POLICY users_isolation ON public.users
    FOR ALL
    USING (auth.uid() = id);

-- ============================================
-- Triggers
-- ============================================

-- Automatically update updated_at timestamp on any modification
DROP TRIGGER IF EXISTS update_users_updated_at ON public.users;
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON public.users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();

-- ============================================
-- Permissions
-- ============================================

-- Grant all permissions to authenticated users (RLS will restrict access)
GRANT ALL ON public.users TO authenticated;

-- ============================================
-- Verification
-- ============================================
-- To verify the table was created:
-- SELECT * FROM information_schema.tables WHERE table_name = 'users';
--
-- To verify RLS is enabled:
-- SELECT * FROM pg_policies WHERE tablename = 'users';
--
-- To verify the trigger exists:
-- SELECT * FROM pg_trigger WHERE tgname = 'update_users_updated_at';

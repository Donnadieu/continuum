-- ============================================
-- Migration: Add user profile fields and conversation type
-- ============================================
-- This migration adds:
-- 1. User profile fields for onboarding chat (profession, location, about)
-- 2. Onboarding chat completion timestamp
-- 3. Conversation type column for categorizing conversations
-- ============================================

-- Add user profile fields to users table
ALTER TABLE public.users
ADD COLUMN IF NOT EXISTS profession VARCHAR(255) DEFAULT NULL;

ALTER TABLE public.users
ADD COLUMN IF NOT EXISTS location VARCHAR(255) DEFAULT NULL;

ALTER TABLE public.users
ADD COLUMN IF NOT EXISTS about TEXT DEFAULT NULL;

ALTER TABLE public.users
ADD COLUMN IF NOT EXISTS onboarding_chat_completed_at TIMESTAMPTZ DEFAULT NULL;

-- Index for finding users who haven't completed onboarding chat
CREATE INDEX IF NOT EXISTS idx_users_onboarding_chat_incomplete
ON public.users(id)
WHERE onboarding_chat_completed_at IS NULL;

-- Add conversation_type column to conversations table
-- Default is 'general' for backwards compatibility
ALTER TABLE public.conversations
ADD COLUMN IF NOT EXISTS conversation_type VARCHAR(50) DEFAULT 'general' NOT NULL;

-- Index for efficient queries by user_id and conversation_type
-- This is commonly used to find onboarding conversations
CREATE INDEX IF NOT EXISTS idx_conversations_user_type
ON public.conversations(user_id, conversation_type);

-- Comments for documentation
COMMENT ON COLUMN public.users.profession IS 'User''s profession or job title, collected during onboarding';
COMMENT ON COLUMN public.users.location IS 'User''s location (city, region, or country), collected during onboarding';
COMMENT ON COLUMN public.users.about IS 'User''s self-description or bio, collected during onboarding';
COMMENT ON COLUMN public.users.onboarding_chat_completed_at IS 'Timestamp when user completed the onboarding chat';
COMMENT ON COLUMN public.conversations.conversation_type IS 'Type of conversation: general, onboarding, etc.';

-- Migration: Add onboarding tracking to users table
-- This field tracks when a user completed the onboarding flow
-- NULL means onboarding is not yet completed

ALTER TABLE public.users
ADD COLUMN IF NOT EXISTS onboarding_completed_at TIMESTAMPTZ DEFAULT NULL;

-- Create partial index for efficient lookup of users who haven't completed onboarding
CREATE INDEX IF NOT EXISTS idx_users_onboarding_incomplete
ON public.users(id)
WHERE onboarding_completed_at IS NULL;

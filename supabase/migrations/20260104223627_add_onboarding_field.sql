-- Add onboarding tracking field to users table
ALTER TABLE public.users
ADD COLUMN IF NOT EXISTS onboarding_completed_at TIMESTAMPTZ DEFAULT NULL;

-- Index for finding users who haven't completed onboarding
CREATE INDEX IF NOT EXISTS idx_users_onboarding_incomplete
ON public.users(id)
WHERE onboarding_completed_at IS NULL;

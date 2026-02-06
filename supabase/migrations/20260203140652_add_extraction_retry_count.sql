-- ============================================
-- Migration: Add Extraction Retry Count to Data Sources
-- Created: 2026-02-03
-- Description: Adds extraction_retry_count column to track retry attempts
--              for failed extractions, enabling automatic retry with backoff.
-- ============================================

-- Add extraction_retry_count column to data_sources table
ALTER TABLE public.data_sources
    ADD COLUMN IF NOT EXISTS extraction_retry_count INTEGER NOT NULL DEFAULT 0;

-- ============================================
-- Indexes
-- ============================================

-- Index for finding sources eligible for retry (error status with low retry count)
CREATE INDEX IF NOT EXISTS idx_data_sources_extraction_retry
    ON public.data_sources(extraction_status, extraction_retry_count)
    WHERE extraction_status = 'error';

-- ============================================
-- Comments
-- ============================================

COMMENT ON COLUMN public.data_sources.extraction_retry_count IS
    'Number of retry attempts for failed extractions. Used for backoff and max retry limits.';

-- ============================================
-- Verification
-- ============================================
-- To verify the column was added:
-- SELECT column_name, data_type, column_default
-- FROM information_schema.columns
-- WHERE table_name = 'data_sources' AND column_name = 'extraction_retry_count';

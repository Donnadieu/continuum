-- ============================================
-- Migration: Add Extraction Status to Data Sources
-- Created: 2026-01-11
-- Description: Adds extraction tracking columns to data_sources table
--              to track entity extraction status separately from sync status.
-- ============================================

-- Add extraction status columns to data_sources table
ALTER TABLE public.data_sources
    ADD COLUMN IF NOT EXISTS extraction_status VARCHAR(20) DEFAULT 'pending' NOT NULL,
    ADD COLUMN IF NOT EXISTS last_extraction_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS extraction_error VARCHAR(1000),
    ADD COLUMN IF NOT EXISTS items_extracted INTEGER DEFAULT 0;

-- ============================================
-- Indexes
-- ============================================

-- Index on extraction_status for finding sources that need extraction
CREATE INDEX IF NOT EXISTS idx_data_sources_extraction_status
    ON public.data_sources(extraction_status);

-- Index for finding sources with extraction errors
CREATE INDEX IF NOT EXISTS idx_data_sources_extraction_errors
    ON public.data_sources(extraction_status)
    WHERE extraction_status = 'error';

-- ============================================
-- Comments
-- ============================================

COMMENT ON COLUMN public.data_sources.extraction_status IS
    'Status of entity extraction: pending, extracting, completed, error';
COMMENT ON COLUMN public.data_sources.last_extraction_at IS
    'Timestamp of last successful extraction';
COMMENT ON COLUMN public.data_sources.extraction_error IS
    'Error message if extraction failed';
COMMENT ON COLUMN public.data_sources.items_extracted IS
    'Count of entities extracted in last extraction run';

-- ============================================
-- Verification
-- ============================================
-- To verify the columns were added:
-- SELECT column_name, data_type, column_default
-- FROM information_schema.columns
-- WHERE table_name = 'data_sources' AND column_name LIKE 'extraction%';

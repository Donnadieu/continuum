-- ============================================
-- Migration: Add Extraction Task ID to Data Sources
-- Created: 2026-01-21
-- Description: Adds extraction_task_id column to track background extraction tasks
--              for recovery after server restart.
-- ============================================

-- Add extraction_task_id column to data_sources table
ALTER TABLE public.data_sources
    ADD COLUMN IF NOT EXISTS extraction_task_id VARCHAR(100);

-- ============================================
-- Indexes
-- ============================================

-- Index on extraction_task_id for finding orphaned tasks on startup
CREATE INDEX IF NOT EXISTS idx_data_sources_extraction_task_id
    ON public.data_sources(extraction_task_id)
    WHERE extraction_task_id IS NOT NULL;

-- ============================================
-- Comments
-- ============================================

COMMENT ON COLUMN public.data_sources.extraction_task_id IS
    'Asyncio task name for background extraction. Used to detect orphaned tasks on server restart.';

-- ============================================
-- Verification
-- ============================================
-- To verify the column was added:
-- SELECT column_name, data_type, column_default
-- FROM information_schema.columns
-- WHERE table_name = 'data_sources' AND column_name = 'extraction_task_id';

-- ============================================
-- Migration: PostgreSQL Extensions and Functions
-- Created: 2026-01-01 (Foundational migration)
-- Description: Enables required PostgreSQL extensions and creates
--              common utility functions for the Continuum database.
-- ============================================

-- Enable UUID generation extension
-- Provides uuid_generate_v4() function for generating UUIDs
-- Note: gen_random_uuid() from pgcrypto is also available in modern PostgreSQL
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enable pgvector extension for semantic search
-- Provides vector type and similarity search operators
CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================
-- Common Functions
-- ============================================

-- Function to automatically update the updated_at timestamp
-- Used by triggers on all tables with updated_at column
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- Verification
-- ============================================
-- To verify extensions are installed:
-- SELECT * FROM pg_extension WHERE extname IN ('uuid-ossp', 'vector');
--
-- To verify function exists:
-- SELECT proname FROM pg_proc WHERE proname = 'update_updated_at';

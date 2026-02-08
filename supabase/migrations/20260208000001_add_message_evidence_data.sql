-- Add evidence_data JSONB column to messages table
-- Stores the full evidence payload for assistant messages so it can be
-- returned when loading conversations (previously constructed on-the-fly
-- during streaming and never persisted).
ALTER TABLE messages ADD COLUMN evidence_data JSONB;

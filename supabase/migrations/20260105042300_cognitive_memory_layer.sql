-- ============================================
-- Continuum Cognitive Memory Layer Migration
-- ============================================
-- Adds tables for the cognitive memory architecture:
-- - Preferences and Core Values
-- - Semantic Knowledge and Domains
-- - Decisions and Patterns
-- - Reasoning Patterns and Communication Profiles
-- - Autobiographical Narratives and Chapters
-- ============================================

-- ============================================
-- PREFERENCES TABLE
-- ============================================
-- User preferences - likes, dislikes, habits

CREATE TABLE IF NOT EXISTS public.preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    preference_type TEXT NOT NULL, -- 'like', 'dislike', 'value', 'habit', 'aversion'
    category TEXT NOT NULL, -- 'food', 'communication', 'work', 'leisure', 'relationships'
    subject TEXT NOT NULL,
    description TEXT NOT NULL,
    strength TEXT NOT NULL DEFAULT 'moderate', -- 'strong', 'moderate', 'mild'
    confidence FLOAT NOT NULL DEFAULT 0.5,
    source_type TEXT NOT NULL DEFAULT 'inferred', -- 'stated', 'inferred', 'observed'
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    last_accessed_at TIMESTAMPTZ,
    access_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_preferences_user ON public.preferences(user_id);
CREATE INDEX IF NOT EXISTS idx_preferences_category ON public.preferences(user_id, category);
CREATE INDEX IF NOT EXISTS idx_preferences_type ON public.preferences(user_id, preference_type);

-- ============================================
-- CORE VALUES TABLE
-- ============================================
-- User's core values and priorities

CREATE TABLE IF NOT EXISTS public.core_values (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    value_name TEXT NOT NULL,
    description TEXT NOT NULL,
    priority_rank INTEGER NOT NULL,
    confidence FLOAT NOT NULL DEFAULT 0.5,
    source_type TEXT NOT NULL DEFAULT 'inferred', -- 'stated', 'inferred', 'observed'
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    supporting_evidence_ids UUID[],
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_core_values_user ON public.core_values(user_id);
CREATE INDEX IF NOT EXISTS idx_core_values_priority ON public.core_values(user_id, priority_rank);

-- ============================================
-- SEMANTIC KNOWLEDGE TABLE
-- ============================================
-- Facts and knowledge the user possesses

CREATE TABLE IF NOT EXISTS public.semantic_knowledge (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    domain TEXT NOT NULL, -- 'technology', 'finance', 'cooking', etc.
    topic TEXT NOT NULL,
    fact TEXT NOT NULL,
    fact_type TEXT NOT NULL, -- 'definition', 'relationship', 'procedure', 'rule'
    confidence FLOAT NOT NULL DEFAULT 1.0,
    source_type TEXT NOT NULL, -- 'learned', 'inferred', 'stated', 'extracted'
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    related_knowledge_ids UUID[],
    last_accessed_at TIMESTAMPTZ,
    access_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_semantic_knowledge_user ON public.semantic_knowledge(user_id);
CREATE INDEX IF NOT EXISTS idx_semantic_knowledge_domain ON public.semantic_knowledge(user_id, domain);
CREATE INDEX IF NOT EXISTS idx_semantic_knowledge_topic ON public.semantic_knowledge(user_id, topic);

-- ============================================
-- KNOWLEDGE DOMAINS TABLE
-- ============================================
-- Aggregated view of user expertise in a domain

CREATE TABLE IF NOT EXISTS public.knowledge_domains (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    domain_name TEXT NOT NULL,
    description TEXT,
    expertise_level TEXT NOT NULL DEFAULT 'novice', -- 'novice', 'familiar', 'proficient', 'expert'
    knowledge_count INTEGER NOT NULL DEFAULT 0,
    first_learned TIMESTAMPTZ,
    last_updated TIMESTAMPTZ,
    confidence FLOAT NOT NULL DEFAULT 1.0,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,

    UNIQUE(user_id, domain_name)
);

CREATE INDEX IF NOT EXISTS idx_knowledge_domains_user ON public.knowledge_domains(user_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_domains_name ON public.knowledge_domains(domain_name);

-- ============================================
-- DECISIONS TABLE
-- ============================================
-- Records of user decisions with context and reasoning

CREATE TABLE IF NOT EXISTS public.decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    decision_date TIMESTAMPTZ NOT NULL,
    domain TEXT NOT NULL, -- 'career', 'financial', 'personal', 'health', 'relationships'
    summary TEXT NOT NULL,
    context TEXT NOT NULL,
    decision_made TEXT NOT NULL,
    alternatives_considered JSONB NOT NULL DEFAULT '{}'::jsonb,
    reasoning TEXT NOT NULL,
    outcome TEXT,
    outcome_evaluation TEXT, -- 'positive', 'negative', 'neutral', 'mixed'
    lessons_learned TEXT,
    significance TEXT NOT NULL, -- 'major', 'moderate', 'minor'
    confidence FLOAT NOT NULL DEFAULT 1.0,
    source_type TEXT NOT NULL, -- 'user_input', 'extracted', 'inferred'
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_decisions_user ON public.decisions(user_id);
CREATE INDEX IF NOT EXISTS idx_decisions_domain ON public.decisions(user_id, domain);
CREATE INDEX IF NOT EXISTS idx_decisions_date ON public.decisions(decision_date);
CREATE INDEX IF NOT EXISTS idx_decisions_significance ON public.decisions(user_id, significance);

-- ============================================
-- DECISION PATTERNS TABLE
-- ============================================
-- Patterns identified across multiple decisions

CREATE TABLE IF NOT EXISTS public.decision_patterns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    domain TEXT NOT NULL, -- 'career', 'financial', 'personal', 'health', 'relationships'
    pattern_name TEXT NOT NULL,
    pattern_description TEXT NOT NULL,
    supporting_decision_ids UUID[] NOT NULL,
    confidence FLOAT NOT NULL DEFAULT 0.5,
    first_observed TIMESTAMPTZ NOT NULL,
    last_observed TIMESTAMPTZ NOT NULL,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_decision_patterns_user ON public.decision_patterns(user_id);
CREATE INDEX IF NOT EXISTS idx_decision_patterns_domain ON public.decision_patterns(user_id, domain);

-- ============================================
-- REASONING PATTERNS TABLE
-- ============================================
-- Patterns in how user thinks and solves problems

CREATE TABLE IF NOT EXISTS public.reasoning_patterns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    pattern_type TEXT NOT NULL, -- 'argumentation', 'problem_solving', 'risk_assessment'
    pattern_name TEXT NOT NULL,
    description TEXT NOT NULL,
    examples TEXT[] NOT NULL DEFAULT '{}',
    counter_examples TEXT[] NOT NULL DEFAULT '{}',
    confidence FLOAT NOT NULL DEFAULT 0.5,
    source_type TEXT NOT NULL, -- 'observed', 'stated', 'inferred'
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    first_observed TIMESTAMPTZ NOT NULL,
    last_observed TIMESTAMPTZ NOT NULL,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_reasoning_patterns_user ON public.reasoning_patterns(user_id);
CREATE INDEX IF NOT EXISTS idx_reasoning_patterns_type ON public.reasoning_patterns(user_id, pattern_type);

-- ============================================
-- COMMUNICATION PROFILES TABLE
-- ============================================
-- User's communication style and preferences

CREATE TABLE IF NOT EXISTS public.communication_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE UNIQUE,
    formality_level TEXT NOT NULL, -- 'formal', 'casual', 'adaptive'
    directness TEXT NOT NULL, -- 'direct', 'diplomatic', 'balanced'
    detail_preference TEXT NOT NULL, -- 'high_detail', 'summary', 'context_dependent'
    tone TEXT[] NOT NULL DEFAULT '{}', -- 'warm', 'professional', 'analytical', etc.
    vocabulary_level TEXT NOT NULL, -- 'simple', 'moderate', 'advanced', 'technical'
    preferred_channels TEXT[] NOT NULL DEFAULT '{}', -- 'email', 'chat', 'call', etc.
    response_speed TEXT NOT NULL, -- 'quick', 'thoughtful', 'varies'
    confidence FLOAT NOT NULL DEFAULT 0.5,
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_communication_profiles_user ON public.communication_profiles(user_id);

-- ============================================
-- AUTOBIOGRAPHICAL NARRATIVES TABLE
-- ============================================
-- Synthesized identity narrative from all memory layers

CREATE TABLE IF NOT EXISTS public.autobiographical_narratives (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    version INTEGER NOT NULL DEFAULT 1,
    identity_summary TEXT NOT NULL,
    life_chapters JSONB NOT NULL DEFAULT '{}'::jsonb,
    key_relationships JSONB NOT NULL DEFAULT '{}'::jsonb,
    core_values_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    defining_experiences JSONB NOT NULL DEFAULT '{}'::jsonb,
    current_focus TEXT,
    aspirations TEXT,
    challenges TEXT,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    generated_at TIMESTAMPTZ NOT NULL,
    source_data_cutoff TIMESTAMPTZ NOT NULL,
    confidence FLOAT NOT NULL DEFAULT 0.0,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_autobiographical_narratives_user ON public.autobiographical_narratives(user_id);
CREATE INDEX IF NOT EXISTS idx_autobiographical_narratives_current ON public.autobiographical_narratives(user_id, is_current);
CREATE INDEX IF NOT EXISTS idx_autobiographical_narratives_version ON public.autobiographical_narratives(user_id, version);

-- ============================================
-- NARRATIVE CHAPTERS TABLE
-- ============================================
-- Individual life chapter within a narrative

CREATE TABLE IF NOT EXISTS public.narrative_chapters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    narrative_id UUID NOT NULL REFERENCES public.autobiographical_narratives(id) ON DELETE CASCADE,
    -- Note: user_id removed - access via narrative.user_id to avoid redundancy
    chapter_name TEXT NOT NULL,
    time_period TEXT NOT NULL,
    start_date TIMESTAMPTZ NOT NULL,
    end_date TIMESTAMPTZ,
    summary TEXT NOT NULL,
    key_event_ids UUID[],
    key_person_ids UUID[],
    themes TEXT[],
    lessons TEXT,
    order_index INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_narrative_chapters_narrative ON public.narrative_chapters(narrative_id);
CREATE INDEX IF NOT EXISTS idx_narrative_chapters_order ON public.narrative_chapters(narrative_id, order_index);

-- ============================================
-- ROW LEVEL SECURITY (RLS)
-- ============================================
-- Enable RLS on all new tables

ALTER TABLE public.preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.core_values ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.semantic_knowledge ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.knowledge_domains ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.decision_patterns ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reasoning_patterns ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.communication_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.autobiographical_narratives ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.narrative_chapters ENABLE ROW LEVEL SECURITY;

-- RLS Policies - user isolation
CREATE POLICY preferences_isolation ON public.preferences
    FOR ALL USING (auth.uid() = user_id);

CREATE POLICY core_values_isolation ON public.core_values
    FOR ALL USING (auth.uid() = user_id);

CREATE POLICY semantic_knowledge_isolation ON public.semantic_knowledge
    FOR ALL USING (auth.uid() = user_id);

CREATE POLICY knowledge_domains_isolation ON public.knowledge_domains
    FOR ALL USING (auth.uid() = user_id);

CREATE POLICY decisions_isolation ON public.decisions
    FOR ALL USING (auth.uid() = user_id);

CREATE POLICY decision_patterns_isolation ON public.decision_patterns
    FOR ALL USING (auth.uid() = user_id);

CREATE POLICY reasoning_patterns_isolation ON public.reasoning_patterns
    FOR ALL USING (auth.uid() = user_id);

CREATE POLICY communication_profiles_isolation ON public.communication_profiles
    FOR ALL USING (auth.uid() = user_id);

CREATE POLICY autobiographical_narratives_isolation ON public.autobiographical_narratives
    FOR ALL USING (auth.uid() = user_id);

-- RLS for narrative_chapters uses join to parent narrative for user isolation
CREATE POLICY narrative_chapters_isolation ON public.narrative_chapters
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.autobiographical_narratives an
            WHERE an.id = narrative_id AND an.user_id = auth.uid()
        )
    );

-- ============================================
-- UPDATED_AT TRIGGERS
-- ============================================
-- Apply updated_at trigger to all new tables

CREATE TRIGGER update_preferences_updated_at
    BEFORE UPDATE ON public.preferences
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_core_values_updated_at
    BEFORE UPDATE ON public.core_values
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_semantic_knowledge_updated_at
    BEFORE UPDATE ON public.semantic_knowledge
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_knowledge_domains_updated_at
    BEFORE UPDATE ON public.knowledge_domains
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_decisions_updated_at
    BEFORE UPDATE ON public.decisions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_decision_patterns_updated_at
    BEFORE UPDATE ON public.decision_patterns
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_reasoning_patterns_updated_at
    BEFORE UPDATE ON public.reasoning_patterns
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_communication_profiles_updated_at
    BEFORE UPDATE ON public.communication_profiles
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_autobiographical_narratives_updated_at
    BEFORE UPDATE ON public.autobiographical_narratives
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_narrative_chapters_updated_at
    BEFORE UPDATE ON public.narrative_chapters
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- ============================================
-- GRANTS
-- ============================================
-- Grant permissions on new tables

GRANT ALL ON public.preferences TO authenticated;
GRANT ALL ON public.core_values TO authenticated;
GRANT ALL ON public.semantic_knowledge TO authenticated;
GRANT ALL ON public.knowledge_domains TO authenticated;
GRANT ALL ON public.decisions TO authenticated;
GRANT ALL ON public.decision_patterns TO authenticated;
GRANT ALL ON public.reasoning_patterns TO authenticated;
GRANT ALL ON public.communication_profiles TO authenticated;
GRANT ALL ON public.autobiographical_narratives TO authenticated;
GRANT ALL ON public.narrative_chapters TO authenticated;

# Supabase Migrations

This directory contains SQL migration scripts for the Continuum database schema.

## Naming Convention

Migrations use timestamp-based naming for proper ordering:

```
{YYYYMMDDHHMMSS}_{description}.sql
```

For example:
- `20260104223627_add_onboarding_field.sql`
- `20260105042300_cognitive_memory_layer.sql`

This ensures migrations always run in the correct order regardless of when they were added to the repository.

## Running Migrations

### Using Supabase CLI (Recommended)

If you have the Supabase CLI installed:

```bash
# Apply all pending migrations
supabase db push

# Reset and reapply all migrations (WARNING: destroys data)
supabase db reset
```

### Using Supabase Dashboard

1. Go to your Supabase project dashboard
2. Navigate to **SQL Editor**
3. Copy and paste the migration file contents
4. Execute the SQL in order (oldest first)

### Local Development with Docker

```bash
# Start local Supabase
supabase start

# Apply migrations
supabase db push

# Check migration status
supabase db status
```

## Migration Files

### 001_initial_schema.sql (Referenced but external)

Creates the foundational schema (run via Supabase dashboard setup):

**Tables:**
- `users` - User accounts (synced with Supabase Auth)
- `entities` - People, places, organizations, concepts
- `relationships` - Connections between entities
- `evidence_links` - Evidence backing entity claims
- `data_sources` - Connected integrations (Gmail, Calendar, etc.)
- `raw_artifacts` - Original source documents
- `embeddings` - Vector embeddings for semantic search
- `conversations` - Chat history
- `messages` - Individual chat messages

**Features:**
- pgvector extension for vector similarity search
- Row Level Security (RLS) policies for user data isolation
- Indexes for performance optimization
- Foreign key constraints
- Timestamp tracking with `created_at` and `updated_at`

### 20260104223627_add_onboarding_field.sql

Adds onboarding tracking to the users table:

- `onboarding_completed_at` - Timestamp when user completed onboarding
- Index for finding users who haven't completed onboarding

### 20260105042300_cognitive_memory_layer.sql

Adds the cognitive memory architecture tables:

**Tables:**
- `preferences` - User likes, dislikes, habits, aversions
- `core_values` - User's core values and priorities
- `semantic_knowledge` - Facts and knowledge the user possesses
- `knowledge_domains` - Aggregated expertise levels by domain
- `decisions` - User decisions with context and reasoning
- `decision_patterns` - Patterns identified across decisions
- `reasoning_patterns` - How the user thinks and solves problems
- `communication_profiles` - User communication style preferences
- `autobiographical_narratives` - Synthesized identity narratives
- `narrative_chapters` - Individual life chapters

## Row Level Security (RLS)

All tables implement Row Level Security to ensure users can only access their own data.

### How RLS Works

```sql
-- Example: Users can only see their own entities
CREATE POLICY "Users can only see their own data"
ON entities FOR ALL
USING (user_id = auth.uid());
```

The `auth.uid()` function returns the current authenticated user's ID from the Supabase Auth JWT token.

### Policy Pattern

Every user-scoped table follows this pattern:

1. **Enable RLS**: `ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;`
2. **Create Policy**: Policy that checks `user_id = auth.uid()`
3. **Grant Access**: `GRANT ALL ON {table} TO authenticated;`

### Testing RLS

To verify RLS is working:

```sql
-- Check policies on a table
SELECT * FROM pg_policies WHERE tablename = 'entities';

-- Verify auth.uid() returns expected value
SELECT auth.uid();
```

## Adding New Migrations

### 1. Generate Migration File

```bash
# Generate timestamp
TIMESTAMP=$(date -u +"%Y%m%d%H%M%S")
FILENAME="${TIMESTAMP}_your_feature_name.sql"

# Create the file
touch "supabase/migrations/${FILENAME}"
```

### 2. Write Migration SQL

```sql
-- ============================================
-- Migration: {description}
-- ============================================

-- Create new table
CREATE TABLE IF NOT EXISTS public.your_table (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    -- your columns here
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

-- Add indexes
CREATE INDEX IF NOT EXISTS idx_your_table_user ON public.your_table(user_id);

-- Enable RLS
ALTER TABLE public.your_table ENABLE ROW LEVEL SECURITY;

-- Create RLS policy
CREATE POLICY your_table_isolation ON public.your_table
    FOR ALL USING (auth.uid() = user_id);

-- Add updated_at trigger
CREATE TRIGGER update_your_table_updated_at
    BEFORE UPDATE ON public.your_table
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- Grant permissions
GRANT ALL ON public.your_table TO authenticated;
```

### 3. Test Locally

```bash
supabase db reset  # Reset local database
supabase db push   # Apply all migrations
```

### 4. Update This README

Add a description of your migration to the "Migration Files" section above.

## Best Practices

### Do

- **Use IF NOT EXISTS** - Makes migrations idempotent
- **Add indexes** - For columns used in WHERE, JOIN, ORDER BY
- **Enable RLS** - All user data tables must have RLS enabled
- **Use CASCADE** - For foreign keys to handle deletions properly
- **Document changes** - Add comments explaining complex logic
- **Use transactions** - Wrap multiple DDL statements in BEGIN/COMMIT

### Don't

- **Drop columns/tables** without careful data migration planning
- **Modify existing columns** without a migration path
- **Disable RLS** on tables with user data
- **Use SELECT * in policies** - Be explicit about columns

## Troubleshooting

### Migration Failed

If a migration fails:

1. Check the error message in Supabase logs
2. Fix the SQL syntax or logic error
3. If local, reset and retry:
   ```bash
   supabase db reset
   supabase db push
   ```

### RLS Blocking Queries

If queries are unexpectedly blocked:

1. Verify RLS policies exist:
   ```sql
   SELECT * FROM pg_policies WHERE tablename = 'your_table';
   ```

2. Check auth context:
   ```sql
   SELECT auth.uid();
   ```

3. Ensure the JWT contains the correct user ID

### Missing Triggers

If `updated_at` isn't updating:

1. Check trigger exists:
   ```sql
   SELECT * FROM pg_trigger WHERE tgname LIKE 'update_%_updated_at';
   ```

2. Verify trigger function exists:
   ```sql
   SELECT proname FROM pg_proc WHERE proname = 'update_updated_at';
   ```

### Performance Issues

If queries are slow:

1. Check indexes:
   ```sql
   SELECT * FROM pg_indexes WHERE tablename = 'your_table';
   ```

2. Analyze query plans:
   ```sql
   EXPLAIN ANALYZE SELECT ... FROM your_table WHERE ...;
   ```

3. Check RLS policy complexity - simple policies perform better

## Resources

- [Supabase Database Documentation](https://supabase.com/docs/guides/database)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [pgvector Documentation](https://github.com/pgvector/pgvector)
- [Row Level Security Guide](https://supabase.com/docs/guides/auth/row-level-security)
- [Supabase CLI Reference](https://supabase.com/docs/reference/cli)

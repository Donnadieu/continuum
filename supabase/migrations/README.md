# Supabase Migrations

This directory contains SQL migration scripts for the Continuum database schema.

## Running Migrations

### Using Supabase CLI

If you have the Supabase CLI installed:

```bash
supabase db push
```

### Using Supabase Dashboard

1. Go to your Supabase project dashboard
2. Navigate to **SQL Editor**
3. Copy and paste the migration file contents
4. Execute the SQL

### Migration Order

Migrations should be run in numerical order:

1. `001_initial_schema.sql` - Initial database schema with tables, indexes, and RLS policies

## Migration Files

### 001_initial_schema.sql

Creates the foundational schema:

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

**RLS Policies:**
All tables include policies to ensure users can only access their own data:
- `SELECT` - Users can read their own records
- `INSERT` - Users can create records for themselves
- `UPDATE` - Users can modify their own records
- `DELETE` - Users can delete their own records

## Adding New Migrations

When adding a new migration:

1. Create a new file with the next sequential number:
   ```
   002_add_feature_name.sql
   ```

2. Include both UP and DOWN migrations:
   ```sql
   -- Up Migration
   ALTER TABLE entities ADD COLUMN new_field TEXT;

   -- Down Migration (commented, for reference)
   -- ALTER TABLE entities DROP COLUMN new_field;
   ```

3. Test locally first:
   ```bash
   supabase db reset  # Reset local database
   supabase db push   # Apply all migrations
   ```

4. Update this README with a description of your migration

## Best Practices

- **Always use transactions** - Wrap DDL statements in `BEGIN`/`COMMIT`
- **Add indexes** - For columns used in WHERE, JOIN, ORDER BY
- **Enable RLS** - All user data tables must have RLS enabled
- **Document changes** - Add comments explaining complex logic
- **Test rollbacks** - Ensure migrations can be reversed if needed
- **Preserve data** - Use ALTER instead of DROP when possible

## Troubleshooting

### Migration Failed

If a migration fails:

1. Check the error message in Supabase logs
2. Fix the SQL syntax or logic error
3. Reset and retry:
   ```bash
   supabase db reset
   supabase db push
   ```

### RLS Blocking Queries

If queries are unexpectedly blocked:

1. Verify RLS policies exist for the table:
   ```sql
   SELECT * FROM pg_policies WHERE tablename = 'your_table';
   ```

2. Check policy conditions match your use case
3. Ensure `auth.uid()` returns the correct user ID

### Performance Issues

If queries are slow after migration:

1. Check if indexes were created:
   ```sql
   SELECT * FROM pg_indexes WHERE tablename = 'your_table';
   ```

2. Analyze query plans:
   ```sql
   EXPLAIN ANALYZE SELECT ...;
   ```

3. Add missing indexes or optimize RLS policies

## Resources

- [Supabase Database Documentation](https://supabase.com/docs/guides/database)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [pgvector Documentation](https://github.com/pgvector/pgvector)
- [Row Level Security Guide](https://supabase.com/docs/guides/auth/row-level-security)

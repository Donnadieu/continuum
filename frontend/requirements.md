## Packages
framer-motion | Animations for smooth transitions and layout changes
date-fns | Formatting dates for timeline and metadata
clsx | Conditional class merging (often used with tailwind-merge)
tailwind-merge | Merging tailwind classes effectively

## Notes
- Using Google Fonts: 'Inter' for UI and 'JetBrains Mono' for code/data.
- API endpoints strictly follow the provided routes manifest.
- Chat streaming is simulated via a single response for now based on the route definition, but UI should support typing effects.

## Authentication
Authentication is handled by Supabase Auth using the `@supabase/supabase-js` client library.

### Auth Flow
1. **Supabase JS Client**: The frontend uses the Supabase client to manage authentication state
   - `supabase.auth.signInWithPassword()` for email/password login
   - `supabase.auth.signUp()` for new user registration
   - `supabase.auth.signInWithOAuth()` for Google/GitHub OAuth login
   - `supabase.auth.signOut()` for logout

2. **JWT Tokens**: Supabase issues JWT access tokens upon successful authentication
   - Tokens are automatically managed by the Supabase client
   - Access tokens are refreshed automatically before expiration
   - Session state is persisted in browser storage

3. **Backend Verification**: API requests include the JWT in the Authorization header
   - Backend validates JWTs using the Supabase service key
   - User ID is extracted from the validated token
   - Row Level Security (RLS) policies enforce data isolation

### Key Files
- `src/hooks/use-auth.ts` - React hook wrapping Supabase auth operations
- `src/lib/api.ts` - Supabase client initialization with environment variables
- `src/lib/auth-utils.ts` - Utility functions for auth error handling

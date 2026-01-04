# Continuum - AI-Powered Personal Context Platform

## Overview
Continuum is an AI-powered personal context platform that remembers your relationships, projects, and history. It allows users to connect their email, calendar, and notes to build a personal knowledge graph.

## Project Architecture

### Frontend (React + Vite)
- **Location**: `frontend/`
- **Port**: 5000
- **Framework**: React 18 with TypeScript
- **Routing**: wouter
- **State Management**: TanStack Query (React Query)
- **Styling**: Tailwind CSS with shadcn/ui components
- **Authentication**: Supabase Auth

### Backend (FastAPI)
- **Location**: `backend/`
- **Port**: 8000
- **Framework**: FastAPI with Python 3.11
- **Database**: PostgreSQL with pgvector for embeddings
- **ORM**: SQLAlchemy 2.0 (async)
- **Auth**: Supabase JWT validation

### Key Directories
```
frontend/
  src/
    components/    # React components
    hooks/         # Custom React hooks
    lib/           # Utilities, API client, Supabase client
    pages/         # Page components
    types/         # TypeScript type definitions
backend/
  api/v1/         # API endpoints
  db/models/      # SQLAlchemy models
  core/           # Core utilities
  config.py       # Application settings
  main.py         # FastAPI app entry
migrations/       # SQL migrations
```

## Development

### Running the Frontend
```bash
npm run dev
```
The frontend runs on port 5000 and proxies API requests to the backend on port 8000.

### Running the Backend
```bash
uvicorn backend.main:app --host localhost --port 8000 --reload
```

## Environment Variables Required
- `VITE_SUPABASE_URL` - Supabase project URL (frontend)
- `VITE_SUPABASE_ANON_KEY` - Supabase anonymous key (frontend)
- `SUPABASE_URL` - Supabase project URL (backend)
- `SUPABASE_ANON_KEY` - Supabase anonymous key (backend)
- `SUPABASE_SERVICE_ROLE_KEY` - Supabase service role key (backend)
- `DATABASE_URL` - PostgreSQL connection string
- `OPENAI_API_KEY` - OpenAI API key for AI features

## Recent Changes
- 2026-01-04: Initial Replit setup
  - Configured Vite to run on port 5000 with all hosts allowed
  - Created missing lib files (utils.ts, queryClient.ts, api.ts)
  - Updated CORS configuration for Replit domains

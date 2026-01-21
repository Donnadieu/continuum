# Backend Skill

Python/FastAPI backend development patterns for the Continuum platform.

## Overview

This skill provides guidance for:

- FastAPI route development
- Pydantic schema design
- SQLAlchemy 2.0 async patterns
- Service layer architecture
- pytest testing patterns
- Neo4j graph operations
- Background worker tasks

## Files

- `SKILL.md` - Main skill file with patterns and workflows
- `references/api-routes.md` - FastAPI route patterns
- `references/database.md` - SQLAlchemy models and repositories
- `references/services.md` - Service layer patterns
- `references/testing.md` - pytest patterns and fixtures

## Usage

Invoke this skill when working on any backend task. The skill will guide you to
the appropriate reference documentation based on your task type.

## Tech Stack

- **Framework**: FastAPI with async/await
- **Database**: PostgreSQL via SQLAlchemy 2.0 (async)
- **Validation**: Pydantic v2
- **Storage**: Supabase Storage for JSON files
- **Graph**: Neo4j for knowledge graph
- **Testing**: pytest + pytest-asyncio
- **Package Manager**: uv

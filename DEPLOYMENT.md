# Continuum Deployment Guide

This guide covers deploying Continuum to production using Docker.

## Prerequisites

- Docker 20.10+
- Docker Compose 2.0+
- Domain name (optional, for HTTPS)

## Quick Start (Docker Compose)

### 1. Clone and Configure

```bash
# Clone the repository
git clone <repository-url>
cd continuum

# Copy environment file
cp .env.example .env

# Generate encryption key
python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'

# Edit .env and add your configuration
nano .env
```

### 2. Required Environment Variables

At minimum, you MUST set these in your `.env` file:

```bash
# Security (REQUIRED)
ENCRYPTION_KEY=<generated-from-command-above>

# Database
POSTGRES_PASSWORD=<strong-password>

# Supabase (if using)
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key

# LLM Provider
LLM_PROVIDER=openai  # or ollama
OPENAI_API_KEY=sk-your-key  # if using openai
```

### 3. Build and Run

```bash
# Build the application
docker-compose build

# Start all services
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f
```

### 4. Access the Application

- Frontend: http://localhost
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## Architecture

The Docker setup includes:

1. **PostgreSQL with pgvector** - Database for storing entities, facts, and embeddings
2. **Backend (FastAPI)** - Python API running on port 8000
3. **Frontend (Nginx)** - React SPA served via Nginx on port 80

## Health Checks

All services have health checks configured:

```bash
# Check health status
docker-compose ps

# Should show "healthy" for all services
```

## Database Migrations

Run migrations after first deployment:

```bash
# Access backend container
docker-compose exec backend bash

# Run migrations
alembic upgrade head
```

## Production Considerations

### Security

1. **Change default passwords** in `.env`:
   - `POSTGRES_PASSWORD`
   - `JWT_SECRET`

2. **Generate a strong encryption key**:
   ```bash
   python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
   ```

3. **Use HTTPS** with a reverse proxy (nginx, Caddy, Traefik)

4. **Limit CORS origins** in `.env`:
   ```bash
   CORS_ORIGINS=["https://yourdomain.com"]
   ```

### Environment Variables

Update these for production:

```bash
# Application
APP_ENV=production
DEBUG=false
LOG_LEVEL=INFO

# Frontend
FRONTEND_URL=https://yourdomain.com
```

### HTTPS with Reverse Proxy

Example Caddy configuration:

```caddy
yourdomain.com {
    reverse_proxy localhost:80
}

api.yourdomain.com {
    reverse_proxy localhost:8000
}
```

Example Nginx configuration:

```nginx
server {
    listen 443 ssl http2;
    server_name yourdomain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://localhost:80;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### Scaling

For production scale:

1. **Use external PostgreSQL** (AWS RDS, Supabase, etc.)
2. **Use external storage** (S3, Supabase Storage)
3. **Deploy multiple backend instances** behind a load balancer
4. **Use managed LLM services** (OpenAI, Anthropic)

### Monitoring

Monitor these endpoints:

- Backend health: `http://backend:8000/health`
- Frontend health: `http://frontend/health`
- Database: Check with `pg_isready`

### Backup

Backup PostgreSQL data:

```bash
# Backup
docker-compose exec postgres pg_dump -U continuum continuum > backup.sql

# Restore
docker-compose exec -T postgres psql -U continuum continuum < backup.sql
```

## Troubleshooting

### Backend won't start

1. Check logs: `docker-compose logs backend`
2. Verify `ENCRYPTION_KEY` is set correctly
3. Ensure database is healthy: `docker-compose ps postgres`

### Frontend shows errors

1. Check if backend is running: `curl http://localhost:8000/health`
2. Verify `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` in `frontend/.env`
3. Rebuild frontend: `docker-compose up -d --build frontend`

### Database connection fails

1. Check PostgreSQL is running: `docker-compose ps postgres`
2. Verify `DATABASE_URL` in `.env` matches postgres service
3. Check network: `docker-compose exec backend ping postgres`

## Development vs Production

This guide focuses on production deployment. For development:

- Use `docker-compose.claude-sandbox.yml` for development
- Use `npm run dev` and `uvicorn --reload` for live reloading
- See `CLAUDE.md` for development setup

## Additional Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [PostgreSQL with pgvector](https://github.com/pgvector/pgvector)
- [Supabase Documentation](https://supabase.com/docs)

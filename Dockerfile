# ===========================================
# Multi-stage Dockerfile for Continuum
# Production deployment with backend + frontend
# ===========================================

# ===========================================
# Stage 1: Backend Builder
# ===========================================
FROM python:3.11-slim AS backend-builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Copy Python dependencies and readme (required by pyproject.toml)
COPY pyproject.toml README.md ./

# Install uv for fast dependency installation
RUN pip install --no-cache-dir uv

# Install dependencies
RUN uv pip install --system --no-cache .

# ===========================================
# Stage 2: Frontend Builder
# ===========================================
FROM node:20-alpine AS frontend-builder

WORKDIR /build

# Copy package files
COPY package.json package-lock.json* ./

# Install all dependencies (including devDependencies for build)
RUN npm ci && npm cache clean --force

# Copy frontend source (index.html is inside frontend/)
COPY frontend/ ./frontend/
COPY vite.config.ts ./
COPY tsconfig.json ./
COPY tailwind.config.ts ./
COPY postcss.config.js ./
COPY components.json ./

# Build frontend
RUN npm run build

# ===========================================
# Stage 3: Production Runtime
# ===========================================
FROM python:3.11-slim

# Install runtime dependencies
RUN apt-get update && apt-get install -y \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -s /bin/bash continuum

# Set working directory
WORKDIR /app

# Copy Python dependencies from builder
COPY --from=backend-builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=backend-builder /usr/local/bin /usr/local/bin

# Copy backend application
COPY backend/ ./backend/
COPY pyproject.toml ./

# Copy frontend build (vite outputs to dist/public)
COPY --from=frontend-builder /build/dist/public ./static

# Copy environment example (for reference)
COPY .env.example ./

# Change ownership to non-root user
RUN chown -R continuum:continuum /app

# Switch to non-root user
USER continuum

# Expose port (80 for Autoscale deployments)
EXPOSE 80

# Set default port (can be overridden by PORT env var)
ENV PORT=80

# Health check - uses PORT env var
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1

# Run application - shell form to allow PORT substitution
CMD uvicorn backend.main:app --host 0.0.0.0 --port ${PORT}

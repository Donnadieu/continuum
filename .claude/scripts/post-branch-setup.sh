#!/bin/bash

# Setup Development Environment
# This script should be run from the project root.

set -e  # Exit on error

echo "🔧 Setting up development environment..."

# Get the directory where the script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"

cd "$PROJECT_ROOT"

echo "📁 Project root: $PROJECT_ROOT"

# 1. Copy .env file
echo ""
echo "📋 Step 1: Copying .env file..."
if [ -f "../app/Backend/.env" ]; then
    cp ../app/Backend/.env ./Backend/.env
    echo "✅ .env file copied successfully"
else
    echo "⚠️  Warning: ../app/Backend/.env not found, skipping..."
fi

# 2. Install all dependencies (Backend + Frontend)
echo ""
echo "📦 Step 2: Installing all dependencies (Backend + Frontend)..."
npm run install:all

# 3. Install root dependencies
echo ""
echo "📦 Step 3: Installing root dependencies..."
npm install

echo ""
echo "✅ Setup complete!"


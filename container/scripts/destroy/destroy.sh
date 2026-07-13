#!/bin/bash

set -e

cd "$(dirname "$0")"

echo "======================================"
echo "Destroying Langfuse stack..."
echo "======================================"

docker compose --env-file .env -f docker-compose-langfuse.yml down -v --remove-orphans || true

echo
echo "======================================"
echo "Destroying Redis stack..."
echo "======================================"

docker compose --env-file .env -f docker-compose-redis.yml down -v --remove-orphans || true

echo
echo "======================================"
echo "Removing unused Docker resources..."
echo "======================================"

docker system prune -f

echo
echo "======================================"
echo "All stacks have been destroyed."
echo "======================================"
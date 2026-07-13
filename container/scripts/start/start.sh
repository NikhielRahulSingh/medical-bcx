#!/bin/bash

set -e

cd "$(dirname "$0")"

echo "Starting Redis..."
docker compose \
  --env-file .env \
  -f docker-compose-redis.yml \
  up -d

echo "Starting Langfuse..."
docker compose \
  --env-file .env \
  -f docker-compose-langfuse.yml \
  up -d

echo ""
echo "Containers started successfully."
echo ""
docker ps
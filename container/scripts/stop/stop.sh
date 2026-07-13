#!/bin/bash

set -e

cd "$(dirname "$0")"

docker compose --env-file .env -f docker-compose-langfuse.yml down
docker compose --env-file .env -f docker-compose-redis.yml down

echo "All containers stopped."
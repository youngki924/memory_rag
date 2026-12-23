#!/usr/bin/env sh
set -eu

CONTAINER_NAME="${POSTGRES_CONTAINER_NAME:-memory-rag-postgres}"
POSTGRES_IMAGE="${POSTGRES_IMAGE:-pgvector/pgvector:pg16}"
POSTGRES_DB="${POSTGRES_DB:-memory_rag}"
POSTGRES_USER="${POSTGRES_USER:-memory_rag}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-memory_rag_dev}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"

if ! command -v docker >/dev/null 2>&1; then
    echo "Docker is required. Install/start Docker Desktop or Docker Engine and try again." >&2
    exit 1
fi

if docker container inspect "$CONTAINER_NAME" >/dev/null 2>&1; then
    RUNNING="$(docker container inspect --format '{{.State.Running}}' "$CONTAINER_NAME")"
    if [ "$RUNNING" != "true" ]; then
        docker start "$CONTAINER_NAME"
    else
        echo "Container '$CONTAINER_NAME' is already running."
    fi
else
    docker run --detach \
        --name "$CONTAINER_NAME" \
        --publish "${POSTGRES_PORT}:5432" \
        --env "POSTGRES_DB=${POSTGRES_DB}" \
        --env "POSTGRES_USER=${POSTGRES_USER}" \
        --env "POSTGRES_PASSWORD=${POSTGRES_PASSWORD}" \
        --volume "${CONTAINER_NAME}-data:/var/lib/postgresql/data" \
        --volume "$(CDPATH= cd -- "$(dirname -- "$0")/init" && pwd):/docker-entrypoint-initdb.d:ro" \
        "$POSTGRES_IMAGE"
fi

printf '\nPostgreSQL connection: postgresql://%s:<password>@localhost:%s/%s\n' \
    "$POSTGRES_USER" "$POSTGRES_PORT" "$POSTGRES_DB"
printf 'pgvector is enabled on first initialization by bin/init/01-enable-vector.sql.\n'

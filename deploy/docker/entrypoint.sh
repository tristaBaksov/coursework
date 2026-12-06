#!/bin/sh
set -e
python -m app.db.migrate
if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
    python -m app.seed --if-empty
fi
exec "$@"

#!/bin/sh
# Apply migrations, optionally load demo data, then hand over to the CMD.
set -e
python manage.py migrate --noinput
if [ "${SEED_DEMO:-false}" = "true" ]; then
  # --if-empty never touches a database that already has users.
  python manage.py seed_demo --if-empty
fi
exec "$@"

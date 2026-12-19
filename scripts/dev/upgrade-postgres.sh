#!/usr/bin/env bash
#
# Move the local developer database (infra/docker-compose.yml) from PostgreSQL
# 16 to PostgreSQL 17, keeping the data.
#
#   ./scripts/dev/upgrade-postgres.sh
#
# WHY A SCRIPT: PostgreSQL 17 cannot open a PostgreSQL 16 data directory, so
# pointing the new image at the old volume fails at start. The data has to be
# dumped by the OLD major and restored into a NEW volume.
#
# WHAT IT DOES
#   1. Refuses to run while the stack's postgres container is up (a dump of a
#      live data directory by a second server is not a dump to trust).
#   2. Starts a throwaway pg16 container on the OLD volume and runs
#      pg_dumpall (every database and role) into a file outside the repository.
#   3. Creates the NEW volume and starts a throwaway pg17 container on it.
#   4. Restores, then compares exact row counts of every public table, and the
#      database list, between old and new. Any difference stops the script.
#   5. Removes only its two throwaway containers.
#
# WHAT IT NEVER DOES: delete, overwrite or modify the old volume's contents
# beyond the ordinary start and clean stop of a postgres server, and it refuses
# to continue if the new volume already exists. Nothing it does is destructive;
# the old volume stays until you remove it yourself (printed at the end).
#
# Overrides (environment): OLD_VOLUME, NEW_VOLUME, OLD_IMAGE, DUMP_DIR.
set -euo pipefail

# Git Bash would rewrite `name:/var/lib/...` arguments into Windows paths.
export MSYS_NO_PATHCONV=1

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
COMPOSE_FILE="${REPO_ROOT}/infra/docker-compose.yml"

OLD_VOLUME="${OLD_VOLUME:-vivekium_pgdata}"
NEW_VOLUME="${NEW_VOLUME:-vivekium_pgdata17}"
OLD_IMAGE="${OLD_IMAGE:-pgvector/pgvector:pg16}"
# The new image is whatever the compose file pins, so the two cannot drift.
NEW_IMAGE="$(grep -m1 -E '^\s+image: pgvector/pgvector' "${COMPOSE_FILE}" | sed -E 's/.*image:[[:space:]]*//')"
DUMP_DIR="${DUMP_DIR:-${HOME}/vivekium-pg-upgrade}"
DUMP_FILE="${DUMP_DIR}/pg16-dumpall-$(date +%Y%m%d-%H%M%S).sql"

# The dev stack's own credentials (infra/docker-compose.yml); nothing secret.
PG_USER=pickready
PG_PASSWORD=pickready
PG_DB=pickready

OLD_CT=vivekium-pg-upgrade-old
NEW_CT=vivekium-pg-upgrade-new

die() { echo "upgrade-postgres: $*" >&2; exit 1; }

[[ -n "${NEW_IMAGE}" ]] || die "no pgvector image found in ${COMPOSE_FILE}"
[[ "${NEW_IMAGE}" == *":pg17@sha256:"* ]] || die "the compose image is not a digest-pinned pg17: ${NEW_IMAGE}"
command -v docker >/dev/null || die "docker is not on PATH"
docker info >/dev/null 2>&1 || die "the docker daemon is not reachable"

docker volume inspect "${OLD_VOLUME}" >/dev/null 2>&1 \
  || die "old volume ${OLD_VOLUME} does not exist; nothing to upgrade (a fresh stack starts on ${NEW_VOLUME} by itself)"
if docker volume inspect "${NEW_VOLUME}" >/dev/null 2>&1; then
  die "new volume ${NEW_VOLUME} already exists. Refusing to overwrite it. If it is a failed earlier attempt, inspect it, then remove it yourself with: docker volume rm ${NEW_VOLUME}"
fi
if [[ -n "$(docker ps -q --filter volume="${OLD_VOLUME}")" ]]; then
  die "a running container still uses ${OLD_VOLUME}. Stop it first: docker compose -f infra/docker-compose.yml down"
fi

cleanup() {
  docker rm -f "${OLD_CT}" "${NEW_CT}" >/dev/null 2>&1 || true
}
trap cleanup EXIT
cleanup

wait_ready() {
  local ct="$1" i
  for i in $(seq 1 60); do
    # The official entrypoint restarts the server once after initdb, so a
    # single pg_isready success can precede that restart; ask for a real query.
    if docker exec "${ct}" psql -U "${PG_USER}" -d postgres -Atc 'select 1' >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  docker logs --tail 30 "${ct}" >&2 || true
  die "${ct} did not become ready"
}

# Exact row count of every public base table, one "table|count" line each.
table_counts() {
  docker exec "$1" psql -U "${PG_USER}" -d "${PG_DB}" -Atc \
    "select table_name || '|' || (xpath('/row/c/text()', query_to_xml(format('select count(*) as c from %I.%I', table_schema, table_name), false, true, '')))[1]::text
       from information_schema.tables
      where table_schema = 'public' and table_type = 'BASE TABLE'
      order by 1"
}

databases() {
  docker exec "$1" psql -U "${PG_USER}" -d postgres -Atc \
    "select datname from pg_database where not datistemplate order by 1"
}

mkdir -p "${DUMP_DIR}"
umask 077

echo "1/5 starting ${OLD_IMAGE} on ${OLD_VOLUME}"
docker run -d --name "${OLD_CT}" -v "${OLD_VOLUME}:/var/lib/postgresql/data" \
  -e POSTGRES_USER="${PG_USER}" -e POSTGRES_PASSWORD="${PG_PASSWORD}" -e POSTGRES_DB="${PG_DB}" \
  "${OLD_IMAGE}" >/dev/null
wait_ready "${OLD_CT}"

echo "2/5 dumping every database and role to ${DUMP_FILE}"
docker exec "${OLD_CT}" pg_dumpall -U "${PG_USER}" > "${DUMP_FILE}"
[[ -s "${DUMP_FILE}" ]] || die "the dump is empty"
tail -n 5 "${DUMP_FILE}" | grep -q "PostgreSQL database cluster dump complete" \
  || die "the dump does not end with its completion marker; it is truncated"

OLD_COUNTS="$(table_counts "${OLD_CT}")"
OLD_DBS="$(databases "${OLD_CT}")"
[[ -n "${OLD_COUNTS}" ]] || die "the old database has no public tables, so there is nothing to verify against; check ${OLD_VOLUME} is the right volume"

echo "3/5 creating ${NEW_VOLUME} and starting ${NEW_IMAGE}"
docker volume create \
  --label com.docker.compose.project=vivekium --label com.docker.compose.volume=pgdata17 \
  "${NEW_VOLUME}" >/dev/null
docker run -d --name "${NEW_CT}" -v "${NEW_VOLUME}:/var/lib/postgresql/data" \
  -e POSTGRES_USER="${PG_USER}" -e POSTGRES_PASSWORD="${PG_PASSWORD}" -e POSTGRES_DB="${PG_DB}" \
  "${NEW_IMAGE}" >/dev/null
wait_ready "${NEW_CT}"

echo "4/5 restoring"
# The new server already has the ${PG_USER} role and the ${PG_DB} database, so
# the dump's CREATE ROLE and CREATE DATABASE for them fail with "already
# exists". That is expected; any OTHER error stops the script.
RESTORE_LOG="${DUMP_DIR}/restore-$(date +%Y%m%d-%H%M%S).log"
docker exec -i "${NEW_CT}" psql -U "${PG_USER}" -d postgres < "${DUMP_FILE}" > "${RESTORE_LOG}" 2>&1 || true
UNEXPECTED="$(grep -E 'ERROR' "${RESTORE_LOG}" | grep -v 'already exists' || true)"
if [[ -n "${UNEXPECTED}" ]]; then
  echo "${UNEXPECTED}" >&2
  die "the restore reported errors (full log: ${RESTORE_LOG}). The old volume is untouched; ${NEW_VOLUME} is kept for inspection."
fi

echo "5/5 verifying row counts"
NEW_COUNTS="$(table_counts "${NEW_CT}")"
NEW_DBS="$(databases "${NEW_CT}")"
[[ "${OLD_DBS}" == "${NEW_DBS}" ]] || die "the database lists differ. old: $(echo "${OLD_DBS}" | tr '\n' ' ') new: $(echo "${NEW_DBS}" | tr '\n' ' ')"
if [[ "${OLD_COUNTS}" != "${NEW_COUNTS}" ]]; then
  diff <(echo "${OLD_COUNTS}") <(echo "${NEW_COUNTS}") >&2 || true
  die "row counts differ between old and new (above). The old volume is untouched; ${NEW_VOLUME} is kept for inspection."
fi
echo "${OLD_COUNTS}" | head -n 8 | sed 's/^/  /'
echo "  ... $(echo "${OLD_COUNTS}" | wc -l | tr -d ' ') public tables, all row counts identical"

# A clean stop, so the new volume holds a consistent cluster for the stack.
docker stop -t 30 "${NEW_CT}" >/dev/null

cat <<EOF

Done. Nothing was deleted.

  Old data (PostgreSQL 16):  volume ${OLD_VOLUME}  (untouched)
  New data (PostgreSQL 17):  volume ${NEW_VOLUME}
  Dump:                      ${DUMP_FILE}

Start the stack on the new database:

  docker compose -f infra/docker-compose.yml up -d

Once you have used it for a while and are satisfied, free the space yourself:

  docker volume rm ${OLD_VOLUME}
  rm -r "${DUMP_DIR}"      # the dump holds password hashes; keep it private

EOF

#!/usr/bin/env bash
# Keep the newest KEEP manual cluster snapshots named release-*; delete older
# ones. Nothing else is touched: automated snapshots and other names stay.
# DRY_RUN=1 prints what would go. A deleted snapshot cannot be restored; the
# seven days of point-in-time restore are separate and unaffected.
set -euo pipefail

keep="${KEEP:-10}"
cluster="${CLUSTER:-vivekium}"
[[ "$keep" =~ ^[0-9]+$ ]] && [ "$keep" -ge 3 ] || { echo "KEEP must be a whole number of at least 3" >&2; exit 2; }

# Oldest first. AWS sorts; the shell filter below is a second guard on the name.
names="$(aws rds describe-db-cluster-snapshots --db-cluster-identifier "$cluster" --snapshot-type manual \
  --query "sort_by(DBClusterSnapshots[?starts_with(DBClusterSnapshotIdentifier, 'release-')], &SnapshotCreateTime)[].DBClusterSnapshotIdentifier" \
  --output text | tr '\t' '\n' | grep -E '^release-' || true)"

total="$(printf '%s' "$names" | grep -c . || true)"
excess=$(( total - keep ))
echo "release snapshots: ${total}, keeping the newest ${keep}"
[ "$excess" -gt 0 ] || exit 0

printf '%s\n' "$names" | head -n "$excess" | while read -r name; do
  if [ "${DRY_RUN:-0}" = 1 ]; then
    echo "would delete ${name}"
  else
    aws rds delete-db-cluster-snapshot --db-cluster-snapshot-identifier "$name" >/dev/null
    echo "deleted ${name}"
  fi
done

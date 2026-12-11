#!/bin/bash
# Every day: the database and the photos. Keeps two weeks.
set -u
while true; do
  now=$(date +%F-%H%M)
  if pg_dump -Fc -f "/backups/part" && mv /backups/part "/backups/db-$now.dump" \
    && tar -czf "/backups/media-$now.tgz" -C / media; then
    echo "Backed up $now"
    # Old copies go only once there is a new one.
    find /backups -name "*-*.*" -mtime +14 -delete
  else
    echo "BACKUP FAILED $now" >&2
  fi
  sleep 86400
done

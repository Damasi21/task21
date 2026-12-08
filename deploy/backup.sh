#!/bin/sh
set -eu
umask 077
cd /opt/task21
stamp=$(date -u +%Y%m%dT%H%M%SZ)
destination="/opt/task21/backups/$stamp"
mkdir "$destination"
docker compose -f deploy/compose.yml --env-file deploy/.env exec -T db pg_dump -U task21 -d task21 -Fc > "$destination/database.dump"
tar -czf "$destination/media.tar.gz" -C /opt/task21/shared media
cp deploy/.env "$destination/production.env"
git rev-parse HEAD > "$destination/revision.txt"
sha256sum "$destination/database.dump" "$destination/media.tar.gz" > "$destination/SHA256SUMS"
echo "Task21 backup completed: $destination"

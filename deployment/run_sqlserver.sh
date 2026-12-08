#!/usr/bin/env bash
set -euo pipefail
if [[ -z "${MSSQL_SA_PASSWORD:-}" ]]; then
  echo "Set MSSQL_SA_PASSWORD before running this script." >&2
  exit 1
fi
if docker ps -a --format '{{.Names}}' | grep -qx 'legacy-mssql'; then
  echo "Container legacy-mssql already exists. Inspect it with: docker ps -a" >&2
  exit 1
fi
docker volume create mssql_data >/dev/null
docker run \
  --name legacy-mssql \
  --hostname legacy-mssql \
  --restart unless-stopped \
  -e ACCEPT_EULA=Y \
  -e MSSQL_SA_PASSWORD="$MSSQL_SA_PASSWORD" \
  -p 1433:1433 \
  -v mssql_data:/var/opt/mssql \
  -d mcr.microsoft.com/mssql/server:2022-latest

echo "SQL Server container started. Restrict security-group TCP/1433 to the AI EC2 security group only."
echo "Check logs: docker logs -f legacy-mssql"

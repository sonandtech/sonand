#!/bin/bash
# Papel usado pela API: sem BYPASSRLS e sem ser dono das tabelas, para que o
# Row-Level Security isole as empresas. As migrations rodam como o dono (POSTGRES_USER).
set -euo pipefail
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
CREATE ROLE sonand_app LOGIN PASSWORD '${APP_DB_PASSWORD:-sonand_app}' NOBYPASSRLS;
GRANT CONNECT ON DATABASE "$POSTGRES_DB" TO sonand_app;
SQL

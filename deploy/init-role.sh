#!/bin/sh
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv pass APP_PASSWORD
CREATE ROLE confapp LOGIN PASSWORD :'pass';
ALTER DATABASE conference OWNER TO confapp;
GRANT USAGE, CREATE ON SCHEMA public TO confapp;
SQL

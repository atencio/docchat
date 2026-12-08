-- Run once as a superuser against the application database, e.g.:
--   psql -U postgres -d rag -f sql/init.sql
-- (The Alembic migration also issues CREATE EXTENSION IF NOT EXISTS, but it requires
--  privileges to do so; this script lets a DBA enable it up-front.)
CREATE EXTENSION IF NOT EXISTS vector;
SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';

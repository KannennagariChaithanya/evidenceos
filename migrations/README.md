# Migrations
Local/dev uses SQLite with idempotent CREATE TABLE IF NOT EXISTS in evidenceos/store.py
(schema mirrors docs/ARCHITECTURE.md). For Postgres production, generate Alembic
migrations from that schema: `alembic init migrations && alembic revision --autogenerate`.
This is documented honestly rather than shipping untested migration scripts.

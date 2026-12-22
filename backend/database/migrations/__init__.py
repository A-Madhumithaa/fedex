"""Pure-Python schema migration notes for PostgreSQL production deployments."""

MIGRATION_NOTES = """
To migrate NEXORA AI from local SQLite to PostgreSQL:
1. Provision PostgreSQL 14+ and create database `nexora_db`.
2. Set `DATABASE_URL=postgresql://nexora:<password>@host:5432/nexora_db` in `backend/.env`.
3. Install `sqlalchemy>=2.0.36` and `psycopg2-binary>=2.9.9`.
4. Run `SCHEMA_SQL` from `database/models.py` (replace `INTEGER PRIMARY KEY AUTOINCREMENT` with `SERIAL PRIMARY KEY`).
"""

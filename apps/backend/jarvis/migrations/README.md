# Database migrations

The runtime migration registry is in `jarvis/database.py` as append-only `MIGRATIONS`.

## Rules

1. Never edit an already released migration. Add the next integer version and a new SQL migration.
2. Keep the registry order strictly increasing; the latest registry version is the only supported maximum.
3. Each migration runs in a SQLite `BEGIN IMMEDIATE` transaction and is recorded in both `schema_version` and `PRAGMA user_version`.
4. A database newer than the running application is rejected at startup. Never auto-downgrade.
5. Add upgrade tests from the previous schema version, data-preservation tests, and failure/rollback tests.
6. Test backup/restore and schema compatibility before changing the production schema.
7. Do not put user data, credentials or migration test databases in Git.

Current schema baseline: version 7. The reminder recurrence migration (v7) adds a constrained recurrence rule with a default of `none`; prior reminder rows are preserved. Future changes must append version 8 rather than editing released migrations.

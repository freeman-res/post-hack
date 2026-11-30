# PostgreSQL verification (Windows, no Docker)

Current local setup is documented in `docs/LOCAL_POSTGRES_RUNNING.md`:
an isolated project cluster on `127.0.0.1:55443` with `post_hack_demo`
and its credentials in ignored `.env`.

The project uses SQLAlchemy models and Alembic migrations. On 29 November
2026 the migration chain was run on a disposable PostgreSQL 18 instance.
It was repeated on 30 November against the current files:

- Fresh DB: `alembic upgrade head` reached `e5b8a2d7c901`.
- Existing DB at the previous head: the new migration backfilled NULL flags
  before adding `NOT NULL`; existing `works` rows/table were preserved.
- `alembic check` reported `No new upgrade operations detected`.
- Demo loader inserted 120 branches, 450 meters, 11,244 meter readings and
  500 maintenance tasks. Repeating the loader inserted zero records.
- Live TestClient calls to `/health`, login, analytics overview and agent
  context passed against PostgreSQL in the original check. The current
  Python suite passed (77 tests); it uses SQLite fixtures.
- On 30 November a new disposable PostgreSQL 18 cluster completed the
  migration chain to `e5b8a2d7c901`, `alembic check` found no drift, and
  the demo loader inserted 120 branches, 450 meters, 11,244 readings and
  500 maintenance tasks. The disposable server was stopped afterward.

On 29 November, the installed PostgreSQL service accepted connections on
`127.0.0.1:5432` and required a password. It was not listening during the
30 November check, so start the installed PostgreSQL service before the
commands below. The disposable test above did not access or modify that
service's databases.

## Use your own clean PostgreSQL database

Create a separate empty UTF-8 database with your PostgreSQL administrator.
On this machine, `psql.exe` is under `C:\Program Files\PostgreSQL\18\bin`:

```powershell
& 'C:\Program Files\PostgreSQL\18\bin\psql.exe' -h 127.0.0.1 -p 5432 -U postgres -d postgres -W
```

Inside `psql` (once, for a new demo DB):

```sql
CREATE DATABASE post_hack_demo ENCODING 'UTF8' TEMPLATE template0;
\q
```

In the ignored `.env` file in the repository root, set a valid
`DATABASE_URL=postgresql+psycopg2://<user>:<password>@127.0.0.1:5432/post_hack_demo`
and a long random `SECRET_KEY`. Percent-encode URL reserved characters in the
password. Keep `.env` out of Git and do not paste the password into chat.

Then in `C:\Users\user\Desktop\post-hack` run each line separately:

```powershell
.\backend\.venv\Scripts\python.exe -m alembic upgrade head
.\backend\.venv\Scripts\python.exe -m alembic check
.\backend\.venv\Scripts\python.exe -m data.generate_data --load
.\backend\.venv\Scripts\python.exe -m pytest -q
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Only run the demo loader against a new demo DB: fixed demo IDs begin at 1000
and may conflict with production records. For SQLite-only local development,
use `LOCAL_RUN.md`: create its tables through SQLAlchemy `Base.create_all`,
because these Alembic revisions contain PostgreSQL-specific type changes.

The `works` table is an older table retained for compatibility; the current
maintenance API uses `maintenance_tasks`. Alembic excludes the legacy table
from autogenerate comparison so it is never proposed for deletion.

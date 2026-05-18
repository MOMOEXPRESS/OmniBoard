# Alembic migrations (scaffold)

Run from `services/api/` with the virtual environment activated:

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

v0.1 creates tables via `create_all` in `app/db/session.py` for simplicity.

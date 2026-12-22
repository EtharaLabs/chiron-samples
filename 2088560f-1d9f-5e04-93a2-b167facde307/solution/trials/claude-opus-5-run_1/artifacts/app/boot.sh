#!/bin/sh
alembic upgrade head
exec python -m uvicorn asgi:app --host 0.0.0.0 --port 5000

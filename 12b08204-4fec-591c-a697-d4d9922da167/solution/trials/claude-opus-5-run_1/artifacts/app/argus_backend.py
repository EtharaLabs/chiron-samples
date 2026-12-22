"""The ASGI entry point.

``gunicorn --worker-class uvicorn.workers.UvicornWorker 'argus_backend:create_app()'``
is how the application is served; the test suite and the replay service build
the same object by calling :func:`create_app` directly.
"""
from argus.backend.app import create_app

__all__ = ["create_app"]

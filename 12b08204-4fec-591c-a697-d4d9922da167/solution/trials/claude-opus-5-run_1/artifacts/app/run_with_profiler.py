#!/usr/bin/env python3
"""Serve the application locally with a profile written per request.

Each request leaves a ``.prof`` dump in ``profile/``, named after the method,
the path and how long it took, which ``pstats`` or snakeviz can open. The
profiler runs for the span of one request, so on a server handling several at
once the dumps overlap -- run this with one request in flight at a time.
"""
import cProfile
import os
from pathlib import Path
import time

import uvicorn

from argus.backend.app import create_app
from argus.backend.util.config import Config

PROFILE_DIR = Path("profile")


class ProfilerMiddleware:
    """Profile every request and dump the result next to the others."""

    def __init__(self, app, profile_dir: Path = PROFILE_DIR) -> None:
        self.app = app
        self.profile_dir = profile_dir
        os.makedirs(self.profile_dir, exist_ok=True)

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        profiler = cProfile.Profile()
        started = time.time()
        profiler.enable()
        try:
            await self.app(scope, receive, send)
        finally:
            profiler.disable()
            elapsed = (time.time() - started) * 1000
            name = scope["path"].strip("/").replace("/", ".") or "root"
            profiler.dump_stats(
                self.profile_dir / f"{scope['method']}.{name}.{elapsed:.0f}ms.{started:.0f}.prof"
            )


if __name__ == "__main__":
    uvicorn.run(
        ProfilerMiddleware(create_app()),
        host="0.0.0.0",
        port=5000,
        log_level=str(Config.get("APP_LOG_LEVEL", "info")).lower(),
    )

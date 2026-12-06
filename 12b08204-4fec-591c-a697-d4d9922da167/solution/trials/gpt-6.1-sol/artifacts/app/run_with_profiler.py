#!/usr/bin/env python3
"""Run the ASGI application with per-request Python profiling."""
import cProfile
from pathlib import Path
from uuid import uuid4
import uvicorn
from argus_backend import create_app

class ProfileRequests:
    def __init__(self, app):self.app=app
    async def __call__(self, scope, receive, send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        profile=cProfile.Profile()
        profile.enable()
        try:await self.app(scope,receive,send)
        finally:
            profile.disable()
            Path('profile').mkdir(exist_ok=True)
            profile.dump_stats(f'profile/{uuid4()}.prof')

if __name__=='__main__':
    uvicorn.run(ProfileRequests(create_app()),host='0.0.0.0',port=5000)

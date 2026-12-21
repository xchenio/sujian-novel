from fastapi import APIRouter

from app.api.v1 import admin, auth, community, editor, public, studio

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(public.router)
api_router.include_router(community.router)
api_router.include_router(studio.router)
api_router.include_router(editor.router)
api_router.include_router(admin.router)

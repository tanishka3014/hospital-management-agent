from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware
from app.config import settings
from app.db import init_db
from app.routers import auth, hospital, rag, agents
app=FastAPI(title=settings.app_name,version="0.1.0",description="Multi-branch hospital system with role-based access, RAG and agent orchestration.")
app.add_middleware(SessionMiddleware,secret_key=settings.secret_key)
@app.on_event("startup")
def startup(): init_db()
@app.get("/health")
def health(): return {"status":"ok","service":"MediRAG"}
app.include_router(auth.router)
app.include_router(hospital.router)
app.include_router(rag.router)
app.include_router(agents.router)

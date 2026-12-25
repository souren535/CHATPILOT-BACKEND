from fastapi import FastAPI
import uvicorn
from app.database.session import engine
from app.api.v1.router import api_router
from app.core.config import settings
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import os
from app.ai.agents.checkpoint import checkpoint_manager
from app.ai.agents.research_graph import build_research_graph

@asynccontextmanager
async def lifespan(app: FastAPI):
    await checkpoint_manager.connect()
    try:
        app.state.research_graph = build_research_graph(
            checkpointer=checkpoint_manager.get_checkpointer()
        )
        yield
    finally:
        await checkpoint_manager.disconnect()
        await engine.dispose()

app = FastAPI(
    title=settings.APP_NAME,
    version='0.1.0',
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.CORS_ORIGINS.split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    api_router,
    prefix=settings.API_V1_PREFIX,
)

@app.get("/")
async def root():
    return {
         "message": "Welcome to chatPilot AI Chatbot API",
        "status": "running",
    }



if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8001")),
        reload=settings.APP_ENV == "development",
    )

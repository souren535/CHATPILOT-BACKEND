from fastapi import APIRouter

from app.api.v1.endpoints import auth, chat, conversations, projects, tool_execution_history, users, uploads, search, web_research, research, images,videos, mcp, tool_approvals, tool_execution_logs,mcp_execution, mcp_tools, mcp_overview

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(projects.router)
api_router.include_router(conversations.router)
api_router.include_router(chat.router)
api_router.include_router(uploads.router)
api_router.include_router(search.router)
api_router.include_router(web_research.router)
api_router.include_router(research.router)
api_router.include_router(images.router)
api_router.include_router(videos.router)
api_router.include_router(mcp.router)
api_router.include_router(tool_approvals.router)
api_router.include_router(tool_execution_logs.router)
api_router.include_router(mcp_execution.router)
api_router.include_router(
    tool_execution_history.router
)
api_router.include_router(mcp_tools.router)

api_router.include_router(mcp_overview.router)
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.project import (
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from app.services import project_service

router = APIRouter(
    prefix="/projects",
    tags=["projects"],
)

@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_project_endpoint(
    data: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await project_service.create_project(db, current_user, data)

@router.get(
    "",
    response_model=list[ProjectResponse],
    status_code=status.HTTP_200_OK,
)
async def get_user_projects(db:AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await project_service.get_user_projects(db, current_user)


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
)

async def get_project_endpoint(project_id: UUID, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user),):
    
    project = await project_service.get_project_by_id(db, current_user, project_id)
    
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    
    return project

@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
)

async def update_project_endpoint(
    project_id: UUID,
    data: ProjectUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await project_service.get_project_by_id(db, current_user, project_id)
    
    if project is None:
         raise HTTPException(status_code=404, detail="Project not found")
     
    return await project_service.update_project(db, project, data)

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)

async def delete_project_endpoint(project_id:UUID, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    project = await project_service.get_project_by_id(db, current_user, project_id) 
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    await project_service.delete_project(db, project)
    


from uuid import UUID

from app.models.project import Project
from app.models.user import User
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.project import ProjectCreate, ProjectUpdate
async def create_project(db: AsyncSession, current_user:User, data: ProjectCreate) -> Project:
    
     project = Project(
         owner_id=current_user.id,
         name=data.name,
         description=data.description,
         instructions=data.instructions
     )
     
     db.add(project)
     await db.commit()
     await db.refresh(project)
     return project
 
async def get_user_projects(db: AsyncSession, current_user: User) -> list[Project]:
    result = await db.execute(
        select(Project).where(Project.owner_id == current_user.id)
        .order_by(Project.created_at.desc())
    )
    
    return list(result.scalars().all())

async def get_project_by_id(
    db: AsyncSession, current_user: User, project_id: UUID
) -> Project | None:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    )
    
    return result.scalar_one_or_none()

async def update_project(db: AsyncSession, project: Project, data: ProjectUpdate) -> Project:
    updates = data.model_dump(exclude_unset=True)
    
    for field, value in updates.items():
        setattr(project, field, value)
        
    await db.commit()
    await db.refresh(project)
    return project

async def delete_project(db: AsyncSession, project: Project) -> None:
    await db.delete(project)
    await db.commit()

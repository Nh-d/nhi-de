from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import SessionDep
from app.models import Project
from app.schemas.research import ProjectCreate, ProjectOut

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
async def list_projects(db: SessionDep) -> list[Project]:
    """List all active research projects with their discovered NMF topics and resources."""
    stmt = (
        select(Project)
        .where(Project.deleted_at.is_(None))
        .options(selectinload(Project.topics), selectinload(Project.resources))
        .order_by(Project.created_at.desc())
    )
    result = await db.scalars(stmt)
    return list(result.all())


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    db: SessionDep,
) -> Project:
    """Create a new research project workspace."""
    project = Project(name=payload.name, description=payload.description)
    db.add(project)
    await db.commit()
    await db.refresh(project, attribute_names=["topics", "resources"])
    return project


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: int, db: SessionDep) -> Project:
    """Fetch a single research project along with its NMF topics and ingested resources."""
    stmt = (
        select(Project)
        .where(Project.id == project_id, Project.deleted_at.is_(None))
        .options(selectinload(Project.topics), selectinload(Project.resources))
    )
    project = await db.scalar(stmt)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: int, db: SessionDep) -> None:
    """Delete a research project and all associated resources, topics, and chunks."""
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await db.delete(project)
    await db.commit()

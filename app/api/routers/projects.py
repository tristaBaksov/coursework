from asyncpg import Connection
from fastapi import APIRouter, Depends, Request

from app.core.deps import ADMIN, CurrentUser, client_ip, get_conn, get_current_user, require_roles
from app.schemas.common import MembersIn, Message, ProjectIn
from app.services import project_service

router = APIRouter(prefix="/api", tags=["Проекты и окружения"])
admin_only = require_roles(ADMIN)


@router.get("/projects")
async def list_projects(user: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    return await project_service.list_projects(conn, user)


@router.get("/projects/{project_id}")
async def get_project(project_id: int, user: CurrentUser = Depends(get_current_user),
                      conn: Connection = Depends(get_conn)):
    return await project_service.get_project(conn, user, project_id)


@router.post("/projects", status_code=201)
async def create_project(body: ProjectIn, request: Request, user: CurrentUser = Depends(admin_only),
                         conn: Connection = Depends(get_conn)):
    return await project_service.create_project(conn, user, body.model_dump(), client_ip(request))


@router.put("/projects/{project_id}")
async def update_project(project_id: int, body: ProjectIn, request: Request,
                         user: CurrentUser = Depends(admin_only), conn: Connection = Depends(get_conn)):
    return await project_service.update_project(conn, user, project_id, body.model_dump(), client_ip(request))


@router.delete("/projects/{project_id}", response_model=Message)
async def delete_project(project_id: int, request: Request, user: CurrentUser = Depends(admin_only),
                         conn: Connection = Depends(get_conn)):
    await project_service.delete_project(conn, user, project_id, client_ip(request))
    return {"detail": "Проект удалён"}


@router.put("/projects/{project_id}/members")
async def set_members(project_id: int, body: MembersIn, request: Request,
                      user: CurrentUser = Depends(admin_only), conn: Connection = Depends(get_conn)):
    return await project_service.set_members(conn, user, project_id, body.user_ids, client_ip(request))


@router.get("/environments")
async def environments(_: CurrentUser = Depends(get_current_user), conn: Connection = Depends(get_conn)):
    return await project_service.list_environments(conn)

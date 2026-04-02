from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from web.app.db import SessionLocal
from web.app.flow import flow_repo
from web.app.schemas import FlowDefinition, FlowExecutionResult
from web.app.services import flow_handler


router = APIRouter(tags=["flows"])


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    session: AsyncSession = SessionLocal()
    try:
        yield session
    finally:
        await session.close()


SessionDep = Annotated[AsyncSession, Depends(get_session)]


@router.post("/flows", response_model=FlowDefinition, status_code=status.HTTP_201_CREATED)
async def create_flow(flow: FlowDefinition, session: SessionDep) -> FlowDefinition:
    validation_errors = flow_handler.validate_flow(flow)
    if validation_errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=validation_errors,
        )

    try:
        return await flow_repo.create_flow(session, flow)
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Flow '{flow.id}' already exists",
        ) from exc


@router.get("/flows", response_model=list[FlowDefinition])
async def get_flows(session: SessionDep) -> list[FlowDefinition]:
    return await flow_repo.list_flows(session)


@router.get("/flows/{flow_id}", response_model=FlowDefinition)
async def get_flow(flow_id: str, session: SessionDep) -> FlowDefinition:
    flow = await flow_repo.get_flow(session, flow_id)
    if flow is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Flow '{flow_id}' not found",
        )
    return flow


@router.post(path="/flows/{flow_id}/execute", response_model=FlowExecutionResult)
async def execute_flow_by_id(flow_id: str, session: SessionDep) -> FlowExecutionResult:
    flow = await flow_repo.get_flow(session, flow_id)
    if flow is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Flow '{flow_id}' not found",
        )

    result = await flow_handler.run_flow(flow)
    await flow_repo.create_flow_execution(session, result)
    return result


@router.get("/flows/{flow_id}/executions", response_model=list[FlowExecutionResult])
async def get_flow_executions(flow_id: str, session: SessionDep) -> list[FlowExecutionResult]:
    flow = await flow_repo.get_flow(session, flow_id)
    if flow is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Flow '{flow_id}' not found",
        )
    return await flow_repo.get_flow_executions(session, flow_id)


@router.post("/flows/validate")
async def validate_flow(flow: FlowDefinition) -> dict[str, str | list[str]]:
    errors = flow_handler.validate_flow(flow)
    if errors:
        return {"status": "invalid", "errors": errors}
    return {"status": "valid", "errors": [], "flow_id": flow.id}

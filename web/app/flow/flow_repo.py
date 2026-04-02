import json
from datetime import UTC, datetime
from typing import cast
import structlog
from structlog.typing import FilteringBoundLogger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


from web.app.schemas import FlowDefinition, FlowExecutionResult, TaskDefinition, ConditionDefinition, TaskStatus
from web.app.flow.models import FlowModel, TaskModel, ConditionModel, FlowExecutionModel

logger = cast(FilteringBoundLogger, structlog.get_logger(__name__))


def _to_flow_definition(flow_model: FlowModel) -> FlowDefinition:
    return FlowDefinition(
        id=flow_model.id,
        name=flow_model.name,
        start_task=flow_model.start_task,
        tasks=[
            TaskDefinition(
                name=task.name,
                description=task.description,
            )
            for task in flow_model.tasks
        ],
        conditions=[
            ConditionDefinition(
                name=condition.name,
                description=condition.description,
                outcome=TaskStatus(condition.outcome),
                source_task=condition.source_task,
                target_task_success=condition.target_task_success,
                target_task_failure=condition.target_task_failure,
            )
            for condition in flow_model.conditions
        ],
    )


async def create_flow(session: AsyncSession, flow: FlowDefinition) -> FlowDefinition:
    flow_model = FlowModel(
        id = flow.id,
        name=flow.name,
        start_task=flow.start_task,
    )
    flow_model.tasks = [
        TaskModel(
            name=task.name,
            description=task.description
        )
        for task in flow.tasks
    ]
    flow_model.conditions = [
        ConditionModel(
            name=condition.name,
            description=condition.description,
            outcome=condition.outcome,
            source_task=condition.source_task,
            target_task_success=condition.target_task_success,
            target_task_failure=condition.target_task_failure,
        )
        for condition in flow.conditions
    ]
    session.add(flow_model)
    await session.commit()
    return flow


async def list_flows(session: AsyncSession) -> list[FlowDefinition]:
    stmt = select(FlowModel).options(
        selectinload(FlowModel.tasks),
        selectinload(FlowModel.conditions),
    )
    flow_models = (await session.scalars(stmt)).all()

    return [_to_flow_definition(flow_model) for flow_model in flow_models]

async def create_task(session: AsyncSession, task: TaskModel) -> TaskModel:
    task_model = TaskModel(
            flow_id=task.flow_id,
            name=task.name,
            description=task.description
    )
    session.add(task_model)
    await session.commit()
    await session.refresh(task_model)
    return task_model

async def create_condition(session: AsyncSession, condition: ConditionModel) -> ConditionModel:
    condition_model =  ConditionModel(
        flow_id=condition.flow_id,
        name=condition.name,
        description=condition.description,
        outcome=condition.outcome,
        source_task=condition.source_task,
        target_task_success=condition.target_task_success,
        target_task_failure=condition.target_task_failure,
    )

    session.add(condition_model)
    await session.commit()
    await session.refresh(condition_model)
    return condition_model

async def get_flow(session: AsyncSession, flow_id: str)-> FlowDefinition | None:
    stmt = (
        select(FlowModel)
        .options(
            selectinload(FlowModel.tasks),
            selectinload(FlowModel.conditions),
        )
        .where(FlowModel.id == flow_id)
    )
    flow_model = await session.scalar(stmt)

    if not flow_model:
        logger.info("Flow not found", flow_id=flow_id)
        return None
    
    return _to_flow_definition(flow_model)
    
async def get_task(session: AsyncSession, task_name: str) -> TaskDefinition | None:
    stmt = select(TaskModel).where(TaskModel.name == task_name)
    task_model = await session.scalar(stmt)

    if not task_model:
        logger.info("Task not found", task_name=task_name)
        return None
    
    return TaskDefinition(
        name=task_model.name,
        description=task_model.description,
    )

async def get_condition(session: AsyncSession, name: str) -> ConditionDefinition | None:
    stmt = select(ConditionModel).where(ConditionModel.name == name)
    condition_model = await session.scalar(stmt)

    if not condition_model:
        logger.info("Condition not found", name=name)
        return None
    
    return ConditionDefinition(
        name=condition_model.name,
        description=condition_model.description,
        outcome=TaskStatus(condition_model.outcome),
        source_task=condition_model.source_task,
        target_task_success=condition_model.target_task_success,
        target_task_failure=condition_model.target_task_failure,
    )


async def create_flow_execution(session: AsyncSession, result: FlowExecutionResult) -> None:
    execution_model = FlowExecutionModel(
        flow_id=result.flow_id,
        status=result.status,
        final_task=result.final_task,
        result_payload=json.dumps(result.model_dump()),
        created_at=datetime.now(UTC).isoformat(),
    )
    session.add(execution_model)
    await session.commit()


async def get_flow_executions(session: AsyncSession, flow_id: str) -> list[FlowExecutionResult]:
    stmt = select(FlowExecutionModel).where(FlowExecutionModel.flow_id == flow_id)
    execution_models = (await session.scalars(stmt)).all()

    return [
        FlowExecutionResult.model_validate(json.loads(execution_model.result_payload))
        for execution_model in execution_models
    ]

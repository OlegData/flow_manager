from enum import Enum
from typing  import Any
from pydantic import BaseModel


class TaskStatus(str,Enum):
    success = "success"
    failure = "failure"

class TaskDefinition(BaseModel):
    name: str
    description: str | None = None

class ConditionDefinition(BaseModel):
    name: str
    description: str | None = None
    outcome: TaskStatus
    source_task: str
    target_task_success: str
    target_task_failure: str
    
class FlowDefinition(BaseModel):
    id: str
    name: str
    start_task: str
    tasks: list[TaskDefinition]
    conditions: list[ConditionDefinition]
    
class TaskResult(BaseModel):
    name: str
    status: TaskStatus
    data: dict[str, Any] | None = None  # pyright: ignore[reportExplicitAny]
    message: str | None = None

class FlowExecutionResult(BaseModel):
    flow_id: str
    status: TaskStatus
    executed_tasks: list[TaskResult]
    final_task: str | None = None
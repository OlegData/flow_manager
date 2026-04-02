from typing import cast

import structlog 
from structlog.typing import FilteringBoundLogger

from web.app.schemas import ConditionDefinition, FlowDefinition, FlowExecutionResult, TaskDefinition, TaskResult, TaskStatus

from web.app.services.tasks import TASKS

END = "end"

logger = cast(FilteringBoundLogger, structlog.get_logger(__name__))

class TaskNotFound(Exception):
    pass


def validate_flow(flow: FlowDefinition) -> list[str]:
    errors: list[str] = []
    task_names = [task.name for task in flow.tasks]
    task_name_set = set(task_names)
    condition_names = [condition.name for condition in flow.conditions]
    valid_targets = task_name_set | {END}
    adjacency: dict[str, set[str]] = {task_name: set() for task_name in task_names}

    if len(task_names) != len(task_name_set):
        errors.append("Task names must be unique")

    if len(condition_names) != len(set(condition_names)):
        errors.append("Condition names must be unique")

    if flow.start_task not in task_name_set:
        errors.append(f"Start task '{flow.start_task}' does not exist")

    for condition in flow.conditions:
        if condition.source_task not in task_name_set:
            errors.append(f"Condition source task '{condition.source_task}' does not exist")

        if condition.target_task_success not in valid_targets:
            errors.append(
                f"Condition '{condition.name}' success target '{condition.target_task_success}' does not exist"
            )
        elif condition.target_task_success != END:
            adjacency.setdefault(condition.source_task, set()).add(condition.target_task_success)

        if condition.target_task_failure not in valid_targets:
            errors.append(
                f"Condition '{condition.name}' failure target '{condition.target_task_failure}' does not exist"
            )
        elif condition.target_task_failure != END:
            adjacency.setdefault(condition.source_task, set()).add(condition.target_task_failure)

    visited: set[str] = set()
    path: set[str] = set()

    def has_cycle(task_name: str) -> bool:
        if task_name in path:
            return True
        if task_name in visited:
            return False

        visited.add(task_name)
        path.add(task_name)
        for next_task_name in adjacency.get(task_name, set()):
            if has_cycle(next_task_name):
                return True
        path.remove(task_name)
        return False

    for task_name in task_names:
        if has_cycle(task_name):
            errors.append("Flow contains a cycle")
            break

    return errors

def get_task(tasks: list[TaskDefinition], task_name: str) -> TaskDefinition:
    for task in tasks:
        if task.name == task_name:
            return task
    logger.error("Task not found in flow definition", task_name=task_name)
    raise TaskNotFound(f"Task '{task_name}' not found in flow definition")

def get_condition(conditions: list[ConditionDefinition], task_name: str) -> ConditionDefinition | None:
    for condition in conditions:
        if condition.source_task == task_name:
            return condition

async def execute_task(task: TaskDefinition) -> TaskResult:
    task_func = TASKS.get(task.name)
    if not task_func:
        logger.error("Task not found in flow definition", task_name=task.name)
        raise TaskNotFound(f"Task '{task.name}' not found in flow definition")
    return await task_func(task.name)


async def run_flow(flow: FlowDefinition) -> FlowExecutionResult:
    tasks: list[TaskResult] = []
    current_task_name = flow.start_task
    visited_tasks: set[str] = set()

    while current_task_name != END:
        if current_task_name in visited_tasks:
            logger.error("Flow contains a cycle", flow_id=flow.id, task_name=current_task_name)
            return FlowExecutionResult(
                flow_id=flow.id,
                status=TaskStatus.failure,
                executed_tasks=tasks,
                final_task=current_task_name,
            )
        visited_tasks.add(current_task_name)

        try:
            task = get_task(flow.tasks, current_task_name)
            result = await execute_task(task)
        except TaskNotFound:
            logger.error("Flow execution failed", flow_id=flow.id, task_name=current_task_name)
            return FlowExecutionResult(
                flow_id=flow.id,
                status=TaskStatus.failure,
                executed_tasks=tasks,
                final_task=current_task_name,
            )

        tasks.append(result)
        condition = get_condition(flow.conditions, current_task_name)
        if condition and condition.outcome == TaskStatus.success:
            next_task = condition.target_task_success
        elif condition and condition.outcome == TaskStatus.failure:
            next_task = condition.target_task_failure
        else:
            next_task = END

        if next_task != END and next_task not in {task_definition.name for task_definition in flow.tasks}:
            logger.error("Flow contains invalid transition", flow_id=flow.id, task_name=current_task_name, next_task=next_task)
            return FlowExecutionResult(
                flow_id=flow.id,
                status=TaskStatus.failure,
                executed_tasks=tasks,
                final_task=current_task_name,
            )

        if next_task == "end":
            return FlowExecutionResult(
                flow_id=flow.id,
                status=result.status,
                executed_tasks=tasks,
                final_task=current_task_name,
            )

        current_task_name = next_task

    return FlowExecutionResult(
        flow_id=flow.id,
        status=TaskStatus.success,
        executed_tasks=tasks,
        final_task=None,
    )

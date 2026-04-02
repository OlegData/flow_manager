import random
from typing import cast
import structlog
from structlog.typing import FilteringBoundLogger

from web.app.schemas import TaskResult, TaskStatus


logger = cast(FilteringBoundLogger, structlog.get_logger(__name__))


def work_result()-> bool:
    return random.choice([True, False])


async def fetch_data(task_name: str) -> TaskResult:
    data = {}
    status = TaskStatus.failure
    message = f"Task {task_name} failed to fetch data"
    
    logger.info("Running fetch data task")
    result = work_result()
    if result:
        status = TaskStatus.success
        data = {
            task_name: status 
        }
        message = f"Task {task_name} fetched data successfully"

    task_result = TaskResult(
        name=task_name,
        status=status,
        data=data,
        message=message,
    )
    
    logger.info("Finished fetch data task", task_name=task_name, status=status)
    return task_result

async def process_data(task_name: str) -> TaskResult:
    data = {}
    status = TaskStatus.failure
    message = f"Task {task_name} failed to process data"
    
    logger.info("Running process data task")
    result = work_result()
    if result:
        status = TaskStatus.success
        data = {
            task_name: status 
        }
        message = f"Task {task_name} process data successfully"

    task_result = TaskResult(
        name=task_name,
        status=status,
        data=data,
        message=message,
    )
    
    logger.info("Finished process data task", task_name=task_name, status=status)
    return task_result

async def store_data(task_name: str) -> TaskResult:
    data = {}
    status = TaskStatus.failure
    message = f"Task {task_name} failed"
    
    logger.info("Running store data task")
    result = work_result()
    if result:
        status = TaskStatus.success
        data = {
            task_name: status 
        }
        message = f"Task {task_name} stored data successfully"

    task_result = TaskResult(
        name=task_name,
        status=status,
        data=data,
        message=message,
    )
    
    logger.info("Finished store data task", task_name=task_name, status=status)
    return task_result

TASKS = {
    'task1': fetch_data,
    'task2': process_data,
    'task3': store_data
}

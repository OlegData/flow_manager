import unittest
from unittest.mock import Mock, patch, call

from web.app.schemas import TaskResult, TaskStatus
from web.app.services import tasks

@patch("web.app.services.tasks.work_result")
@patch("web.app.services.tasks.logger")
class Tasks(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_data_success(self, mock_logger: Mock, mock_work_result: Mock):
        task_name = "task1"
        expected_result = TaskResult(
            name=task_name,
            status=TaskStatus.success,
            data={
                task_name: TaskStatus.success
            },
            message=f"Task {task_name} fetched data successfully"
            
        )
        result = await tasks.fetch_data(task_name)
        self.assertEqual(result, expected_result)
        mock_work_result.assert_called_once()

        mock_logger.info.assert_has_calls([  # pyright: ignore[reportAny]
            call("Running fetch data task"),
            call("Finished fetch data task", task_name=task_name, status=TaskStatus.success),
        ])
        
    async def test_fetch_data_failure(self, mock_logger: Mock, mock_work_result: Mock):
        task_name = "task1"
        mock_work_result.return_value = False
        expected_result = TaskResult(  # noqa: F841  # pyright: ignore[reportUnusedVariable]
            name=task_name,
            status=TaskStatus.success,
            data={},
            message=f"Task {task_name} fetched data successfully",
        )

        result = await tasks.fetch_data(task_name)
        self.assertEqual(result.name, task_name)
        self.assertEqual(result.status, TaskStatus.failure)
        self.assertEqual(result.data, {})
        self.assertEqual(result.message, f"Task {task_name} failed to fetch data")
        mock_work_result.assert_called_once()
        mock_logger.info.assert_has_calls([  # pyright: ignore[reportAny]
            call("Running fetch data task"),
            call("Finished fetch data task", task_name=task_name, status=TaskStatus.failure),
        ])

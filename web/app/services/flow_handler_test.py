import unittest
from unittest.mock import AsyncMock, Mock, call, patch

from web.app.schemas import (
    ConditionDefinition,
    FlowDefinition,
    FlowExecutionResult,
    TaskDefinition,
    TaskResult,
    TaskStatus,
)
from web.app.services import flow_handler


class FlowHandler(unittest.IsolatedAsyncioTestCase):
    def _make_task(self, name: str) -> TaskDefinition:
        return TaskDefinition(name=name, description="description")

    def _make_condition(
        self,
        name: str,
        source_task: str,
        outcome: TaskStatus,
        target_task_success: str,
        target_task_failure: str,
    ) -> ConditionDefinition:
        return ConditionDefinition(
            name=name,
            description="description",
            outcome=outcome,
            source_task=source_task,
            target_task_success=target_task_success,
            target_task_failure=target_task_failure,
        )

    def _make_task_result(self, name: str, status: TaskStatus) -> TaskResult:
        return TaskResult(
            name=name,
            status=status,
            data={name: status},
            message="message",
        )

    def _make_flow(
        self,
        tasks: list[str],
        conditions: list[ConditionDefinition],
        *,
        flow_id: str = "flow1",
        start_task: str = "task1",
    ) -> FlowDefinition:
        return FlowDefinition(
            id=flow_id,
            name="flow",
            start_task=start_task,
            tasks=[self._make_task(task_name) for task_name in tasks],
            conditions=conditions,
        )

    def test_get_task_returns_matching_task(self):
        tasks = [self._make_task("task1"), self._make_task("task2"), self._make_task("task3")]

        task = flow_handler.get_task(tasks, "task2")

        self.assertEqual(task, self._make_task("task2"))

    @patch("web.app.services.flow_handler.logger")
    def test_get_task_raises_when_task_missing(self, mock_logger: Mock) -> None:
        tasks = [self._make_task("task1"), self._make_task("task3")]

        with self.assertRaises(flow_handler.TaskNotFound):
            flow_handler.get_task(tasks, "task2")

        mock_logger.error.assert_called_once_with("Task not found in flow definition", task_name="task2")

    def test_get_condition_returns_matching_condition(self):
        conditions = [
            self._make_condition("condition1", "task1", TaskStatus.success, "task1", "end"),
            self._make_condition("condition2", "task2", TaskStatus.success, "task2", "end"),
        ]

        condition = flow_handler.get_condition(conditions, "task2")

        self.assertEqual(
            condition,
            self._make_condition("condition2", "task2", TaskStatus.success, "task2", "end"),
        )

    def test_get_condition_returns_none_when_missing(self):
        conditions = [
            self._make_condition("condition1", "task1", TaskStatus.success, "task1", "end"),
            self._make_condition("condition2", "task2", TaskStatus.success, "task2", "end"),
        ]

        self.assertIsNone(flow_handler.get_condition(conditions, "task3"))

    def test_get_condition_returns_failure_outcome_condition(self):
        conditions = [
            self._make_condition("condition1", "task1", TaskStatus.failure, "task2", "end"),
        ]

        self.assertEqual(
            flow_handler.get_condition(conditions, "task1"),
            self._make_condition("condition1", "task1", TaskStatus.failure, "task2", "end"),
        )

    def test_validate_flow_returns_no_errors_for_valid_flow(self) -> None:
        flow = self._make_flow(
            ["task1", "task2"],
            [
                self._make_condition("condition1", "task1", TaskStatus.success, "task2", "end"),
            ],
        )

        result = flow_handler.validate_flow(flow)

        self.assertEqual(result, [])

    def test_validate_flow_returns_error_when_start_task_missing(self) -> None:
        flow = self._make_flow(
            ["task1", "task2"],
            [],
            start_task="task3",
        )

        result = flow_handler.validate_flow(flow)

        self.assertEqual(result, ["Start task 'task3' does not exist"])

    def test_validate_flow_returns_error_when_task_names_are_not_unique(self) -> None:
        flow = FlowDefinition(
            id="flow1",
            name="flow",
            start_task="task1",
            tasks=[self._make_task("task1"), self._make_task("task1")],
            conditions=[],
        )

        result = flow_handler.validate_flow(flow)

        self.assertIn("Task names must be unique", result)

    def test_validate_flow_returns_error_when_condition_targets_are_invalid(self) -> None:
        flow = self._make_flow(
            ["task1"],
            [
                self._make_condition("condition1", "task1", TaskStatus.success, "task2", "task3"),
            ],
        )

        result = flow_handler.validate_flow(flow)

        self.assertEqual(
            result,
            [
                "Condition 'condition1' success target 'task2' does not exist",
                "Condition 'condition1' failure target 'task3' does not exist",
            ],
        )

    def test_validate_flow_returns_error_when_condition_source_task_is_invalid(self) -> None:
        flow = self._make_flow(
            ["task1"],
            [
                self._make_condition("condition1", "task2", TaskStatus.success, "task1", "end"),
            ],
        )

        result = flow_handler.validate_flow(flow)

        self.assertEqual(result, ["Condition source task 'task2' does not exist"])

    def test_validate_flow_returns_error_when_flow_contains_cycle(self) -> None:
        flow = self._make_flow(
            ["task1", "task2"],
            [
                self._make_condition("condition1", "task1", TaskStatus.success, "task2", "end"),
                self._make_condition("condition2", "task2", TaskStatus.success, "task1", "end"),
            ],
        )

        result = flow_handler.validate_flow(flow)

        self.assertIn("Flow contains a cycle", result)

    @patch.object(flow_handler, "TASKS")
    async def test_execute_task_returns_task_result(self, mock_tasks: Mock):
        mock_exec = AsyncMock()
        mock_exec.return_value = self._make_task_result("task_name", TaskStatus.success)
        mock_tasks.get.return_value = mock_exec  # pyright: ignore[reportUnknownMemberType]

        result = await flow_handler.execute_task(self._make_task("task1"))

        self.assertEqual(result, self._make_task_result("task_name", TaskStatus.success))
        mock_tasks.get.assert_called_once_with("task1")  # pyright: ignore[reportUnknownMemberType]
        mock_exec.assert_called_once_with("task1")

    @patch.object(flow_handler, "TASKS")
    async def test_execute_task_returns_failure_result(self, mock_tasks: Mock):
        mock_exec = AsyncMock()
        mock_exec.return_value = self._make_task_result("task_name", TaskStatus.failure)
        mock_tasks.get.return_value = mock_exec  # pyright: ignore[reportUnknownMemberType]

        result = await flow_handler.execute_task(self._make_task("task1"))

        self.assertEqual(result, self._make_task_result("task_name", TaskStatus.failure))
        mock_tasks.get.assert_called_once_with("task1")  # pyright: ignore[reportUnknownMemberType]
        mock_exec.assert_called_once_with("task1")

    @patch("web.app.services.flow_handler.logger")
    @patch.object(flow_handler, "TASKS")
    async def test_execute_task_raises_when_task_handler_missing(self, mock_tasks: Mock, mock_logger: Mock):
        mock_tasks.get.return_value = None  # pyright: ignore[reportUnknownMemberType]

        with self.assertRaises(flow_handler.TaskNotFound):
            await flow_handler.execute_task(self._make_task("task1"))

        mock_tasks.get.assert_called_once_with("task1")  # pyright: ignore[reportUnknownMemberType]
        mock_logger.error.assert_called_once_with("Task not found in flow definition", task_name="task1")

    @patch.object(flow_handler, "execute_task", new_callable=AsyncMock)
    async def test_run_flow_returns_success_result(self, mock_execute_task: Mock):
        flow = self._make_flow(
            ["task1", "task2", "task3"],
            [
                self._make_condition("condition_task1_result", "task1", TaskStatus.success, "task2", "end"),
                self._make_condition("condition_task2_result", "task2", TaskStatus.success, "task3", "end"),
            ],
        )
        task1_result = self._make_task_result("task1", TaskStatus.success)
        task2_result = self._make_task_result("task2", TaskStatus.success)
        task3_result = self._make_task_result("task3", TaskStatus.success)
        mock_execute_task.side_effect = [task1_result, task2_result, task3_result]

        result = await flow_handler.run_flow(flow)

        self.assertEqual(
            result,
            FlowExecutionResult(
                flow_id="flow1",
                status=TaskStatus.success,
                executed_tasks=[task1_result, task2_result, task3_result],
                final_task="task3",
            ),
        )
        self.assertEqual(
            mock_execute_task.call_args_list,
            [call(flow.tasks[0]), call(flow.tasks[1]), call(flow.tasks[2])],
        )

    @patch.object(flow_handler, "execute_task", new_callable=AsyncMock)
    async def test_run_flow_returns_failure_result(self, mock_execute_task: Mock):
        flow = self._make_flow(
            ["task1", "task2", "task3"],
            [
                self._make_condition("condition_task1_result", "task1", TaskStatus.failure, "task2", "end"),
                self._make_condition("condition_task2_result", "task2", TaskStatus.success, "task3", "end"),
            ],
        )
        task_result = self._make_task_result("task1", TaskStatus.failure)
        mock_execute_task.return_value = task_result

        result = await flow_handler.run_flow(flow)

        self.assertEqual(
            result,
            FlowExecutionResult(
                flow_id="flow1",
                status=TaskStatus.failure,
                executed_tasks=[task_result],
                final_task="task1",
            ),
        )
        mock_execute_task.assert_called_once_with(flow.tasks[0])

    @patch.object(flow_handler, "execute_task", new_callable=AsyncMock)
    async def test_run_flow_uses_target_task_success_when_condition_outcome_is_success(self, mock_execute_task: Mock):
        flow = self._make_flow(
            ["task1", "task2"],
            [
                self._make_condition("condition_task1_result", "task1", TaskStatus.success, "task2", "end"),
                self._make_condition("condition_task2_result", "task2", TaskStatus.failure, "end", "end"),
            ],
        )
        task1_result = self._make_task_result("task1", TaskStatus.failure)
        task2_result = self._make_task_result("task2", TaskStatus.success)
        mock_execute_task.side_effect = [task1_result, task2_result]

        result = await flow_handler.run_flow(flow)

        self.assertEqual(
            result,
            FlowExecutionResult(
                flow_id="flow1",
                status=TaskStatus.success,
                executed_tasks=[task1_result, task2_result],
                final_task="task2",
            ),
        )
        self.assertEqual(mock_execute_task.call_args_list, [call(flow.tasks[0]), call(flow.tasks[1])])

    @patch.object(flow_handler, "execute_task", new_callable=AsyncMock)
    async def test_run_flow_uses_target_task_failure_when_condition_outcome_is_failure(self, mock_execute_task: Mock):
        flow = self._make_flow(
            ["task1", "task2", "task3"],
            [
                self._make_condition("condition_task1_result", "task1", TaskStatus.failure, "task2", "task3"),
                self._make_condition("condition_task3_result", "task3", TaskStatus.failure, "end", "end"),
            ],
        )
        task1_result = self._make_task_result("task1", TaskStatus.success)
        task3_result = self._make_task_result("task3", TaskStatus.failure)
        mock_execute_task.side_effect = [task1_result, task3_result]

        result = await flow_handler.run_flow(flow)

        self.assertEqual(
            result,
            FlowExecutionResult(
                flow_id="flow1",
                status=TaskStatus.failure,
                executed_tasks=[task1_result, task3_result],
                final_task="task3",
            ),
        )
        self.assertEqual(mock_execute_task.call_args_list, [call(flow.tasks[0]), call(flow.tasks[2])])

    @patch.object(flow_handler, "execute_task", new_callable=AsyncMock)
    async def test_run_flow_returns_failure_when_task_execution_fails(self, mock_execute_task: Mock):
        flow = self._make_flow(["task1"], [])
        mock_execute_task.side_effect = flow_handler.TaskNotFound("Task 'task1' not found in flow definition")

        result = await flow_handler.run_flow(flow)

        self.assertEqual(
            result,
            FlowExecutionResult(
                flow_id="flow1",
                status=TaskStatus.failure,
                executed_tasks=[],
                final_task="task1",
            ),
        )
        mock_execute_task.assert_called_once_with(flow.tasks[0])

    @patch.object(flow_handler, "execute_task", new_callable=AsyncMock)
    async def test_run_flow_returns_failure_when_flow_contains_cycle(self, mock_execute_task: Mock):
        flow = self._make_flow(
            ["task1", "task2"],
            [
                self._make_condition("condition1", "task1", TaskStatus.success, "task2", "end"),
                self._make_condition("condition2", "task2", TaskStatus.success, "task1", "end"),
            ],
        )
        task1_result = self._make_task_result("task1", TaskStatus.success)
        task2_result = self._make_task_result("task2", TaskStatus.success)
        mock_execute_task.side_effect = [task1_result, task2_result]

        result = await flow_handler.run_flow(flow)

        self.assertEqual(
            result,
            FlowExecutionResult(
                flow_id="flow1",
                status=TaskStatus.failure,
                executed_tasks=[task1_result, task2_result],
                final_task="task1",
            ),
        )
        self.assertEqual(mock_execute_task.call_args_list, [call(flow.tasks[0]), call(flow.tasks[1])])

    @patch.object(flow_handler, "execute_task", new_callable=AsyncMock)
    async def test_run_flow_returns_failure_when_transition_target_is_missing_at_runtime(self, mock_execute_task: Mock):
        flow = self._make_flow(
            ["task1"],
            [
                self._make_condition("condition1", "task1", TaskStatus.success, "task2", "end"),
            ],
        )
        task1_result = self._make_task_result("task1", TaskStatus.success)
        mock_execute_task.return_value = task1_result

        result = await flow_handler.run_flow(flow)

        self.assertEqual(
            result,
            FlowExecutionResult(
                flow_id="flow1",
                status=TaskStatus.failure,
                executed_tasks=[task1_result],
                final_task="task1",
            ),
        )
        mock_execute_task.assert_called_once_with(flow.tasks[0])

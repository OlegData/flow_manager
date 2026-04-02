import unittest

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload
from sqlalchemy.pool import StaticPool

from web.app.flow import flow_repo
from web.app.flow.models import Base, ConditionModel, TaskModel
from web.app.schemas import (
    ConditionDefinition,
    FlowDefinition,
    FlowExecutionResult,
    TaskDefinition,
    TaskResult,
    TaskStatus,
)


class FlowRepoTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.engine = create_async_engine(  # pyright: ignore[reportUnannotatedClassAttribute, reportUninitializedInstanceVariable]
            "sqlite+aiosqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.session_factory = async_sessionmaker(bind=self.engine, class_=AsyncSession, autoflush=False, autocommit=False)  # pyright: ignore[reportUnannotatedClassAttribute, reportUninitializedInstanceVariable]
        self.session: AsyncSession = self.session_factory()  # pyright: ignore[reportUninitializedInstanceVariable]

    async def asyncTearDown(self) -> None:
        await self.session.close()
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await self.engine.dispose()

    def _make_flow(self) -> FlowDefinition:
        return FlowDefinition(
            id="flow1",
            name="flow",
            start_task="task1",
            tasks=[
                TaskDefinition(name="task1", description="description"),
                TaskDefinition(name="task2", description="description"),
            ],
            conditions=[
                ConditionDefinition(
                    name="condition1",
                    description="description",
                    outcome=TaskStatus.success,
                    source_task="task1",
                    target_task_success="task2",
                    target_task_failure="end",
                )
            ],
        )

    async def test_create_flow_saves_flow_with_tasks_and_conditions(self) -> None:
        flow = self._make_flow()

        result = await flow_repo.create_flow(self.session, flow)

        self.assertEqual(result, flow)
        flow_model = await self.session.scalar(
            select(flow_repo.FlowModel)
            .options(
                selectinload(flow_repo.FlowModel.tasks),
                selectinload(flow_repo.FlowModel.conditions),
            )
            .where(flow_repo.FlowModel.id == "flow1")
        )
        self.assertIsNotNone(flow_model)
        self.assertEqual(flow_model.name, "flow")
        self.assertEqual(flow_model.start_task, "task1")
        self.assertEqual(len(flow_model.tasks), 2)
        self.assertEqual(len(flow_model.conditions), 1)

    async def test_get_flow_returns_full_flow_definition(self) -> None:
        flow = self._make_flow()
        await flow_repo.create_flow(self.session, flow)

        result = await flow_repo.get_flow(self.session, "flow1")

        self.assertEqual(result, flow)

    async def test_get_flow_returns_none_when_missing(self) -> None:
        result = await flow_repo.get_flow(self.session, "missing")

        self.assertIsNone(result)

    async def test_create_task_saves_task(self) -> None:
        self.session.add(flow_repo.FlowModel(id="flow1", name="flow", start_task="task1"))  # pyright: ignore[reportPrivateLocalImportUsage]
        await self.session.commit()
        task = TaskModel(flow_id="flow1", name="task1", description="description")

        result = await flow_repo.create_task(self.session, task)

        self.assertEqual(result.name, "task1")
        self.assertEqual(result.description, "description")
        self.assertIsNotNone(result.id)

    async def test_create_task_saves_task_without_flow(self) -> None:
        task = TaskModel(flow_id=None, name="task1", description="description")

        result = await flow_repo.create_task(self.session, task)

        self.assertEqual(result.name, "task1")
        self.assertEqual(result.description, "description")
        self.assertIsNone(result.flow_id)
        self.assertIsNotNone(result.id)

    async def test_get_task_returns_task_definition(self) -> None:
        self.session.add(flow_repo.FlowModel(id="flow1", name="flow", start_task="task1"))  # pyright: ignore[reportPrivateLocalImportUsage]
        self.session.add(TaskModel(flow_id="flow1", name="task1", description="description"))
        await self.session.commit()

        result = await flow_repo.get_task(self.session, "task1")

        self.assertEqual(
            result,
            TaskDefinition(name="task1", description="description"),
        )

    async def test_get_task_returns_none_when_missing(self) -> None:
        result = await flow_repo.get_task(self.session, "missing")

        self.assertIsNone(result)

    async def test_create_condition_saves_condition(self) -> None:
        self.session.add(flow_repo.FlowModel(id="flow1", name="flow", start_task="task1"))  # pyright: ignore[reportPrivateLocalImportUsage]
        await self.session.commit()
        condition = ConditionModel(
            flow_id="flow1",
            name="condition1",
            description="description",
            outcome=TaskStatus.success,
            source_task="task1",
            target_task_success="task2",
            target_task_failure="end",
        )

        result = await flow_repo.create_condition(self.session, condition)

        self.assertEqual(result.name, "condition1")
        self.assertEqual(result.source_task, "task1")
        self.assertEqual(result.target_task_success, "task2")
        self.assertIsNotNone(result.id)

    async def test_create_condition_saves_condition_without_flow(self) -> None:
        condition = ConditionModel(
            flow_id=None,
            name="condition1",
            description="description",
            outcome=TaskStatus.success,
            source_task="task1",
            target_task_success="task2",
            target_task_failure="end",
        )

        result = await flow_repo.create_condition(self.session, condition)

        self.assertEqual(result.name, "condition1")
        self.assertEqual(result.source_task, "task1")
        self.assertEqual(result.target_task_success, "task2")
        self.assertIsNone(result.flow_id)
        self.assertIsNotNone(result.id)

    async def test_get_condition_returns_condition_definition(self) -> None:
        self.session.add(flow_repo.FlowModel(id="flow1", name="flow", start_task="task1"))  # pyright: ignore[reportPrivateLocalImportUsage]
        self.session.add(
            ConditionModel(
                flow_id="flow1",
                name="condition1",
                description="description",
                outcome=TaskStatus.success,
                source_task="task1",
                target_task_success="task2",
                target_task_failure="end",
            )
        )
        await self.session.commit()

        result = await flow_repo.get_condition(self.session, "condition1")

        self.assertEqual(
            result,
            ConditionDefinition(
                name="condition1",
                description="description",
                outcome=TaskStatus.success,
                source_task="task1",
                target_task_success="task2",
                target_task_failure="end",
            ),
        )

    async def test_get_condition_returns_none_when_missing(self) -> None:
        result = await flow_repo.get_condition(self.session, "missing")

        self.assertIsNone(result)

    async def test_create_flow_execution_saves_execution_result_payload(self) -> None:
        self.session.add(flow_repo.FlowModel(id="flow1", name="flow", start_task="task1"))  # pyright: ignore[reportPrivateLocalImportUsage]
        await self.session.commit()
        execution_result = FlowExecutionResult(
            flow_id="flow1",
            status=TaskStatus.failure,
            executed_tasks=[
                TaskResult(
                    name="task1",
                    status=TaskStatus.success,
                    data={"task1": TaskStatus.success},
                    message="task1 completed",
                ),
                TaskResult(
                    name="task2",
                    status=TaskStatus.failure,
                    data={"task2": TaskStatus.failure},
                    message="task2 failed",
                ),
            ],
            final_task="task2",
        )

        await flow_repo.create_flow_execution(self.session, execution_result)

        execution_model = await self.session.scalar(select(flow_repo.FlowExecutionModel))  # pyright: ignore[reportPrivateLocalImportUsage]

        self.assertIsNotNone(execution_model)
        self.assertEqual(execution_model.flow_id, "flow1")
        self.assertEqual(execution_model.status, TaskStatus.failure)
        self.assertEqual(execution_model.final_task, "task2")
        self.assertIsNotNone(execution_model.id)
        self.assertIn("executed_tasks", execution_model.result_payload)
        self.assertIn("task1", execution_model.result_payload)
        self.assertIn("task2", execution_model.result_payload)

    async def test_get_flow_executions_returns_saved_execution_results(self) -> None:
        self.session.add(flow_repo.FlowModel(id="flow1", name="flow", start_task="task1"))  # pyright: ignore[reportPrivateLocalImportUsage]
        await self.session.commit()
        execution_result = FlowExecutionResult(
            flow_id="flow1",
            status=TaskStatus.success,
            executed_tasks=[
                TaskResult(
                    name="task1",
                    status=TaskStatus.success,
                    data={"task1": TaskStatus.success},
                    message="task1 completed",
                ),
            ],
            final_task="task1",
        )
        await flow_repo.create_flow_execution(self.session, execution_result)

        result = await flow_repo.get_flow_executions(self.session, "flow1")

        self.assertEqual(result, [execution_result])

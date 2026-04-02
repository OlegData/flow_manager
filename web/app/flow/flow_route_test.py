import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from web.app.flow import flow_route
from web.app.flow.models import Base
from web.app.main import create_app
from web.app.schemas import FlowExecutionResult, TaskResult, TaskStatus


class FlowRouteIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_async_engine(
            "sqlite+aiosqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.session_factory = async_sessionmaker(bind=self.engine, class_=AsyncSession, autoflush=False, autocommit=False)
        import asyncio
        asyncio.run(self._create_all())

        self.app = create_app()

        async def override_get_session():
            session: AsyncSession = self.session_factory()
            try:
                yield session
            finally:
                await session.close()

        self.app.dependency_overrides[flow_route.get_session] = override_get_session
        self.client = TestClient(self.app)

        self.flow_payload = {
            "id": "flow1",
            "name": "demo-flow",
            "start_task": "task1",
            "tasks": [
                {"name": "task1", "description": "fetch"},
                {"name": "task2", "description": "process"},
                {"name": "task3", "description": "store"},
            ],
            "conditions": [
                {
                    "name": "condition1",
                    "description": "go to task2",
                    "outcome": "success",
                    "source_task": "task1",
                    "target_task_success": "task2",
                    "target_task_failure": "end",
                },
                {
                    "name": "condition2",
                    "description": "go to task3",
                    "outcome": "success",
                    "source_task": "task2",
                    "target_task_success": "task3",
                    "target_task_failure": "end",
                },
            ],
        }

    def tearDown(self) -> None:
        self.app.dependency_overrides.clear()
        import asyncio
        asyncio.run(self._drop_all())
        asyncio.run(self.engine.dispose())

    async def _create_all(self) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def _drop_all(self) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)

    @patch("web.app.flow.flow_route.flow_handler.run_flow", new_callable=AsyncMock)
    def test_flow_api_happy_path(self, mock_run_flow) -> None:
        mock_run_flow.return_value = FlowExecutionResult(
            flow_id="flow1",
            status=TaskStatus.success,
            executed_tasks=[
                TaskResult(
                    name="task1",
                    status=TaskStatus.success,
                    data={"task1": TaskStatus.success},
                    message="task1 completed",
                ),
                TaskResult(
                    name="task2",
                    status=TaskStatus.success,
                    data={"task2": TaskStatus.success},
                    message="task2 completed",
                ),
                TaskResult(
                    name="task3",
                    status=TaskStatus.success,
                    data={"task3": TaskStatus.success},
                    message="task3 completed",
                ),
            ],
            final_task="task3",
        )

        validate_response = self.client.post("/flows/validate", json=self.flow_payload)
        self.assertEqual(validate_response.status_code, 200)
        self.assertEqual(
            validate_response.json(),
            {"status": "valid", "errors": [], "flow_id": "flow1"},
        )

        create_response = self.client.post("/flows", json=self.flow_payload)
        self.assertEqual(create_response.status_code, 201)
        self.assertEqual(create_response.json(), self.flow_payload)

        list_response = self.client.get("/flows")
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(list_response.json(), [self.flow_payload])

        get_response = self.client.get("/flows/flow1")
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(get_response.json(), self.flow_payload)

        execute_response = self.client.post("/flows/flow1/execute")
        self.assertEqual(execute_response.status_code, 200)
        self.assertEqual(execute_response.json()["flow_id"], "flow1")
        self.assertEqual(execute_response.json()["status"], "success")
        self.assertEqual(execute_response.json()["final_task"], "task3")
        self.assertEqual(len(execute_response.json()["executed_tasks"]), 3)

        executions_response = self.client.get("/flows/flow1/executions")
        self.assertEqual(executions_response.status_code, 200)
        self.assertEqual(len(executions_response.json()), 1)
        self.assertEqual(executions_response.json()[0]["flow_id"], "flow1")
        self.assertEqual(executions_response.json()[0]["status"], "success")

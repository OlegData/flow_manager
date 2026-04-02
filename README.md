Flow Manager

Small FastAPI service for storing, validating, and executing flows.

## What It Does

A flow contains:

- `tasks`
- `conditions`
- `start_task`

The API lets you:

- validate a `FlowDefinition` before saving it
- save flows in SQLite
- execute a saved flow
- inspect execution history

## Local Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn web.app.main:app --host 0.0.0.0 --port 8000 --reload
```

Useful links:

- `http://localhost:8000/`
- `http://localhost:8000/health`
- `http://localhost:8000/docs`

## Docker

```bash
docker build -t flow-manager .
docker run --rm -p 8000:8000 flow-manager
```

## Example Flow

```bash
curl -X POST http://localhost:8000/flows/validate \
  -H "Content-Type: application/json" \
  -d '{
    "id": "flow1",
    "name": "demo-flow",
    "start_task": "task1",
    "tasks": [
      {"name": "task1", "description": "fetch"},
      {"name": "task2", "description": "process"},
      {"name": "task3", "description": "store"}
    ],
    "conditions": [
      {
        "name": "condition1",
        "description": "go to next task",
        "outcome": "success",
        "source_task": "task1",
        "target_task_success": "task2",
        "target_task_failure": "end"
      },
      {
        "name": "condition2",
        "description": "go to final task",
        "outcome": "success",
        "source_task": "task2",
        "target_task_success": "task3",
        "target_task_failure": "end"
      }
    ]
  }'
```

Example flow creation:

```bash
curl -X POST http://localhost:8000/flows \
  -H "Content-Type: application/json" \
  -d '{
    "id": "flow1",
    "name": "demo-flow",
    "start_task": "task1",
    "tasks": [
      {"name": "task1", "description": "fetch"},
      {"name": "task2", "description": "process"},
      {"name": "task3", "description": "store"}
    ],
    "conditions": [
      {
        "name": "condition1",
        "description": "go to next task",
        "outcome": "success",
        "source_task": "task1",
        "target_task_success": "task2",
        "target_task_failure": "end"
      },
      {
        "name": "condition2",
        "description": "go to final task",
        "outcome": "success",
        "source_task": "task2",
        "target_task_success": "task3",
        "target_task_failure": "end"
      }
    ]
  }'
```

Example flow execution:

```bash
curl -X POST http://localhost:8000/flows/flow1/execute
```

## How The API Works

The service works with a `FlowDefinition`.
A flow contains:

- `tasks`: the list of tasks available inside the flow
- `conditions`: transition rules between tasks
- `start_task`: the first task to start from

### Tasks

Each task describes a unit of work:

- `name`: task identifier
- `description`: optional human-readable description

Example:

```json
{
  "name": "task1",
  "description": "fetch data"
}
```

### Conditions

Each condition describes how the flow moves after a source task:

- `source_task`: the task this condition belongs to
- `outcome`: decides which transition field is used
- `target_task_success`: next task when the condition uses the success branch
- `target_task_failure`: next task when the condition uses the failure branch

Example:

```json
{
  "name": "condition1",
  "description": "transition after task1",
  "outcome": "success",
  "source_task": "task1",
  "target_task_success": "task2",
  "target_task_failure": "end"
}
```

### Flow

A flow combines all tasks and conditions into one executable definition.

Minimal example:

```json
{
  "id": "flow1",
  "name": "demo-flow",
  "start_task": "task1",
  "tasks": [
    {"name": "task1", "description": "fetch data"},
    {"name": "task2", "description": "process data"},
    {"name": "task3", "description": "store data"}
  ],
  "conditions": [
    {
      "name": "condition1",
      "description": "task1 to task2",
      "outcome": "success",
      "source_task": "task1",
      "target_task_success": "task2",
      "target_task_failure": "end"
    },
    {
      "name": "condition2",
      "description": "task2 to task3",
      "outcome": "success",
      "source_task": "task2",
      "target_task_success": "task3",
      "target_task_failure": "end"
    },
    {
      "name": "condition3",
      "description": "finish after task3",
      "outcome": "success",
      "source_task": "task3",
      "target_task_success": "end",
      "target_task_failure": "end"
    }
  ]
}
```


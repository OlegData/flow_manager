from fastapi import APIRouter, FastAPI
from web.app.flow import flow_route

router = APIRouter()


@router.get("/")
def root() -> dict[str, object]:
    return {
        "status": "ok",
        "links": {
            "root": "/",
            "health": "/health",
            "docs": "/docs",
            "flows": "/flows",
            "flow": "/flows/{flow_id}",
            "validate_flow": "/flows/validate",
            "execute_flow": "/flows/{flow_id}/execute",
            "executions": "/flows/{flow_id}/executions",
        },
    }


@router.get(path="/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


def register_routes(app: FastAPI) -> None:
    app.include_router(router)
    app.include_router(flow_route.router)

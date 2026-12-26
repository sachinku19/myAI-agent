from fastapi import APIRouter, Query, Request

router = APIRouter(prefix="/security", tags=["Security"])


@router.get("/audit", summary="List security policy audit log entries")
def list_audit_events(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
) -> list:
    return request.app.state.audit_logger.list_events(limit=limit)

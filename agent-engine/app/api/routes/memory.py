from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request

from app.memory.memory_schemas import (
    MemoryCreateRequest,
    MemoryRecord,
    MemorySettings,
    MemorySettingsUpdate,
    MemoryUpdateRequest,
)

router = APIRouter(prefix="/memory", tags=["Memory"])


@router.get("/settings", response_model=MemorySettings, summary="Get memory preferences")
def get_memory_settings(request: Request) -> MemorySettings:
    return request.app.state.memory_manager.get_settings()


@router.patch("/settings", response_model=MemorySettings, summary="Update memory preferences")
def update_memory_settings(payload: MemorySettingsUpdate, request: Request) -> MemorySettings:
    return request.app.state.memory_manager.update_settings(payload)


@router.get("/search", response_model=List[MemoryRecord], summary="Search approved memories")
def search_memories(
    request: Request,
    q: str = Query(default="", max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
) -> List[MemoryRecord]:
    items = request.app.state.memory_retriever.search_memories(q, limit=limit)
    return [MemoryRecord.model_validate(item) for item in items]


@router.get("", response_model=List[MemoryRecord], summary="List saved approved memories")
def list_memories(
    request: Request,
    category: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
) -> List[MemoryRecord]:
    items = request.app.state.memory_manager.list_memories(category=category, limit=limit)
    return [MemoryRecord.model_validate(item) for item in items]


@router.post("", response_model=MemoryRecord, status_code=201, summary="Save a user-approved memory")
def create_memory(payload: MemoryCreateRequest, request: Request) -> MemoryRecord:
    record = request.app.state.memory_manager.create_memory(
        content=payload.content,
        category=payload.category,
        tags=payload.tags,
        user_approved=payload.user_approved,
    )
    return MemoryRecord.model_validate(record)


@router.patch("/{memory_id}", response_model=MemoryRecord, summary="Update a saved memory")
def update_memory(
    memory_id: str,
    payload: MemoryUpdateRequest,
    request: Request,
) -> MemoryRecord:
    record = request.app.state.memory_manager.update_memory(
        memory_id=memory_id,
        content=payload.content,
        category=payload.category,
        tags=payload.tags,
    )
    return MemoryRecord.model_validate(record)


@router.delete("/{memory_id}", summary="Delete a single saved memory")
def delete_memory(memory_id: str, request: Request) -> dict:
    deleted = request.app.state.memory_manager.delete_memory(memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Memory '{memory_id}' not found.")
    return {"deleted": True, "memory_id": memory_id}


@router.delete("", summary="Clear all saved memories (requires confirm=true)")
def clear_memories(
    request: Request,
    confirm: bool = Query(default=False),
) -> dict:
    count = request.app.state.memory_manager.clear_all_memories(confirm=confirm)
    return {"cleared": True, "deleted_count": count}

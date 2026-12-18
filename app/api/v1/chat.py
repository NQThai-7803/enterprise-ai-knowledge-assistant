from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    enforce_chat_rate_limit,
    get_audit_context,
    get_chat_generation_service,
    get_current_user,
    get_grounded_answer_service,
)
from app.db.session import get_db_session
from app.models import User
from app.schemas.chat import (
    ActiveChatMessage,
    ChatAnswerResponse,
    ChatMessageCreate,
    ChatMessageStatusRead,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionSummary,
)
from app.schemas.common import DEFAULT_PAGE, DataResponse, ListResponse
from app.services.audit_service import AuditContext
from app.services.chat_generation_service import ChatGenerationService
from app.services.chat_session_service import ChatSessionService
from app.services.grounded_answer_service import GroundedAnswerService

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post(
    "/sessions",
    response_model=DataResponse[ChatSessionSummary],
    status_code=status.HTTP_201_CREATED,
)
async def create_chat_session(
    payload: ChatSessionCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> DataResponse[ChatSessionSummary]:
    chat_session = await ChatSessionService(session).create_session(
        payload=payload,
        current_user=current_user,
        audit_context=audit_context,
    )
    return DataResponse[ChatSessionSummary](
        data=ChatSessionSummary.from_session(chat_session),
        meta=None,
    )


@router.get("/sessions", response_model=ListResponse[ChatSessionSummary])
async def list_chat_sessions(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    page: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
    page_size: Annotated[int | None, Query(ge=1)] = None,
    include_archived: bool = False,
) -> ListResponse[ChatSessionSummary]:
    rows, meta = await ChatSessionService(session).list_sessions(
        current_user=current_user,
        page=page,
        page_size=page_size,
        include_archived=include_archived,
    )
    return ListResponse[ChatSessionSummary](
        data=[ChatSessionSummary.from_session_row(row) for row in rows],
        meta=meta,
    )


# @router.get("/sessions/{session_id}", response_model=DataResponse[ChatSessionDetail])
# @router.delete(
#     "/sessions/{session_id}",
#     status_code=status.HTTP_204_NO_CONTENT,
#     response_model=None,
# )
# async def delete_chat_session(
#     session_id: UUID,
#     current_user: Annotated[User, Depends(get_current_user)],
#     session: Annotated[AsyncSession, Depends(get_db_session)],
#     audit_context: Annotated[AuditContext, Depends(get_audit_context)],
# ) -> None:
#     await ChatSessionService(session).delete_session(
#         session_id=session_id,
#         current_user=current_user,
#         audit_context=audit_context,
#     )
# async def read_chat_session(
#     session_id: UUID,
#     current_user: Annotated[User, Depends(get_current_user)],
#     session: Annotated[AsyncSession, Depends(get_db_session)],
#     message_page: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
#     message_page_size: Annotated[int | None, Query(ge=1)] = None,
# ) -> DataResponse[ChatSessionDetail]:
#     detail = await ChatSessionService(session).get_session_detail(
#         session_id=session_id,
#         current_user=current_user,
#         message_page=message_page,
#         message_page_size=message_page_size,
#     )
#     return DataResponse[ChatSessionDetail](
#         data=ChatSessionDetail.from_parts(
#             chat_session=detail.chat_session,
#             messages=detail.messages,
#             citations_by_message_id=detail.citations_by_message_id,
#             message_pagination=detail.message_pagination,
#         ),
#         meta=None,
#     )


@router.get(
    "/sessions/{session_id}",
    response_model=DataResponse[ChatSessionDetail],
)
async def read_chat_session(
    session_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    message_page: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
    message_page_size: Annotated[int | None, Query(ge=1)] = None,
) -> DataResponse[ChatSessionDetail]:
    detail = await ChatSessionService(session).get_session_detail(
        session_id=session_id,
        current_user=current_user,
        message_page=message_page,
        message_page_size=message_page_size,
    )

    return DataResponse[ChatSessionDetail](
        data=ChatSessionDetail.from_parts(
            chat_session=detail.chat_session,
            messages=detail.messages,
            citations_by_message_id=detail.citations_by_message_id,
            feedback_by_message_id=detail.feedback_by_message_id,
            readable_titles=detail.readable_titles,
            message_pagination=detail.message_pagination,
        ),
        meta=None,
    )


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_chat_session(
    session_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> None:
    await ChatSessionService(session).delete_session(
        session_id=session_id,
        current_user=current_user,
        audit_context=audit_context,
    )


_SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}
# A Redis Stream entry id, as the events carry it in their SSE ``id``.
_EVENT_ID_PATTERN = r"^[0-9]{1,20}-[0-9]{1,20}$"


@router.post(
    "/sessions/{session_id}/messages/stream",
    status_code=status.HTTP_200_OK,
    response_class=StreamingResponse,
)
async def stream_chat_message(
    request: Request,
    session_id: UUID,
    payload: ChatMessageCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    generation: Annotated[ChatGenerationService, Depends(get_chat_generation_service)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
    include_status: bool = False,
) -> StreamingResponse:
    """BR-17: the answer runs as a job; this stream only reads its events."""
    await enforce_chat_rate_limit(request, current_user)
    submitted = await generation.submit(
        current_user=current_user,
        session_id=session_id,
        question=payload.content,
        audit_context=audit_context,
    )
    return StreamingResponse(
        generation.relay(
            request=request,
            current_user=current_user,
            message_id=submitted.assistant_message_id,
            after=None,
            include_status=include_status,
        ),
        media_type="text/event-stream",
        headers=_SSE_HEADERS,
    )


@router.get(
    "/messages/{message_id}/events",
    status_code=status.HTTP_200_OK,
    response_class=StreamingResponse,
)
async def read_chat_message_events(
    request: Request,
    message_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    generation: Annotated[ChatGenerationService, Depends(get_chat_generation_service)],
    after: Annotated[str | None, Query(pattern=_EVENT_ID_PATTERN)] = None,
    last_event_id: Annotated[
        str | None, Header(alias="Last-Event-ID", pattern=_EVENT_ID_PATTERN)
    ] = None,
) -> StreamingResponse:
    """BR-17: resume an answer's events after an id, or its snapshot once they expired."""
    await generation.ensure_owned(current_user=current_user, message_id=message_id)
    return StreamingResponse(
        generation.relay(
            request=request,
            current_user=current_user,
            message_id=message_id,
            after=last_event_id or after,
            include_status=True,
        ),
        media_type="text/event-stream",
        headers=_SSE_HEADERS,
    )


@router.get("/active", response_model=DataResponse[list[ActiveChatMessage]])
async def list_active_chat_messages(
    current_user: Annotated[User, Depends(get_current_user)],
    generation: Annotated[ChatGenerationService, Depends(get_chat_generation_service)],
) -> DataResponse[list[ActiveChatMessage]]:
    """BR-17: the current user's answers still PENDING or STREAMING (at most one)."""
    active = await generation.list_active(current_user=current_user)
    return DataResponse[list[ActiveChatMessage]](data=active, meta=None)


@router.post("/messages/{message_id}/cancel", response_model=DataResponse[ChatMessageStatusRead])
async def cancel_chat_message(
    message_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    generation: Annotated[ChatGenerationService, Depends(get_chat_generation_service)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> DataResponse[ChatMessageStatusRead]:
    result = await generation.cancel(
        current_user=current_user, message_id=message_id, audit_context=audit_context
    )
    return DataResponse[ChatMessageStatusRead](data=result, meta=None)


@router.post(
    "/sessions/{session_id}/messages",
    response_model=DataResponse[ChatAnswerResponse],
    status_code=status.HTTP_201_CREATED,
)
async def submit_chat_message(
    request: Request,
    session_id: UUID,
    payload: ChatMessageCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    answer_service: Annotated[GroundedAnswerService, Depends(get_grounded_answer_service)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> DataResponse[ChatAnswerResponse]:
    await enforce_chat_rate_limit(request, current_user)
    result = await answer_service.answer_question(
        current_user=current_user,
        session_id=session_id,
        question=payload.content,
        audit_context=audit_context,
    )
    return DataResponse[ChatAnswerResponse](
        data=ChatAnswerResponse.from_result(result),
        meta=None,
    )

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    enforce_upload_rate_limit,
    get_audit_context,
    get_current_user,
    get_document_processing_enqueue,
    get_document_upload_limits,
    require_admin,
    require_manager_or_admin,
)
from app.audit.events import AuditEventType
from app.db.session import get_db_session
from app.document_processing.document_types import SUPPORTED_DOCUMENT_TYPES
from app.models import (
    Document,
    DocumentAccessScope,
    DocumentLifecycleStatus,
    DocumentStatus,
    User,
)
from app.schemas.common import (
    DEFAULT_PAGE,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    DataResponse,
    ListResponse,
)
from app.schemas.document import (
    AdminDocumentResponse,
    DocumentDetailResponse,
    DocumentListItem,
    DocumentPermissionCreate,
    DocumentPermissionResponse,
    DocumentPermissionUpdate,
    DocumentSafeResponse,
    DocumentStatusResponse,
    DocumentUpdate,
    DocumentUploadFileType,
    DocumentUploadLimitsResponse,
    DocumentUploadResponse,
    document_view,
)
from app.services.audit_service import AuditContext
from app.services.display_names import admin_display_names
from app.services.document_permission_service import DocumentPermissionService
from app.services.document_service import (
    DocumentDownload,
    DocumentService,
    DocumentUploadLimits,
    EnqueueDocumentProcessing,
)
from app.storage.base import FileStorage
from app.storage.factory import get_file_storage

router = APIRouter(prefix="/documents", tags=["Documents"])

# BR-4 option (a): an Admin caller gets AdminDocumentResponse (with names), others the base item.
DocumentUploadView = DocumentUploadResponse | AdminDocumentResponse
DocumentListView = DocumentListItem | AdminDocumentResponse
DocumentDetailView = DocumentDetailResponse | AdminDocumentResponse


async def _views(
    cls: type[DocumentSafeResponse],
    documents: list[Document],
    session: AsyncSession,
    current_user: User,
) -> list[DocumentSafeResponse]:
    """What the caller may see of these Documents; every endpoint that returns one uses it."""
    names = await admin_display_names(
        session,
        current_user=current_user,
        user_ids=[document.uploaded_by for document in documents],
        department_ids=[document.department_id for document in documents],
    )
    viewable_ids = await DocumentService(session).viewable_predecessor_ids(
        documents, current_user=current_user
    )
    return [
        document_view(
            cls, d, current_user_id=current_user.id, viewable_ids=viewable_ids, names=names
        )
        for d in documents
    ]


@router.post(
    "/upload",
    response_model=DataResponse[DocumentUploadView],
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(
    request: Request,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form(max_length=255)],
    access_scope: Annotated[DocumentAccessScope, Form()],
    current_user: Annotated[User, Depends(require_manager_or_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    storage: Annotated[FileStorage, Depends(get_file_storage)],
    upload_limits: Annotated[DocumentUploadLimits, Depends(get_document_upload_limits)],
    enqueue_processing: Annotated[
        EnqueueDocumentProcessing, Depends(get_document_processing_enqueue)
    ],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
    description: Annotated[str | None, Form()] = None,
    department_id: Annotated[UUID | None, Form()] = None,
    document_code: Annotated[str | None, Form(max_length=128)] = None,
    document_version: Annotated[str | None, Form(max_length=64)] = None,
    effective_from: Annotated[date | None, Form()] = None,
    effective_to: Annotated[date | None, Form()] = None,
    lifecycle_status: Annotated[DocumentLifecycleStatus, Form()] = DocumentLifecycleStatus.ACTIVE,
    supersedes_document_id: Annotated[UUID | None, Form()] = None,
) -> DataResponse[DocumentUploadView]:
    await enforce_upload_rate_limit(request, current_user)
    document = await DocumentService(
        session,
        storage=storage,
        upload_limits=upload_limits,
        enqueue_processing=enqueue_processing,
    ).upload_document(
        file=file,
        title=title,
        description=description,
        access_scope=access_scope,
        department_id=department_id,
        current_user=current_user,
        audit_context=audit_context,
        document_code=document_code,
        document_version=document_version,
        effective_from=effective_from,
        effective_to=effective_to,
        lifecycle_status=lifecycle_status,
        supersedes_document_id=supersedes_document_id,
    )
    return DataResponse[DocumentUploadView](
        data=(await _views(DocumentUploadResponse, [document], session, current_user))[0],
        meta=None,
    )


@router.get("/upload-limits", response_model=DataResponse[DocumentUploadLimitsResponse])
async def get_upload_limits(
    _current_user: Annotated[User, Depends(require_manager_or_admin)],
    upload_limits: Annotated[DocumentUploadLimits, Depends(get_document_upload_limits)],
) -> DataResponse[DocumentUploadLimitsResponse]:
    """BR-19: what POST /documents/upload enforces, so the page never shows its own copy."""
    return DataResponse[DocumentUploadLimitsResponse](
        data=DocumentUploadLimitsResponse(
            max_upload_size_mb=upload_limits.max_upload_size_bytes // (1024 * 1024),
            file_types=[
                DocumentUploadFileType(
                    mime_type=file_type.mime_type, extensions=list(file_type.extensions)
                )
                for file_type in SUPPORTED_DOCUMENT_TYPES.values()
            ],
        ),
        meta=None,
    )


@router.get("", response_model=ListResponse[DocumentListView])
async def list_documents(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    page: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    search: Annotated[str | None, Query(max_length=200)] = None,
    status_filter: Annotated[DocumentStatus | None, Query(alias="status")] = None,
    access_scope: DocumentAccessScope | None = None,
    department_id: UUID | None = None,
    sort_by: str = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
) -> ListResponse[DocumentListView]:
    documents, meta = await DocumentService(session).list_documents(
        current_user=current_user,
        page=page,
        page_size=page_size,
        search=search,
        status=status_filter,
        access_scope=access_scope,
        department_id=department_id,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return ListResponse[DocumentListView](
        data=await _views(DocumentListItem, documents, session, current_user),
        meta=meta,
    )


@router.get("/{document_id}/status", response_model=DataResponse[DocumentStatusResponse])
async def get_document_status(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DataResponse[DocumentStatusResponse]:
    service = DocumentService(session)
    document = await service.get_document_status(
        document_id=document_id,
        current_user=current_user,
    )
    return DataResponse[DocumentStatusResponse](
        data=DocumentStatusResponse.from_document(
            document,
            can_manage=await service.can_manage(document, current_user=current_user),
        ),
        meta=None,
    )


@router.post(
    "/{document_id}/reprocess",
    response_model=DataResponse[DocumentStatusResponse],
    status_code=status.HTTP_202_ACCEPTED,
)
async def reprocess_document(
    request: Request,
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    enqueue_processing: Annotated[
        EnqueueDocumentProcessing, Depends(get_document_processing_enqueue)
    ],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> DataResponse[DocumentStatusResponse]:
    await enforce_upload_rate_limit(request, current_user)
    service = DocumentService(session, enqueue_processing=enqueue_processing)
    document = await service.reprocess_document(
        document_id=document_id,
        current_user=current_user,
        audit_context=audit_context,
    )
    return DataResponse[DocumentStatusResponse](
        data=DocumentStatusResponse.from_document(
            document,
            can_manage=await service.can_manage(document, current_user=current_user),
        ),
        meta=None,
    )


@router.get("/{document_id}/download")
async def download_document(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    storage: Annotated[FileStorage, Depends(get_file_storage)],
    upload_limits: Annotated[DocumentUploadLimits, Depends(get_document_upload_limits)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> StreamingResponse:
    download = await DocumentService(
        session,
        storage=storage,
        upload_limits=upload_limits,
    ).get_document_download(
        document_id=document_id,
        current_user=current_user,
        audit_context=audit_context,
    )
    return _file_response(download, disposition="attachment")


@router.get("/{document_id}/preview")
async def preview_document(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    storage: Annotated[FileStorage, Depends(get_file_storage)],
    upload_limits: Annotated[DocumentUploadLimits, Depends(get_document_upload_limits)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> StreamingResponse:
    """BR-2: the same bytes and access rules as download, shown inline."""
    download = await DocumentService(
        session,
        storage=storage,
        upload_limits=upload_limits,
    ).get_document_download(
        document_id=document_id,
        current_user=current_user,
        audit_context=audit_context,
        event_type=AuditEventType.DOCUMENT_VIEWED,
    )
    return _file_response(download, disposition="inline")


def _file_response(download: DocumentDownload, *, disposition: str) -> StreamingResponse:
    return StreamingResponse(
        download.chunks,
        media_type=download.media_type,
        headers={
            "Content-Disposition": f'{disposition}; filename="{download.filename}"',
            "Content-Length": str(download.file_size),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.get(
    "/{document_id}/permissions",
    response_model=DataResponse[list[DocumentPermissionResponse]],
)
async def list_document_permissions(
    document_id: UUID,
    current_user: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DataResponse[list[DocumentPermissionResponse]]:
    permissions = await DocumentPermissionService(session).list_permissions(document_id=document_id)
    return DataResponse[list[DocumentPermissionResponse]](
        data=[DocumentPermissionResponse.from_permission(permission) for permission in permissions],
        meta=None,
    )


@router.post(
    "/{document_id}/permissions",
    response_model=DataResponse[DocumentPermissionResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_document_permission(
    document_id: UUID,
    payload: DocumentPermissionCreate,
    current_user: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> DataResponse[DocumentPermissionResponse]:
    permission = await DocumentPermissionService(session).create_permission(
        document_id=document_id,
        payload=payload,
        current_user=current_user,
        audit_context=audit_context,
    )
    return DataResponse[DocumentPermissionResponse](
        data=DocumentPermissionResponse.from_permission(permission),
        meta=None,
    )


@router.patch(
    "/{document_id}/permissions/{permission_id}",
    response_model=DataResponse[DocumentPermissionResponse],
)
async def update_document_permission(
    document_id: UUID,
    permission_id: UUID,
    payload: DocumentPermissionUpdate,
    current_user: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> DataResponse[DocumentPermissionResponse]:
    permission = await DocumentPermissionService(session).update_permission(
        document_id=document_id,
        permission_id=permission_id,
        payload=payload,
        current_user=current_user,
        audit_context=audit_context,
    )
    return DataResponse[DocumentPermissionResponse](
        data=DocumentPermissionResponse.from_permission(permission),
        meta=None,
    )


@router.delete(
    "/{document_id}/permissions/{permission_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_document_permission(
    document_id: UUID,
    permission_id: UUID,
    current_user: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> Response:
    await DocumentPermissionService(session).delete_permission(
        document_id=document_id,
        permission_id=permission_id,
        current_user=current_user,
        audit_context=audit_context,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{document_id}", response_model=DataResponse[DocumentDetailView])
async def get_document_detail(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DataResponse[DocumentDetailView]:
    document = await DocumentService(session).get_document_detail(
        document_id=document_id,
        current_user=current_user,
    )
    return DataResponse[DocumentDetailView](
        data=(await _views(DocumentDetailResponse, [document], session, current_user))[0],
        meta=None,
    )


@router.patch("/{document_id}", response_model=DataResponse[DocumentDetailView])
async def update_document(
    document_id: UUID,
    payload: DocumentUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> DataResponse[DocumentDetailView]:
    document = await DocumentService(session).update_document(
        document_id=document_id,
        payload=payload,
        current_user=current_user,
        audit_context=audit_context,
    )
    return DataResponse[DocumentDetailView](
        data=(await _views(DocumentDetailResponse, [document], session, current_user))[0],
        meta=None,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    audit_context: Annotated[AuditContext, Depends(get_audit_context)],
) -> Response:
    await DocumentService(session).soft_delete_document(
        document_id=document_id,
        current_user=current_user,
        audit_context=audit_context,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

from __future__ import annotations

from collections.abc import Collection
from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import (
    Document,
    DocumentAccessScope,
    DocumentLifecycleStatus,
    DocumentPermission,
    DocumentPermissionLevel,
    DocumentStatus,
)

if TYPE_CHECKING:
    from app.services.display_names import DisplayNames


class DocumentUploadMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=255)
    description: str | None = None
    document_code: str | None = Field(default=None, max_length=128)
    document_version: str | None = Field(default=None, max_length=64)
    effective_from: date | None = None
    effective_to: date | None = None

    @model_validator(mode="after")
    def validate_effective_dates(self) -> DocumentUploadMetadata:
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("effective_to must not precede effective_from.")
        return self

    access_scope: DocumentAccessScope
    department_id: UUID | None = None

    @field_validator("title", mode="before")
    @classmethod
    def trim_title(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        if not value:
            msg = "Document title must not be empty."
            raise ValueError(msg)
        return value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class DocumentSafeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str | None
    document_code: str | None
    document_version: str | None
    effective_from: date | None
    effective_to: date | None
    lifecycle_status: DocumentLifecycleStatus
    supersedes_document_id: UUID | None

    @field_validator("lifecycle_status", mode="before")
    @classmethod
    def default_missing_lifecycle_status(cls, value: object) -> object:
        return value or DocumentLifecycleStatus.ACTIVE

    original_filename: str
    mime_type: str
    file_size: int
    status: DocumentStatus
    access_scope: DocumentAccessScope
    department_id: UUID | None
    uploaded_by: UUID
    created_at: datetime
    updated_at: datetime
    # BR-4: whether the caller uploaded this Document; for every caller who can view it.
    uploaded_by_me: bool = False

    @classmethod
    def from_document(
        cls,
        document: Document,
        *,
        current_user_id: UUID | None = None,
        viewable_ids: Collection[UUID] = (),
    ):
        view = cls.model_validate(document)
        view.uploaded_by_me = document.uploaded_by == current_user_id
        # A link to a Document the caller cannot view would tell them that it exists.
        if view.supersedes_document_id not in viewable_ids:
            view.supersedes_document_id = None
        return view


class DocumentUploadResponse(DocumentSafeResponse):
    pass


class DocumentListItem(DocumentSafeResponse):
    pass


class DocumentDetailResponse(DocumentSafeResponse):
    pass


class DocumentStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: DocumentStatus
    error_message: str | None
    # BR-7: a stable code for why processing failed (API_SPEC §7); null unless FAILED.
    error_code: str | None = None
    updated_at: datetime
    # Whether the caller may POST /documents/{id}/reprocess now: FAILED, and theirs to manage.
    can_reprocess: bool = False
    # Whether the caller may DELETE /documents/{id}.
    can_delete: bool = False

    @classmethod
    def from_document(cls, document: Document, *, can_manage: bool) -> DocumentStatusResponse:
        view = cls.model_validate(document)
        view.can_reprocess = can_manage and document.status == DocumentStatus.FAILED
        view.can_delete = can_manage
        return view


class DocumentUploadFileType(BaseModel):
    mime_type: str
    extensions: list[str]


class DocumentUploadLimitsResponse(BaseModel):
    max_upload_size_mb: int
    file_types: list[DocumentUploadFileType]


class DocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=255)
    description: str | None = None
    document_code: str | None = Field(default=None, max_length=128)
    document_version: str | None = Field(default=None, max_length=64)
    effective_from: date | None = None
    effective_to: date | None = None
    lifecycle_status: DocumentLifecycleStatus | None = None
    supersedes_document_id: UUID | None = None
    access_scope: DocumentAccessScope | None = None
    department_id: UUID | None = None

    @field_validator("title", mode="before")
    @classmethod
    def trim_title(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is not None and not value:
            msg = "Document title must not be empty."
            raise ValueError(msg)
        return value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @model_validator(mode="after")
    def reject_empty_payload(self) -> DocumentUpdate:
        if not self.model_fields_set:
            msg = "At least one field must be provided."
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def validate_effective_dates(self) -> DocumentUpdate:
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("effective_to must not precede effective_from.")
        if self.supersedes_document_id is not None:
            # A document may be linked to a predecessor, but never to itself;
            # the service performs the request/document-level validation.
            return self
        return self


class DocumentPermissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID | None = None
    department_id: UUID | None = None
    permission: DocumentPermissionLevel

    @model_validator(mode="after")
    def require_exactly_one_grantee(self) -> DocumentPermissionCreate:
        if (self.user_id is None) == (self.department_id is None):
            msg = "Exactly one grantee must be provided."
            raise ValueError(msg)
        return self


class DocumentPermissionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    permission: DocumentPermissionLevel


class DocumentPermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    user_id: UUID | None
    department_id: UUID | None
    permission: DocumentPermissionLevel
    created_by: UUID
    created_at: datetime

    @classmethod
    def from_permission(
        cls,
        document_permission: DocumentPermission,
    ) -> DocumentPermissionResponse:
        return cls.model_validate(document_permission)


class AdminDocumentResponse(DocumentSafeResponse):
    """BR-4 option (a): the names an Admin caller sees. Other roles get DocumentSafeResponse
    without these keys; both fields are required so a response without them never parses as
    this model."""

    uploaded_by_name: str | None
    department_name: str | None


def document_view(
    cls: type[DocumentSafeResponse],
    document: Document,
    *,
    current_user_id: UUID,
    viewable_ids: Collection[UUID],
    names: DisplayNames | None,
) -> DocumentSafeResponse:
    view = cls.from_document(document, current_user_id=current_user_id, viewable_ids=viewable_ids)
    if names is None:
        return view
    return AdminDocumentResponse(
        **view.model_dump(),
        uploaded_by_name=names.user(document.uploaded_by),
        department_name=names.department(document.department_id),
    )

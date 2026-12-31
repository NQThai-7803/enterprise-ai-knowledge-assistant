from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql import ColumnElement

from app.core.permissions import build_accessible_document_filter, choose_highest_permission
from app.models import (
    Department,
    Document,
    DocumentAccessScope,
    DocumentLifecycleStatus,
    DocumentPermission,
    DocumentPermissionLevel,
    DocumentStatus,
    User,
)
from app.retrieval.authority import answer_document_filter

DOCUMENT_SORT_FIELDS = {
    "title": Document.title,
    "status": Document.status,
    "created_at": Document.created_at,
    "updated_at": Document.updated_at,
    "file_size": Document.file_size,
}


async def create(
    session: AsyncSession,
    *,
    title: str,
    description: str | None,
    original_filename: str,
    storage_key: str,
    mime_type: str,
    file_size: int,
    checksum_sha256: str,
    access_scope: DocumentAccessScope,
    department_id: UUID | None,
    uploaded_by: UUID,
    document_code: str | None = None,
    document_version: str | None = None,
    effective_from=None,
    effective_to=None,
    lifecycle_status: DocumentLifecycleStatus = DocumentLifecycleStatus.ACTIVE,
    supersedes_document_id: UUID | None = None,
) -> Document:
    document = Document(
        title=title,
        description=description,
        document_code=document_code,
        document_version=document_version,
        effective_from=effective_from,
        effective_to=effective_to,
        lifecycle_status=lifecycle_status,
        supersedes_document_id=supersedes_document_id,
        original_filename=original_filename,
        storage_key=storage_key,
        mime_type=mime_type,
        file_size=file_size,
        checksum_sha256=checksum_sha256,
        status=DocumentStatus.UPLOADED,
        access_scope=access_scope,
        department_id=department_id,
        uploaded_by=uploaded_by,
        error_message=None,
        is_deleted=False,
    )
    session.add(document)
    return document


async def get_active_duplicate_by_uploader_and_checksum(
    session: AsyncSession,
    *,
    uploaded_by: UUID,
    checksum_sha256: str,
) -> Document | None:
    statement = select(Document).where(
        Document.uploaded_by == uploaded_by,
        Document.checksum_sha256 == checksum_sha256,
        Document.is_deleted.is_(False),
    )
    return await session.scalar(statement)


async def list_accessible_documents(
    session: AsyncSession,
    *,
    current_user: User,
    limit: int,
    offset: int,
    search: str | None = None,
    status: DocumentStatus | None = None,
    access_scope: DocumentAccessScope | None = None,
    department_id: UUID | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> list[Document]:
    sort_column = DOCUMENT_SORT_FIELDS[sort_by]
    order_by = sort_column.desc() if sort_order == "desc" else sort_column.asc()
    id_order_by = Document.id.desc() if sort_order == "desc" else Document.id.asc()
    statement = (
        select(Document)
        .where(
            build_accessible_document_filter(current_user),
            *_document_filter_conditions(
                search=search,
                status=status,
                access_scope=access_scope,
                department_id=department_id,
            ),
        )
        .order_by(order_by, id_order_by)
        .limit(limit)
        .offset(offset)
    )
    return list(await session.scalars(statement))


async def count_accessible_documents(
    session: AsyncSession,
    *,
    current_user: User,
    search: str | None = None,
    status: DocumentStatus | None = None,
    access_scope: DocumentAccessScope | None = None,
    department_id: UUID | None = None,
) -> int:
    statement = (
        select(func.count())
        .select_from(Document)
        .where(
            build_accessible_document_filter(current_user),
            *_document_filter_conditions(
                search=search,
                status=status,
                access_scope=access_scope,
                department_id=department_id,
            ),
        )
    )
    return await session.scalar(statement) or 0


async def get_accessible_by_id(
    session: AsyncSession,
    *,
    document_id: UUID,
    current_user: User,
) -> Document | None:
    statement = select(Document).where(
        Document.id == document_id,
        build_accessible_document_filter(current_user),
    )
    return await session.scalar(statement)


async def accessible_titles_by_id(
    session: AsyncSession, *, document_ids: set[UUID], current_user: User
) -> dict[UUID, str]:
    """T10: the current title of each document the user may read now; the others are left out."""
    if not document_ids:
        return {}
    rows = await session.execute(
        select(Document.id, Document.title).where(
            Document.id.in_(document_ids), build_accessible_document_filter(current_user)
        )
    )
    return {row.id: row.title for row in rows}


async def get_by_id_including_deleted(
    session: AsyncSession,
    document_id: UUID,
) -> Document | None:
    return await session.get(Document, document_id)


async def get_active_by_id(
    session: AsyncSession,
    document_id: UUID,
) -> Document | None:
    statement = select(Document).where(
        Document.id == document_id,
        Document.is_deleted.is_(False),
    )
    return await session.scalar(statement)


async def get_effective_direct_permission(
    session: AsyncSession,
    *,
    document_id: UUID,
    user_id: UUID,
    department_id: UUID | None,
) -> DocumentPermissionLevel | None:
    conditions = [DocumentPermission.user_id == user_id]
    if department_id is not None:
        conditions.append(DocumentPermission.department_id == department_id)
    statement = select(DocumentPermission.permission).where(
        DocumentPermission.document_id == document_id,
        or_(*conditions),
    )
    permissions = set(await session.scalars(statement))
    return choose_highest_permission(permissions)


async def count_documents_by_department(
    session: AsyncSession,
    department_id: UUID,
) -> int:
    statement = (
        select(func.count()).select_from(Document).where(Document.department_id == department_id)
    )
    return await session.scalar(statement) or 0


def _document_filter_conditions(
    *,
    search: str | None,
    status: DocumentStatus | None,
    access_scope: DocumentAccessScope | None,
    department_id: UUID | None,
) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if search:
        search_term = f"%{search.strip()}%"
        conditions.append(
            or_(
                Document.title.ilike(search_term),
                Document.original_filename.ilike(search_term),
                Document.description.ilike(search_term),
                Document.document_code.ilike(search_term),  # BR-1: by code, inside the same filters
            )
        )
    if status is not None:
        conditions.append(Document.status == status)
    if access_scope is not None:
        conditions.append(Document.access_scope == access_scope)
    if department_id is not None:
        conditions.append(Document.department_id == department_id)
    return conditions


async def labels_by_id(session: AsyncSession, document_ids: set[UUID]) -> dict[UUID, str]:
    """BR-11: a Document's code, else its title (soft-deleted ones included); never its text."""
    if not document_ids:
        return {}
    rows = await session.execute(
        select(Document.id, func.coalesce(Document.document_code, Document.title)).where(
            Document.id.in_(document_ids)
        )
    )
    return {key: value for key, value in rows.all()}


@dataclass(frozen=True, slots=True)
class VersionFacts:
    """DEC-044: what a source needs to say about its version; never its text."""

    code: str | None
    version: str | None
    title: str
    department: str | None
    effective_from: date | None
    effective_to: date | None
    lifecycle: str
    supersedes_id: UUID | None
    # version_chains only: every member of the chain it replaces, directly or through others.
    replaces: frozenset[UUID] = frozenset()


async def version_facts_by_id(
    session: AsyncSession, document_ids: set[UUID]
) -> dict[UUID, VersionFacts]:
    """The version facts of documents already retrieved for the user (so already permitted)."""
    if not document_ids:
        return {}
    rows = await session.execute(
        select(
            Document.id,
            Document.document_code,
            Document.document_version,
            Document.title,
            Department.name,
            Document.effective_from,
            Document.effective_to,
            Document.lifecycle_status,
            Document.supersedes_document_id,
        )
        .outerjoin(Department, Department.id == Document.department_id)
        .where(Document.id.in_(document_ids))
    )
    return {
        row[0]: VersionFacts(
            code=row[1],
            version=row[2],
            title=row[3],
            department=row[4],
            effective_from=row[5],
            effective_to=row[6],
            lifecycle=getattr(row[7], "value", str(row[7])),
            supersedes_id=row[8],
        )
        for row in rows.all()
    }


async def version_chains(
    session: AsyncSession, document_ids: set[UUID] | None, *, current_user: User
) -> dict[UUID, VersionFacts]:
    """docs/design/version-retrieval.md: the facts of every version of these documents that an
    answer to this user may use; None: of every document that has another version. A version they
    may not read is walked through inside the query, and nothing about it is returned;
    `supersedes_id` could name one, so it stays None."""
    if document_ids is not None and not document_ids:
        return {}
    link = aliased(Document)
    # UNION drops repeated rows, so a loop of versions ends.
    start = (
        Document.supersedes_document_id.is_not(None)
        if document_ids is None
        else Document.id.in_(document_ids)
    )
    chain = select(Document.id).where(start).cte("chain", recursive=True)
    chain = chain.union(
        select(case((link.id == chain.c.id, link.supersedes_document_id), else_=link.id)).where(
            link.supersedes_document_id.is_not(None),
            or_(link.id == chain.c.id, link.supersedes_document_id == chain.c.id),
        )
    )
    in_chain = select(chain.c.id)
    replaced = (
        select(Document.id.label("newer"), Document.supersedes_document_id.label("older"))
        .where(Document.id.in_(in_chain), Document.supersedes_document_id.is_not(None))
        .cte("replaced", recursive=True)
    )
    replaced = replaced.union(
        select(replaced.c.newer, link.supersedes_document_id).where(
            link.id == replaced.c.older, link.supersedes_document_id.is_not(None)
        )
    )
    usable = (
        Document.id.in_(in_chain),
        Document.status == DocumentStatus.READY,
        build_accessible_document_filter(current_user),
        answer_document_filter(),
    )
    older = (
        select(replaced.c.newer, replaced.c.older)
        .where(replaced.c.older.in_(select(Document.id).where(*usable)))
        .subquery()
    )
    rows = await session.execute(
        select(
            Document.id,
            Document.document_code,
            Document.document_version,
            Document.title,
            Department.name,
            Document.effective_from,
            Document.effective_to,
            Document.lifecycle_status,
            older.c.older,
        )
        .outerjoin(Department, Department.id == Document.department_id)
        .outerjoin(older, older.c.newer == Document.id)
        .where(*usable)
    )
    facts: dict[UUID, VersionFacts] = {}
    for row in rows.all():
        known = facts.get(row[0])
        facts[row[0]] = VersionFacts(
            code=row[1],
            version=row[2],
            title=row[3],
            department=row[4],
            effective_from=row[5],
            effective_to=row[6],
            lifecycle=getattr(row[7], "value", str(row[7])),
            supersedes_id=None,
            replaces=(known.replaces if known else frozenset()) | ({row[8]} if row[8] else set()),
        )
    return facts


async def permission_labels_by_id(
    session: AsyncSession, permission_ids: set[UUID]
) -> dict[UUID, str]:
    """BR-11: the label of the Document a direct grant belongs to; revoked grants have none."""
    if not permission_ids:
        return {}
    rows = await session.execute(
        select(DocumentPermission.id, func.coalesce(Document.document_code, Document.title))
        .join(Document, Document.id == DocumentPermission.document_id)
        .where(DocumentPermission.id.in_(permission_ids))
    )
    return {key: value for key, value in rows.all()}

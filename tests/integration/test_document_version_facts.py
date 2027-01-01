from __future__ import annotations

import asyncio
import uuid
from datetime import date

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import (
    Department,
    Document,
    DocumentAccessScope,
    DocumentLifecycleStatus,
    DocumentStatus,
    User,
    UserRole,
)
from app.repositories.document_repository import version_facts_by_id

pytestmark = pytest.mark.integration


async def seed_and_read(factory: async_sessionmaker[AsyncSession]) -> tuple:
    async with factory() as session:
        department = Department(name=f"Kho {uuid.uuid4().hex[:6]}", code=uuid.uuid4().hex[:8])
        owner = User(
            email=f"facts-{uuid.uuid4()}@example.com", full_name="Facts", hashed_password="x",
            role=UserRole.ADMIN, is_active=True,
        )  # fmt: skip
        session.add_all([department, owner])
        await session.flush()

        def document(**fields: object) -> Document:
            return Document(
                original_filename="kho.pdf", storage_key=f"tests/{uuid.uuid4()}.pdf",
                mime_type="application/pdf", file_size=1, checksum_sha256="0" * 64,
                status=DocumentStatus.READY, access_scope=DocumentAccessScope.DEPARTMENT,
                uploaded_by=owner.id, department_id=department.id, **fields,
            )  # fmt: skip

        old = document(title="Quy dinh kho", document_code="QD-KHO", document_version="1.0",
                       effective_from=date(2025, 1, 1))  # fmt: skip
        session.add(old)
        await session.flush()
        new = document(title="Quy dinh kho", document_code="QD-KHO", document_version="2.0",
                       effective_from=date(2027, 1, 1), supersedes_document_id=old.id,
                       lifecycle_status=DocumentLifecycleStatus.ACTIVE)  # fmt: skip
        session.add(new)
        await session.commit()
        facts = await version_facts_by_id(session, {old.id, new.id})
        return facts, old.id, new.id, department.name


def test_the_facts_of_a_document_do_not_tell_that_a_newer_version_exists(
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
) -> None:
    """The note on a document that has ended reads only these facts."""

    async def read() -> tuple[object, object]:
        _, old, new, _ = await seed_and_read(async_session_factory_for_tests)
        async with async_session_factory_for_tests() as session:
            with_newer = await version_facts_by_id(session, {old})
            await session.execute(delete(Document).where(Document.id == new))
            return with_newer, await version_facts_by_id(session, {old})

    with_newer, alone = asyncio.run(read())
    assert with_newer == alone and len(alone) == 1


def test_version_facts_read_code_version_dates_department_and_predecessor(
    async_session_factory_for_tests: async_sessionmaker[AsyncSession],
) -> None:
    facts, old, new, department = asyncio.run(seed_and_read(async_session_factory_for_tests))

    assert facts[new].supersedes_id == old and facts[old].supersedes_id is None
    assert (facts[new].code, facts[new].version, facts[new].department) == (
        "QD-KHO",
        "2.0",
        department,
    )
    assert facts[new].effective_from == date(2027, 1, 1) and facts[new].lifecycle == "ACTIVE"

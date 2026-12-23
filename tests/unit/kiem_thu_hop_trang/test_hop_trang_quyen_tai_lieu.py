"""Kiểm thử hộp trắng – đường cơ bản (basis path) của can_view_document và can_edit_document.

Báo cáo cuối kỳ môn Kiểm thử phần mềm, mục 5.2 và 5.3 (Nguyễn Quốc Thái).
Mỗi test ứng với một đường B1..B8 trong Bảng 5.2 / Bảng 5.5. Kết quả mong đợi lấy từ RBAC.md.
User và Document được thay bằng đối tượng giả (SimpleNamespace) nên không cần cơ sở dữ liệu.
"""

from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from app.core.permissions import can_edit_document, can_view_document
from app.models import DocumentAccessScope, DocumentPermissionLevel, UserRole

PHONG_A = uuid4()
PHONG_B = uuid4()
NGUOI_KHAC = uuid4()


def nguoi_dung(role: UserRole, department_id: UUID | None = None) -> SimpleNamespace:
    return SimpleNamespace(id=uuid4(), role=role, department_id=department_id)


def tai_lieu(
    *,
    access_scope: DocumentAccessScope = DocumentAccessScope.PRIVATE,
    department_id: UUID | None = None,
    uploaded_by: UUID = NGUOI_KHAC,
    is_deleted: bool = False,
) -> SimpleNamespace:
    return SimpleNamespace(
        access_scope=access_scope,
        department_id=department_id,
        uploaded_by=uploaded_by,
        is_deleted=is_deleted,
    )


# ---------------------------------------------------------------------------
# 5.2 can_view_document – Bảng 5.2
# ---------------------------------------------------------------------------


def test_view_B1_staff_xem_tai_lieu_phong_minh() -> None:
    # 1 → 2F → 4F → 6F → 8aT → 8bT → 8cT → 9 → E
    user = nguoi_dung(UserRole.STAFF, PHONG_A)
    doc = tai_lieu(access_scope=DocumentAccessScope.DEPARTMENT, department_id=PHONG_A)
    assert can_view_document(user, doc) is True


def test_view_B2_tai_lieu_da_xoa_mem() -> None:
    # 1 → 2T → 3 → E
    user = nguoi_dung(UserRole.ADMIN)
    doc = tai_lieu(is_deleted=True)
    assert can_view_document(user, doc) is False


def test_view_B3_admin_xem_tai_lieu_private_nguoi_khac() -> None:
    # 1 → 2F → 4T → 5 → E
    user = nguoi_dung(UserRole.ADMIN)
    doc = tai_lieu(access_scope=DocumentAccessScope.PRIVATE)
    assert can_view_document(user, doc) is True


def test_view_B4_tai_lieu_toan_to_chuc() -> None:
    # 1 → 2F → 4F → 6T → 7 → E
    user = nguoi_dung(UserRole.STAFF, PHONG_B)
    doc = tai_lieu(access_scope=DocumentAccessScope.ORGANIZATION)
    assert can_view_document(user, doc) is True


def test_view_B5_nguoi_tai_len_xem_tai_lieu_private() -> None:
    # 1 → 2F → 4F → 6F → 8aF → 10T → 11 → E
    user = nguoi_dung(UserRole.STAFF, PHONG_A)
    doc = tai_lieu(access_scope=DocumentAccessScope.PRIVATE, uploaded_by=user.id)
    assert can_view_document(user, doc) is True


def test_view_B6_staff_khong_co_phong_ban() -> None:
    # 1 → 2F → 4F → 6F → 8aT → 8bF → 10F → 12 → E
    user = nguoi_dung(UserRole.STAFF, None)
    doc = tai_lieu(access_scope=DocumentAccessScope.DEPARTMENT, department_id=PHONG_A)
    assert can_view_document(user, doc, None) is False


def test_view_B7_khac_phong_nhung_co_quyen_view_truc_tiep() -> None:
    # 1 → 2F → 4F → 6F → 8aT → 8bT → 8cF → 10F → 12 → E
    user = nguoi_dung(UserRole.STAFF, PHONG_B)
    doc = tai_lieu(access_scope=DocumentAccessScope.DEPARTMENT, department_id=PHONG_A)
    assert can_view_document(user, doc, DocumentPermissionLevel.VIEW) is True


def test_view_B8_private_nguoi_khac_khong_co_quyen() -> None:
    # 1 → 2F → 4F → 6F → 8aF → 10F → 12 → E
    user = nguoi_dung(UserRole.STAFF, PHONG_A)
    doc = tai_lieu(access_scope=DocumentAccessScope.PRIVATE)
    assert can_view_document(user, doc, None) is False


# ---------------------------------------------------------------------------
# 5.3 can_edit_document – Bảng 5.5
# ---------------------------------------------------------------------------


def test_edit_B1_manager_sua_tai_lieu_phong_minh() -> None:
    # 1 → 2F → 4F → 6F → 8F → 10aT → 10bT → 10cT → 11 → E
    user = nguoi_dung(UserRole.MANAGER, PHONG_A)
    doc = tai_lieu(access_scope=DocumentAccessScope.DEPARTMENT, department_id=PHONG_A)
    assert can_edit_document(user, doc) is True


def test_edit_B2_tai_lieu_da_xoa_mem() -> None:
    # 1 → 2T → 3 → E
    user = nguoi_dung(UserRole.ADMIN)
    doc = tai_lieu(is_deleted=True)
    assert can_edit_document(user, doc) is False


def test_edit_B3_admin_sua_tai_lieu_private_nguoi_khac() -> None:
    # 1 → 2F → 4T → 5 → E
    user = nguoi_dung(UserRole.ADMIN)
    doc = tai_lieu(access_scope=DocumentAccessScope.PRIVATE)
    assert can_edit_document(user, doc) is True


def test_edit_B4_staff_co_quyen_manage_van_khong_duoc_sua() -> None:
    # 1 → 2F → 4F → 6T → 7 → E
    user = nguoi_dung(UserRole.STAFF, PHONG_A)
    doc = tai_lieu(access_scope=DocumentAccessScope.PRIVATE)
    assert can_edit_document(user, doc, DocumentPermissionLevel.MANAGE) is False


def test_edit_B5_manager_la_nguoi_tai_len() -> None:
    # 1 → 2F → 4F → 6F → 8T → 9 → E
    user = nguoi_dung(UserRole.MANAGER, PHONG_A)
    doc = tai_lieu(access_scope=DocumentAccessScope.PRIVATE, uploaded_by=user.id)
    assert can_edit_document(user, doc) is True


def test_edit_B6_private_nguoi_khac_co_quyen_edit() -> None:
    # 1 → 2F → 4F → 6F → 8F → 10aF → 12 → E
    user = nguoi_dung(UserRole.MANAGER, PHONG_A)
    doc = tai_lieu(access_scope=DocumentAccessScope.PRIVATE)
    assert can_edit_document(user, doc, DocumentPermissionLevel.EDIT) is True


def test_edit_B7_manager_khong_co_phong_ban() -> None:
    # 1 → 2F → 4F → 6F → 8F → 10aT → 10bF → 12 → E
    user = nguoi_dung(UserRole.MANAGER, None)
    doc = tai_lieu(access_scope=DocumentAccessScope.DEPARTMENT, department_id=PHONG_A)
    assert can_edit_document(user, doc, None) is False


def test_edit_B8_khac_phong_chi_co_quyen_view() -> None:
    # 1 → 2F → 4F → 6F → 8F → 10aT → 10bT → 10cF → 12 → E
    user = nguoi_dung(UserRole.MANAGER, PHONG_A)
    doc = tai_lieu(access_scope=DocumentAccessScope.DEPARTMENT, department_id=PHONG_B)
    assert can_edit_document(user, doc, DocumentPermissionLevel.VIEW) is False


# Bổ sung: kiểm tra biên của tập quyền ở nút 12 (VIEW_LEVELS / EDIT_LEVELS).
@pytest.mark.parametrize(
    ("ham", "quyen", "mong_doi"),
    [
        (can_view_document, DocumentPermissionLevel.VIEW, True),
        (can_view_document, DocumentPermissionLevel.EDIT, True),
        (can_view_document, DocumentPermissionLevel.MANAGE, True),
        (can_edit_document, DocumentPermissionLevel.VIEW, False),
        (can_edit_document, DocumentPermissionLevel.EDIT, True),
        (can_edit_document, DocumentPermissionLevel.MANAGE, True),
    ],
)
def test_nut_12_tap_quyen_truc_tiep(ham, quyen, mong_doi) -> None:
    user = nguoi_dung(UserRole.MANAGER, PHONG_A)
    doc = tai_lieu(access_scope=DocumentAccessScope.PRIVATE)
    assert ham(user, doc, quyen) is mong_doi

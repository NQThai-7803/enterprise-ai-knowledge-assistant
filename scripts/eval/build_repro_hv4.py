"""Build the documents of repro_hv4_dev (DEC-047): self-made PDFs written to the reproduction
steps of the testers' 2026-11-28 report, section 3 (HV4-F1 to F6, SEC06-F1). Fictional data;
no held-out content. Writes eval-data/repro-hv4/*.pdf, manifest.json and SHA256SUMS.

    docker run --rm -v <repo>:/src -w /src <backend image> python scripts/eval/build_repro_hv4.py

Tables are drawn with ruled cells, as a Word export is, so text extraction gives one cell per
line (HV4-F3). A page break falls inside the zone A list (HV4-F2) and inside the form (HV4-F6).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "eval-data" / "repro-hv4"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
LEFT, TOP, LINE, BOTTOM = 60, 70, 18, 790

# Each page is a list of blocks: a string is one line, a list of rows is a ruled table.
DOCUMENTS = [
    {
        "code": "RH-TT-2027", "version": "1.0", "effective_from": "2026-11-01",
        "title": "Tờ trình dự thảo quy định phí gửi xe năm 2027",
        "pages": [[
            "TỜ TRÌNH (DỰ THẢO)", "Về việc ban hành quy định phí gửi xe năm 2027", "",
            "Ban Quản lý tòa nhà kính trình phương án phí gửi xe năm 2027 như sau:",
            "- Phí gửi xe máy dự kiến: 150.000 đồng/tháng.",
            "- Phí gửi ô tô dự kiến: 1.000.000 đồng/tháng.",
            "Phương án này chưa được phê duyệt.",
        ]],
    },
    {
        "code": "RH-QD-12", "version": "1.0", "effective_from": "2027-03-01",
        "title": "Quyết định số 12/2027 về phí gửi xe",
        "pages": [[
            "QUYẾT ĐỊNH SỐ 12/2027", "Về phí gửi xe tại tòa nhà", "",
            "Điều 1. Phí gửi xe áp dụng từ ngày 01/03/2027 theo bảng sau (đơn vị: đồng):",
            [["Loại xe", "Phí tháng", "Phí giờ"], ["Xe máy", "180.000", "5.000"],
             ["Ô tô", "1.200.000", "25.000"]],
            "Điều 2. Quyết định có hiệu lực từ ngày 01/03/2027.",
        ]],
    },
    {
        "code": "RH-KHU", "version": "1.0", "effective_from": "2026-01-01",
        "title": "Quy định phân khu an ninh tòa nhà",
        "pages": [
            ["QUY ĐỊNH PHÂN KHU AN NINH", "",
             "Các tầng của hai tòa nhà được chia thành hai khu an ninh như sau.", "",
             *[f"Ghi chú {n}: khu an ninh quyết định thẻ ra vào được cấp." for n in range(1, 30)],
             "1. Khu A, gồm các tầng:", "- Tầng 1 và tầng 2 của tòa A;", "- Tầng 3 của tòa A;"],
            ["- Tầng 7 và tầng 8 của tòa B;", "2. Khu B, gồm các tầng:",
             "- Tầng 4 và tầng 5 của tòa A;", "- Tầng 1 đến tầng 6 của tòa B."],
        ],
    },
    {
        "code": "RH-NQ", "version": "1.0", "effective_from": "2026-01-01",
        "title": "Nội quy ra vào tòa nhà",
        "pages": [[
            "NỘI QUY RA VÀO TÒA NHÀ", "",
            "1. Tòa nhà mở cửa lúc 07:00 và đóng cửa lúc 21:00 từ thứ Hai đến thứ Sáu.",
            "2. Ngoài giờ trên, khách phải đăng ký với bảo vệ tại sảnh.",
        ]],
    },
    *[
        {
            "code": f"RH-QC-{name.upper()}", "version": "1.0", "effective_from": "2026-01-01",
            "title": f"Quy chế chi tiêu nội bộ năm 2026 của Công ty {name}",
            "pages": [
                [f"QUY CHẾ CHI TIÊU NỘI BỘ NĂM 2026 CỦA CÔNG TY {name.upper()}", "",
                 "Quy chế này áp dụng cho toàn bộ nhân viên của công ty."],
                ["Chương II. Công tác phí", "Công tác phí được thanh toán theo chứng từ thực tế."],
                ["Chương III. Các khoản hỗ trợ",
                 f"Mức hỗ trợ gửi xe đạp của nhân viên: {amount} đồng/tháng."],
            ],
        }
        for name, amount in (("Alpha", "120.000"), ("Beta", "150.000"))
    ],
    {
        "code": "RH-MAU", "version": "1.0", "effective_from": "2026-01-01",
        "title": "Mẫu đăng ký hội viên hiệp hội doanh nghiệp",
        "pages": [
            ["MẪU ĐĂNG KÝ HỘI VIÊN", "",
             *[f"Hướng dẫn {n}: ghi đầy đủ và rõ ràng các mục dưới đây." for n in range(1, 34)],
             "1. Tên doanh nghiệp: ....................", "2. Địa chỉ: ....................",
             "3. Số điện thoại: ...................."],
            ["4. Số lao động (người): ....................",
             "5. Ngành nghề kinh doanh chính: ....................", "",
             "Ngày ... tháng ... năm ..."],
        ],
    },
]  # fmt: skip


def _table(page: pymupdf.Page, rows: list[list[str]], y: float) -> float:
    width = 150
    for row in rows:
        for column, cell in enumerate(row):
            x = LEFT + column * width
            page.draw_rect(pymupdf.Rect(x, y, x + width, y + LINE + 6), width=0.8)
            page.insert_text((x + 4, y + LINE), cell, fontname="dejavu", fontsize=11)
        y += LINE + 6
    return y + LINE


def build_pdf(document: dict, path: Path) -> None:
    pdf = pymupdf.open()
    for blocks in document["pages"]:
        page = pdf.new_page()
        page.insert_font(fontname="dejavu", fontfile=FONT)
        y = TOP
        for block in blocks:
            if isinstance(block, list):
                y = _table(page, block, y)
                continue
            assert y < BOTTOM, f"{document['code']}: page overflows"
            page.insert_text((LEFT, y), block, fontname="dejavu", fontsize=11)
            y += LINE
    stamp = "D:20261203000000"
    pdf.set_metadata(
        {"title": document["title"], "author": "Fictional Sample", "creationDate": stamp,
         "modDate": stamp}
    )  # fmt: skip
    pdf.save(path, garbage=4, deflate=True)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest, sums = [], []
    for document in DOCUMENTS:
        file = f"{document['code']}.pdf"
        build_pdf(document, OUT / file)
        manifest.append({
            "code": document["code"], "version": document["version"], "title": document["title"],
            "file": file, "effective_from": document["effective_from"],
            "lifecycle_status": "ACTIVE", "visibility": "ORGANIZATION",
        })  # fmt: skip
        sums.append(f"{hashlib.sha256((OUT / file).read_bytes()).hexdigest()}  {file}")
    (OUT / "manifest.json").write_text(
        json.dumps({"documents": manifest}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    (OUT / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print(f"{len(manifest)} documents -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

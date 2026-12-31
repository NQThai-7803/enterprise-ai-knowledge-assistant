"""Build the sample document of the demo scene "not yet in force" (deploy/demo/samples/README.md).
Invented: Nova Digital has no rule on meeting rooms in corpus v3, and no question set asks for one.

    docker run --rm -v <repo>:/src -w /src <backend image> python deploy/demo/build_sample.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval.build_repro_hv4 import build_pdf  # noqa: E402

FILE = "ND-ADM-001_Su_dung_phong_hop_v1.0.pdf"
DOCUMENT = {
    "code": "ND-ADM-001",
    "version": "1.0",
    "effective_from": "2027-02-15",
    "title": "Quy định sử dụng phòng họp và thiết bị trình chiếu",
    "pages": [
        [
            "CÔNG TY CÔNG NGHỆ NOVA DIGITAL",
            "QUY ĐỊNH SỬ DỤNG PHÒNG HỌP VÀ THIẾT BỊ TRÌNH CHIẾU",
            "Mã tài liệu: ND-ADM-001. Phiên bản: 1.0.",
            "Quy định này áp dụng từ ngày 15/02/2027.",
            "",
            "Điều 1. Đặt phòng họp",
            "1. Người đặt đăng ký trên lịch chung của Công ty, sớm nhất 14 ngày trước buổi họp.",
            "2. Mỗi lượt đặt phòng họp kéo dài tối đa 4 giờ.",
            "3. Phòng họp trên 20 chỗ phải được trưởng đơn vị đồng ý.",
            "",
            "Điều 2. Hủy và trả phòng",
            "1. Phòng đã đặt mà sau 15 phút không có người đến thì được trả lại lịch chung.",
            "2. Người đặt tắt đèn, tắt máy lạnh và xếp lại bàn ghế trước khi rời phòng.",
            "",
            "Điều 3. Thiết bị trình chiếu",
            "1. Máy chiếu di động được mượn tại quầy hành chính và trả trong ngày.",
            "2. Người mượn báo ngay cho quầy hành chính khi thiết bị hỏng.",
        ]
    ],
}


def main() -> int:
    out = Path(__file__).parent / "samples" / FILE
    build_pdf(DOCUMENT, out)
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

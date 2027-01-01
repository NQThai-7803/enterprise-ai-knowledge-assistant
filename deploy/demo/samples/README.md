# Hai tài liệu mẫu cho cảnh "văn bản chưa hoặc không còn hiệu lực"

Vào ngày trình diễn 18/01/2027, corpus v3 không cho thấy được cảnh nào trong hai cảnh này:

- **Chưa đến ngày hiệu lực:** cả 14 tài liệu đều đã có hiệu lực. Dùng `ND-ADM-001_Su_dung_phong_hop_v1.0.pdf`, quy định giả về phòng họp và máy chiếu.
- **Đã hết hiệu lực:** chỉ ND-HR-003 v2.0 hết hạn, và v2.1 đã thay nó. Dùng `ND-ADM-002_Tu_do_ca_nhan_v1.0.pdf`, quy định tạm giả về tủ đồ cá nhân. Cảnh này cần cờ `RAG_ENDED_DOCUMENT_NOTE_ENABLED` bật (DEC-071). Cờ tắt thì không tải tài liệu này lên.

Corpus v3 không có hai nội dung này, và không bộ câu hỏi nào hỏi về chúng. Hai tệp do `deploy/demo/build_sample.py` dựng.

## Tải lên (admin, trang Tải tài liệu lên)

| Ô | ND-ADM-001 | ND-ADM-002 |
|---|---|---|
| Tiêu đề | Quy định sử dụng phòng họp và thiết bị trình chiếu | Quy định tạm về tủ đồ cá nhân |
| Ai được xem tài liệu này? | Toàn công ty | Toàn công ty |
| Mã tài liệu | ND-ADM-001 | ND-ADM-002 |
| Phiên bản | 1.0 | 1.0 |
| **Hiệu lực từ** | **15/02/2027** | 01/10/2026 |
| **Hiệu lực đến** | để trống | **31/12/2026** |
| Vòng đời | Đang hiệu lực | Đang hiệu lực |
| Thay thế tài liệu | để trống | để trống |

Lưu ý khi hỏi lấy ngày từ hai ô hiệu lực, không lấy từ chữ trong PDF. Bỏ trống ô in đậm thì không có lưu ý.

## Hỏi

| Tài liệu | Câu hỏi | Ý phải có trong câu trả lời |
|---|---|---|
| ND-ADM-001 | Phòng họp được đặt sớm nhất bao nhiêu ngày trước buổi họp? | 14 ngày |
| ND-ADM-001 | Phòng họp đã đặt được giữ bao nhiêu phút khi chưa ai đến? | 15 phút |
| ND-ADM-002 | Tủ đồ cá nhân không dùng tới sau mấy tuần sẽ bị thu lại? | 3 tuần |
| ND-ADM-002 | Làm mất chìa khóa tủ đồ phải đền bao nhiêu? | 80.000 đồng |

Cuối câu trả lời phải có dòng do backend thêm, kèm số trích dẫn:

> Lưu ý: ND-ADM-001 v1.0 chưa có hiệu lực, áp dụng từ 15/02/2027 [1].

> Lưu ý: ND-ADM-002 v1.0 đã hết hiệu lực sau ngày 31/12/2026 [1].

## Trước khi dùng

- **Chỉ tải lên bản demo ngày 14/01/2027,** sau khi đã chạy xong held-out v7, ma trận quyền và hai buổi dùng thử (`docs/ops/demo-2027-01-18-checklist.md`, mục 8).
- **Hỏi hai lần mỗi câu trên bản demo.** Câu nào không ổn định thì bỏ, không sửa hệ thống riêng cho câu đó.
- **Sau đó hỏi lại mọi câu của kịch bản.** Tài liệu mẫu không được xuất hiện trong trích dẫn của câu khác, và câu trả lời vẫn phải đúng, đủ ý. Câu nào hỏng thì xóa tài liệu mẫu gây ra rồi hỏi lại (DEC-071).
- Hai tài liệu này không thuộc corpus v3. `pilot.ps1 check` so danh sách tài liệu của từng tài khoản, nên từ lúc tải lên sẽ báo FAIL ở các dòng "lists its twin's documents". Dòng khác báo FAIL là lỗi thật.
- Xóa tài liệu khi không dùng cảnh đó nữa.

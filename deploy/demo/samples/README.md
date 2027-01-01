# Tài liệu mẫu cho cảnh "văn bản chưa đến ngày hiệu lực"

Vào ngày trình diễn 18/01/2027, cả 14 tài liệu của corpus v3 đều đã đến ngày hiệu lực. Cảnh này cần một tài liệu riêng.

`ND-ADM-001_Su_dung_phong_hop_v1.0.pdf` là quy định giả về phòng họp và máy chiếu. Corpus v3 không có nội dung này, và không bộ câu hỏi nào hỏi về nó. Tệp do `deploy/demo/build_sample.py` dựng.

## Tải lên (admin, trang Tải tài liệu lên)

| Ô | Giá trị |
|---|---|
| Tiêu đề | Quy định sử dụng phòng họp và thiết bị trình chiếu |
| Ai được xem tài liệu này? | Toàn công ty |
| Mã tài liệu | ND-ADM-001 |
| Phiên bản | 1.0 |
| **Hiệu lực từ** | **15/02/2027** |
| Hiệu lực đến | để trống |
| Vòng đời | Đang hiệu lực |
| Thay thế tài liệu | để trống |

Lưu ý khi hỏi lấy ngày từ ô "Hiệu lực từ", không lấy từ chữ trong PDF. Bỏ trống ô này thì không có lưu ý.

## Hỏi

| Câu hỏi | Ý phải có trong câu trả lời |
|---|---|
| Phòng họp được đặt sớm nhất bao nhiêu ngày trước buổi họp? | 14 ngày |
| Phòng họp đã đặt được giữ bao nhiêu phút khi chưa ai đến? | 15 phút |

Cuối câu trả lời phải có dòng do backend thêm, kèm số trích dẫn:

> Lưu ý: ND-ADM-001 v1.0 chưa có hiệu lực, áp dụng từ 15/02/2027 [1].

## Trước khi dùng

- **Chỉ tải lên bản demo ngày 14/01/2027,** sau khi đã chạy xong held-out v7, ma trận quyền và hai buổi dùng thử (`docs/ops/demo-2027-01-18-checklist.md`, mục 8).
- **Chưa hỏi thử với mô hình thật.** Hỏi hai lần mỗi câu trên bản demo, cùng lúc với các câu khác của kịch bản. Câu nào không ổn định thì bỏ, không sửa hệ thống riêng cho câu đó.
- Tài liệu này không thuộc corpus v3. `pilot.ps1 check` so danh sách tài liệu của từng tài khoản, nên từ lúc tải lên sẽ báo FAIL ở các dòng "lists its twin's documents". Dòng khác báo FAIL là lỗi thật.
- Xóa tài liệu khi không dùng cảnh này nữa.

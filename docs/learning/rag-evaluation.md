# Đánh giá RAG (RAG evaluation)

Ví dụ trong tài liệu này đều tự đặt, không lấy từ bộ câu hỏi riêng tư.

## Lỗi nằm ở tầng nào

Tài liệu ghi "Phụ cấp gửi xe là 150.000 đồng/tháng". EAKA quy lỗi cho tầng hỏng đầu tiên:

- **Không tìm thấy (retrieval_recall):** đoạn này không có trong 20 đoạn đầu. Cần sửa khâu tìm.
- **Không được chọn (retrieval_selection):** đoạn này có trong top 20 nhưng không vào prompt. Cần sửa khâu xếp hạng hoặc chọn đoạn.
- **Lỗi sinh (generation):** đoạn này đã vào prompt mà mô hình trả lời 200.000.
- **Lỗi kiểm chứng (verification):** mô hình trả lời đúng 150.000 nhưng bộ kiểm chứng lại từ chối.

Biết đúng tầng thì mới sửa đúng chỗ. Đổi mô hình không cứu được một đoạn chưa bao giờ vào prompt.

## Recall@k

- **Là gì:** số giá trị cần có nằm trong k đoạn đầu, chia cho tổng số giá trị cần có. Tính từng câu rồi lấy trung bình, nên mỗi câu nặng như nhau.
- **Ví dụ:** một câu cần 2 giá trị, ở hạng 2 và hạng 7. Recall@1 = 0, Recall@5 = 0,5, Recall@10 = 1.
- **Giới hạn:** không cho biết đoạn đúng đứng đầu hay đứng cuối trong k đoạn. Recall@5 cũng không phải "tỷ lệ vào prompt", vì EAKA lấy 5 đoạn nhưng tối đa 2 đoạn mỗi tài liệu.

## MRR (Mean Reciprocal Rank)

- **Là gì:** trung bình của 1/hạng của đoạn đúng đầu tiên; không tìm thấy thì tính 0.
- **Ví dụ:** câu ở trên được 1/2 = 0,5.
- **Giới hạn:** chỉ nhìn giá trị tìm thấy đầu tiên, nên câu trên vẫn được 0,5 dù giá trị thứ hai có bị mất. Vì vậy phải đọc cùng Recall@k.

## Hạng trước và sau khi lọc phiên bản

- Truy hồi trả về cả đoạn của phiên bản không áp dụng. EAKA bỏ chúng rồi mới chọn đoạn cho prompt.
- **Ví dụ:** đoạn đúng đứng hạng 6, phía trên có 2 đoạn của bản không áp dụng. Trước lọc, Recall@5 = 0; sau lọc nó lên hạng 4, Recall@5 = 1.
- **Số chính là hạng sau lọc,** vì đó là thứ tự mà bước chọn đoạn nhận được.
- **Giới hạn:** trace chỉ lưu 20 đoạn trước lọc, nên số sau lọc chỉ báo đến k = 10.
- **Điều kiện:** `RAG_SIMPLE_RERANK_ENABLED` và `RAG_VERSION_COUNTERPART_ENABLED` phải tắt (mặc định). Khi bật, EAKA xếp lại hoặc thêm đoạn sau bước lọc mà 20 đoạn trong trace không thể hiện, nên hạng sau lọc không còn là thứ tự bước chọn đoạn nhận được.

## Khoảng tin cậy 95% (confidence interval)

- **Vì sao cần:** bộ câu hỏi nhỏ, thay vài câu là điểm đổi.
- **Bootstrap:** bốc ngẫu nhiên có hoàn lại đúng bằng số câu, tính trung bình, lặp 10.000 lần rồi giữ 95% ở giữa. Seed cố định để chạy lại ra cùng số.
- **Không dùng Wilson** vì Wilson dành cho tỷ lệ đúng/sai, còn Recall@k của một câu có thể là 0,5.
- **Giới hạn:** chỉ nói về độ dao động do chọn câu hỏi. Nó không sửa được một bộ câu hỏi thiên lệch.

## Bảng điểm (scorecard)

- **Là gì:** một trang gom kết quả đã có của một lượt chạy, tạo bằng `scripts/eval/scorecard.py`. Script không đo gì mới.
- **Đọc mẫu số trước.** Ví dụ một bộ có 10 câu: 6 câu có đáp án và 4 câu phải từ chối. EAKA đúng 7/10, nghe khá tốt. Tách ra thì đúng 4/4 câu phải từ chối, nhưng chỉ 3/6 câu có đáp án.
- **"0 rò rỉ" cũng cần mẫu số.** 0/5 chỉ nói rằng 5 câu đó không lộ gì, không chứng minh hệ thống không bao giờ rò rỉ. Nếu bộ câu hỏi không có câu nào thử quyền thì trang ghi `not measured`, không ghi 0.
- **Vì sao script từ chối ghép hai lượt khác commit, ngày đo hay cách chấm:** nếu lượt A được 7/10 và lượt B được 8/10 nhưng chấm theo luật khác, ta không biết hệ thống tốt lên hay luật dễ hơn.
- **Còn câu `to_read`:** máy chưa chắc câu trả lời kết luận "Có" hay "Không", phải có người đọc. Điểm còn có thể đổi, nên không dùng để chọn cấu hình.
- **Giới hạn:** bảng điểm chỉ nói về lượt chạy đã lưu. Nó không nói gì về `main` hiện tại.

## Cổng kiểm tra truy hồi (retrieval gate)

- **Là gì:** mỗi PR chạm vào phần truy hồi được hỏi lại cùng một bộ câu hỏi, rồi so với kết quả đã lưu (file mốc, baseline). Không gọi LLM, vì chỉ cần biết đoạn đúng đứng ở đâu.
- **Vì sao không chỉ đếm câu bị mất.** Ví dụ 4 câu có đoạn đúng ở hạng 1, 2, 3 và không tìm thấy. Một PR đẩy câu đầu từ hạng 1 xuống hạng 4. Recall@5 vẫn là 0,75, không câu nào mất, nhưng MRR giảm từ 0,458 xuống 0,271. Hạng báo động sớm hơn.
- **Vì sao cố định ID.** Hai đoạn bằng điểm được xếp theo ID. Nếu mỗi lần nạp lại sinh ID ngẫu nhiên thì thứ tự đổi dù code không đổi, và cổng báo động nhầm.
- **Vì sao file mốc phải đổi trong commit riêng.** Nếu sửa mốc cùng lúc với code thì PR làm tụt hạng vẫn hiện "không đổi". Tách ra thì người duyệt thấy rõ ai hạ mốc và vì sao.
- **Khi nào đỏ (DEC-068):** mất ròng từ 2 câu, MRR@10 giảm hơn 0,015, hoặc mất từ 3 câu dù được thêm bao nhiêu. Một câu không đủ làm đỏ: với 99 câu, một câu kéo MRR xuống nhiều nhất 1/99 = 0,0101. Rò rỉ quyền thì một lần cũng đỏ.
- **Vì sao phải thử làm hỏng (PR #199, đã đóng).** Cổng luôn xanh thì chưa chứng minh được gì. Đổi chỗ hai đoạn đầu: không câu nào mất, Recall@5 vẫn 0,889, chỉ MRR giảm 0,111 và làm cổng đỏ. Tắt bộ lọc quyền: điểm gần như không đổi, nhưng cổng đỏ vì 76 lượt rò rỉ.
- **Giới hạn:** gold là những trang mà chính EAKA từng trích dẫn, nên thiên về EAKA. Cổng cho biết "có tụt không", không cho biết "tốt đến đâu". Không so với điểm Recall@k ở trên, vì bên đó xếp hạng giá trị, còn ở đây xếp hạng trang.

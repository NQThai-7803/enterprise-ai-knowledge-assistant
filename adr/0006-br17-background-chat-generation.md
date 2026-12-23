# ADR 0006: Câu trả lời chạy nền, tách khỏi kết nối SSE (BR-17)

## Status

Accepted (owner, 2026-11-29; DEC-043). Merged in PR #78 (`2c4f5d4`).

## Context

- `POST /chat/sessions/{id}/messages/stream` sinh câu trả lời ngay trong request SSE (`ChatStreamService`). Người dùng chuyển trang thì frontend abort, server thấy client ngắt và hủy task: câu trả lời mất, không có gì được lưu.
- Ràng buộc giữ nguyên:
  - SSE gom toàn bộ câu trả lời và kiểm chứng xong mới phát (`strategy=buffer_after_validation`). Không phát nội dung chưa kiểm chứng.
  - `POST .../messages` (không stream) là đường eval dùng: hành vi và kết quả không đổi.
  - GPU 4 GB: mỗi lúc chỉ nên sinh một câu. Máy owner có 7,8 GB RAM.
  - Frontend hiện tại (`frontend/src/api/sse.ts`) ném lỗi khi gặp tên event lạ. Phiên backend không sửa `frontend/**`.

## Options

| | A. Celery queue `chat` + worker riêng (chọn) | B. Task asyncio trong process API |
|---|---|---|
| Client ngắt kết nối | job chạy tiếp | job chạy tiếp |
| API restart/deploy | job không bị ảnh hưởng | job đang chạy mất, phải chuyển FAILED |
| Giới hạn GPU | một hàng đợi chung, `--concurrency` | semaphore riêng từng process API |
| Hủy | qua trạng thái trong DB, worker kiểm định kỳ | như A, hoặc hủy task cục bộ nếu cùng process |
| Job mồ côi | quét khi worker khởi động | quét khi API khởi động |
| RAM | worker giữ thêm một bản embedding + reranker | không thêm |
| Vận hành | thêm một service compose | không thêm |

Chọn **A**, theo đề xuất của owner: tách việc sinh câu trả lời khỏi vòng đời của API (deploy hay restart API không làm mất job), và giới hạn GPU nằm ở một chỗ. Chi phí RAM của worker được đo khi dựng lại stack demo.

## Decision

1. **Trạng thái tin nhắn.**
   - Cột mới `chat_messages.status`: `PENDING | STREAMING | COMPLETED | FAILED | CANCELLED`, mặc định `COMPLETED` (mọi dòng cũ và đường đồng bộ). Thêm `error_code` (FAILED) và `started_at`.
   - Ràng buộc nội dung không rỗng chỉ áp cho tin `COMPLETED`: tin ASSISTANT đang chạy có nội dung rỗng.
   - Tin USER và tin ASSISTANT của cùng một lượt đi chung trạng thái. Chỉ cặp `COMPLETED` vào bộ nhớ hội thoại, nên câu đang chạy, hỏng hay bị hủy không lọt vào ngữ cảnh của câu sau.
   - Khi nhận câu hỏi, API lưu cặp `PENDING`, commit, rồi mới enqueue và trả luồng.
2. **Job.**
   - Task `chat.generate_answer(message_id)` trên queue `chat` (`CELERY_CHAT_QUEUE`), không dùng chung queue `documents`.
   - Service compose `chat-worker` với `--concurrency ${CHAT_WORKER_CONCURRENCY:-1}`. Mỗi process con giữ một event loop dùng lại giữa các task, vì engine DB và client LLM gắn với loop.
   - Worker chỉ nhận `message_id`. Nó đọc chủ session từ DB, kiểm tài khoản còn hoạt động, rồi gọi đúng pipeline của `GroundedAnswerService` với `User` vừa đọc. Vì vậy phạm vi quyền được tính lại lúc job bắt đầu, không lấy từ payload.
   - Tài khoản bị khóa thì job `FAILED` với `CHAT_USER_INACTIVE`.
   - Kết quả được ghi lên chính dòng ASSISTANT đã tạo (nội dung, `grounding_status`, `segments`, citation, token), kèm audit như đường đồng bộ.
3. **Sự kiện.**
   - Redis Stream `chat:msg:{message_id}`. Id của Redis tăng dần và được dùng làm `id:` của SSE.
   - Thứ tự: `stream.started` → `status PENDING` → `status STREAMING` → (`message.delta`, `citations.ready`) → `status <cuối>` → một event kết thúc (`message.completed` | `stream.error` | `stream.cancelled`).
   - Payload của các event cũ giữ nguyên. `segments` (BR-3/BR-12) và `evidence_spans` theo code point (BR-15) đến từ cùng `ChatAnswerResponse`.
   - `stream.started` có thêm `message_id` và `user_message_id`.
   - Stream hết hạn `CHAT_EVENT_STREAM_TTL_SECONDS` (3600) sau event kết thúc. Trong lúc chạy, hạn được đặt bằng timeout cộng TTL.
   - `heartbeat` do bên đọc tự phát, không có `id`, không lưu.
4. **Endpoint.**
   - `POST /chat/sessions/{id}/messages/stream`: tạo cặp, enqueue, trả SSE đọc từ stream. Client ngắt kết nối thì chỉ phía đọc dừng. Event `status` chỉ có khi gửi `?include_status=true`, để frontend hiện tại không gặp event lạ.
   - `GET /chat/messages/{message_id}/events`: SSE nối lại sau `Last-Event-ID` hoặc `?after=`, luôn kèm `status`. Stream đã hết hạn thì trả một event `snapshot` (tin nhắn lấy từ DB) rồi đóng.
   - `GET /chat/sessions/{id}`: mỗi tin có `status` và `error_code`.
     - Nội dung từng phần là rỗng cho tới khi kiểm chứng xong, do quy tắc gom rồi mới phát.
   - `GET /chat/active`: các tin `PENDING`/`STREAMING` của người dùng hiện tại.
   - `POST /chat/messages/{message_id}/cancel`: idempotent.
     - Tin đang chạy thì thành `CANCELLED`.
     - Tin đã kết thúc thì trả trạng thái hiện có, không đổi gì.
   - `POST .../messages` không đổi: vẫn đồng bộ, không qua job.
5. **Quyền.**
   - Chỉ chủ session được xem events, hủy, hay xem tin nhắn. Người khác, kể cả Admin, nhận `404` như khi id không tồn tại.
6. **Giới hạn.**
   - Mỗi người dùng chỉ có một tin đang chạy. Kiểm dưới khóa dòng `users`; tin thứ hai nhận `409 CHAT_GENERATION_IN_PROGRESS`.
   - `CHAT_GENERATION_TIMEOUT_SECONDS` (300) giới hạn thời gian chạy của job, đo từ lúc `STREAMING`. Quá hạn thì `FAILED` với `CHAT_GENERATION_TIMEOUT`.
   - Tin `PENDING` quá cùng mức đó mà chưa chạy thì `FAILED` với `CHAT_GENERATION_EXPIRED`. Việc kiểm này chạy khi worker khởi động, khi gửi câu mới và khi đọc `/chat/active`.
   - Khi worker khởi động: tin `STREAMING` thành `FAILED` với `CHAT_GENERATION_INTERRUPTED`.
7. **Hủy.**
   - API đổi trạng thái cặp và ghi `status CANCELLED` + `stream.cancelled`.
   - Worker kiểm trạng thái mỗi giây trong lúc pipeline chạy, và hủy pipeline ở lần chờ tiếp theo (mốc an toàn: pipeline chỉ ghi DB ở bước cuối).
   - Bước ghi kết quả khóa dòng ASSISTANT và chỉ ghi khi tin còn `STREAMING`, nên giữa hủy và hoàn tất chỉ một bên thắng.
8. **Logout.** Job không dùng token: đăng xuất hay thu hồi refresh token không dừng job, và lần đăng nhập sau sẽ thấy kết quả.
9. **Audit (BR-11).** `CHAT_GENERATION_CANCELLED` (actor là người hủy) và `CHAT_GENERATION_FAILED` (actor là chủ tin, kèm `error_code`). Lượt thành công ghi `CHAT_QUESTION_SUBMITTED` và `CHAT_ANSWER_GENERATED`/`CHAT_NO_ANSWER_GENERATED` như trước.

## Consequences

- Đường stream cần worker `chat` chạy: `compose.yaml`, `compose.prod.yaml` và compose demo đều thêm `chat-worker`. Không có worker thì tin nằm `PENDING` rồi thành `FAILED` với `CHAT_GENERATION_EXPIRED`.
- Phép quét khi khởi động giả định chỉ có **một** container worker `chat`, với số process tùy ý. Muốn nhiều container thì cần thêm lease theo từng worker; việc này chưa làm.
- Một job mất trong broker (worker chết khi đã nhận mà chưa chạy) nằm `PENDING` cho tới khi hết hạn.
- **Eval đo đường đồng bộ** (`POST .../messages`), không qua job; người dùng đi qua job. Hai đường chạy cùng một pipeline trong `GroundedAnswerService`:
  - `answer_question` (đồng bộ) và `answer_pending_message` (job) cùng gọi `conversation_context_builder.build`, rồi `_prepare_answer_draft` (truy hồi, prompt, LLM, kiểm chứng);
  - phần lưu (`_persist_message_pair` / `_complete_pending_pair`) dựng segments bằng cùng `_draft_segments` và lưu citation bằng cùng `citation_repository.create_many`;
  - chỉ khác chỗ ghi: một bên tạo cặp tin, một bên ghi lên dòng `STREAMING` đã có. Bộ nhớ hội thoại của cả hai chỉ đọc cặp `COMPLETED`.
- **Thứ bảo đảm hai đường trả cùng kết quả là test parity** `tests/api/test_chat_path_parity.py`, không phải eval.
  - Cùng câu hỏi, cùng user, cùng phạm vi quyền, retrieval lọc quyền thật, validator thật và LLM giả chỉ phụ thuộc prompt.
  - Test so prompt, `grounding_status`, nội dung, segments, citations và `evidence_spans`, cả ở phản hồi lẫn bản đã lưu, với một user có quyền và một user không có.
  - Một thay đổi làm hai đường lệch nhau phải làm test này fail; đã thử bằng cách bỏ segments ở đường job.
- UAT (nhánh so với main, 2 vòng) xác nhận đường đồng bộ không đổi.
- Frontend hiện tại vẫn chạy trên luồng POST như cũ. Contract cho phiên UI: `docs/ui/BR-17-contract.md`.

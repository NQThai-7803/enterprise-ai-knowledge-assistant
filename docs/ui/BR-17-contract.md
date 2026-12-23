# BR-17: contract cho phiên UI — câu trả lời chạy nền, rời trang không bị ngắt

Phiên backend viết, ngày 29/11/2026. Thiết kế: `adr/0006-br17-background-chat-generation.md`, DEC-043. Chi tiết API: `API_SPEC.md` mục 8, các phần "BR-17 …". File này là file duy nhất phiên backend ghi trong `docs/ui/`.

## 1. Đã đổi gì

- Câu trả lời của `POST /api/v1/chat/sessions/{session_id}/messages/stream` giờ do worker `chat` sinh, không còn chạy trong kết nối SSE.
  - Server lưu câu hỏi và một câu trả lời rỗng ở trạng thái `PENDING` **trước** khi mở luồng.
  - UI ngắt kết nối (chuyển trang, đóng tab, `AbortController.abort()`) thì chỉ dừng việc đọc, job vẫn chạy đến hết và lưu kết quả.
- Muốn dừng câu trả lời thì gọi `POST /api/v1/chat/messages/{message_id}/cancel`. Abort không còn là cách hủy.
- Mỗi người dùng chỉ có **một** câu đang chạy. Gửi câu thứ hai khi câu đầu chưa xong thì nhận `409 CHAT_GENERATION_IN_PROGRESS`.
- Nội dung chỉ được phát sau khi kiểm chứng xong, như trước. Trong lúc chạy, câu trả lời không có nội dung từng phần, chỉ có trạng thái.

## 2. Tương thích với UI hiện tại

UI hiện tại vẫn chạy mà không cần sửa:

- Luồng POST giữ nguyên các event cũ: `stream.started`, `heartbeat`, `message.delta`, `citations.ready`, `message.completed`, `stream.error`, `stream.cancelled`.
  - Event `status` chỉ xuất hiện khi UI gửi `?include_status=true`, vì `frontend/src/api/sse.ts` hiện ném lỗi khi gặp tên event lạ.
- Lỗi xảy ra trước khi luồng mở (404, 409, 422, 429) là phản hồi JSON theo envelope chuẩn, không phải `stream.error`. Trước đây session của người khác cho `stream.error`, nay là `404 CHAT_SESSION_NOT_FOUND`.
- Trong `GET /chat/sessions/{id}`, tin ASSISTANT đang chạy có `content: ""`. UI hiện tại sẽ hiện một bong bóng rỗng cho tới khi tải lại. Nên hiện trạng thái theo mục 5.

## 3. Thứ tự event

```text
stream.started
status            {"status": "PENDING"}
status            {"status": "STREAMING"}
heartbeat*        (không có id, cứ LLM_STREAM_HEARTBEAT_SECONDS giây một lần, mặc định 15)
message.delta     (một lần, toàn bộ câu trả lời đã kiểm chứng)
citations.ready   (nếu có trích dẫn)
status            {"status": "COMPLETED"}
message.completed (event cuối)
```

Kết thúc khác:

```text
… status {"status": "FAILED", "error_code": "..."} → stream.error     (event cuối)
… status {"status": "CANCELLED"}                   → stream.cancelled (event cuối)
```

- Event cuối luôn là một trong `message.completed`, `stream.error`, `stream.cancelled`. Sau nó server đóng luồng.
- Mỗi event (trừ `heartbeat`) có `id:` dạng `<mili giây>-<số thứ tự>`, tăng dần. UI giữ `id` cuối cùng đã nhận để nối lại.
- `stream.started` có thêm `message_id` (câu trả lời) và `user_message_id` (câu hỏi). Đó là id dùng cho `events` và `cancel`.

## 4. Nối lại (sau khi rời trang, mất mạng, tải lại)

```http
GET /api/v1/chat/messages/{message_id}/events
Accept: text/event-stream
Authorization: Bearer <access-token>
Last-Event-ID: 1795933294923-0        (hoặc ?after=1795933294923-0)
```

- Trả các event **sau** id đó, mỗi event một lần, đúng thứ tự, tới event cuối. Không mất, không lặp.
- Không gửi id thì nhận từ đầu (`stream.started`).
- Endpoint này luôn có event `status`.
- Event đã hết hạn (1 giờ sau khi kết thúc, `CHAT_EVENT_STREAM_TTL_SECONDS`), hoặc UI hỏi sau event cuối, thì nhận **một** event `snapshot` rồi luồng đóng:

```json
{
  "session_id": "8f1c…",
  "message": {
    "id": "c2a0…", "role": "ASSISTANT", "status": "COMPLETED", "error_code": null,
    "content": "Nhân viên được nghỉ 12 ngày phép năm. [1]",
    "grounding_status": "ANSWERED",
    "segments": [ { "kind": "verified", "text": "Nhân viên được nghỉ 12 ngày phép năm.", "citation_ids": [1], "break_after": "none" } ],
    "citations": [ { "citation_order": 1, "document_title": "…", "page_number": 3, "excerpt": "…", "evidence_spans": [ { "start": 0, "end": 37 } ] } ],
    "response_time_ms": 4210, "created_at": "2026-11-29T08:00:00Z"
  }
}
```

- `snapshot.message` có cùng dạng với một tin trong `GET /chat/sessions/{id}`.
- Fetch SSE dùng `Authorization` header như luồng POST. Không đưa token vào query string.

## 5. Trạng thái và badge

- `GET /api/v1/chat/active` → `{ "data": [ { "message_id", "session_id", "status": "PENDING" | "STREAMING", "created_at" } ], "meta": null }`. Danh sách có tối đa một phần tử.
  - Dùng để hiện badge "đang trả lời" và để nối lại khi người dùng quay về (gọi `events` với `message_id` này).
- `GET /api/v1/chat/sessions/{id}`: mỗi tin có `status` và `error_code`.
  - Câu hỏi có cùng trạng thái với câu trả lời của nó.
  - `PENDING`/`STREAMING`: hiện "đang trả lời…" thay cho nội dung rỗng.
  - `FAILED`: hiện thông báo lỗi theo `error_code` (mục 7).
  - `CANCELLED`: hiện "đã hủy".
- Đăng xuất không dừng job. Lần đăng nhập sau, kết quả đã nằm trong session.

## 6. Hủy

```http
POST /api/v1/chat/messages/{message_id}/cancel
```

- `200` `{ "data": { "message_id", "session_id", "status": "CANCELLED", "error_code": null } }`.
  - Gọi lại hay gọi khi câu đã xong đều trả trạng thái hiện có, không lỗi (idempotent).
- Luồng đang mở nhận `status CANCELLED` rồi `stream.cancelled` `{ "code": "CHAT_GENERATION_CANCELLED", "message": "…", "retryable": false }`.
- Worker dừng ở mốc an toàn kế tiếp. Có thể chậm vài giây khi model đang sinh.

## 7. Lỗi

| Mã | Ở đâu | Gợi ý cho UI |
|---|---|---|
| `CHAT_GENERATION_IN_PROGRESS` | `409` của POST stream | "Đang trả lời câu trước"; mở câu đang chạy (`/chat/active`) hoặc mời hủy |
| `CHAT_MESSAGE_NOT_FOUND` | `404` của `events` / `cancel` | id lạ hoặc không phải của người dùng: coi như không tồn tại |
| `CHAT_SESSION_NOT_FOUND` | `404` của POST stream | như trước |
| `CHAT_GENERATION_TIMEOUT`, `CHAT_GENERATION_EXPIRED`, `CHAT_GENERATION_INTERRUPTED`, `CHAT_GENERATION_ENQUEUE_FAILED` | `stream.error`, `error_code` | `retryable: true`: cho hỏi lại |
| `CHAT_USER_INACTIVE` | `stream.error`, `error_code` | tài khoản bị khóa |
| `CHAT_GENERATION_FAILED` và các mã chat/LLM/citation cũ | `stream.error`, `error_code` | như `stream.error` trước đây |

409 theo envelope chuẩn (BR-10):

```json
{ "error": { "code": "CHAT_GENERATION_IN_PROGRESS",
             "message": "Another answer is still being generated; wait for it or cancel it.",
             "details": null, "request_id": null } }
```

## 8. Quyền

- Chỉ chủ session đọc được `events`, gọi được `cancel`, xem được tin nhắn. Người khác, kể cả Admin, nhận `404`, giống id không tồn tại.

## 9. Gợi ý luồng UI

1. Gửi câu hỏi bằng POST stream với `?include_status=true`, rồi lưu `message_id` của `stream.started`.
2. Rời trang thì abort fetch như hiện nay: job vẫn chạy.
3. Quay lại trang hoặc tải lại thì gọi `GET /chat/active`. Nếu có câu đang chạy, gọi `GET …/events` với `Last-Event-ID` đã lưu, hoặc không gửi id để nhận từ đầu.
4. Gặp `snapshot` thì thay bong bóng bằng `snapshot.message`.
5. Nút "Dừng" gọi `cancel`, không abort.

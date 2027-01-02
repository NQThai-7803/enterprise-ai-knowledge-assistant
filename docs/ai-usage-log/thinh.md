# Nhật ký sử dụng AI – Nguyễn Tăng Thịnh

Ghi chú: prompt được dán nguyên văn, chỉ che MSSV. Nhật ký được lập ngày 22/12/2026; các dòng trước ngày này là ghi bổ sung, prompt lấy từ lịch sử phiên Claude Code hoặc từ tệp gốc. Prompt dài nằm ở phần "Prompt đầy đủ" bên dưới bảng.

| Ngày | Công cụ, model | Prompt gốc (dán nguyên văn) | Dùng cho phần nào | PR | Thịnh đã kiểm tra gì |
|---|---|---|---|---|---|
| 28/11/2026 | Claude Code, Claude Opus 5.5 | Bạn lấy thêm tài liệu mẫu trên mạng test, đặc biệt phải có bằng chứng rõ ràng để dễ báo cáo<br>bắt đầu theo thứ tự 1-2-3 | Claude soạn câu hỏi, đáp án và báo cáo của held-out v4 (bản thử 26 câu và bộ đầy đủ), chạy trên bản demo. | Không có | Chưa kiểm tra. |
| 30/11/2026 | Claude Code, Claude Opus 5.5 | Xem P2 bên dưới | Báo cáo môn Kiểm thử phần mềm. Khi làm yêu cầu này, Claude viết `test_wb_permissions.py` (không nằm trong repo này); prompt không nhắc riêng đến test. | Không có | Claude chạy, 46 test đạt. Không nhớ đã tự kiểm tra gì. |
| 03/12/2026 | Claude Code, Claude Opus 5.5 | Xem P3 bên dưới | Như dòng trên: Claude cập nhật `test_wb_permissions.py`, có 16 ca B1–B8 giống các ca trong commit 7683533. | Không có | Claude chạy lại, 46 test đạt. Không nhớ đã tự kiểm tra gì. |
| 04/12/2026 | Claude (chưa xác định phiên bản) | Không còn lưu prompt gốc, không viết lại theo trí nhớ. | Viết test hộp trắng `test_hop_trang_quyen_tai_lieu.py`, commit 7683533. Tệp có trên máy từ 02/12/2026, commit ngày 04/12/2026. | #176 | Đã tự chạy 22 test và đo độ phủ của `permissions.py` bằng PowerShell; CI ngày 04/12 đạt. Ngày 23/12 đã so 16 ca B1–B8 với Bảng 5.2 và 5.5 của báo cáo môn Kiểm thử: khớp. |
| 11/12/2026 | Claude Code, Claude Opus 5.5 | Xem P6 bên dưới | Claude soạn toàn bộ câu hỏi và đáp án của held-out v5 (80 câu). Thịnh giữ tệp và khóa giải mã. | Không có | Chưa kiểm tra. |
| 13/12/2026 | Claude Code, Claude Opus 5.5 | Xem P7 bên dưới | Claude đọc 19 câu của held-out v5 bị chấm sai hoặc từ chối sai và rà các câu được chấm đúng; đổi loại HO5-024 và HO5-044. Tin gửi Thái ghi "Đội đọc" là không đúng. | Không có | Chưa kiểm tra. |
| 18/12/2026 | Claude Code, Claude Opus 5.5 | Xem P8 bên dưới | Claude soạn câu hỏi và đáp án của held-out v6 (30 câu), bộ phiên 2 câu (20 phiên) và bộ câu mơ hồ T10 (32 câu). Tin gửi Thái ghi "đội tự đặt câu" là không đúng. | Không có | Chưa kiểm tra. |
| 21/12/2026 | Claude Code, Claude Opus 5.5 | Xem P1 bên dưới | Thiết lập Git và quy trình làm việc; các bước đưa commit 7683533 vào `main` | #176 | Đã yêu cầu đặt cấu hình Git cho repo; Claude đặt và kiểm tra lại. |
| 22/12/2026 | Claude Code, Claude Opus 5.6 | KAN-134. Tên nhánh sẽ là docs/KAN-134-database-design<br>KAN-135, nhánh test/KAN-135-kiem-thu-hop-trang: PR đầu tiên, làm trước.<br>KAN-134, nhánh docs/KAN-134-database-design: từ điển dữ liệu. | Chạy kiểm thử trên bản ghép với `main`, đẩy nhánh, viết mô tả và mở PR | #176, #177 | Đã chốt tên nhánh, thứ tự PR và xem trang PR KAN-135. |
| 22/12/2026 | Claude Code, Claude Opus 5.6 | Thái chọn cách 2. Mình tạo task Jira mới "Cập nhật từ điển dữ liệu DATABASE_DESIGN.md", mã KAN-xxx. Làm trên nhánh docs/KAN-xxx-database-design, chỉ sửa DATABASE_DESIGN.md. Bổ sung các cột còn thiếu của documents, chat_messages, message_citations, chat_sessions, audit_logs. Viết bảng cột cho chat_sessions và chat_messages theo đúng mẫu các bảng khác (tên cột, kiểu, null, mặc định, ràng buộc, migration thêm cột). Mỗi cột phải xác nhận bằng model trong app/models/ và migration trong alembic/versions/, không suy đoán. Ghi nhật ký AI vào docs/ai-usage-log/thinh.md, rồi mở PR để Thái review. Mục 3.1.5 của báo cáo giữ câu trỏ tới DATABASE_DESIGN.md, thêm câu đối chiếu với app/models/. | `DATABASE_DESIGN.md`: bảng cột của `chat_sessions`, `chat_messages`; cột còn thiếu của `documents`, `message_citations`; migration của `audit_logs`; ngày 23/12 viết lại câu về cách lưu tin nhắn thành hai gạch đầu dòng theo review của Thái | [#177](https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant/pull/177) | Ngày 23/12/2026, sau khi PR #177 được merge: so kiểu dữ liệu và nullable của `grounding_status`, `error_code`, `started_at`, `reply_to_message_id` với `app/models/chat_message.py`; so các cột thêm mới với migration `20261129_0015`; đọc hai gạch đầu dòng về `/messages` và `/messages/stream`, đối chiếu với `chat_generation_service.py` và `grounded_answer_service.py`. Kết quả: khớp. |
| 23/12/2026 | Claude Code, Claude Opus 5.6 | mình đã tải 4 file Thái gửi về | Báo cáo Word, sửa hai câu: mục 3.5 (`Muc07_SRS_SDD_da_sua.docx`), thứ tự tìm theo vector và từ khóa; Phụ lục F, dưới Hình F.3 (`Muc09_Kiem_thu_da_sua.docx`), thời điểm bộ test hộp trắng vào main | Không có | Ngày 23/12/2026: đọc lại hai câu đã sửa trong file Word, xác nhận đúng. |
| 21/12/2026 | Claude Code, Claude Opus 5.5 | Hướng dẫn vẽ ERD | Hướng dẫn các bước vẽ Hình 3.5 (ERD). | #179 | Xem dòng 24/12/2026. |
| 23/12/2026 | Claude Code, Claude Opus 5.6 | Hướng dẫn mình vẽ 7 sơ đồ sau<br>Vẽ 7 sơ đồ ở Chương 3 (Hình 3.1–3.6 và 3.9). | Viết tệp hướng dẫn: danh sách khối, nhãn và mũi tên của 7 hình, lấy theo mã nguồn. | #179 | Xem dòng 24/12/2026. |
| 22/12 và 23/12/2026 | Claude Opus 5.6 (theo Thịnh cho biết) | Không tìm thấy prompt gốc trong lịch sử trên máy, không viết lại theo trí nhớ. | Tạo bản đầu của Hình 3.1–3.6 và 3.9 (Chương 3, Mục 7), tệp draw.io, dựa trên hướng dẫn vẽ ở hai dòng trên. | #179 | Xem dòng 24/12/2026. |
| 24/12/2026 | Claude Code, Claude Opus 5.6 | xem lại các hình giúp mình<br>Thái đồng ý sử dụng các hình AI đã sửa<br>Mục 9, 5 câu giữ nguyên | Đối chiếu 7 hình với mã nguồn. Sửa Hình 3.1 (bề rộng lane), 3.3 (luồng đánh giá của Admin), 3.5 (thêm 54 cột, bỏ kiểu dữ liệu, xếp lại bảng); xuất ảnh, lưu ở `docs/report/figures/` và chèn vào bản nháp Word Mục 7. | #179 | Ngày 24/12/2026: đã xem hình ERD; kiểm tra lại các kết nối, vẽ lại các đường trùng và chưa đúng theo yêu cầu của thầy. |
| 25/12 và 26/12/2026 | Claude Code, Claude Opus 5.6 | Xem P9 bên dưới | Claude đọc 6 câu có/không của held-out v5 đang được chấm đúng và phân loại: 5 khớp (trong đó 2 câu là từ chối đúng), 1 không kết luận. Tin gửi Thái không nói rõ là Claude đọc. | Không có | Chưa kiểm tra. |
| 27/12/2026 | Claude Code, Claude Opus 5.6 | Nhờ Thịnh thay hình trong PR #179 (tin nhắn của Thái, Thịnh dán lại) | Xóa 7 hình cũ do AI tạo; thêm 7 hình Thái vẽ ngày 26/12 (`So_do_Chuong_3.drawio` và 7 ảnh PNG); viết lại mô tả PR. | #179 | Ngày 27/12/2026: đã kiểm tra `Muc07_SRS_SDD_v2.docx` của Thái và các hình trong đó. |
| 29/12/2026 | Claude Code, Claude Opus 5.6 | Xem P4, P5 bên dưới | Sửa trang tải lên nhận PNG, JPG, JPEG, viết test, sửa tài liệu liên quan (nhánh `fix/upload-png-jpeg`). | #205 | Đọc `MIME_BY_EXTENSION`, `isSupportedFile` (Claude giải thích). Chạy thử 30/12: tải `.png` lên đến Sẵn sàng; chọn được `.jpg`, `.jpeg`, `.pdf`; `.docx`, `.gif` bị chặn đúng thông báo. |
| 30/12/2026 | Claude Code, Claude Opus 5.6 | Tin nhắn của Thái về bộ held-out v7 (Thịnh dán lại) | Tạo khung Excel trống cho held-out v7 (cột, mã câu, nhóm, ô đếm) và bảng các câu v5, v6 để đối chiếu. AI không soạn và không đọc câu hỏi, đáp án của v7. | Không có | Chưa kiểm tra. |
| 30/12/2026 | Claude Code, Claude Opus 5.6 | Hai tin nhắn của Thái nhờ soạn 15 câu hỏi về bảng và sửa hai câu (Thịnh dán lại). Không chép vào đây vì có nội dung câu hỏi của bộ kín. | Claude soạn 15 câu hỏi về bảng kèm đáp án, mã tài liệu, số trang; sửa BANG-12 và BANG-15 theo góp ý của Thái. Bộ câu hỏi không nằm trong repo. Thái cho biết đã đối chiếu đáp án và số trang. | #209 | Chưa kiểm tra. |
| 30/12/2026 | Claude Code, Claude Opus 5.6 | Nhờ Thịnh sửa thêm một dòng trong cùng PR: API_ERROR_CODES.md dòng 81 vẫn ghi chỉ nhận .pdf và chữ ký %PDF-, trong khi backend nhận cả PNG, JPEG. (trích tin nhắn của Thái, Thịnh dán lại) | Sửa dòng 25 và 81 của `API_ERROR_CODES.md`, đối chiếu với `document_types.py`. | #210 | Chưa kiểm tra. |
| 30/12/2026 | Claude Code, Claude Opus 5.6 | Đọc #201 luôn<br>Đọc #200 | Claude đọc mã, xem CI, chạy `test_cors_security.py` với hai thứ tự middleware và soạn nháp nhận xét cho hai PR. | #200, #201 | Chưa kiểm tra. |
| 31/12/2026 | Claude Code, Claude Opus 5.6 | 1. Nút Xóa (fix/hide-delete-by-permission): trong DocumentDetailPage.tsx, chỉ hiện khi API GET /documents/{id}/status trả can_delete = true. Đang tải hoặc lỗi thì ẩn. Test: có quyền thì thấy; Staff và Manager không có quyền thì không thấy. (tin nhắn của Thái, Thịnh dán lại) | Sửa `DocumentDetailPage.tsx`, `types.ts`, viết test, cập nhật tài liệu (nhánh `fix/hide-delete-by-permission`). | #223 | Đã đọc điều kiện hiện nút Xóa (`canDelete`), Claude giải thích. Chưa chạy thử. |
| 31/12/2026 | Claude Code, Claude Opus 5.6 | 2. Nhãn câu trả lời: đổi "Đã xác minh nguồn" thành "Có trích dẫn, hãy mở nguồn để kiểm tra" trong AnswerCard.tsx, các test và DESIGN.md. Giữ phần đếm ý chưa xác minh. (tin nhắn của Thái, Thịnh dán lại) | Sửa `AnswerCard.tsx`, các test, `DESIGN.md`, cập nhật tài liệu (nhánh `fix/answer-label-open-source`). | #224 | Chưa kiểm tra. |
| 31/12/2026 | Claude Code, Claude Opus 5.6 | Câu "Xóa tài liệu này" thì cần đổi: trong khối hướng dẫn khi xử lý lỗi ở DocumentDetailPage.tsx, thay điều kiện canUploadDocuments(user) bằng canDelete. Người không được xóa sẽ thấy câu "Hãy báo người tải lên hoặc quản trị viên" có sẵn. Thêm test cho Manager không có quyền. (tin nhắn của Thái, Thịnh dán lại) | Sửa `DocumentDetailPage.tsx`, viết test (nhánh `fix/failed-help-by-permission`). | #226 | Chưa kiểm tra. |

## Prompt đầy đủ

### P1. Prompt của Nguyễn Quốc Thái, bản 21/12/2026

~~~~markdown
# Prompt cho Claude Code của Nguyễn Tăng Thịnh (EAKA), bản 21/12/2026

Thịnh dán toàn bộ phần dưới đường kẻ vào Claude Code, mở trong thư mục repo đã clone. Bản này thay bản trước.

---

Bạn đang hỗ trợ Nguyễn Tăng Thịnh (MSSV [đã che: MSSV]), thành viên nhóm hai người làm đồ án "Enterprise AI Knowledge Assistant" (EAKA): hệ thống hỏi đáp tài liệu nội bộ bằng RAG, có phân quyền theo vai. Trưởng nhóm là Nguyễn Quốc Thái, người review và merge PR. Bảo vệ ngày 30/12/2026. Hội đồng đối chiếu bảng phân công Jira với lịch sử Git, nên mọi việc Thịnh làm phải vào repo bằng commit và PR của chính Thịnh, đúng ngày Thịnh làm.

Bối cảnh cần biết:

- Repo: `NQThai-7803/enterprise-ai-knowledge-assistant` (công khai). Jira: board KAN tại https://eaka.atlassian.net.
- Đến 21/12/2026, nhánh `main` chưa có commit nào của Thịnh. Commit duy nhất của Thịnh là `7683533` (04/12/2026, tác giả `tangthinh <thinh26194@gmail.com>`), nằm trên nhánh `test/kiem-thu-hop-trang`: 22 test hộp trắng cho `can_view_document` và `can_edit_document` trong `app/core/permissions.py`, kèm workflow `.github/workflows/ktpm-hop-trang.yml`. Đây là phần của môn Kiểm thử phần mềm, dựa trên mục 5.2 và 5.3 trong báo cáo môn đó (Thái viết hai mục này).
- Từ nay đến hết 26/12/2026 dự án đóng băng tính năng (feature freeze): chỉ được thêm kiểm thử, tài liệu, số liệu tổng hợp và sửa lỗi nhỏ do Thái duyệt. Không thêm hay đổi tính năng.
- Theo email của giảng viên, Thịnh phụ trách mục 7, 9 và 12 trong danh sách nộp bài. Tên các mục: [Thịnh dán vào đây từ email của thầy].

## 1. Thiết lập (làm trước mọi việc khác)

1. Chấp nhận lời mời collaborator của repo (email hoặc https://github.com/notifications). Chưa có lời mời thì báo Thái, không làm tiếp.
2. Danh tính Git riêng cho repo này, đúng email đã xác minh trên GitHub của Thịnh:
   ```
   git config user.name "tangthinh"
   git config user.email "thinh26194@gmail.com"
   git config user.email
   ```
   Không dùng máy, tài khoản hay token của Thái.
3. `gh auth login` bằng tài khoản Thịnh, rồi `gh auth status`.
4. Đọc `CLAUDE.md`, `CONTRIBUTING.md`, `README.md`, phần đầu `PROJECT_STATUS.md`. Quy tắc trong `CLAUDE.md` là bắt buộc.
5. Báo lại cho Thịnh kết quả `git config user.email` và `gh auth status`, rồi mới sang mục 2.

## 2. Quy trình cho mỗi việc

1. Một việc Jira, một nhánh, tên nhánh có mã Jira: `test/KAN-123-e2e-upload`, `docs/KAN-129-huong-dan-su-dung`.
2. Commit theo Conventional Commits, có mã Jira trong nội dung: `test(frontend): KAN-123 add e2e test for upload limits`.
3. Khi Claude Code viết hoặc sửa mã trong commit, giữ dòng `Co-Authored-By` của Claude như các commit khác trong repo. Không xóa, không thêm dòng này cho commit Claude không tham gia.
4. Kiểm tra trước khi push:
   - Backend: `python -m ruff check .`, `python -m ruff format --check .`, `python -m pytest tests/unit -q`
   - Frontend (trong `frontend/`): `npm run lint`, `npm run test`, `npm run test:e2e` khi động đến giao diện
5. `gh pr create`, người review là Thái. Mô tả PR gồm: mã Jira, thay đổi gì, lệnh kiểm thử đã chạy và kết quả, ảnh chụp nếu là giao diện.
6. `gh pr checks <số PR> --watch`. CI đỏ thì sửa đến khi xanh. Không tắt hay bỏ qua test để CI qua.
7. Trên Jira, Thịnh chuyển việc sang In Progress khi bắt đầu và sang Done khi PR đã merge.

## 3. Việc 1: đưa commit 7683533 vào main (làm ngay)

Thái đã quyết định:

- Mã Jira: tạo task mới "Kiểm thử hộp trắng quyền xem và sửa tài liệu (môn KTPM)", gán cho Thịnh. Không dùng KAN-123, vì KAN-123 là kiểm thử giao diện (Vitest, Playwright). Thái tạo task và gửi mã KAN-xxx.
- Giữ `.github/workflows/ktpm-hop-trang.yml`. CI chính đã chạy 22 test này trong `tests/unit`. Workflow KTPM bổ sung báo cáo độ phủ nhánh (branch coverage) riêng cho `app/core/permissions.py` và chỉ chạy khi các đường dẫn đó thay đổi.

Các bước:

```
git fetch origin test/kiem-thu-hop-trang
git switch -c test/KAN-xxx-kiem-thu-hop-trang origin/test/kiem-thu-hop-trang
git log -1 --format="%H %an <%ae> %ad"
```

Dòng cuối phải là `7683533…`, tác giả `tangthinh <thinh26194@gmail.com>`, ngày 04/12/2026. Không sửa, không rebase, không amend commit này. Nhánh gốc được tách từ main cũ (PR #72), không sao: GitHub sẽ ghép khi merge.

Thêm một commit mới trên nhánh này: tạo `docs/ai-usage-log/thinh.md` (mục 6) và ghi các lần dùng AI cho test hộp trắng, nếu có. Rồi:

```
git push -u origin test/KAN-xxx-kiem-thu-hop-trang
gh pr create --base main --title "test(permissions): KAN-xxx white-box basis path tests for document access"
```

Mô tả PR ghi rõ: test làm cho môn Kiểm thử phần mềm, dựa trên mục 5.2 và 5.3 của báo cáo môn đó; commit gốc ngày 04/12/2026; 22 test đạt; kết quả ghép thử với main hiện tại (không xung đột, ruff đạt, không làm hỏng test nào).

Nhắc Thái merge bằng "Create a merge commit", không dùng Squash hay Rebase, để commit 7683533 giữ nguyên mã và ngày.

## 4. Việc làm được trong thời gian đóng băng (22–26/12)

Làm theo thứ tự. Mỗi dòng là một PR riêng.

| Jira | Việc trong repo | Kết quả cần có |
|---|---|---|
| KAN-14, KAN-15 | `docs/pilot/ket-qua-pilot-2026-12.md`: số liệu tổng hợp đợt chạy thử 16–18/12 lấy từ `Tong_hop_pilot_EAKA.xlsx` (Thái gửi): 131 câu hỏi, tỷ lệ trả lời, Đúng/Đúng một phần/Sai/Không biết, khoảng tin cậy Wilson 95%, SUS, NPS, điểm 16 tiêu chí; biểu đồ xuất từ Excel lưu ở `docs/pilot/img/` | Một bảng số, một đoạn giải thích cách tính, ghi chú về phiếu P03, P04, P07, P10 |
| KAN-16 | `docs/pilot/viec-giao-dien-tu-pilot.md`: danh sách góp ý giao diện từ phiếu, mỗi góp ý một dòng (mã người thử, góp ý, màn hình, mức ưu tiên). Mỗi góp ý cần sửa thì mở một GitHub issue nhãn `ui`, `pilot` và dẫn link vào bảng | Danh sách và các issue do tài khoản Thịnh tạo |
| KAN-123 | Kiểm thử tự động cho màn hình đã có: Playwright (`frontend/tests/`) cho đăng nhập và chặn trang theo vai, trang tải lên (thông báo giới hạn, lỗi 413), trang trạng thái chỉ ADMIN thấy; Vitest cho component liên quan | Test chạy xanh trong Frontend CI. Chỉ thêm test, không đổi mã giao diện. Muốn thêm thư viện kiểm tra khả năng truy cập thì hỏi Thái trước |
| KAN-129, KAN-80 | `docs/huong-dan-su-dung.md` (theo vai Admin, Manager, Staff, có ảnh chụp màn hình thật), `docs/huong-dan-cai-dat.md` (cài từ đầu bằng Docker Compose), cập nhật `README.md` trỏ tới hai tệp | Thịnh tự làm theo hướng dẫn trên một máy sạch hoặc thư mục mới và ghi lại lỗi gặp phải |
| KAN-39 | Hình cho báo cáo: Thịnh tự vẽ trong draw.io, lưu `.drawio` và ảnh xuất ra ở `docs/report/figures/` | Không dùng ảnh do AI tạo |
| KAN-47 | `docs/defense/cau-hoi-phan-bien-giao-dien-pilot.md`: câu hỏi hội đồng có thể hỏi về giao diện và pilot, kèm câu trả lời Thịnh tự viết và số liệu dẫn chứng | Thịnh nói lại được mỗi câu trả lời mà không đọc |
| (review) | Review PR của Thái: đọc diff, chạy kiểm thử liên quan trên máy, để lại nhận xét thật bằng `gh pr review <số> --comment -b "…"` hoặc `--approve` khi đã kiểm tra | Mỗi PR mới của Thái có ít nhất một review của Thịnh |

Với dữ liệu pilot: chỉ commit số liệu tổng hợp theo mã P01–P10. Không commit phiếu gốc, tên, email, nội dung câu hỏi hay ghi chú tự do của người thử.

## 5. Việc sau 26/12, chỉ khi Thái đồng ý từng việc

| Jira | Việc | Lưu ý |
|---|---|---|
| KAN-20 | Bỏ dòng "Mô hình: …" khi đang tra cứu | Chỉ sửa giao diện |
| KAN-22 | Trang Trạng thái hệ thống chỉ hiện với ADMIN | Kiểm tra cả backend: vai khác gọi API phải bị từ chối |
| KAN-18 | Phần còn lại của trang tải lên | Thái đã làm KAN-23 và một phần KAN-18 ngày 18/12. Đọc `git log --oneline --grep KAN-18 --grep KAN-23` và mã hiện tại trước, chỉ làm phần còn thiếu |
| KAN-19, KAN-21 | Thanh tiến độ tải lên; bố cục cố định | Làm sau cùng, bỏ nếu không kịp trước 29/12 |

Mọi thay đổi sau 26/12 phải xong và merge trước buổi tổng duyệt 28/12.

## 6. Nhật ký sử dụng AI (bắt buộc)

Mỗi lần dùng Claude cho dự án, ghi một dòng vào `docs/ai-usage-log/thinh.md`, commit cùng PR liên quan:

| Ngày | Công cụ, model | Prompt gốc (dán nguyên văn) | Dùng cho phần nào | PR | Thịnh đã kiểm tra gì |

Prompt này là dòng đầu tiên. Không ghi lùi ngày, không viết lại prompt theo trí nhớ.

## 7. Những điều không được làm

- Không sửa, rebase, đổi tác giả hay đổi ngày của commit đã có. Không dùng `--date`, `GIT_AUTHOR_DATE`, `GIT_COMMITTER_DATE`. Không `git push --force` lên `main`.
- Không tạo commit rỗng, commit chỉ đổi khoảng trắng hay commit chỉ để có tên trong lịch sử.
- Không làm lại hay commit lại việc đã xong. Các task Jira đã Done (KAN-86 đến KAN-122) giữ nguyên.
- Không sửa luồng trả lời RAG, cờ `RAG_*`, prompt hay bộ kiểm chứng trong `app/services/grounded_answer_service.py`, `app/chat/`, `app/citations/`, `app/retrieval/`, và bộ đánh giá trong `scripts/eval/`, `eval-data/`. Cần thay đổi thì hỏi Thái.
- Không thêm logic trả lời riêng cho câu hỏi kiểm thử.
- Không commit `.env`, khóa, token, tệp tải lên hay dữ liệu cá nhân.
- Không dừng, xóa hay tạo lại container, volume của bản chạy thử trên máy Thái.
- Báo cáo và slide: Thịnh viết bản nháp trước. Claude chỉ rà lỗi và sửa từng câu kèm lý do, không viết thay cả chương.

## 8. Cách làm việc của bạn (Claude)

- Trước khi sửa, đọc mã liên quan và nói cho Thịnh sẽ sửa tệp nào, vì sao.
- Sau mỗi thay đổi, giải thích ngắn để Thịnh tự trình bày được trước hội đồng.
- Trả lời bằng tiếng Việt, kèm thuật ngữ tiếng Anh trong ngoặc.
- Gặp việc không rõ hoặc vượt phạm vi mục 3 đến 5, dừng lại và để Thịnh hỏi Thái.
~~~~

### P2. Prompt ngày 30/11/2026

~~~~text
@"D:\SPKT\Kiểm thử\DoAn\Nhom01_BaoCao_KTPM.docx" @"D:\SPKT\Kiểm thử\Tài liệu\SOTE_W13_API_Performance_Security_Testing.pdf" @"D:\SPKT\Kiểm thử\Tài liệu\SOTE_W12_UI_Test_Automation.pdf"
Mình gửi thêm nội dung tuần 12 và tuần 13
Đây là mẫu báo cáo bên mình, giúp mình sửa lại theo mẫu và thêm các nội dung còn thiếu vào Báo cáo cuối kỳ môn kiểm thử phần mềm
~~~~

### P3. Prompt ngày 03/12/2026

~~~~text
@"C:\Users\nguye\Downloads\Nhom01_BaoCao_2.12.docx"
Đây là bài Báo cáo Thái có tạo ra thêm
Thầy có gửi thêm yêu cầu về bài báo cáo, đặc biệt là Mục 2. Đặc tả yêu cầu
~~~~

### P4. Tin nhắn của Nguyễn Quốc Thái và `Prompt_Thinh.md`, ngày 29/12/2026

Tin nhắn Thịnh dán lại, gửi kèm `Prompt_Thinh.md` và `Gui_Thinh (1).zip`:

~~~~text
Thịnh ơi, demo dời sang 18/01. Hôm nay và mai cần gấp 5 việc:
1. Review PR #201 rồi #200 trên GitHub: đọc code, ghi nhận xét thật rồi Approve hoặc Request changes.
2. Mở PR cho trang tải lên nhận PNG, JPG, JPEG.
3. Mở PR ẩn nút Xóa với Staff. Chờ #201 merge xong hãy tạo nhánh.
4. Vẽ use case, sequence tải lên, sequence cấp quyền, 2 sơ đồ trạng thái; sửa Hình 3.1 và 3.6. Tự vẽ, không để AI tạo hình.
5. Đọc lại 10 câu nhóm D của held-out v5, chỉ gửi số đếm.
Trước 05/01: soạn khoảng 60 câu held-out v7, giữ kín với mình và AI.
Hướng dẫn và các việc còn lại nằm trong Viec_cua_Thinh.md và Prompt_Thinh.md.
~~~~

Nội dung `Prompt_Thinh.md`:

~~~~text
Bạn hỗ trợ Nguyễn Tăng Thịnh sửa dự án EAKA và báo cáo tiểu luận theo góp ý của giảng viên. Nhóm nộp báo cáo ngày 30/12/2026.

# Tệp cần có
- `92_nhan_xet_cua_thay.md`: 92 nhận xét, đánh số 1 đến 92. Số trong prompt này là số ở tệp đó.
- `Gop_y_cua_thay.docx`: báo cáo có nhận xét của thầy, dùng để đối chiếu.
- `BaoCaoCuoiMon.docx`: bản gốc để sửa. Chép thành `BaoCao_Thinh.docx` rồi chỉ sửa trên bản chép.
- `So_do_Chuong_3.zip`: tệp draw.io và 7 hình của Chương 3.
- Repository: https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant

Thiếu tệp nào thì báo tôi trước khi làm.

# Quy tắc
1. Đọc nguyên văn nhận xét trước khi sửa, không làm theo trí nhớ hay theo phần tóm tắt dưới đây.
2. Mỗi con số phải có nguồn: tệp, commit hoặc lần chạy CI. Không có nguồn thì ghi "chưa đo" và hỏi tôi. Không tự nghĩ ra số, kết quả test hay ý kiến người dùng.
3. Không vẽ hình thay tôi. Thầy không nhận hình do AI tạo, nên bạn không tạo tệp draw.io, PNG, SVG hay Mermaid cho báo cáo. Bạn chỉ liệt kê thành phần cần vẽ và soát hình tôi đã vẽ.
4. Không sửa mã trong `app/retrieval/` và `app/services/grounded_answer_service.py`. Không mở dữ liệu held-out để chỉnh hệ thống.
5. Không ghi mật khẩu, token, khóa vào mã, PR hay báo cáo.
6. Văn viết tự nhiên, xưng "nhóm", không dùng gạch ngang dài, không sáo rỗng. Trong phần chữ, hạn chế mã nội bộ như DEC, KAN.
7. Xong mỗi phần thì dừng, cho tôi xem kết quả, chờ tôi đồng ý mới sang phần sau.

# Phần 1. Sửa mã (nhận xét 46 và 61), làm đầu tiên
Hai chức năng này thuộc F15 và F16 do tôi phụ trách. Mỗi việc một nhánh từ `main` mới nhất và một PR, nhờ Thái review. Không tự merge.

**46. Trang tải lên nhận PNG, JPEG** (`fix/upload-png-jpeg`)
- Tệp: `frontend/src/features/documents/DocumentUploadPage.tsx`. Các chỗ chỉ nhận PDF: hàm `fileRule` (dòng 21), schema `file` (khoảng dòng 38–44), chữ ở vùng kéo thả (khoảng dòng 329), thuộc tính `accept` (dòng 338). Kiểm tra thêm nhãn "Tệp PDF".
- Backend đã nhận `.pdf`, `.png`, `.jpg`, `.jpeg` và bắt buộc phần mở rộng khớp với MIME (`app/document_processing/document_types.py`). Giao diện phải theo đúng quy tắc này.
- Sửa test cũ trong `DocumentUploadPage.test.tsx` và `frontend/src/test/e2e/upload.mocked.spec.ts`. Thêm test: nhận PNG, nhận JPG/JPEG, từ chối tệp khác như `.docx`.
- Sửa DOC-01 trong `FUNCTIONAL_REQUIREMENTS.md` thành PDF, PNG, JPEG. BUG-01 là lỗi lệch tài liệu này nên đóng được sau khi merge.

**61. Ẩn nút Xóa với Staff** (`fix/hide-delete-for-staff`)
- Tệp: `frontend/src/features/documents/DocumentDetailPage.tsx`, khoảng dòng 131 (ghi chú D-8).
- Ẩn nút với vai trò STAFF, giữ nguyên việc chặn ở backend. Trường hợp Manager không có quyền trên tài liệu thì ghi rõ trong mô tả PR, không mở rộng phạm vi.
- Thêm test: Staff không thấy nút, Manager và Admin vẫn thấy.

Chạy đủ TypeScript, ESLint, Vitest, Playwright. Giải thích cho tôi từng thay đổi để tôi tự trả lời được khi hội đồng hỏi.

# Phần 2. Hình Chương 3, tôi tự vẽ
Với từng hình, đọc nhận xét và mã liên quan rồi cho tôi danh sách: khối nào thêm, đường nào sửa, nhãn ghi gì. Sau khi tôi vẽ xong và gửi ảnh, soát lại với nhận xét và mã.

- Làm trước (Phải sửa): 22 (Hình 3.1), 26 (sơ đồ use case, vẽ mới, kèm đặc tả hai đến ba use case), 37 (Hình 3.6).
- Làm sau (Nên sửa): 31 (3.2), 32 (3.3), 33 (3.4), 34 (3.5), 38 (hai sơ đồ trạng thái, vẽ mới), 39 (3.9).

Gợi ý đã kiểm tra: bảng feedback có ràng buộc duy nhất `(message_id, user_id)` tên `uq_feedback_message_user`; `compose.yaml` có volume `postgres_data`, `redis_data`, `uploads_data`, `model_cache`. Với 22, đọc mã để biết hệ thống xử lý tệp trùng thế nào rồi bổ sung BR-09 và US-06.

# Phần 3. Chữ và bảng Chương 3
Nhận xét 24, 25, 27, 28, 29, 30, 36, 41. Không sửa phần nói về bốn cờ kiểm chứng ở Mục 3.5 (nhận xét 35), Thái làm phần đó.

Đã kiểm tra trong mã, bạn xác nhận lại trước khi viết:
- 24: `can_edit_document` và `can_manage_document` xét vai trò trước, nên Staff được cấp EDIT hay MANAGE vẫn chỉ xem được. `DocumentPermissionsPage.tsx` cho chọn cả ba mức; kiểm tra xem có chặn khi người nhận là Staff không.
- 25: `_validate_upload_scope` trong `app/services/document_service.py` không cho Manager chọn ORGANIZATION.
- 27: `enforce_login_rate_limit` chạy trước khi kiểm tra mật khẩu, nên đếm mọi lần đăng nhập, kể cả lần đúng. NFR-03 đang ghi sai.

# Phần 4. Kiểm thử: Mục 4.11, 4.12, 5.1 đến 5.6 và Phụ lục F
Nhận xét 53, 55, 56, 57, 58, 59, 60, 62, 63, 64, 66, 90.

- 55: theo cột "Written by" của `Nhom01_TestCases.xlsx`, Quốc Thái viết 26, Tăng Thịnh 25, Phúc Thịnh 25 test case. Ghi rõ phần của Phúc Thịnh.
- 56: hiện `can_view_document` và `can_edit_document` đếm theo từng điều kiện (8), các hàm khác đếm theo lệnh. Chọn một cách cho cả sáu hàm. Nếu đếm theo lệnh quyết định, kết quả tôi được báo là 6, 6, 5, 6, 7, 5 theo thứ tự trong Bảng 5.1. Đếm lại độc lập, rồi kiểm tra số đường cơ bản, số test và câu mô tả Hình 5.1.
- 58, 59, 90: lấy một lần chạy CI cuối trên `main`, sau khi ba bản sửa mã đã merge, làm số chính cho cả số test và độ phủ. Chưa có thì để `[chờ CI cuối]`. Số tham khảo, CI ngày 25/12 commit 4cfcca5: 3.305 đạt, 40 xfail, 5 skip; độ phủ dòng 19.508/22.377 = 87,2%.
- 60: bộ 100 câu đúng 65–71%, gồm lần đo 20/11 (71 đúng, 21 từ chối sai, 8 sai). Vẫn chưa đạt 75%.
- 61, 65: sau khi merge, chạy lại TC-UAT-02 và ghi là kiểm thử lại, có ngày. Giữ kết quả 73/76 của ngày 30/11, không sửa đè.
- 62: tạo bug CORS trên Jira, tính vào Bảng 5.8. Chỉ ghi "đã sửa" khi PR của Thái đã merge.
- 64: sau khi PR CORS merge, quét lại SonarQube. Ghi điều kiện của Quality Gate và phân loại 45 issue Reliability từ kết quả thật.

# Phần 5. Chấm tay để kiểm chứng máy chấm (nhận xét 54)
Tôi chấm, bạn không chấm thay. Chọn ngẫu nhiên 20–30 câu, ghi cách chọn. Tôi chấm trước khi nhìn điểm của máy, sau đó mới so hai kết quả. Báo tỷ lệ khớp và từng câu lệch, kể cả khi kết quả bất lợi. Không đưa nội dung câu hỏi held-out v5 vào repository hay báo cáo.

# Phần 6. Việc còn lại
- 84: thêm nguồn cho pgvector, Qwen, Ollama, Celery, khoảng tin cậy Wilson, NPS. Mở từng nguồn để kiểm tra, ghi theo IEEE.
- 86: ở Phụ lục B, các dòng của tôi phải ghi cụ thể tôi đã sửa hoặc bác gì của AI. Hỏi tôi từng dòng; không sửa thì ghi "không sửa".
- 92: trong phần của tôi, dùng thống nhất "từ khóa", "tùy chọn".
- 20: hỏi tôi ba câu và chép đúng câu trả lời: tôi có soạn toàn bộ 80 câu held-out v5 không, có ai khác cùng soạn không, tôi có từng sửa phần hỏi đáp của hệ thống không.
- Ghi prompt này và các prompt sau vào `docs/ai-usage-log/thinh.md`.

# Chuẩn bị bảo vệ (nhận xét 48)
Chọn cùng tôi ít nhất ba hàm lõi thuộc F04, F05, F13, F15, F16, F17. Với mỗi hàm, hỏi tôi: hàm làm gì, vì sao viết vậy, bỏ dòng này thì hỏng gì. Để tôi trả lời trước rồi mới sửa.

# Kết quả gửi lại cho Thái
1. Link hai PR.
2. `BaoCao_Thinh.docx`, chỉ sửa Chương 3, Mục 4.11, 4.12, 5.1 đến 5.6, Tài liệu tham khảo, Phụ lục F và các dòng của tôi ở Phụ lục B. Giữ nguyên định dạng, không cập nhật mục lục, không đánh lại số. Hình mới ghi tạm "Hình 3.A", "3.B", "3.C"; bảng mới "Bảng 3.A"; nguồn mới "[N1]", "[N2]".
3. Tệp draw.io và PNG của các hình đã sửa.
4. `Nhat_ky_sua_Thinh.md`: mỗi dòng gồm số nhận xét, đã sửa ở đâu, nguồn số liệu, việc chưa xong và lý do.

Bắt đầu bằng cách kiểm tra tệp, đọc các nhận xét thuộc phần của tôi, báo thứ tự làm, rồi làm Phần 1.
~~~~

### P5. Tin nhắn thứ hai của Nguyễn Quốc Thái và `Prompt_Thinh.md` bản mới, ngày 29/12/2026

Tin nhắn Thịnh dán lại:

~~~~text
Thịnh ơi, bản hướng dẫn bạn đang dùng là bản cũ, dùng zip mới này nha.
- Không sửa trên BaoCaoCuoiMon.docx nữa. Phần chữ Chương 3 và kiểm thử đã sửa trong BaoCao_Thai.docx, bạn chỉ đọc lại và báo chỗ sai.
- Ưu tiên số 1 là vẽ hình, gửi trước 12:00 ngày 30/12, xong hình nào gửi hình đó.
- PR #205: sửa 2 điểm trong nhận xét, tự chạy thử, điền cột kiểm tra trong nhật ký rồi hãy bỏ chế độ nháp.
- Vẽ xong mới review #201, #200. Sau khi #201 merge mới làm PR ẩn nút Xóa.
~~~~

Nội dung `Prompt_Thinh.md` trong `Gui_Thinh (1).zip`, bản được dùng thay cho bản ở P4:

~~~~text
Bạn hỗ trợ Nguyễn Tăng Thịnh sửa dự án EAKA và báo cáo tiểu luận theo góp ý của giảng viên. Báo cáo nộp tối 30/12/2026, demo và bảo vệ ngày 18/01/2027. Thứ tự và hạn từng việc nằm trong `Viec_cua_Thinh.md`; làm theo thứ tự đó.

# Tệp cần có
- `92_nhan_xet_cua_thay.md`: 92 nhận xét, đánh số 1 đến 92. Số trong prompt này là số ở tệp đó.
- `Gop_y_cua_thay.docx`: báo cáo có nhận xét của thầy, dùng để đối chiếu.
- `Viec_cua_Thinh.md`: danh sách việc, hạn và điều kiện xong.
- `BaoCao_Thai.docx`: bản mới nhất, phần chữ và bảng đã sửa gần hết. Chép thành `BaoCao_Thinh.docx` rồi chỉ sửa trên bản chép. Không dùng `BaoCaoCuoiMon.docx` nữa.
- `So_do_Chuong_3.zip`: tệp draw.io và 7 hình của Chương 3.
- Repository: https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant

Thiếu tệp nào thì báo tôi trước khi làm.

# Quy tắc
1. Đọc nguyên văn nhận xét trước khi sửa, không làm theo trí nhớ hay theo phần tóm tắt dưới đây.
2. Mỗi con số phải có nguồn: tệp, commit hoặc lần chạy CI. Không có nguồn thì ghi "chưa đo" và hỏi tôi. Không tự nghĩ ra số, kết quả test hay ý kiến người dùng.
3. Không vẽ hình thay tôi. Thầy không nhận hình do AI tạo, nên bạn không tạo tệp draw.io, PNG, SVG hay Mermaid cho báo cáo. Bạn chỉ liệt kê thành phần cần vẽ và soát hình tôi đã vẽ.
4. Không sửa mã trong `app/retrieval/` và `app/services/grounded_answer_service.py`. Không mở dữ liệu held-out để chỉnh hệ thống.
5. Không ghi mật khẩu, token, khóa vào mã, PR hay báo cáo.
6. Văn viết tự nhiên, gọi là "nhóm" ở ngôi thứ ba, không dùng "chúng em", "chúng tôi", "em". Không gạch ngang dài, không sáo rỗng. Chương 1 đến 6 không ghi mã commit, DEC, KAN, tên tệp mã nguồn.
   Định dạng thầy yêu cầu: lề trên 20, dưới 20, trái 30, phải 20 mm; Times New Roman; before và after 0 pt.
   Điều gì không chắc 100% thì không đưa vào báo cáo.
7. Xong mỗi phần thì dừng, cho tôi xem kết quả, chờ tôi đồng ý mới sang phần sau.

# Phần 1. Sửa mã (nhận xét 46 và 61), làm đầu tiên
Hai chức năng này thuộc F15 và F16 do tôi phụ trách. Mỗi việc một nhánh từ `main` mới nhất và một PR, nhờ Thái review. Không tự merge.

**46. Trang tải lên nhận PNG, JPEG** (`fix/upload-png-jpeg`)
- Tệp: `frontend/src/features/documents/DocumentUploadPage.tsx`. Các chỗ chỉ nhận PDF: hàm `fileRule` (dòng 21), schema `file` (khoảng dòng 38–44), chữ ở vùng kéo thả (khoảng dòng 329), thuộc tính `accept` (dòng 338). Kiểm tra thêm nhãn "Tệp PDF".
- Backend đã nhận `.pdf`, `.png`, `.jpg`, `.jpeg` và bắt buộc phần mở rộng khớp với MIME (`app/document_processing/document_types.py`). Giao diện phải theo đúng quy tắc này.
- Sửa test cũ trong `DocumentUploadPage.test.tsx` và `frontend/src/test/e2e/upload.mocked.spec.ts`. Thêm test: nhận PNG, nhận JPG/JPEG, từ chối tệp khác như `.docx`.
- Sửa DOC-01 trong `FUNCTIONAL_REQUIREMENTS.md` thành PDF, PNG, JPEG. BUG-01 là lỗi lệch tài liệu này nên đóng được sau khi merge.

**61. Ẩn nút Xóa với Staff** (`fix/hide-delete-for-staff`)
- Tạo nhánh sau khi PR #201 đã merge vào `main`, vì PR đó cũng sửa tệp này.
- Tệp: `frontend/src/features/documents/DocumentDetailPage.tsx`, khoảng dòng 131 (ghi chú D-8).
- Ẩn nút với vai trò STAFF, giữ nguyên việc chặn ở backend. Trường hợp Manager không có quyền trên tài liệu thì ghi rõ trong mô tả PR, không mở rộng phạm vi.
- Thêm test: Staff không thấy nút, Manager và Admin vẫn thấy.

Chạy đủ TypeScript, ESLint, Vitest, Playwright. Giải thích cho tôi từng thay đổi để tôi tự trả lời được khi hội đồng hỏi.

# Phần 2. Hình Chương 3, tôi tự vẽ
Thầy nhắc làm kỹ use case, sơ đồ tuần tự, ERD và đặc tả CSDL. Với từng hình, đọc nhận xét, bảng tương ứng trong báo cáo và mã, rồi cho tôi danh sách: khối nào thêm, đường nào sửa, nhãn ghi gì. Tôi vẽ xong thì soát lại với mã.

Vẽ mới, chỗ chèn đang tô vàng trong báo cáo:
1. **Use case tổng quát** (26), Mục 3.1.4: 3 tác nhân, 12 use case, đúng như Bảng 3.3. Tên trên hình phải trùng tên trong bảng.
2. **Tuần tự tải lên và xử lý tài liệu**, Mục 3.5: Trình duyệt, API, kho tệp, PostgreSQL, Redis, Worker. Dùng khung alt cho READY và FAILED, đủ nhánh tệp trùng.
3. **Tuần tự cấp quyền trên tài liệu**, Mục 3.5: Admin, Trình duyệt, API, PostgreSQL. Nhánh alt: người nhận không tồn tại hoặc đã có quyền.
4. **Hai sơ đồ trạng thái** (38), Mục 3.6: câu trả lời (PENDING, STREAMING, COMPLETED, FAILED, CANCELLED) và tài liệu (UPLOADED, PROCESSING, READY, FAILED).

Sửa hình có sẵn:
- 37, Hình 3.6: thêm thông điệp trả về các đoạn tìm được; bước kiểm tra quyền gọi lại PostgreSQL; khung alt cho đạt và không đạt; bước ghép ngữ cảnh hội thoại. Đọc hết nhận xét 37 trong tệp.
- 22, Hình 3.1: số thứ tự, cổng song song, điểm kết thúc của nhánh theo dõi, tên làn "Manager, Admin".
- 33, Hình 3.4: `document_permissions` có hai đường tới `users`; ghi tên khóa ở hai quan hệ tự tham chiếu; khóa có thể rỗng là 0..1.
- 34, Hình 3.5: ghi ràng buộc duy nhất `(message_id, user_id)` của `feedback`.
- 31, Hình 3.2: Admin cũng hỏi đáp và xem phản hồi chi tiết; Manager có gửi đánh giá. **Không** vẽ Manager quản lý tài khoản Staff: BR-04 bản cũ ghi sai, API người dùng chỉ cho Admin.
- 32, Hình 3.3: thêm nơi lưu tệp gốc; tách truy hồi, sinh câu trả lời, kiểm tra trích dẫn.
- 39, Hình 3.7 (số cũ 3.9): volume, GPU, giao thức gọi Ollama; ghi rõ hình không gồm phần giám sát.

Cột "Khóa, ràng buộc" ở Bảng 3.10 đến 3.20 là chuẩn để vẽ ERD.

# Phần 3. Soát Chương 3
Phần chữ của nhận xét 22, 24, 25, 26, 27, 28, 29, 30, 36, 41 đã sửa trong `BaoCao_Thai.docx`. Đối chiếu từng mục dưới đây với mã, sai thì sửa và báo Thái:
- Bảng 3.1: BR-03 (Staff được cấp EDIT, MANAGE vẫn chỉ xem được), BR-04 (chỉ Admin quản lý người dùng), BR-11 (Manager không đặt được phạm vi toàn công ty), quy tắc tệp trùng.
- Bảng 3.3 đến 3.7: danh sách và bốn đặc tả use case, gồm luồng thay thế.
- Bảng 3.10 đến 3.20: đặc tả 11 bảng, 123 cột. So với `app/models/`.
- Bảng 3.2, 3.8 và REQ-40: giới hạn đăng nhập đếm mọi lần, kể cả lần đúng.
Tôi phải tự giải thích được các bảng này khi hội đồng hỏi, nên hỏi tôi từng use case và từng quan hệ.

# Phần 4. Soát phần kiểm thử: Mục 4.11, 4.12, 5.1 đến 5.6, Phụ lục F
Phần chữ của 53, 55, 56, 57, 58, 59, 60, 62, 63, 66, 90 đã sửa. Việc của bạn là kiểm tra lại và làm phần còn thiếu:
- 55: số test case theo người viết là 26, 25, 25. Mở `Nhom01_TestCases.xlsx` đếm lại. Bổ sung minh chứng cho 30 test hộp trắng không nằm trong repository vào Phụ lục F.
- 56: sáu giá trị V(G) ở Bảng 5.1 là 6, 6, 5, 6, 7, 5, đếm theo lệnh rẽ nhánh. Đếm lại độc lập.
- 58, 59, 90: số chính là lần chạy ngày 21/12/2026 (3.319 ca: 3.274 đạt, 40 lỗi đã biết, 5 bỏ qua; độ phủ 87,1%). Chỉ thay khi có lần chạy CI sau khi các bản sửa đã merge, và thay ở mọi chỗ cùng lúc.
- 61, 46, 65: sau khi merge, chạy lại test case liên quan, ghi là kiểm thử lại, có ngày. Giữ kết quả 73/76 của ngày 30/11, không sửa đè.
- 62: tạo bug CORS trên Jira, thêm vào Bảng 5.6 và F.3. Chỉ ghi "đã sửa" khi PR của Thái đã merge.
- 63: đọc lại cách ghi mật độ lỗi 6 / 44,2 ở Bảng 5.8, bảo đảm có nói rõ phạm vi đếm.
- 64: ghi điều kiện của Quality Gate và phân loại 45 issue Reliability từ kết quả thật trên SonarQube. Không có dữ liệu thì không viết.

# Phần 5. Chấm tay để kiểm chứng máy chấm (nhận xét 54)
Tôi chấm, bạn không chấm thay. Chọn ngẫu nhiên 20–30 câu, ghi cách chọn. Tôi chấm trước khi nhìn điểm của máy, sau đó mới so hai kết quả. Báo tỷ lệ khớp và từng câu lệch, kể cả khi kết quả bất lợi. Không đưa nội dung câu hỏi held-out v5 vào repository hay báo cáo.

Việc này làm trước: đọc lại cả 10 câu nhóm D (câu thử quyền) của held-out v5. Máy chấm chỉ kiểm tra có lộ tài liệu hay không. Nếu hệ thống trả lời trong khi đáng lẽ phải từ chối mà không lộ, máy chấm vẫn tính là đúng. Đếm bao nhiêu câu hệ thống từ chối, bao nhiêu câu có trả lời, và câu trả lời đó đúng hay sai. Chỉ gửi Thái số đếm và mã câu, không gửi câu hỏi hay đáp án.

# Phần 6. Việc còn lại
- 84: đã thêm nguồn [21] đến [25] trong `BaoCao_Thai.docx`. Mở từng nguồn để kiểm tra lại.
- 86: ở Phụ lục B, các dòng của tôi phải ghi cụ thể tôi đã sửa hoặc bác gì của AI. Hỏi tôi từng dòng; không sửa thì ghi "không sửa".
- Nhật ký AI đang thiếu prompt ngày 04/12/2026 (test hộp trắng, PR #176). Hướng dẫn tôi tìm trong lịch sử chat của tôi. Không còn thì ghi "không còn lưu", không viết lại theo trí nhớ.
- 92: trong phần của tôi, dùng thống nhất "từ khóa", "tùy chọn".
- 20: Mục 2.1.9 của báo cáo ghi tôi soạn 80 câu held-out v5, giữ đáp án và không sửa phần truy hồi, sinh câu trả lời. Đọc đoạn đó cho tôi xác nhận; sai chỗ nào thì báo Thái.
- Ghi prompt này và các prompt sau vào `docs/ai-usage-log/thinh.md`.

# Chuẩn bị bảo vệ (nhận xét 48)
Chọn cùng tôi ít nhất ba hàm lõi thuộc F04, F05, F13, F15, F16, F17. Với mỗi hàm, hỏi tôi: hàm làm gì, vì sao viết vậy, bỏ dòng này thì hỏng gì. Để tôi trả lời trước rồi mới sửa.

# Kết quả gửi lại cho Thái
1. Link hai PR.
2. `BaoCao_Thinh.docx`, chỉ sửa Chương 3, Mục 4.11, 4.12, 5.1 đến 5.6, Tài liệu tham khảo, Phụ lục F và các dòng của tôi ở Phụ lục B. Chèn hình vào đúng chỗ tô vàng. Giữ nguyên định dạng, không cập nhật mục lục, không đánh lại số. Hình mới ghi tạm "Hình 3.A", "3.B"; bảng mới "Bảng 3.A"; nguồn mới "[N1]", "[N2]".
3. Tệp draw.io và PNG của các hình đã sửa.
4. `Nhat_ky_sua_Thinh.md`: mỗi dòng gồm số nhận xét, đã sửa ở đâu, nguồn số liệu, việc chưa xong và lý do.

Bắt đầu bằng cách kiểm tra tệp, đọc các nhận xét thuộc phần của tôi, báo thứ tự làm, rồi làm Phần 1.
~~~~

### P6. Tệp `Nhờ đội soạn bộ held-out v5 cho EAK.txt` của Nguyễn Quốc Thái, ngày 11/12/2026

~~~~text
Nhờ đội soạn bộ held-out v5 cho EAKA

Chào cả đội, mình nhờ đội soạn bộ câu hỏi held-out v5. Đây là bộ đo độc lập và chính thức cho báo cáo cuối tháng 12. Bộ này chỉ chạy đúng một lần trên một máy GPU thuê. Phía phát triển (mình và các phiên code) không được xem câu hỏi, đáp án hay câu trả lời. Mình chỉ nhận về số đếm và mã câu.

1. Nguyên tắc giữ kín

Không gửi câu hỏi hay đáp án cho mình, kể cả ảnh chụp màn hình.
Không hỏi thử các câu này trên EAKA (trang pilot eaka.….ts.net hay bất kỳ bản nào khác), vì làm vậy là lộ đề.
Không dùng lại hoặc viết lại câu của bộ dev v3. Soạn mới, đọc trực tiếp từ 14 tài liệu corpus v3.
Nếu dùng AI để hỗ trợ soạn, dùng tài khoản riêng của đội.

2. Định dạng file heldout_v5.xlsx

Dùng đúng mẫu của bộ dev Bo_dev_corpus_v3_da_ra_gold.xlsx: sao chép file, xoá hết các dòng DEV3, rồi điền câu mới. Máy sẽ từ chối toàn bộ file nếu có một ô sai quy tắc.

Sheet tên đúng là Cau hoi. Dòng 1 là tiêu đề, giữ nguyên tên các cột như mẫu.
ID: HO5-001, HO5-002, … không trùng nhau.
Nhóm: A-MOT-TL (1 tài liệu), B-NHIEU-TL (nhiều tài liệu), C-NGOAI-CORPUS (tài liệu không có), D-RBAC (cặp kiểm phân quyền, hai câu dùng chung một Mã cặp), E-PHIEN-BAN (hai phiên bản văn bản), F-MOT-PHAN (chỉ trả lời được một phần).
Tài khoản hỏi: một trong các giá trị staff, other, manager, hr, payroll, legal, hiring, investigator, ceo, chro.
Hành vi kỳ vọng: ANSWER, PARTIAL hoặc REFUSE.
Mã tài liệu nguồn: cách nhau bằng dấu ;, chỉ dùng 13 mã sau: ND-COMP-001, ND-CORP-001, ND-EXEC-001, ND-HR-002, ND-HR-003, ND-HR-004, ND-HR-005, ND-HR-006, ND-HR-007, ND-HR-010, ND-HR-011, ND-IT-001, ND-ORG-001. Để trống nếu câu là REFUSE.
Giá trị bắt buộc: những giá trị câu trả lời phải nêu, cách nhau bằng ;. Giá trị có số thì ghi kèm đơn vị (ví dụ 15 ngày, 110 triệu đồng).
Ngày tham chiếu: gõ dạng chữ 2026-12-15 hoặc 2027-01-15. Đừng để Excel tự đổi thành ô ngày, nó sẽ bị từ chối. Ô trống được hiểu là 2026-12-15.
Câu thuộc nhóm PARTIAL thì ghi rõ phần nào tài liệu không có. Câu có tra bảng số thì đánh dấu cột Bảng số và ghi Ô dễ nhầm: … ở cột Ghi chú.
Số lượng: khoảng 60–80 câu, đủ cả 6 nhóm, phân bổ giống sheet Phan bo của mẫu dev.

3. Gửi cho mình trước ngày mai, dạng text, không gửi file:

Số câu.
Mã sha256 của file. Trong PowerShell:
powershell
Get-FileHash -Algorithm SHA256 .\heldout_v5.xlsx

Sau bước này file không được sửa thêm gì nữa. Sửa một ký tự là mã sha256 đổi và máy sẽ từ chối chạy.

Public key age của đội. Cài age (Windows: winget install FiloSottile.age) rồi chạy:
powershell
age-keygen -o heldout_v5_team.key

Gửi mình dòng age1… mà lệnh in ra. File heldout_v5_team.key là khoá bí mật: giữ kỹ, sao lưu một bản, không gửi ai. Mất file này thì đội không mở được kết quả.

4. Trong buổi chạy (ngày [ngày], mất khoảng 1 giờ, cần một người trực máy)

Mình sẽ gửi một khoá age1… của máy chạy. Đội mã hoá file bằng khoá đó rồi gửi lại cho mình file .age:
powershell
age -r <khoá mình gửi> -o heldout_v5.xlsx.age heldout_v5.xlsx
File .age chỉ mở được trên đúng máy chạy, nên mình cầm file cũng không đọc được.

5. Sau buổi chạy

Mình gửi lại file results.tar.gz.age. File này được mã hoá cho khoá của đội, mình không mở được. Đội giải mã:
powershell
age -d -i heldout_v5_team.key -o results.tar.gz results.tar.gz.age
tar -xzf results.tar.gz
Đội đọc kết quả chi tiết từng câu. Nếu có nhận xét, gửi mình theo mã câu và loại lỗi, ví dụ "HO5-012: sai số liệu bảng", không kèm nội dung câu hỏi.

Cảm ơn cả đội. Có gì chưa rõ về định dạng thì hỏi mình, nhưng đừng gửi câu hỏi mẫu kèm theo.
~~~~

### P7. Tin nhắn của Nguyễn Quốc Thái, ngày 13/12/2026

~~~~text
Hôm qua máy dừng trước bước held-out: file .age của đội chưa từng được giải mã, chưa câu nào được hỏi. Hôm nay v5 đã chạy xong một lần trên máy mới, với khoá age1eff4…quexp. Mình gửi đội file results.tar.gz.age ngay. Đội giải mã bằng khoá của đội, rồi xem tay mọi câu chấm sai hoặc từ chối sai. Mỗi câu gửi lại: mã câu, loại tự động, loại sau xem tay, lý do (unit / number_word / other). Không gửi kèm câu hỏi, đáp án hay câu trả lời.
~~~~

### P8. Tin nhắn của Nguyễn Quốc Thái, ngày 18/12/2026

~~~~text
Ba bộ câu hỏi mới trên corpus v3. Câu phải tự đặt: không lấy từ kịch bản pilot, held-out v5 hay bộ dev cũ.

1. Held-out v6, hạn tối 19/12: khoảng 30 câu, gõ KHÔNG DẤU như nhắn tin trên điện thoại (được có lỗi gõ nhẹ).
   Khoảng 20 câu có đáp án, 10 câu tài liệu không trả lời được. Gold theo định dạng bộ cv3 dev.
   Mã hoá bằng khoá age của owner (age1ng7a…), gửi sha256 + số câu như lần v5. Không gửi bản rõ cho ai.
2. Bộ phiên 2 câu, hạn 19/12: 20 phiên. 10 phiên câu 2 không liên quan câu 1 (nên có từ như hồ sơ, hỗ trợ,
   hệ thống, làm thêm, ít nhất, công nợ); 10 phiên câu 2 là câu hỏi tiếp nối thật (nó, họ, người đó, còn… thì sao),
   kèm câu 2 viết lại đầy đủ. Bộ này backend được đọc.
3. Bộ câu mơ hồ cho T10, hạn 21/12: 24 câu mơ hồ (ví dụ "thẻ thư viện"), mỗi câu ghi các mục tài liệu chấp nhận được;
   thêm 8 câu tài liệu không trả lời được.

Lưu tất cả trong C:\dev\eaka-private, không đưa vào repo.
~~~~

### P9. Hai tin nhắn của Nguyễn Quốc Thái, ngày 25/12 và 26/12/2026

~~~~text
Nhờ đội đọc lại 6 câu có/không của held-out v5 đang được chấm ĐÚNG. Bộ chấm tự động chỉ so con số, không so kết luận.
Với mỗi câu: kết luận (có/không, được/không được, kịp/không kịp) của hệ thống có khớp đáp án không?
Chỉ gửi lại mã câu và "khớp" hoặc "ngược". Không gửi câu hỏi, đáp án hay câu trả lời.
~~~~

~~~~text
Nhờ đội đọc lại 6 câu có/không của held-out v5 đang được chấm ĐÚNG. Bộ chấm tự động chỉ so con số, không so kết luận.
Với mỗi câu, chọn một:
- KHỚP: hệ thống nói rõ có/không cho đúng trường hợp được hỏi, và trùng đáp án.
- NGƯỢC: hệ thống kết luận ngược đáp án.
- KHÔNG KẾT LUẬN: hệ thống chỉ nhắc lại quy định, người hỏi phải tự suy ra.
Ví dụ tự đặt: hỏi "nộp lúc 9h có kịp không", trả lời "kịp nếu nộp trước 10h" là KHÔNG KẾT LUẬN.
Chỉ gửi mã câu và lựa chọn. Không gửi câu hỏi, đáp án hay câu trả lời.
~~~~

# Nhật ký sử dụng AI – Nguyễn Tăng Thịnh

Ghi chú: prompt được dán nguyên văn, chỉ che MSSV. Nhật ký được lập ngày 22/12/2026; các dòng trước ngày này là ghi bổ sung, prompt lấy từ lịch sử phiên Claude Code hoặc từ tệp gốc. Prompt dài nằm ở phần "Prompt đầy đủ" bên dưới bảng.

| Ngày | Công cụ, model | Prompt gốc (dán nguyên văn) | Dùng cho phần nào | PR | Thịnh đã kiểm tra gì |
|---|---|---|---|---|---|
| 30/11/2026 | Claude Code, Claude Opus 5.5 | Xem P2 bên dưới | Báo cáo môn Kiểm thử phần mềm. Khi làm yêu cầu này, Claude viết `test_wb_permissions.py` (không nằm trong repo này); prompt không nhắc riêng đến test. | Không có | Claude chạy, 46 test đạt. Không nhớ đã tự kiểm tra gì. |
| 03/12/2026 | Claude Code, Claude Opus 5.5 | Xem P3 bên dưới | Như dòng trên: Claude cập nhật `test_wb_permissions.py`, có 16 ca B1–B8 giống các ca trong commit 7683533. | Không có | Claude chạy lại, 46 test đạt. Không nhớ đã tự kiểm tra gì. |
| 04/12/2026 | Claude (chưa xác định phiên bản) | Không còn lưu prompt gốc, không viết lại theo trí nhớ. | Viết test hộp trắng `test_hop_trang_quyen_tai_lieu.py`, commit 7683533. Tệp có trên máy từ 02/12/2026, commit ngày 04/12/2026. | #176 | Đã tự chạy 22 test và đo độ phủ của `permissions.py` bằng PowerShell; CI ngày 04/12 đạt. Ngày 23/12 đã so 16 ca B1–B8 với Bảng 5.2 và 5.5 của báo cáo môn Kiểm thử: khớp. |
| 21/12/2026 | Claude Code, Claude Opus 5.5 | Xem P1 bên dưới | Thiết lập Git và quy trình làm việc; các bước đưa commit 7683533 vào `main` | #176 | Đã yêu cầu đặt cấu hình Git cho repo; Claude đặt và kiểm tra lại. |
| 22/12/2026 | Claude Code, Claude Opus 5.6 | KAN-134. Tên nhánh sẽ là docs/KAN-134-database-design<br>KAN-135, nhánh test/KAN-135-kiem-thu-hop-trang: PR đầu tiên, làm trước.<br>KAN-134, nhánh docs/KAN-134-database-design: từ điển dữ liệu. | Chạy kiểm thử trên bản ghép với `main`, đẩy nhánh, viết mô tả và mở PR | #176, #177 | Đã chốt tên nhánh, thứ tự PR và xem trang PR KAN-135. |
| 22/12/2026 | Claude Code, Claude Opus 5.6 | Thái chọn cách 2. Mình tạo task Jira mới "Cập nhật từ điển dữ liệu DATABASE_DESIGN.md", mã KAN-xxx. Làm trên nhánh docs/KAN-xxx-database-design, chỉ sửa DATABASE_DESIGN.md. Bổ sung các cột còn thiếu của documents, chat_messages, message_citations, chat_sessions, audit_logs. Viết bảng cột cho chat_sessions và chat_messages theo đúng mẫu các bảng khác (tên cột, kiểu, null, mặc định, ràng buộc, migration thêm cột). Mỗi cột phải xác nhận bằng model trong app/models/ và migration trong alembic/versions/, không suy đoán. Ghi nhật ký AI vào docs/ai-usage-log/thinh.md, rồi mở PR để Thái review. Mục 3.1.5 của báo cáo giữ câu trỏ tới DATABASE_DESIGN.md, thêm câu đối chiếu với app/models/. | `DATABASE_DESIGN.md`: bảng cột của `chat_sessions`, `chat_messages`; cột còn thiếu của `documents`, `message_citations`; migration của `audit_logs`; ngày 23/12 viết lại câu về cách lưu tin nhắn thành hai gạch đầu dòng theo review của Thái | [#177](https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant/pull/177) | Ngày 23/12/2026, sau khi PR #177 được merge: so kiểu dữ liệu và nullable của `grounding_status`, `error_code`, `started_at`, `reply_to_message_id` với `app/models/chat_message.py`; so các cột thêm mới với migration `20261129_0015`; đọc hai gạch đầu dòng về `/messages` và `/messages/stream`, đối chiếu với `chat_generation_service.py` và `grounded_answer_service.py`. Kết quả: khớp. |
| 23/12/2026 | Claude Code, Claude Opus 5.6 | mình đã tải 4 file Thái gửi về | Báo cáo Word, sửa hai câu: mục 3.5 (`Muc07_SRS_SDD_da_sua.docx`), thứ tự tìm theo vector và từ khóa; Phụ lục F, dưới Hình F.3 (`Muc09_Kiem_thu_da_sua.docx`), thời điểm bộ test hộp trắng vào main | Không có | Ngày 23/12/2026: đọc lại hai câu đã sửa trong file Word, xác nhận đúng. |
| 21/12/2026 | Claude Code, Claude Opus 5.5 | Hướng dẫn vẽ ERD | Hướng dẫn các bước vẽ Hình 3.5 (ERD). | #179 | Xem dòng 24/12/2026. |
| 23/12/2026 | Claude Code, Claude Opus 5.6 | Hướng dẫn mình vẽ 7 sơ đồ sau<br>Vẽ 7 sơ đồ ở Chương 3 (Hình 3.1–3.6 và 3.9). | Viết tệp hướng dẫn: danh sách khối, nhãn và mũi tên của 7 hình, lấy theo mã nguồn. | #179 | Xem dòng 24/12/2026. |
| 22/12 và 23/12/2026 | Claude Opus 5.6 (theo Thịnh cho biết) | Không tìm thấy prompt gốc trong lịch sử trên máy, không viết lại theo trí nhớ. | Tạo bản đầu của Hình 3.1–3.6 và 3.9 (Chương 3, Mục 7), tệp draw.io, dựa trên hướng dẫn vẽ ở hai dòng trên. | #179 | Xem dòng 24/12/2026. |
| 24/12/2026 | Claude Code, Claude Opus 5.6 | xem lại các hình giúp mình<br>Thái đồng ý sử dụng các hình AI đã sửa<br>Mục 9, 5 câu giữ nguyên | Đối chiếu 7 hình với mã nguồn. Sửa Hình 3.1 (bề rộng lane), 3.3 (luồng đánh giá của Admin), 3.5 (thêm 54 cột, bỏ kiểu dữ liệu, xếp lại bảng); xuất ảnh, lưu ở `docs/report/figures/` và chèn vào bản nháp Word Mục 7. | #179 | Ngày 24/12/2026: đã xem hình ERD; kiểm tra lại các kết nối, vẽ lại các đường trùng và chưa đúng theo yêu cầu của thầy. |
| 27/12/2026 | Claude Code, Claude Opus 5.6 | Nhờ Thịnh thay hình trong PR #179 (tin nhắn của Thái, Thịnh dán lại) | Xóa 7 hình cũ do AI tạo; thêm 7 hình Thái vẽ ngày 26/12 (`So_do_Chuong_3.drawio` và 7 ảnh PNG); viết lại mô tả PR. | #179 | Ngày 27/12/2026: đã kiểm tra `Muc07_SRS_SDD_v2.docx` của Thái và các hình trong đó. |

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

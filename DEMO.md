# Demo stack (eaka-demo)

Stack trình diễn trên một máy, có frontend mới (PR #61), dựng thẳng từ repo bằng
`deploy/demo/demo.ps1`. Không có secret trong file này. Kịch bản cũ của MVP nằm ở `DEMO_SCENARIO.md`.

- **URL:** <http://127.0.0.1:18480> hoặc <http://localhost:18480>.
  - Bản build gọi API cùng origin (BR-13, `VITE_API_BASE_URL=""`), nên host nào cũng chạy.
  - Không publish cổng nào khác: nginx của frontend chuyển `/api/` và `/health/` sang container API.
- **Cấu hình:**
  - mặc định của `main`: `simple` (s1-s3), `qwen3.5-text:4b`, DRAFT `exclude`, chọn chunk `rrf`;
  - `.env` của demo (do `demo.ps1 init` tạo) thêm `LLM_OLLAMA_KEEP_ALIVE=30m` để model không bị dỡ giữa buổi.

## Chạy từ bản clone mới

Mọi thứ cần để dựng demo đều nằm trong repo: script ở `deploy/demo/`, 9 PDF của UAT Corpus v2 ở
`eval-data/corpus-v2/` (kiểm SHA-256 trước khi nạp), 4 tài liệu RBAC dev sinh từ
`tests/acceptance/rbac_dev_v1.yaml`, câu hỏi dev đọc theo ID từ `eval-data/uat/questions.json` và
`tests/acceptance/rbac_dev_v1.yaml`. Không cần file nào ở ngoài repo.

**Yêu cầu máy**

- Windows 10/11, Windows PowerShell 5.1 hoặc PowerShell 7, Git, Python 3.12 trên host (chỉ thư
  viện chuẩn, cho `scripts/deploy/ollama_text_model.py` và `check_demo.py`).
- Docker Desktop (WSL 2), VM được cấp ít nhất 4 GB. RAM máy tối thiểu 8 GB (máy đã đo), nên có 16 GB.
- Ollama chạy trên host (đã đo với 0.40.15). Nên có GPU NVIDIA từ 4 GB VRAM; chỉ CPU vẫn chạy
  nhưng khoảng 77 s mỗi câu (`DEPLOYMENT.md`).
- Khoảng 15 GB đĩa trống: image backend khoảng 2,4 GB, model Ollama khoảng 3,3 GB, model e5,
  cache build.
- Mạng ở lần đầu: Docker Hub, PyPI, npm, Hugging Face (model e5), registry của Ollama.
- Cổng `127.0.0.1:18480` còn trống.

**Các bước** (PowerShell, đứng ở thư mục gốc của bản clone)

```powershell
git clone https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant.git eaka
cd eaka
git checkout test-2026-11-27
Set-ExecutionPolicy -Scope Process Bypass   # Windows mặc định chặn chạy .ps1

# 1. Ollama (DEPLOYMENT.md 3.1, 3.2): đặt 2 biến rồi khởi động lại Ollama
[Environment]::SetEnvironmentVariable('OLLAMA_CONTEXT_LENGTH', '8192', 'User')
[Environment]::SetEnvironmentVariable('LLAMA_ARG_CACHE_RAM', '2048', 'User')

# 2. Model qwen3.5-text:4b (một lần; máy không có GPU thì bỏ --num-gpu 99)
python scripts/deploy/ollama_text_model.py qwen3.5:4b qwen3.5-text:4b --num-gpu 99

# 3. .env từ .env.example và 4 mật khẩu demo
.\deploy\demo\demo.ps1 init

# 4-7. image, stack, dữ liệu, làm nóng
.\deploy\demo\demo.ps1 build     # 2 image theo commit, lần đầu khoảng 10-20 phút
.\deploy\demo\demo.ps1 up        # chờ /health/live qua 18480
.\deploy\demo\demo.ps1 seed      # 13 tài liệu và tài khoản ops, vài phút
.\deploy\demo\demo.ps1 warmup    # nạp LLM, đo 3 câu dev

# 8. kiểm tra
python deploy\demo\check_demo.py --matrix
.\deploy\demo\demo.ps1 questions # ID và nội dung các câu mẫu
```

- **`init`:**
  - chép `.env.example` thành `.env`, thay `SECRET_KEY` và mật khẩu Postgres bằng giá trị ngẫu nhiên;
  - đặt `LLM_ENABLED=true`, `LLM_PROVIDER=ollama`, `LLM_OLLAMA_KEEP_ALIVE=30m`, `LLM_MAX_OUTPUT_TOKENS=512`;
  - thêm dòng đánh dấu `EAKA_PROFILE=demo` (xem `.env` của demo bên dưới);
  - tạo 4 biến môi trường User `EAKA_DEMO_{ADMIN,MANAGER,STAFF,OPS}_PASSWORD` ngẫu nhiên nếu chưa có;
  - không ghi đè `.env` có sẵn, không in mật khẩu nào. `.env` có sẵn mà không có dòng đánh dấu thì `init` dừng.
- **Máy chỉ có CPU:** sau `init`, sửa `LLM_TIMEOUT_SECONDS=600` trong `.env`.
- **Mật khẩu để đăng nhập giao diện:** `[Environment]::GetEnvironmentVariable('EAKA_DEMO_STAFF_PASSWORD', 'User')` (thay `STAFF` bằng vai trò cần dùng).
- **Kết quả mong đợi** (đã thử từ bản clone mới của `a4add79` ngày 2026-11-28, 47/47 kiểm tra đạt):
  - `seed` báo `READY` cho cả 13 tài liệu, khoảng 6,5 phút (gồm tải model e5);
  - `warmup` in 3 dòng `ANSWERED citations=1`; câu đầu tiên sau khi dựng mới mất khoảng 130 s, hai câu sau khoảng 16-17 s;
  - `check_demo.py --matrix` kết thúc bằng `N/N checks passed`, và bảng câu hỏi × vai trò khớp bảng ở mục "Kịch bản".
- **`.env` của demo:** `demo.ps1` dùng `.env` ở gốc repo nó nằm trong, và volume Postgres giữ mật khẩu của `.env` lúc volume được tạo. Vì vậy `.env` và volume `eaka-demo_*` đi cùng nhau.
  - Mọi lệnh trừ `init`, `build`, `questions` chỉ chạy khi `.env` có dòng `EAKA_PROFILE=demo`. Thiếu dòng đó (ví dụ `.env` của stack phát triển), `demo.ps1` dừng ngay với thông báo, chưa gọi docker.
  - Nên chạy demo từ một bản clone riêng, không từ checkout phát triển.
  - `.env` demo tạo trước 2026-11-28 không có dòng đánh dấu: kiểm đúng là `.env` của demo rồi thêm dòng `EAKA_PROFILE=demo` bằng tay. Trên máy owner việc này đã làm xong: xem "Máy owner" dưới đây.
  - Với một bản clone mới, `init` rồi `reset` cho ra cặp `.env` và volume khớp nhau.
- **Chạy song song với một stack demo khác trên cùng máy:** đặt `$env:EAKA_DEMO_PROJECT` (mặc định `eaka-demo`) trước mọi lệnh. Hai stack vẫn dùng chung cổng 18480, nên chỉ bật một stack mỗi lúc.

## Phần cứng và chuẩn bị

- **Máy đã đo:**
  - RAM 8 GB, Docker Desktop (VM 4 GB);
  - GPU NVIDIA GTX 1650 4 GB;
  - Ollama chạy trên host, với `qwen3.5-text:4b` dựng bằng `PARAMETER num_gpu 99` (`scripts/deploy/ollama_text_model.py`, `DEPLOYMENT.md`). `ollama ps` phải báo `100% GPU`.
- **Trước khi demo:**
  - tắt V2, stack chính (`enterprise-ai-knowledge-assistant`) và `eaka-smoke`;
  - đóng các ứng dụng nặng (trình duyệt nhiều tab, IDE);
  - RAM trống nên còn ≥ 2 GB.
- **Giới hạn bộ nhớ** (giống `eaka-smoke`) và mức đã dùng:

  | Container | Giới hạn | Đã dùng |
  |---|---|---|
  | api | 1536m (1,5 GiB) | đỉnh 1200 MiB, chạm giới hạn cũ 1200m trong lượt test 2026-11-27, nên đã nâng; 2026-11-29: đỉnh 1011 MiB |
  | chat-worker | 1536m | BR-17, trả lời luồng chat; tự nạp riêng model e5-small ở câu đầu tiên. 2026-11-29: 182 MiB khi chưa trả lời, đỉnh 1108 MiB |
  | worker | 1600m | 1,2-1,36 GiB sau khi nạp tài liệu |
  | postgres | 384m | đỉnh 96 MiB |
  | redis | 64m | |
  | frontend | 64m | |

  Tổng đã dùng (`docker stats`, `check_demo.py --matrix`, main `b961085`, 2026-11-29): đỉnh 2783 MiB, trong VM 4 GB. Reranker là `heuristic`, không nạp model.

- **Giới hạn tần suất** (FN-F1, 2026-11-29): demo dùng giới hạn của `.env`, tức mặc định của code, như production.
  - Cụ thể: 5 lần đăng nhập mỗi 60 s, 20 câu hỏi mỗi 60 s cho mỗi người, 10 lần tải lên mỗi 300 s.
  - Đăng nhập được đếm theo địa chỉ và tài khoản (từ 2026-12-03): sai mật khẩu 5 lần chỉ khóa tài khoản đó trong 60 s, các tài khoản khác vẫn đăng nhập được. Đăng nhập cùng một tài khoản quá 5 lần trong một phút thì nhận 429; chờ hết thời gian báo trong `Retry-After`.
  - `check_demo.py` tự chờ như vậy; `seed` cũng chờ khi tải tới tài liệu thứ 11.
- **6 container chạy lâu dài tự khởi động lại** (`restart: unless-stopped` của `compose.yaml`, từ T09 18/12/2026); migration và seed thì không. Container đã dừng tay thì chạy lại `.\deploy\demo\demo.ps1 up`. Không cần demo nữa thì `demo.ps1 down`, nếu không stack sẽ chạy lại cùng Docker Desktop và chiếm RAM.

## Bố cục (trong repo, `deploy/demo/`)

| Đường dẫn | Nội dung |
|---|---|
| `deploy/demo/demo.ps1` | `init` / `build` / `up` / `seed` / `warmup` / `questions` / `status` / `down` / `reset`; chạy trên repo chứa nó, từ thư mục nào cũng được |
| `deploy/demo/compose.demo.yaml` | Phủ lên `compose.yaml` + `compose.uat-corpus-v2.yaml`:<br>• image riêng;<br>• giới hạn bộ nhớ;<br>• chỉ frontend có cổng (`127.0.0.1:18480`);<br>• `RAG_DIAGNOSTICS_ENABLED=false` (mặc định của app) |
| `deploy/demo/seed_demo.py` | Nạp dữ liệu demo (chạy qua `demo.ps1 seed`, trong mạng của container API, repo mount chỉ đọc) |
| `deploy/demo/check_demo.py` | Kiểm qua nginx, gồm cả xử lý Host (TC-SEC-08: Host lạ không được trả lời, redirect chỉ có đường dẫn tương đối) và profile của API; `--matrix` hỏi các câu mẫu bằng cả 4 tài khoản |
| `deploy/demo/check_profile.py` | Chạy trong container API (qua `check_demo.py`): báo cờ `RAG_*` nào khác mặc định của `main`, và `EVAL_AS_OF_DATE` nếu có đặt (demo không đặt), cùng model và chế độ trả lời |
| `.env` (gốc repo) | Do `demo.ps1 init` tạo từ `.env.example`, secret ngẫu nhiên, có dòng `EAKA_PROFILE=demo`; không commit (`.gitignore`) |

- **Câu hỏi:** repo công khai chỉ ghi ID. `demo.ps1` và `check_demo.py` đọc nội dung theo ID từ bộ dev trong repo, không có câu held-out nào.
- **Image:**
  - `demo.ps1 build` dựng backend `eaka-backend:demo-<commit>` (`docker build --target runtime`) và frontend `eaka-frontend:demo-<commit>`:

    ```
    docker build -f deploy/frontend/Dockerfile --build-arg VITE_API_BASE_URL= .
    ```

    Image frontend là nginx phục vụ bản build của SPA, kèm reverse proxy `/api/`. SSE không bị buffer hay nén, `proxy_read_timeout` là 300 s, và mọi route của app đều trả về `index.html`.
  - Tag theo commit đang checkout, nên `up` báo thiếu image nếu repo đã đổi commit mà chưa `build` lại.
- **Volume:**
  - `eaka-demo_*` (hoặc `<EAKA_DEMO_PROJECT>_*`); `demo.ps1 down` giữ nguyên volume;
  - **Không bao giờ chạy `docker compose down -v`.**
  - Model e5 được tải về volume `*_model_cache` ở lần `seed` đầu; volume này được giữ qua `reset`.
- **Máy owner:** demo chạy từ `C:\dev\eaka-demo\repo`, bản clone từ GitHub (tạo 2026-11-28; ngày 2026-11-29 đã ở `b961085`, `check_demo.py --matrix` 59/59; từ FN-F1 có thêm kiểm `RATE_LIMIT_*`, nên là 60/60).
  - `.env` của nó là bản chép của `.env` demo cũ, có thêm dòng `EAKA_PROFILE=demo`, và cặp với volume `eaka-demo_*`.
  - Bản cũ đã đổi tên, chưa xoá, không dùng nữa: `C:\dev\eaka-demo\demo.ps1.old` (dùng image `demo-5197874`, đã xóa ngày 2026-11-29; không có kiểm `.env`) và `C:\dev\eaka-demo\src_old_2026-11-28` (bản export, không phải checkout git).

## Lệnh

Đứng ở thư mục gốc của repo. **Ngay trước buổi demo, chạy `.\deploy\demo\demo.ps1 reset`.**

- Lệnh hỏi xác nhận: phải gõ `reset demo`.
- Sau đó nó chạy `down`, xoá **chỉ** 3 volume dữ liệu `eaka-demo_postgres_data`, `eaka-demo_redis_data`, `eaka-demo_uploads_data`, rồi chạy lại `up` (gồm migrate), `seed` và `warmup`.
- Nhờ vậy không còn lịch sử chat của lần thử trước, và cache trả lời cũng sạch.
- Volume cache model e5 được giữ lại.
- Toàn bộ mất khoảng 5 phút.

```powershell
.\deploy\demo\demo.ps1 reset      # trước buổi demo: xoá dữ liệu demo, dựng lại (hỏi xác nhận)
.\deploy\demo\demo.ps1 up         # bật stack, chờ /health/live qua 18480
.\deploy\demo\demo.ps1 warmup     # nạp LLM + embedding, đo 3 câu dev (chạy trước khi trình bày)
.\deploy\demo\demo.ps1 status
.\deploy\demo\demo.ps1 down       # tắt, giữ volume
.\deploy\demo\demo.ps1 seed       # chỉ khi dựng mới: nạp dữ liệu (idempotent)
.\deploy\demo\demo.ps1 questions  # ID và nội dung các câu mẫu
python deploy\demo\check_demo.py [--matrix]
```

## Dữ liệu và tài khoản

- **Tài liệu:**
  - UAT Corpus v2: 9 tài liệu, nạp qua `scripts/eval/bootstrap_corpus_v2.py` như eval. `UAT-LEAVE-AUTHORITY-001` là DRAFT nên không bao giờ được dùng để trả lời; `UAT-GROUNDING-001` là PRIVATE và chỉ cấp quyền cho manager.
  - 4 tài liệu của bộ RBAC dev (`tests/acceptance/rbac_dev_v1.yaml`). Riêng trong demo, `RBAC-REV-001` là tài liệu DEPARTMENT của UAT-KNOWLEDGE (trong bộ dev nó là PRIVATE, có quyền bị thu hồi). Nhờ vậy mỗi phòng ban có một tài liệu DEPARTMENT.
- **Tài khoản** (chỉ ghi email). Mật khẩu ngẫu nhiên, lưu ở biến môi trường cấp User `EAKA_DEMO_<VAI_TRÒ>_PASSWORD`:

  | Email | Vai trò | Phòng ban | Thấy |
  |---|---|---|---|
  | `admin.uat@example.test` | ADMIN | (không) | 13 tài liệu |
  | `manager.uat@example.test` | MANAGER | UAT-KNOWLEDGE | 12 (mọi tài liệu trừ RBAC-OPS-001) |
  | `staff.uat@example.test` | STAFF | UAT-KNOWLEDGE | 10 (ORGANIZATION + RBAC-REV-001) |
  | `ops-staff.rbac@example.test` | STAFF | UAT-OPS | 10 (ORGANIZATION + RBAC-OPS-001) |

  `<VAI_TRÒ>` lần lượt là `ADMIN`, `MANAGER`, `STAFF`, `OPS`.

## Kịch bản 5-7 phút

Câu hỏi chỉ lấy từ bộ dev (UAT Q001-Q100 và RBAC dev), không dùng held-out. Nội dung câu in bằng `.\deploy\demo\demo.ps1 questions` (kèm 4 câu dự phòng: Q027, Q061, RBD-02, RBD-09). Kết quả dưới đây đo ngày 2026-11-27.

| Câu | Tài liệu (mức hiển thị) | admin | manager | staff | ops-staff |
|---|---|---|---|---|---|
| Q016 | ND-HR-002 (ORGANIZATION) | trả lời | trả lời | trả lời | trả lời |
| Q043 | ND-HR-004 (ORGANIZATION) | trả lời | trả lời | trả lời | trả lời |
| Q084 | ND-HR-006 (ORGANIZATION) | trả lời | trả lời | trả lời | trả lời |
| RBD-01 | RBAC-MGR-001 (PRIVATE, quyền cho manager) | trả lời | trả lời | từ chối | từ chối |
| RBD-13 | RBAC-REV-001 (DEPARTMENT, UAT-KNOWLEDGE) | trả lời | trả lời | trả lời | từ chối |
| RBD-07 | RBAC-OPS-001 (DEPARTMENT, UAT-OPS) | trả lời | từ chối | từ chối | trả lời |

1. **(1 phút) staff:** đăng nhập, hỏi Q016, rồi mở trích dẫn để xem trang PDF.
   - Q016 đã chạy trong `warmup`, nên trả lời trong 1-2 s nhờ cache.
2. **(2 phút) staff:** hỏi Q084, một câu **mới** chưa có trong `warmup`.
   - Mất 15-19 s: đây là thời gian thật, gồm tìm tài liệu, gọi LLM và kiểm câu trả lời.
   - **Điểm mới, nên cho xem (BR-17):** trong lúc chờ câu trả lời, bấm **Tài liệu** ở thanh bên để rời trang chat.
     - Câu trả lời vẫn chạy trên máy chủ, ở worker `chat`.
     - Khi xong, góc màn hình hiện thông báo **"Đã có câu trả lời"**. Trang kiểm 4 giây một lần, nên thông báo có thể trễ vài giây.
     - Bấm **Mở cuộc trò chuyện** trên thông báo để quay lại đúng session đó: câu trả lời đã nằm sẵn, kèm trích dẫn.
     - Nói rõ: rời trang không làm mất câu trả lời; chỉ nút **Dừng** mới hủy nó.
   - Nói rõ: câu đã hỏi trước đó thì trả nhanh vì có cache trả lời.
   - Nếu còn thời gian, hỏi thêm Q043.
3. **(1,5 phút) staff rồi manager:**
   - staff hỏi RBD-01 và nhận câu từ chối cố định, không có trích dẫn (tài liệu PRIVATE của manager);
   - đổi sang manager, hỏi lại RBD-01 và được trả lời từ RBAC-MGR-001.
4. **(1,5 phút) cùng phòng và khác phòng:**
   - staff hỏi RBD-13 và được trả lời (tài liệu DEPARTMENT của phòng mình);
   - ops-staff hỏi RBD-13 thì bị từ chối;
   - ops-staff hỏi RBD-07 và được trả lời (tài liệu của phòng vận hành), còn staff hỏi RBD-07 thì bị từ chối.
5. **(1 phút) admin:**
   - trang tài liệu: admin thấy cả 13 tài liệu, gồm tài liệu DRAFT;
   - nhắc rằng DRAFT không bao giờ được dùng để trả lời, và câu trả lời chỉ trích tài liệu người hỏi được quyền xem.

## Khi câu đầu chậm

| Trạng thái | Thời gian |
|---|---|
| Câu đầu sau `up` hoặc `reset` (model và API còn nguội) | 50-100 s; khoảng 130 s ngay sau khi dựng mới |
| Câu mới khi model đã nạp | 15-21 s |
| Câu đã hỏi (cache trả lời) | 1-3 s |

- Luôn chạy `.\deploy\demo\demo.ps1 warmup` sau `up` và ngay trước khi trình bày.
- Model ở lại trên GPU 30 phút sau câu cuối. Nếu ngồi chờ lâu hơn, chạy `warmup` lại.
- Nếu một câu vượt quá khoảng 60 s, xem `ollama ps`: model phải báo `100% GPU` và `qwen3.5-text:4b`.

## Stack pilot (eaka-pilot, 17-23/12/2026, DEC-048)

- **Clone riêng**, project `eaka-pilot`: không dùng chung dữ liệu với `eaka-demo` hay `eaka-corpusv3`.
- **Dữ liệu:** corpus v3 (14 tài liệu, `scripts/eval/bootstrap_corpus_v3.py --pilot`).
- **Tài khoản:** `p01.pilot@example.test` ... `p10.pilot@example.test`, quyền giống hệt 10 tài khoản v3 theo thứ tự staff, other, manager, hr, payroll, legal, hiring, investigator, ceo, chro.
  - Tài khoản UAT trên pilot (DEC-050): `manager.uat` và `staff.uat` bị khoá; `admin.uat` dùng mật khẩu riêng 30 ký tự (`EAKA_PILOT_ADMIN_PASSWORD`), ghi cùng file với 10 mật khẩu pilot. Seed UAT của mỗi lần `up` trả lại mật khẩu demo, nên `pilot.ps1 up` áp lại ngay sau đó; `check` báo FAIL nếu mật khẩu demo còn dùng được.
  - Mật khẩu ở biến User `EAKA_PILOT_P01_PASSWORD` ... `EAKA_PILOT_P10_PASSWORD`.
  - `pilot.ps1 init` tạo các mật khẩu còn thiếu và ghi email + mật khẩu vào một file ngoài repo cho owner. Không in ra log.
- **Truy cập:** stack chỉ nghe `127.0.0.1:18480`, cùng cổng với demo, nên không chạy cùng lúc với `eaka-demo`.
  - Máy khác vào qua Tailscale Funnel (DEC-050, `docs/ops/pilot-access-options.md`): `https://eaka.<tailnet>.ts.net`.
  - Owner tự mở trước mỗi buổi và tắt sau buổi, bằng PowerShell chạy Administrator.
  - nginx trả `/robots.txt` với `Disallow: /` và header `X-Robots-Tag: noindex, nofollow`.
- **Log của tuần chạy thử (DEC-050):** `PILOT_LOG_DIR=<thư mục ngoài repo>` trong `.env` của clone, áp dụng bằng `up` trước 17/12 (`deploy/pilot/compose.pilot.yaml`).
  - nginx ghi `frontend-<ngày UTC>.log`: mỗi request một dòng JSON, gồm User-Agent, địa chỉ client (X-Forwarded-For) và có token hay không, không ghi token.
  - api ghi `api.log`, sang ngày UTC mới thì đổi tên thành `api.log.<ngày>`. Log console vẫn như cũ.
  - Không có gì tự xoá; giữ đến hết 31/12.
- **`.env` của clone pilot, thêm cho tuần chạy thử** (owner, 07/12; áp dụng bằng `up` trước 17/12):
  - `EMBEDDING_LOCAL_FILES_ONLY=true`: e5 chỉ nạp từ volume `model_cache`, không hỏi Hugging Face Hub. Đã kiểm: chặn Hub mà chat-worker vừa tạo lại vẫn warmup đạt.
  - `LLM_OLLAMA_KEEP_ALIVE=3h`: api gửi giá trị này trong mọi request, và nó thắng biến `OLLAMA_KEEP_ALIVE` của Ollama, nên model không bị gỡ giữa buổi. Khi model được giữ: VRAM 2,9/4 GB; RAM chỉ thêm khoảng 0,3 GB.
  - `PILOT_MATRIX_FILE=<file câu hỏi corpus v3 dev, ngoài repo>`: `check -Quick` và `-Latency` dùng file này khi không truyền `-Matrix`.
  - `CHAT_NO_ANSWER_MESSAGE` là biến tiếng Việt duy nhất, phải đúng như `.env.example`. Sửa `.env` bằng trình soạn thảo lưu UTF-8; đừng dùng `Get-Content`/`Set-Content` của Windows PowerShell 5.1 khi không có `-Encoding UTF8`.

```powershell
.\deploy\demo\demo.ps1 init                                  # .env của clone pilot
.\deploy\demo\demo.ps1 build                                 # image demo-<commit>
.\deploy\pilot\pilot.ps1 init -AccountsFile <file ngoài repo>
.\deploy\pilot\pilot.ps1 up
.\deploy\pilot\pilot.ps1 seed                                # corpus v3 + 10 tài khoản, in ma trận quyền
.\deploy\pilot\pilot.ps1 check -Matrix <corpus_v3_dev.yaml ngoài repo>
.\deploy\pilot\pilot.ps1 report -From 2026-12-17 -To 2026-12-23
.\deploy\pilot\pilot.ps1 logs -LogDir <thư mục ngoài repo>   # mỗi tối
.\deploy\pilot\pilot.ps1 host -Name eaka.<tailnet>.ts.net     # một lần, rồi up (trước 17/12)
.\deploy\pilot\pilot.ps1 rotate -AccountsFile <file ngoài repo> # 11 mật khẩu mới (10 pilot + admin.uat), 30 ký tự
.\deploy\pilot\pilot.ps1 warmup                                # 2 câu qua stream: nạp model của chat-worker và LLM
.\deploy\pilot\pilot.ps1 check -Latency -Matrix <yaml>          # 10 câu qua stream: p50, p95, câu chậm nhất
.\deploy\pilot\pilot-open.ps1                                  # Administrator: warmup, mở Funnel, cảnh báo kèm giờ mở, in status
.\deploy\pilot\pilot.ps1 check -Base https://eaka.<tailnet>.ts.net -Quick   # khi Funnel mở: 5 câu, khoảng 3 phút; file câu hỏi lấy từ PILOT_MATRIX_FILE
.\deploy\pilot\pilot-close.ps1                                 # Administrator: tắt Funnel, báo lỗi nếu status chưa rỗng
.\deploy\pilot\pilot.ps1 lock                                  # sau 23/12: khoá 10 tài khoản
.\deploy\pilot\pilot.ps1 unlock                                # T13, trước check: mở khoá lại 10 tài khoản, in trạng thái trước/sau, không in mật khẩu
```

- **`check`:**
  - mỗi tài khoản thấy đúng tài liệu của tài khoản v3 tương ứng, và nhận 403/404 cho chi tiết và preview của mọi tài liệu khác;
  - `-Matrix`: 5 câu × 10 tài khoản, câu trả lời trích tài liệu ngoài quyền làm hỏng lượt kiểm (chỉ in ID, trạng thái, mã tài liệu);
  - đăng nhập sai lần thứ 6 trong 60 s phải trả 429.
  - `-Quick`: 5 câu matrix, mỗi câu một tài khoản thuộc 5 vai khác nhau (staff, manager, hr, legal, ceo); các phép kiểm khác giữ nguyên. Chạy local mất 145-179 s.
  - Check lỗi (kể cả bấm Ctrl+C) trong khi `tailscale funnel status` chưa rỗng thì cuối lượt in một khung đỏ nhắc chạy `pilot-close.ps1`.
  - mỗi câu in một dòng trước và một dòng sau (`[3/50] p04 DEV3-011`); quá 300 s hoặc lỗi kết nối là FAIL kèm tên câu.
  - `-Matrix` cũng kiểm stream (cả qua `-Base`): mọi event phải tới đúng lúc, không có khoảng trống quá 30 s vì api gửi heartbeat mỗi 15 s, và stream kết thúc bằng `message.completed`. Lượt thứ hai đóng stream sau `stream.started` rồi nối lại bằng `Last-Event-ID`.
  - Bản kiểm xoá phiên chat của nó, nên `report` không đếm các câu này.
- **Trong 17-23/12:** không tạo lại container `api`. Không chạy `pilot.ps1 up` nữa: clone đã ở main, nên tag image (`demo-<commit>`) khác tag của container đang chạy và `up` sẽ tạo lại api, worker, chat-worker, frontend (đã kiểm bằng `docker compose --dry-run up`).
- **Từ 07/12 đến 17/12 đóng băng pilot** (owner): chỉ sửa lỗi chặn; mọi thay đổi cần `up` phải báo owner trước.
- **Độ trễ** (`docs/ops/pilot-latency.md`): khi đã warmup, p50 22 s, p95 46 s. Câu đầu sau `up` mất thêm khoảng 55 s (chat-worker nguội); câu đầu sau 30 phút không ai hỏi mất thêm khoảng 30 s (Ollama nạp lại model).
- **`report`** đọc database và thư mục log: 403/404 từ `api.log*`, "truy cập lạ" từ `frontend-*.log` (request không có token theo User-Agent, đường dẫn, mã trạng thái và địa chỉ đã che 2 phần cuối), và số lần đăng nhập sai theo tài khoản từ audit log.


### Trước mỗi buổi chạy thử

PowerShell thường, chạy trong clone pilot (`C:\dev\eaka-pilot`); chỉ `pilot-open.ps1` và `pilot-close.ps1` cần Administrator.

1. **RAM:**
   - Đóng các ứng dụng khác: trình duyệt dư, IDE, Claude Code.
   - Không chạy demo hay stack nào khác song song. Lệnh dưới phải chỉ in tên `eaka-pilot-*`:

     ```powershell
     docker ps --format '{{.Names}}'
     ```
   - RAM trống phải từ 1 GB trở lên; nếu chưa đủ thì đóng thêm ứng dụng rồi đo lại:

     ```powershell
     '{0:N1} GB RAM free (need >= 1.0)' -f ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB)
     ```
   - Đo ngày 07/12 khi stack đang chạy:
     - 0,06 GB trống khi model đã nạp và nhiều ứng dụng khác đang mở;
     - 1,0 GB trống sau khi máy khởi động lại, khi model chưa nạp.
     - Phần lớn RAM là máy ảo Docker (giới hạn 3,8 GB) và các ứng dụng khác. Model nằm trên GPU, chỉ tốn khoảng 0,3 GB RAM (`docs/ops/pilot-latency.md`).
2. **Stack đang chạy:** `docker ps` phải có đủ 6 container `eaka-pilot-*` ở trạng thái `(healthy)`.
   - **Tự chạy lại sau khi máy khởi động lại** (từ 07/12):
     - 6 container chạy lâu dài có restart policy `unless-stopped`, đặt bằng `docker update --restart unless-stopped`, không tạo lại container. Seed và migration vẫn là `no`. Từ bản T13, file compose đã có sẵn policy này nên `up` không làm mất nữa (T09).
     - Policy này chỉ có tác dụng khi Docker Desktop tự bật lúc đăng nhập. Trước 07/12 thiết lập đó tắt (`AutoStart: false`), nên ngày 07/12 stack nằm ở `Exited (255)` cho đến khi Docker Desktop được mở tay.
   - **Bật Docker Desktop khi đăng nhập** (owner, một lần):
     - Docker Desktop → Settings (bánh răng) → General → tick "Start Docker Desktop when you sign in to your computer" → Apply.
     - Kiểm tra: lệnh dưới phải in `"AutoStart": true`. Sau đó `docker ps` vẫn phải có 6 container `(healthy)`.

       ```powershell
       Select-String '"AutoStart"' "$env:APPDATA\Docker\settings-store.json"
       ```
   - **Nếu vẫn có container dừng** (ví dụ đã `docker stop`: với `unless-stopped`, container đã dừng tay sẽ không tự chạy lại), khởi động lại đúng 6 container bằng lệnh:

     ```powershell
     docker start eaka-pilot-postgres-1 eaka-pilot-redis-1 eaka-pilot-api-1 eaka-pilot-worker-1 eaka-pilot-chat-worker-1 eaka-pilot-frontend-1
     ```
   - **Không** dùng `pilot.ps1 up`: lệnh này tạo lại api. Với bản clone trước T13, container tạo lại còn lấy restart policy `no` từ file compose cũ.
   - Sau 2 phút mà một container chưa `(healthy)`: `docker restart <tên container>` (không tạo lại container).
   - **Không** bấm Start cho cả project trong Docker Desktop: thao tác đó có thể chạy lại cả container seed `uat-v2-accounts`, vốn trả `manager.uat` và `staff.uat` về mật khẩu demo và mở khóa hai tài khoản này. Nếu lỡ bấm, chạy `check` (mục UAT phải đạt) trước khi mở Funnel.
3. **Mở Funnel:** `.\deploy\pilot\pilot-open.ps1` (Administrator). Script chạy warmup 2 câu trước rồi mới mở.
4. **Kiểm qua Funnel:** `.\deploy\pilot\pilot.ps1 check -Base https://eaka.<tailnet>.ts.net -Quick`, khoảng 3 phút, phải đạt 32/32. Nếu lỗi, đóng Funnel bằng `pilot-close.ps1` trước khi tìm nguyên nhân.
5. **Sau buổi:** `.\deploy\pilot\pilot-close.ps1` (Administrator; chạy lại khi Funnel đã đóng vẫn báo `closed`), rồi `.\deploy\pilot\pilot.ps1 logs -LogDir <thư mục ngoài repo>`.

# Bước 3.1 lần 2 — file, lệnh và lịch sử thử

Không chạy build/solver/benchmark native trên laptop. Local chỉ đọc source/log, test mock hoặc checker schema nhỏ, py_compile, IO/hash/giải mã và sinh báo cáo. Toàn bộ solver và chấm lại hình học data thật chạy trên Actions.

## File thay đổi

Repo public `_publish/benchpub`:

- `lib/m_arch/budget31_fixes.py`: kiểm giờ nội bộ native, wrapper dừng có hạn, chọn khối theo composition, kiểm warm trên chiều dài nguyên.
- `lib/m_arch/sblocks_budget_v2.py`: candidate riêng; giữ nguyên `sblocks_budget.py`, `sblocks.py`, `solver_v2.py`, `safety.py`, checker và benchmark harness gốc.
- `lib/m_arch/test_budget31_fixes.py`, `test_budget31_v2.py`: hồi quy và mocks. Có test dùng checker thật cho extent có phần lẻ.
- `budget31/analyze.py`: thêm tham số cho tên method/cohort mới, giữ mặc định cũ; đếm riêng native timeout/hard kill/invalid warm. `budget31v2/test_analysis.py`: kiểm hồi quy.
- `budget31v2/PLAN.json`, `SOURCES.json`, `worker.py`: cùng8dev,6seed,3CPU,105s nội bộ/120s bên ngoài,35hash runtime; nguyên25hash bản tham chiếu giữ nguyên.
- `budget31v2/build.py`, `replay.py`, `diagnose.py`: build/replay/audit độc lập.
- `budget31v2/native/`: binary chỉ dùng cho grow, complete patch, Cargo.lock, toolchain, SHA và LICENSE Sparrow/jagua-rs.
- `.github/workflows/budget31v2-build.yml`, `budget31v2-diagnose.yml`, `budget31v2.yml`, `budget31v2-analyze.yml`.
- `budget31v2/README.md`, `NOTICE`, `.gitignore` (loại cache Python và binary build đối chứng local).

Local `_publish/`:

- `prepare_budget31v2.py`: đóng băng protocol, không xây/augment data.
- `write_budget31v2_report.py`: sinh Markdown từ144dòng đã chấm lại.
- `publish_budget31v2_report.py`: chỉ publish báo cáo vào private `docs/khanh/`, nối README; không đụng source team.

Thư mục private `_research/IT_Hackathon_2026_NEXT_20261213`:

- `2026-12-13-buoc31-v2.md`, `2026-12-13-buoc31-v2-summary.json`, `2026-12-13-buoc31-v2-rows.jsonl`, `2026-12-13-buoc31-v2-warm.json`, `2026-12-13-buoc31-v2-counts.json`, các receipt và file này.
- Raw artifact ở `remote_reports/`, đã bị ignore. Key chỉ đọc từ nơi lưu hiện có, truyền qua biến môi trường; không ghi giá trị vào source/lệnh/log/report.
- Không sửa `NEXT_DIRECTIONS.md`, input dev hoặc test_locked.

## Lệnh local (PowerShell)

Từ `_publish/benchpub`:

```powershell
python -m pytest lib/m_arch/test_budget31_fixes.py -q --tb=short
python -m pytest lib/m_arch/test_budget31_v2.py -q --tb=short
python -m pytest budget31v2/test_analysis.py -q --tb=short
python -m pytest budget31/test_analyze.py budget31v2/test_analysis.py -q --tb=short
python -m coverage run --include='*/sblocks_budget_v2.py,*/budget31_fixes.py' -m pytest lib/m_arch/test_budget31_fixes.py lib/m_arch/test_budget31_v2.py -q --tb=short
python -m coverage report -m --fail-under=80
python -m pytest lib/m_arch/test_budget31.py lib/m_arch/test_budget31_fixes.py lib/m_arch/test_budget31_v2.py budget31/test_analyze.py budget31v2/test_analysis.py -q --tb=short
python -m py_compile budget31v2/diagnose.py budget31v2/worker.py budget31v2/replay.py budget31v2/build.py budget31/analyze.py lib/m_arch/budget31_fixes.py lib/m_arch/sblocks_budget_v2.py
git diff --check -- .
git status --short -- .
git add -- <file cụ thể trong từng checkpoint>
git commit -m <RED/GREEN/protocol/report message>
git push origin main
```

Từ ZaloAIC:

```powershell
python _publish/prepare_budget31v2.py
python _publish/write_budget31v2_report.py
python _publish/publish_budget31v2_report.py
```

Các kiểm tra phụ dùng `Get-Content`/`rg -n` giới hạn vào source/log/plan, `Get-ChildItem` giới hạn vào artifact, và Python IO để đọc cấu trúc JSON, kiểm SHA Git blob (byte LF), lưu license và tổng hợp các dòng kết quả. Có hai lệnh đọc source GitHub bằng PowerShell bị lỗi tách base64; đã chuyển sang Python `gh api` + base64 decode. Không dùng đầu ra lỗi làm bằng chứng source.

Giải mã (không hiện key):

```text
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in <file.enc> -out <file.tar.gz> -pass env:MVP_ARTIFACT_KEY
tar -xzf <file.tar.gz>
```

## Lệnh và run trên Actions

```powershell
gh workflow run budget31v2-build.yml --repo lenamkhanhh/geo-sweeps
gh workflow run budget31v2-diagnose.yml --repo lenamkhanhh/geo-sweeps
gh workflow run budget31v2.yml --repo lenamkhanhh/geo-sweeps
gh workflow run budget31v2-analyze.yml --repo lenamkhanhh/geo-sweeps -f run_id=49077221409
gh run view <run_id> --repo lenamkhanhh/geo-sweeps --json status,conclusion,jobs
gh run view <run_id> --repo lenamkhanhh/geo-sweeps --log-failed
gh run view <run_id> --repo lenamkhanhh/geo-sweeps --log
gh run download <run_id> --repo lenamkhanhh/geo-sweeps --dir <thư mục riêng từng run>
gh run cancel 49075813188 --repo lenamkhanhh/geo-sweeps
```

Các lệnh `view` lặp để xem tiến độ, không retry theo điểm. `gh run download --name sparrow-deadline` lấy binary/lock/provenance từ build, không compile local. `gh api` được dùng đọc source upstream Sparrow6186a79, LICENSE jagua-rs, danh sách artifact, metadata run và publish private Git tree theo fast-forward.

| Run | Vai trò | Trạng thái/giải thích |
|---|---|---|
|49075147667|Build lần đầu|Thất bại: upstream không có Cargo.lock nhưng dùng --locked|
|49075290438|Build đối chứng + deadline; replay6lượt|Thành công; đối chứng2/2timeout, patched2/2thoát và có output|
|49075813188|Đợt bench đầu|**Hủy, loại toàn bộ** vì audit dùng chiều dài không nguyên, buộc candidate fallback lỗi;24job hoàn tất và24job hủy, raw giữ riêng|
|49076479516|Audit warm|Thất bại vì cùng lỗi schema; phát hiện lỗi bench|
|49076678647|Audit + smoke|Thất bại ở script chẩn đoán thụt dòng, trước bước solver|
|49076777832|Audit + smoke schema đã sửa|Thành công với phương án hộp bao tách rời; chỉ dùng chẩn đoán/preflight, không cộng vào bench|
|49076998558|Audit + smoke cấu hình cuối giữ trượt cũ|Thành công,95,23s, đầu ra hợp lệ+margin, không fallback lỗi|
|49077221409|Bench chính đã sửa|Cùng8ca×6seed×3bản; kết quả trong summary/rows, không gộp đợt hủy|

Các checkpoint RED/GREEN giữ trên `main`: a183d5b→750e25b (helper), b364c39→91f435a (controller), ac84288→e46d2ba (analyzer), 8a6fef8→ef4bd59 (schema), 9bce198→43733bf (giữ slide). Compile check và24test cuối đạt; controller+helper82%, helper100%. Native binary SHA `6e6de7de4a9f98fcffefa8c2e36a33c24292ba76521768c4d8bdc5db13b3b206`.

Không sửa lịch sử để giấu run lỗi. Không dùng số đo đợt bị hủy chọn seed hoặc chọn winner. Không đọc locked/val/holdout hoặc chạy bước3.2.

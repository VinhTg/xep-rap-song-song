# Bước3.1 lần3 — file và lệnh

Phạm vi: chỉ sửa candidate, không đổi checker, harness điểm lỗi, default, dữ liệu hoặc binary của đối chứng. Laptop chỉ chạy mocks/schema tests, compile Python và IO/hash. Native, replay và chấm data thật chạy trên Actions.

## File

Trong `_publish/benchpub`:

- `lib/m_arch/stable_blocks.py`: gọi binary deadline đã có cho cold block; cờ80/20 như cũ; chừa flush, chặn hard timeout, log đầy đủ, kiểm khối đủk/geometry/margin.
- `lib/m_arch/sblocks_budget_v3.py`: candidate riêng, thay hai điểm gọi tạo/tinh chỉnh khối; giữ grow timeout fix và active-contribution selector.
- `lib/m_arch/test_stable_blocks.py`, `test_budget31_v3.py`:8test helper và2test routing. `test_budget31_v2.py`: chạy cùng4contract trên v2/v3.
- `budget31v3/preflight.py`, `worker.py`, `test_stability_analysis.py`, `PLAN.json`, `SOURCES.json`, `README.md`.
- `.github/workflows/budget31v3-preflight.yml`, `budget31v3.yml`, `budget31v3-analyze.yml`.
- `NOTICE`: nguồn gốc và phạm vi dùng binary sửa deadline.

Không sửa `stable` vào `sblocks.py` dùng chung; không đổi `sblocks_budget_v2.py`, `budget31_fixes.py`, `safety.py`, checker/harness. Nguyên35hash runtime của đợt trước giữ nguyên, thêm4file thành39hash; binary SHA6e6de7de…3b3b206 giữ nguyên.

Local `_publish/`: `prepare_budget31v3.py`, `monitor_budget31v3.py`, `read_budget31v3.py`, `write_budget31v3_report.py`, `publish_budget31v3_report.py`: chọn protocol có sẵn, theo dõi trong lượt chat, lưu/kiểm hash và báo cáo; không chạy solver.

Private `_research/IT_Hackathon_2026_NEXT_20261213/`: báo cáo `STEP_3_1_V3*`, receipt team; raw ở `remote_reports/` đã ignore. Không sửa kế hoạch gốc hoặc input.

## Lệnh test và Git

```powershell
python -m pytest lib/m_arch/test_stable_blocks.py -q --tb=short
python -m pytest lib/m_arch/test_budget31_v3.py -q --tb=short
python -m coverage run --include='*/sblocks_budget_v3.py,*/stable_blocks.py' -m pytest lib/m_arch/test_stable_blocks.py lib/m_arch/test_budget31_v3.py lib/m_arch/test_budget31_v2.py -q --tb=short
python -m coverage report -m --fail-under=80
python -m pytest lib/m_arch/test_budget31.py lib/m_arch/test_budget31_fixes.py lib/m_arch/test_budget31_v2.py lib/m_arch/test_budget31_v3.py lib/m_arch/test_stable_blocks.py budget31/test_analyze.py budget31v2/test_analysis.py budget31v3/test_stability_analysis.py -q --tb=short
python -m py_compile lib/m_arch/stable_blocks.py lib/m_arch/sblocks_budget_v3.py budget31v3/preflight.py budget31v3/worker.py
git status --short -- .
git diff --check -- .
git add -- <các file cụ thể của checkpoint>
git commit -m <message của từng RED/GREEN/protocol/report>
git push origin main
```

RED/GREEN:04ac83b→2d4b6d1 helper (8test,96%); b41b878→349aa62 controller (18test,81% chung). Lần đo coverage trước khi tái dùng contract chỉ70%, đã bổ sung kiểm grow/fallback qua cả hai controller, kết quả81%. Message349aa62 ghi87% nhầm; actual81% được ghi đúng ở CI/docs. Tổng40test local đạt.

Một lần gom test v2/v3 bị trùng basename `test_analysis.py`; đã đổi tên test mới thành `test_stability_analysis.py`, không xóa test cũ. Đây là lỗi collection, không phải benchmark thất bại. Chạy lại40test đạt.

## Chuẩn bị, theo dõi và artifact

Từ ZaloAIC:

```powershell
python _publish/prepare_budget31v3.py
python -u _publish/monitor_budget31v3.py
python _publish/read_budget31v3.py
python _publish/write_budget31v3_report.py
python _publish/publish_budget31v3_report.py
```

Monitor chỉ đọc job trong lượt chat và dispatch chấm lại khi run chính thành công, không retry solver/seed, có stop-file; không tạo automation định kỳ. Chuẩn bị protocol chỉ sao chép metadata8dev/6seed, không augment/build data.

Từ benchpub:

```powershell
gh workflow run budget31v3-preflight.yml --repo lenamkhanhh/geo-sweeps
gh run view 49081273522 --repo lenamkhanhh/geo-sweeps --json status,conclusion,jobs
gh run download 49081273522 --repo lenamkhanhh/geo-sweeps --dir <remote_reports/run49081273522>
gh workflow run budget31v3.yml --repo lenamkhanhh/geo-sweeps
gh run view 49081595322 --repo lenamkhanhh/geo-sweeps --json status,conclusion,jobs
gh workflow run budget31v3-analyze.yml --repo lenamkhanhh/geo-sweeps -f run_id=49081595322
gh run download 49081595322 --repo lenamkhanhh/geo-sweeps --pattern 'budget31v3-<case>-*' --dir <remote_reports/run49081595322/encrypted>
gh run download <analysis_run> --repo lenamkhanhh/geo-sweeps --dir <remote_reports/analysis_run/encrypted>
```

`view` lặp để theo dõi. Một lần dispatch preflight ngay sau push bị404 do workflow chưa đăng ký xong; gọi lại cùng workflow thành công, không có benchmark nào được retry theo điểm. Giải mã preflight lần đầu dùng nhầm đường dẫn do `gh run download` tạo thư mục tên artifact; đã sửa sang `stable-block-preflight/preflight.tar.enc`.

Giải mã dùng key hiện có qua biến môi trường, không hiện giá trị:

```text
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in <artifact.enc> -out <artifact.tar.gz> -pass env:MVP_ARTIFACT_KEY
tar -xzf <artifact.tar.gz>
```

Đọc log cũ bằng `Get-Content`/`Get-ChildItem` giới hạn đúng block3/block4 seed7 và Python đọc rows để tìm stage mất nghiệm. Dùng Python IO đọc Git blob và tính SHA để tránh CRLF; verify35hash cũ trước dispatch. Reader raw chỉ giải mã/hash/so metadata, không chấm hình học local. Publisher dùng GitHub Git-data API, chỉ thêm báo cáo `docs/khanh/` và link README trên private repo team, không sửa source team.

Sau bench: đã lưu đủ48archive mã hóa (218.273.296byte), tính SHA từng archive. Giải nén toàn bộ local chậm do nhiều SVG, nên dừng riêng helper `python _publish/read_budget31v3.py` sau9archive bằng cách xác định đúng command line qua `Get-CimInstance Win32_Process -Filter "Name='python.exe'"` rồi `Stop-Process` đúng PID10716. Không dừng hoặc đổi bất kỳ solver/seed nào. Toàn bộ manifest/hash và96output đã được kiểm trên Actions; bảng block lấy từ telemetry đã xác minh, không dùng số đếm thư mục giải nén dở. Receipt raw ghi rõ local chưa full-verify. Source helper reader vẫn được giữ để chạy IO kiểm thêm khi cần.

Publisher local lần đầu đọc script tiếng Việt bằng encoding mặc định cp1252 bị lỗi; đổi rõ `encoding='utf8'` rồi compile-check đạt. Không tác động solver/dữ liệu/kết quả.

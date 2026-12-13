# Bước 3.1 — file, lệnh và kiểm chứng

Không chạy native solver, benchmark hoặc build trên laptop. Lệnh Python local dưới đây là test mock hoặc IO/hash. Hai workflow Actions chứa lệnh thực thi solver và chấm lại.

## File đã thêm/sửa

Trong `_publish/benchpub`:

- `lib/m_arch/sblocks_budget.py`: controller mới, không đổi `sblocks.py`/`solver_v2.py`/`safety.py`/checker.
- `lib/m_arch/test_budget31.py`, `budget31_red.xml`, `budget31_green.xml`: kiểm thử và bằng chứng RED/GREEN.
- `budget31/PLAN.json`, `SOURCES.json`, `dev8.tar.enc`: protocol, runtime hash, tám input dev mã hóa.
- `budget31/worker.py`, `.github/workflows/budget31.yml`: chạy paired pilot.
- `budget31/test_analyze.py`, `analyze.py`, `.github/workflows/budget31-analyze.yml`: kiểm đủ bộ, hash, chấm lại và bootstrap.
- `budget31/README.md`, `NOTICE`: mô tả và nguồn gốc.

Trong `_publish/packingsolver/_research/IT_Hackathon_2026_NEXT_20261213`:

- `.gitignore`: loại `remote_reports/` khỏi Git.
- `2026-12-13-buoc31-pilot.md`, `2026-12-13-buoc31-summary.json`, `2026-12-13-buoc31-rows.jsonl`, file này: báo cáo và số liệu đã chấm lại.
- `remote_reports/run49072762898/`: tám raw artifact, layout/log và manifest giữ local.
- `remote_reports/run49074064680/`: artifact chấm lại và bản giải mã.
- `NEXT_DIRECTIONS.md`: chỉ đọc, không sửa.

Helper local ở `_publish/`: `prepare_budget31.py`, `read_budget31.py`, `publish_budget31_report.py`. Không chứa key; đọc key hiện có và truyền qua biến môi trường. Không đưa helper có đường dẫn cá nhân vào code thực thi công khai.

## Kiểm thử local

Chạy từ `_publish/benchpub`:

```powershell
python -m pytest lib/m_arch/test_budget31.py -q --tb=short
python -m coverage run --include='*/sblocks_budget.py' -m pytest lib/m_arch/test_budget31.py -q --tb=short --junitxml=lib/m_arch/budget31_green.xml
python -m coverage report -m --fail-under=80
python -m pytest budget31/test_analyze.py -q --tb=short
git diff --check -- .
```

Controller: RED do chưa có module, sau đó 7 test đạt,82%. Analyzer: RED do chưa có implementation, sau đó5test đạt. Có một lần gọi coverage với `--source` dạng đường dẫn file khiến không thu được dữ liệu; đã sửa sang `--include` và chạy lại, chỉ dùng kết quả82% hợp lệ.

## IO, chuẩn bị và đọc bằng chứng

Chạy từ `_publish/..` (thư mục ZaloAIC):

```powershell
python _publish/prepare_budget31.py
python _publish/read_budget31.py
python _publish/publish_budget31_report.py
```

`prepare_budget31.py` chỉ đọc metadata dev/canonical, kiểm đường dẫn trong `data/dev` và hash trước khi sao chép; không đọc input locked. `read_budget31.py` giải mã dữ liệu, giải nén an toàn và kiểm hash, không chấm hình học hoặc gọi solver. Ngoài ra dùng `Get-Content`, `rg -n`, `Get-ChildItem` trong các thư mục plan/source/artifact để kiểm tra đường dẫn, code, NOTICE, trạng thái Git và receipt; đọc hướng dẫn TDD/security/memory để giữ các ràng buộc cũ.

Giải mã dùng đúng cấu hình sẵn có, không ghi giá trị key vào lệnh hoặc log:

```text
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in <artifact.enc> -out <artifact.tar.gz> -pass env:MVP_ARTIFACT_KEY
tar -xzf <artifact.tar.gz>
```

Bản summary/rows chấm lại được sao chép từ `remote_reports/run49074064680/analysis/` vào hai file `STEP_3_1_*` bên trên.

## Git và Actions

```powershell
git status --short -- .
git remote -v
git show --stat --oneline f97303a
git show --stat --oneline 1fb903d
git show --stat --oneline 9de0bc8
git show --stat --oneline 9b67211
git add -- <danh sách file của từng checkpoint>
git commit -m <RED/GREEN/protocol/hash/report message>
git push origin main
gh workflow run budget31.yml --repo lenamkhanhh/geo-sweeps
gh run view 49072762898 --repo lenamkhanhh/geo-sweeps --json status,conclusion,jobs
gh run download 49072762898 --repo lenamkhanhh/geo-sweeps --dir <remote_reports/run49072762898/encrypted>
gh workflow run budget31-analyze.yml --repo lenamkhanhh/geo-sweeps -f run_id=49072762898
gh run view 49074064680 --repo lenamkhanhh/geo-sweeps --json status,conclusion,jobs
gh run view 49074064680 --repo lenamkhanhh/geo-sweeps --log
gh run download 49074064680 --repo lenamkhanhh/geo-sweeps --dir <remote_reports/run49074064680/encrypted>
gh api users/lenamkhanhh
gh api users/KenGieth
gh api users/wibulord2k7
gh api repos/lenamkhanhh/geo-sweeps
gh api repos/VinhTg/xep-rap-song-song
gh api repos/VinhTg/xep-rap-song-song/contents/docs/khanh
gh api repos/VinhTg/xep-rap-song-song/contents/docs/khanh/README.md
```

Các `gh run view` được lặp trong lúc chờ, chỉ để đọc tiến độ. Publisher dùng GitHub Git-data API tạo blob/tree/commit rồi cập nhật `main` bằng fast-forward, chỉ thêm báo cáo vào `docs/khanh/` và nối link vào README hiện có. Không sửa source của team.

Checkpoint public: `f97303a` RED controller → `1fb903d` GREEN ban đầu → `9de0bc8`7test/82% + protocol → `9b67211` runtime hash Linux → `fe3c491` RED analyzer → `accd57c` GREEN analyzer + workflow. Không squash hoặc thay lịch sử thử nghiệm.

Trên Actions: controller7test/82%; analyzer5test + chấm lại48output, coverage93%; cả hai run đều hoàn tất thành công. Lệnh solver chính xác nằm trong `budget31/worker.py`; không tái chạy solver chỉ vì điểm chưa tốt.

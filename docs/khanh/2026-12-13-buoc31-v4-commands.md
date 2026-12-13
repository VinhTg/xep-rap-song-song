# Bước3.1 lần4 — file/lệnh và đối chiếu

Solver và chấm hình học data thật chỉ chạy trên Actions. Local chạy mocks, math DP, py_compile, Git/sync, tải3artifact verified nhỏ và ghép thống kê. Không augment/build data, không đọc val/locked/holdout, không sửa checker/default/harness/native binary.

## File

Repo chính `_publish/benchpub`:

- `lib/m_arch/adaptive_k4.py`, `test_adaptive_k4.py`: tính ngưỡng DP, probe/forecast, nối tiếp raw native doc và chứng nhận.
- `lib/m_arch/sblocks_budget_v4.py`, `test_budget31_v4.py`; `test_budget31_v2.py` thêm cùng contract cho v4.
- `budget31v4/PLAN.json`, `SOURCES.json`, `worker.py`, `preflight.py`, `analyze_partition.py`, `test_partition_analysis.py`, `README.md`.
- `.github/workflows/budget31v4.yml`, `budget31v4-preflight.yml`, `budget31v4-rejudge.yml`, `NOTICE`.

Repo phụ: snapshot55file ban đầu rồi56file sau khi bổ sung shared helper, trong `budget31v4_snapshot/`; chỉ thêm3workflow có working/upload path tương ứng. Git tree fast-forward, không force-push, không đụng source cũ hoặc index/worktree chính. Cùng45runtime hash, nguyên39hash cũ giữ nguyên; file helper phân tích bổ sung là bản gốc không thay đổi từ repo chính.

Local `_publish/`: `prepare_budget31v4.py`, `sync_budget31v4.py`, `monitor_budget31v4.py`, `aggregate_budget31v4.py`, `collect_budget31v4_metadata.py`, `write_budget31v4_report.py`, `publish_budget31v4_report.py`.

Private `_research/IT_Hackathon_2026_NEXT_20261213/`: `2026-12-13-buoc31-v4.md`, SUMMARY/ROWS/ADAPTATION/RUNS/METADATA/COMMANDS và receipt team. Raw trên Actions có16artifact/repo, ID/digest/link đầy đủ trong metadata; giữ30ngày. Không giải nén hàng loạt SVG local.

## Test

```powershell
python -m pytest lib/m_arch/test_adaptive_k4.py -q --tb=short
python -m coverage run --include='*/adaptive_k4.py' -m pytest lib/m_arch/test_adaptive_k4.py -q --tb=short
python -m pytest lib/m_arch/test_budget31_v4.py -q --tb=short
python -m coverage run --include='*/sblocks_budget_v4.py,*/adaptive_k4.py' -m pytest lib/m_arch/test_budget31_v4.py lib/m_arch/test_adaptive_k4.py lib/m_arch/test_budget31_v2.py -q --tb=short
python -m coverage report -m --fail-under=80
python -m pytest budget31v4/test_partition_analysis.py -q --tb=short
python -m pytest lib/m_arch/test_budget31.py lib/m_arch/test_budget31_fixes.py lib/m_arch/test_budget31_v2.py lib/m_arch/test_budget31_v3.py lib/m_arch/test_stable_blocks.py lib/m_arch/test_adaptive_k4.py lib/m_arch/test_budget31_v4.py budget31/test_analyze.py budget31v2/test_analysis.py budget31v3/test_stability_analysis.py budget31v4/test_partition_analysis.py -q --tb=short
python -m py_compile budget31v4/worker.py budget31v4/preflight.py budget31v4/analyze_partition.py lib/m_arch/adaptive_k4.py lib/m_arch/sblocks_budget_v4.py
git diff --check -- .
```

68test đạt. Adaptive/controller27contract, coverage86%; helper99%. RED/GREEN:07cb462→2bed4b3 (helper12test); c101aef→cc51f49 (controller3case và shared contracts); d0628d6→bda89a1 (partition9case). Test ngưỡng ban đầu đoán sai vì bỏ qua tổ hợp k3+k4; đã đối chiếu thẳng `compose` tại1260,6 và1260,7mm để xác nhận biên0,1mm. Không chốt code khi test còn đỏ.

## Git và tài khoản

```powershell
gh api repos/wibulord2k7/geo-sweeps
gh api users/wibulord2k7
gh api repos/KenGieth/geo-sweeps
gh api users/KenGieth
gh secret list --repo lenamkhanhh/geo-sweeps
gh secret list --repo wibulord2k7/geo-sweeps
gh secret list --repo KenGieth/geo-sweeps
git fetch wibu main
git fetch ken main
git rev-parse HEAD
git status --short -- .
git add -- <file cụ thể của từng checkpoint>
git commit -m <RED/GREEN/protocol/report>
git push origin main
```

KenGieth được thêm theo chỉ định mới của anh, ghi đè điều kiện ngày tạo trước đó. Có đủ push/workflow/MVP_ARTIFACT_KEY trên cả3repo. Không in giá trị key; không phân phối personal access token vào repo phụ.

Từ ZaloAIC:

```powershell
python _publish/prepare_budget31v4.py
python _publish/sync_budget31v4.py
python -u _publish/monitor_budget31v4.py
python _publish/aggregate_budget31v4.py
python _publish/collect_budget31v4_metadata.py
python _publish/write_budget31v4_report.py
python _publish/publish_budget31v4_report.py
```

Sync dùng Git read-tree/update-index/write-tree/commit-tree với `GIT_INDEX_FILE` riêng trong `.git/`, rồi fast-forward remote. Chỉ dùng Git blob để giữ byteLF/SHA. Một lần sync gọi trước khi cell tạo SOURCES xong bị thiếu file; đã chờ command hoàn tất rồi sync, không có remote thay đổi từ lần lỗi đó.

## Dispatch và kiểm chứng

```powershell
gh workflow run budget31v4-preflight.yml --repo lenamkhanhh/geo-sweeps -f solver=yes
gh workflow run budget31v4-preflight.yml --repo wibulord2k7/geo-sweeps -f solver=no
gh workflow run budget31v4-preflight.yml --repo KenGieth/geo-sweeps -f solver=no
gh workflow run budget31v4.yml --repo lenamkhanhh/geo-sweeps -f shard=0
gh workflow run budget31v4.yml --repo wibulord2k7/geo-sweeps -f shard=1
gh workflow run budget31v4.yml --repo KenGieth/geo-sweeps -f shard=2
gh workflow run budget31v4-rejudge.yml --repo wibulord2k7/geo-sweeps -f run_id=49084879506 -f shard=1
gh workflow run budget31v4-rejudge.yml --repo KenGieth/geo-sweeps -f run_id=49084880001 -f shard=2
gh run view <run_id> --repo <repo> --json status,conclusion,jobs,headSha,url
gh run download <verification_run_id> --repo <repo> --name verified-<partition> --dir <remote_reports/v4_verified/partition>
```

Preflight IDs:49084653119,49084775807,49084776699. Benchmark IDs:49084879309,49084879506,49084880001. Rejudge chính cùng runID; repo phụ chấm riêng49085361369/49085368285. Các `view` lặp chỉ đọc tiến độ, không retry solver theo điểm.

Gói snapshot đầu thiếu `budget31/analyze.py`: phát hiện lúc kiểm phụ thuộc; đã sync bổ sung và thêm preflight test import. Hai job tự chấm từ commit cũ bị lỗi import, còn16job solver/repo đều thành công. Chạy workflow chấm riêng trên đúng16artifact gốc, kiểm đủ48row/repo. Giữ lịch sử lỗi; không thay data/seed/source45hash, không chạy lại solver. Phân biệt solver thành công và trạng thái tổng workflow trong METADATA.

Artifact verified được giải mã qua `openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 ... -pass env:MVP_ARTIFACT_KEY`, tar filter `data`. Key chỉ ở biến môi trường. Ghép3×48row sau khi kiểm SHA plan/SOURCES, đủ case/seed/method, repo/run/input/host/CPU/budget đúng; bootstrap10.000lần theo8ca với mean6seed. Local chỉ thống kê nhỏ; không chấm hình học lại.

Nguồn/lệnh đọc dùng Get-Content, scoped Git/rg và Python JSON trong đúng thư mục source/report. Publisher chỉ thêm báo cáo `docs/khanh/` và link README ở repo team private, không đụng code team.

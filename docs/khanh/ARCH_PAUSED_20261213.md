# Báo cáo và bàn giao lúc tạm dừng — 13/12/2026

## 1. Trạng thái chốt

**Đã tạm dừng theo yêu cầu của anh để chuyển sang GitHub Actions.**

- Pilot: hoàn tất **16/16 lượt** trên 4 case, 2 profile, mỗi seed 42 lặp hai lần.
- Main: đã khóa hash và thu đủ **29/36 case = 145/180 lượt theo cặp**, **0 lượt bị checker nội bộ loại**.
- Còn **7 case = 35 lượt** cần chạy đủ block năm profile.
- Có thêm **16 lượt đơn đã hoàn tất** trong các case bị ngắt. Giữ nguyên raw, không trộn chúng vào 145 lượt đã đủ block.
- Orchestrator local đã dừng; file `orch_r2/STOP` được giữ lại. **Cả 6 phiên Kaggle acc1–acc3 đã nhận xác nhận hủy session**; notebook không bị xóa. Không dùng acc4.
- **Chưa dispatch GitHub Actions**, chưa sửa workflow, chưa mở repo public.
- **Chưa qua cổng G, chưa chọn khe cuối, chưa đổi solver mặc định.** B/C/D/E và các bước sau chưa triển khai.

`results/PAUSE_SUMMARY.json` là số liệu checkpoint; `results/KAGGLE_PAUSE_RECEIPTS.json` giữ xác nhận dừng cả sáu session.

Đã chạy `verify_checkpoint.py`: kiểm đủ **29 manifest, 145 output/row**, membership file, đối chiếu parent–child, budget/affinity/khe native, pin archive và sáu receipt hủy; tất cả pass. Đây là kiểm byte/metadata, không chạy lại solver hoặc audit hình học trên laptop. Kết quả ở `results/CHECKPOINT_VERIFICATION.json`.

## 2. Đã làm phần thuật toán nào

Chỉ triển khai **bước 0 / G: an toàn khe**, bọc quanh controller hiện tại; chưa dùng ML, DL hoặc RL.

1. `safety.py`: context manager nâng khe dựng mà không sửa source nền; kiểm khoảng hở bằng STRtree và khoảng cách tròn giải tích; xoay rigid xác định tối đa `1e-6 rad`, chỉ nhận perturbation qua checker cũ và đạt margin `1.0001 mm`.
2. `solver_v2.py`: entry G-only, giữ controller, seed, angle fallback 0/180 → 90 → liên tục và baseline hiện tại; lưu nghiệm trước/sau jitter, trace khe thực tế truyền xuống native, metric và fallback.
3. `bench.py`, `queue_run.py`: nguyên block case/seed/repeat chạy tuần tự trên một VM; hard timeout, affinity, chấm độc lập và seal manifest gồm cả instance/certificate/log.
4. `orchestrate.py`: queue riêng, lưu trạng thái có retry khi Windows khóa file; archive pin cố định, không tự rebuild trong lúc đo; kéo đầy đủ bằng chứng và hủy session đúng RPC/KID.
5. `orchestrate_live.py`: lớp điều phối sửa race ở snapshot cuối; không đổi code timed solver hoặc archive đã khóa.
6. `report_step0.py`, `ANALYSIS_GROUPS.json`: phân tích đủ cohort, tổng WA, số bộ, W/T/L, bootstrap theo case và bảng nhóm input. Phân tích điểm main **chưa chạy**, vì cohort chưa đủ.
7. `site_check.py`, `stage_diagnostic.py`, `stage_evidence.py`: đối chiếu worker website trên Kaggle, timeout hữu hạn, giữ nguyên byte nghiệm; đóng gói bằng chứng bằng archive đã nén trên cloud để giảm việc CPU ở laptop.

Source checker giữ nguyên SHA-256:

```text
532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b
```

Không sửa các source dùng chung `PS_DEEP/native.py`, `PS_DEEP/solver.py`, `FIT_FIX/pipeline.py`, `SPARROW/final_solver.py`, `SPARROW/ps_rot.py` hay binary. `ps_rot.py` vốn đã có chỉnh sửa từ chat khác; không revert hoặc nhận đó là sửa của đợt này. Snapshot đo đã giữ đúng byte của nó.

## 3. Điều kiện đo cố định

| Mục | Điều kiện |
|---|---|
| Data | 4 development + 36 evaluation case có sẵn trong PS_WARM, SHA trong `DATA_PLAN.json` |
| Seed | 42; pilot lặp cùng seed hai lần |
| Máy | Kaggle CPU, 4 CPU logic; mỗi lượt pin `[0,1,2]`, tức 3 CPU |
| Hạn ngoài | 120 giây, gồm khởi động Python, xử lý, solver và ghi output |
| `reference120` | Giữ budget engine gốc 120 s; là cầu nối với bản cũ |
| `reference105` | Engine 100 s + dự trữ hậu xử lý 5 s trong budget nội bộ 105 s |
| `gap1005 / gap101 / gap102` | Cùng engine 100 s + reserve 5 s; khe lần lượt 1,005 / 1,01 / 1,02 mm; có jitter |
| Chấm | Checker gốc; lỗi/timeout của một lượt bình thường tính n=0, WA=diện tích tấm |
| So tác động khe | So với `reference105`; so với `reference120` báo riêng vì khác budget engine |

Các case chính được chạy đủ cả năm profile trên cùng VM; thứ tự profile xoay theo case. **Không chạy solver/build/native benchmark trên laptop.** Local chỉ chạy test mock/IO/hình học rất nhỏ và đóng gói/hash file.

Không tạo hoặc augment dataset mới. `DATASET_PLAN.md` vẫn là kế hoạch; không build data trong đợt này.

## 4. Kết quả pilot đã kiểm chứng

| Chỉ số, 8 lượt mỗi bản | reference105 | gap101 + jitter |
|---|---:|---:|
| Tổng bộ | 162 | 162 |
| Tổng WA (mm²) | 15.926.858,29065 | 15.926.858,29065 |
| Thay đổi WA | — | 0,00% |
| Lỗi execution / checker nội bộ | 0 / 0 | 0 / 0 |
| Wall lớn nhất (s) | 91,481 | 92,592 |
| Bound khoảng hở nhỏ nhất (mm) | 1,0000135764 | 1,0099982009 |

Bốn case là `set_000376`, `set_000181`, `set_000046`, `set_000563`. Không thấy chênh số bộ/WA giữa hai lần lặp. Đây là **4 case**, không phải 8 case độc lập; chưa đủ để kết luận trên tập ẩn.

Đã được anh cho phép chạy JS website trên Kaggle. Worker công bố được khóa SHA `707eb94db130da8a1c61be21bbfdb58a635995837cc1f74e9ec36fbf0e9707a2`, harness SHA `99c86fba453eac476fbe26def38a353f277b29ddfa5e098404887f561aef301a`. Không nộp website và không đưa JS bên thứ ba vào repo.

| Website diagnostic | Valid | Bị báo GAP_VIOLATION |
|---|---:|---:|
| reference105 cuối | 0/8 | 8/8 |
| gap101 trước jitter | 2/8 | 6/8 |
| gap101 sau jitter | 8/8 | 0/8 |

Các nghiệm website nhận đều giữ đúng số bộ nội bộ. Đây là worker website công bố, **chưa được xác nhận là checker chấm chính thức**. Main 36 case chưa đối chiếu website đầy đủ.

## 5. Kiểm tra và lỗi đã xử lý

- Bộ **21 test mock/IO/geometry nhỏ** đã pass; thêm **1 test riêng cho nghiệm vừa khít** pass. Snapshot core R2 trước đó đã qua 18 test trên ba VM Kaggle.
- Coverage cloud 99,34% là phép đo **17 test trước R2** trên safety/entry, không phải coverage toàn repo hay bản mới nhất.
- Native smoke thật trên Kaggle: 18 bộ hợp lệ, trace native spacing 1,01 mm, khoảng hở bound 1,0099975 mm.
- Pilot R0 lỗi lazy import controller sau khi phục hồi `sys.path`. Giữ raw/source lỗi, thêm test tiến trình mới, sửa preload và chạy lại **toàn bộ** pilot R2; không chọn lại riêng kết quả xấu.
- Có lỗi đường dẫn tương đối của diagnostic; đã giữ log và sửa trước phép đối chiếu thành công.
- Một race collector khiến `set_000852` bị gọi lại sau khi snapshot chưa thấy `DONE`. Hủy lượt gọi trùng trước khi có block đủ năm profile; thu lại và kiểm hash **block hoàn tất đầu tiên**, không chọn theo điểm. Partial thừa được giữ riêng.
- `orchestrate_live.py` đã có test tái hiện lỗi rồi GREEN: khi thấy trạng thái terminal mới hơn snapshot, lấy snapshot cuối mới trước khi requeue.
- Có một lần reset backoff cũ của pilot trên acc2/slot1; các native queue đang chạy được giữ nguyên. Chi tiết trong `JOBS.json` / `orch_r2/state.json`.

Giới hạn đã xác định: `gap_exact` trong stress cũ gồm hai hình 2999,5 × 1500 mm, vừa khe đúng 1 mm. Nâng khe cứng làm mất bộ. Test mới xác nhận `micro_jitter` giữ incumbent checker-valid nếu không xoay được; khi làm bước F phải giữ phân biệt chuẩn thật 1 mm và biên tăng cường để nhận perturbation, tránh làm rơi nghiệm vừa khít.

## 6. Checkpoint và bảy case còn thiếu

File máy đọc:

- `results/MAIN_PARTIAL_BLOCKS.jsonl`: 29 block đã seal, có worker/chunk và SHA manifest.
- `results/MAIN_PARTIAL_ROWS.jsonl`: 145 lượt đủ block.
- `results/INTERRUPTED_CASE_INDIVIDUAL_ROWS.jsonl`: 16 lượt đơn hoàn tất trong case chưa đủ block, không dùng cho bảng so cặp chính.
- `results/REMAINING_CASE_BLOCKS.json`: spec nguyên bảy block còn thiếu; tổng 35 lượt nếu chạy lại đủ năm profile.
- `results/KAGGLE_PAUSE_RECEIPTS.json`: xác nhận dừng sáu session; `JOBS.json` ghi `MAIN_PAUSED_BY_USER`.

Helper bàn giao: `finalize_pause.py`, `verify_checkpoint.py`, `snapshot_status.py`. Test mới: `tests/test_terminal_snapshot.py`, `tests/test_analysis_groups.py`, `tests/test_exact_fit_incumbent.py`; core tests trước đó ở `tests/test_entry.py`, `tests/test_safety.py`, `tests/test_orchestration.py`, `tests/test_bench.py`. Các file sửa trong giai đoạn bàn giao là báo cáo này, `README.md`, `STEP_0.md`, `.gitignore`, ledger/helper và JSON kết quả; không sửa thuật toán timed.

```text
set_000967
set_000429
set_000949
set_000162
set_000473
set_000790
set_000537
```

Raw local nằm tại:

```text
D:\Code\Code\AIO\Code\ZaloAIC\_publish\packingsolver\_research\IT_Hackathon_2026_ARCH_20261213\orch_r2\collected
D:\Code\Code\AIO\Code\ZaloAIC\_publish\packingsolver\_research\IT_Hackathon_2026_ARCH_20261213\remote_reports\pause_20261213
```

Cả sáu archive cuối đã đối chiếu SHA-256 với phía Kaggle trước khi hủy VM. Giữ raw/certificate và lịch sử lỗi trong thư mục ignored, không đưa khối raw lớn vào Git.

## 7. Bàn giao sang GitHub Actions

1. **Không khởi động lại Kaggle tự động**; giữ `orch_r2/STOP`. Đợt này chưa dispatch Actions.
2. Dùng snapshot Linux đúng byte `repro/step0_r2.tar.gz`, pin trong `BUNDLE_PIN.json`:

   ```text
   fcd7c273ef47817bb4e98148a1455684a36fc319ed1b7e5ec26c7c6e566f3580
   ```

3. Kiểm `nproc`/affinity của runner: harness hiện yêu cầu ít nhất ba CPU logic. Không tự đổi xuống hai CPU, seed, binary, checker hoặc budget rồi gọi đó là cùng đợt đo.
4. Mỗi case phải chạy đủ năm profile trên cùng runner. **Không ghép vài profile Kaggle với profile còn thiếu trên Actions** để tạo một cặp.
5. Nếu chạy bảy case còn thiếu trên Actions, báo rõ hai platform. Để có một bảng 36 case đồng nhất trên Actions, nên chạy lại đủ 36×5 ở môi trường đó; 29 case Kaggle giữ làm bằng chứng đối chiếu riêng.
6. Quota Actions hiện tại chưa đọc được vì token thiếu scope `user` cho API billing. “Private minutes gần hết” là ghi trong plan, không phải số quota vừa xác minh. Kiểm quota/chi phí trước khi dispatch. Cả hai repo đã xác minh là **private**; không tự đổi visibility.
7. Chỉ phân tích/đối chiếu đầy đủ rồi mới xét gate: tăng WA ≤ 0,3% với reference105, 0 lỗi nội bộ, báo website; chưa qua thì không đi tiếp B/C/D/E. Chưa đổi mặc định trước các gate dev nhiều seed, holdout và stress của plan.

## 8. Nơi đã lưu code và báo cáo

- Code/checkpoint private: https://github.com/lenamkhanhh/ITHackPackingSolver — branch `main`, checkpoint đã push trước lúc pause `d54847d`.
- Báo cáo pilot private cho team: https://github.com/VinhTg/xep-rap-song-song/blob/main/docs/khanh/ARCH_STEP_0.md — bản pilot trước khi pause, commit `e708dbf`.
- `STEP_0.md`, `README.md`, protocol, source freeze, pin và các JSON pilot đã có trong repo. Bản bàn giao này cùng partial JSON là checkpoint mới cần dùng khi tiếp tục.

Các helper ngoài Git root đã dùng: `D:\Code\Code\AIO\Code\ZaloAIC\_publish\arch_remote.py`, `prepare_arch_bundle.py`, `run_arch_pilot.py`; runtime Kaggle v1.2 riêng ở `_publish\kaggle_runtime_matched`. Không cập nhật global MCP/config hoặc credential.

## 9. Lệnh kiểm tra chính đã thực hiện

```text
python -m pytest tests -q --tb=short --junitxml=qualification/green_analysis_21.xml
python -m pytest tests/test_exact_fit_incumbent.py -q --tb=short --junitxml=qualification/green_exact_fit.xml
python -m py_compile report_step0.py
python bench.py pilot
python bench.py main
python snapshot_status.py
python finalize_pause.py
python verify_checkpoint.py
```

Cloud: qualify source/archive SHA, pytest core, native smoke, `queue_run.py` các chunk; diagnostic Node timeout 30 s; phân tích pilot với 10.000 bootstrap case, seed 20261213; export/pull/hash. Pause: giữ STOP, kill đúng job ở cwd ARCH, chụp sáu archive cuối, verify SHA và manifest, ingest block mới hoàn tất rồi cancel đúng RPC/KID. Git: commit theo checkpoint RED/GREEN và push private `main`; không chạy workflow Actions trong đợt này.


Checkpoint bàn giao đã push: [6370440](https://github.com/lenamkhanhh/ITHackPackingSolver/tree/6370440/_research/IT_Hackathon_2026_ARCH_20261213).

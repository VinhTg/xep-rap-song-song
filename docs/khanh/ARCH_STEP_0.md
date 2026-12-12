# Step 0 — an toàn khe, đang kiểm chứng

Chưa qua cổng G; chưa triển khai B/C/D/E và chưa đổi solver mặc định.

## Điều kiện cố định

- Dùng lại 4 development case và 36 evaluation case đã có, không tạo/augment data.
- Checker nguyên bản SHA-256 `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`.
- Hạn ngoài 120 s, 3 logical CPU; tất cả native/timed runs trên Kaggle CPU.
- Seed 42. Pilot: 4 case × 2 profile × 2 lần lặp = 16 lượt. Main: 36 case × 5 profile = 180 lượt.
- `reference120` giữ budget engine gốc 120 s. `reference105` và các ứng viên dùng engine 100 s + dự trữ 5 s hậu xử lý. Chênh lệch gap đo với `reference105`; cầu nối với 120 s báo riêng.
- Khe dựng: 1,005 / 1,01 / 1,02 mm; xoay rigid xác định tối đa 1e-6 rad. Chỉ nhận perturbation qua checker cũ và audit khoảng hở ≥ 1,0001 mm.
- Một block case/seed/repeat chạy tuần tự trên cùng VM. Lưu cả các lần lỗi, instance/certificate/log và hash manifest.
- Nguồn điều kiện chi tiết: `STEP_0_PROTOCOL.json`, `DATA_PLAN.json`, `SOURCE_FREEZE.json`, `BUNDLE_PIN.json`.

## Đã xác minh

- Mock/IO/fresh-process tests: **18/18 pass** cả local và ba VM Kaggle của revision R2. Local không chạy binary/benchmark.
- Coverage cloud trước R2: **99,34%** trên `safety.py` + `solver_v2.py` (17 tests); cần phân biệt với full benchmark.
- Native smoke đầu tiên: 18 bộ, checker hợp lệ, native spacing 1,01 mm; bound khoảng hở 1,009997500001133 mm.
- Worker website đúng SHA `707eb94db130da8a1c61be21bbfdb58a635995837cc1f74e9ec36fbf0e9707a2` đã chạy trên Kaggle sau khi người dùng cho phép. Smoke trước/sau jitter đều valid và 18 bộ. Đây là implementation website công bố, chưa xác nhận checker chấm chính thức.
- Harness diagnostic bên ngoài SHA `99c86fba453eac476fbe26def38a353f277b29ddfa5e098404887f561aef301a`; không đưa JS bên thứ ba vào repo, không nộp website.

## Lỗi kỹ thuật được giữ lại

Pilot R0 phát hiện entry phục hồi `sys.path` trước khi controller lazy-import `solver`; các tiến trình dừng trước native. Đã giữ source bundle, output 0, log và traceback. Hai block đầu (4 lượt) được ingest; thêm một block (2 lượt) đã thu raw. Các lỗi vẫn là lỗi ở revision R0, không chuyển thành điểm hợp lệ và không trộn vào kết luận R2.

Sửa: preload đúng controller dưới đường dẫn gốc trước khi phục hồi search path. Thêm test tiến trình mới (RED tái hiện lỗi, GREEN sau sửa). Chạy lại **toàn bộ** lịch pilot với mã job `r2_...`, không chọn lại riêng các kết quả kém. Một lỗi đường dẫn tương đối của script diagnostic cũng được giữ log và sửa trước phép đối chiếu thành công.

## Trạng thái

**Pilot R2 đã hoàn tất và thu đủ 8 block / 16 lượt, kiểm manifest cả trước và sau chuyển máy.** Main 180 lượt đang được triển khai, chưa đủ số để chọn khe. Không dùng acc4. Chỉ đi tiếp B/C/D/E sau báo cáo đủ dữ liệu và cổng G.

Máy pilot: Kaggle CPU, 4 CPU logic Xeon @ 2,20 GHz, pin 3 CPU `[0,1,2]`; Python 3.13.18, NumPy 2.3.5, Shapely 2.1.2, psutil 7.2.2. Ba VM: acc2/slot1, acc3/slot1–2. Bốn case `set_000376`, `set_000181`, `set_000046`, `set_000563`, mỗi case lặp seed 42 hai lần; mỗi cặp phương án cùng VM.

| Pilot, 8 lượt mỗi bản | reference105 | gap101 + jitter |
|---|---:|---:|
| Tổng bộ | 162 | 162 |
| Tổng WA (mm²) | 15.926.858,29065 | 15.926.858,29065 |
| WA thay đổi | — | 0,00% |
| Lỗi execution / checker nội bộ | 0 / 0 | 0 / 0 |
| Wall lớn nhất (s) | 91,481 | 92,592 |
| Bound khoảng hở nhỏ nhất (mm) | 1,0000135764 | 1,0099982009 |

Không có chênh số bộ/WA giữa hai lần lặp trên bốn case. 6/8 nghiệm tham chiếu không đạt **ngưỡng tăng cường 1,0001 mm**; điều này không phải lỗi checker gốc, vốn yêu cầu 1 mm. Ứng viên 8/8 đạt ngưỡng tăng cường.

Đối chiếu worker website, 24 phép kiểm trên đúng byte nghiệm đã đo:

| Nghiệm | Valid | Bị báo GAP_VIOLATION |
|---|---:|---:|
| reference105, cuối | 0/8 | 8/8 |
| gap101, trước jitter | 2/8 | 6/8 |
| gap101, sau jitter | 8/8 | 0/8 |

Các nghiệm website chấp nhận đều giữ đúng số bộ nội bộ, không có lỗi thực thi diagnostic. Đây là bằng chứng bất đồng giữa hai checker trên pilot và tác dụng của perturbation; **không phải kết quả chấm chính thức** hay bảo đảm trên tập ẩn. Pilot bốn case quá nhỏ để thay cho main 36 case. CI bootstrap quan sát bằng 0 vì toàn bộ cặp hòa, không có nghĩa sai số tổng quát bằng 0.

Số liệu máy đọc: `results/pilot_summary.json`, `results/pilot_site.jsonl`, `results/pilot_site_summary.json`. Snapshot timed R2: archive SHA-256 `fcd7c273ef47817bb4e98148a1455684a36fc319ed1b7e5ec26c7c6e566f3580`; giữ nguyên cho main. Archive 8 block bằng chứng đã chuyển Kaggle và kiểm SHA `00931fb0d9553486d6bfbb7f27447aa9fd5deb3b462eb6d0ef7aa5498e8a241c`.

## Lệnh kiểm tra chính

```powershell
python -m pytest tests -q --tb=short --junitxml=qualification/green_r2_18.xml
python bench.py pilot
python bench.py main
python ..\prepare_arch_bundle.py green  # chạy tại root packingsolver, trước timed R2
```

Cloud dùng owner-guard `arch_remote.py` với account, slot và RPC session chính xác. Các thao tác đã chạy: inventory/quota/capacity; push archive; giải nén, đối chiếu hash; pytest với coverage; native smoke; fetch worker đúng SHA; diagnostic Node timeout 30 s; background `queue_run.py`; kéo và kiểm manifest. Pipeline/solver/binary/checker gốc không chỉnh sửa.


Nguồn và code tại commit private [b9aa6c0](https://github.com/lenamkhanhh/ITHackPackingSolver/tree/b9aa6c0/_research/IT_Hackathon_2026_ARCH_20261213). Đây là báo cáo pilot; main 180 lượt chưa hoàn tất, chưa qua cổng G và chưa đổi solver mặc định.

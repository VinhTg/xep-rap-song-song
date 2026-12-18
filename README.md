# Xếp rập cắt vải

Bộ giải Python cho bài toán xếp rập của IT Hackathon 2026. Chương trình đọc kích thước tấm vải và danh sách mảnh từ JSON, rồi tìm cách đặt được nhiều bộ hoàn chỉnh nhất. Mỗi mảnh được xoay và tịnh tiến, giữ khe cắt tối thiểu 1 mm.

Repo gồm chế độ tìm kiếm song song với ngân sách 120 giây, bộ kiểm tra bố trí và 1.000 đề luyện tập. Sau khi cài thư viện, các lệnh chạy ngoại tuyến.

## Chạy thử

Dùng Python 3.13 và chạy các lệnh từ thư mục gốc của repo.

```sh
python -m pip install -r requirements.txt
python solve_layout.py examples/vi_du_input.json ket_qua.json
python validate_layout.py examples/vi_du_input.json ket_qua.json
```

Lệnh `solve_layout.py` mặc định xếp theo hàng và cột để có kết quả nhanh. Để thử nhiều chiến lược trong giới hạn thời gian, thêm `--timed`.

```sh
python solve_layout.py --timed examples/vi_du_input.json ket_qua_120_giay.json
python validate_layout.py examples/vi_du_input.json ket_qua_120_giay.json
```

Dùng tên đầu ra mới khi chạy lại. Solver mở tệp ở chế độ tạo mới để bảo vệ kết quả đã lưu. Xem các chế độ khác bằng `python solve_layout.py --help`.

## Đọc kết quả

Bộ kiểm tra luyện tập trả về `valid` (tính hợp lệ), `n` (số bộ hoàn chỉnh), `WA` (diện tích vải thừa, mm²) và `utilization_pct` (tỷ lệ vải được sử dụng). Với một đầu vào cố định, mỗi bộ hợp lệ được thêm vào làm giảm `WA` đúng bằng diện tích của một bộ.

Một bố trí hợp lệ có hai bộ được tính đủ hai bộ. Trong ví dụ bên dưới, nếu một cặp mảnh của bộ thứ hai chỉ cách nhau 0,99 mm hoặc bộ đó thiếu một mảnh, cả ca về 0 bộ.

| Bố trí cho cùng một đầu vào | Kết quả checker |
| --- | --- |
| [Hai bộ đủ mảnh, khe nhỏ nhất đúng 1 mm](examples/khe_1mm.json) | Hợp lệ, 2 bộ |
| [Khe giữa hai mảnh giảm xuống 0,99 mm](examples/khe_0_99mm.json) | Sai khe, 0 bộ |
| [Bộ thứ hai thiếu một mảnh](examples/bo_do_dang.json) | Bộ dở dang, 0 bộ |

```sh
python validate_layout.py examples/vi_du_input.json examples/khe_1mm.json
```

## Cấu trúc repo

| Đường dẫn | Nội dung |
| --- | --- |
| [solve_layout.py](solve_layout.py) | Lệnh tạo bố trí JSON |
| [validate_layout.py](validate_layout.py) | Lệnh kiểm tra và tính điểm bố trí |
| [algorithms/](algorithms/) | MaxRects, No-Fit Polygon, tìm kiếm theo lưới, Spyrrow và điều phối tiến trình |
| [examples/](examples/) | Một đầu vào và ba bố trí để thử checker |
| [Demo_Hackathon/](Demo_Hackathon/) | Bộ 1.000 đề luyện tập và các ca đối chứng |
| [docs/benchmark.md](docs/benchmark.md) | Cách chạy benchmark, tiếp tục lượt đo và đọc kết quả |

Các kết quả trong repo được đánh giá bằng checker luyện tập. Chế độ `--timed` trả bố trí hợp lệ tốt nhất tìm được trong thời gian chạy.

Trên [1.000 test huấn luyện do ban tổ chức công bố](docs/benchmark.md#kết-quả-1000-test-ban-tổ-chức), thuật toán **TileSqueeze** của chế độ `--timed` (ghép ô mẫu rồi nén dãy n+1 bộ) đạt **19.237 bộ hoàn chỉnh**, dùng trung bình **83,00% tấm vải**, với **1.000/1.000 ca hợp lệ trong 120 giây** theo checker của repo. Bản đo ngày 12/12/2026 đạt 17.958 bộ và 77,46%.

Trên [1.000 đề luyện tập nhóm tự sinh](docs/benchmark.md#kết-quả-1000-đề-luyện-tập), TileSqueeze đạt **37.596 bộ**, dùng trung bình **77,47% tấm vải**, cũng với 1.000/1.000 ca hợp lệ trong 120 giây. Bộ này có nhiều hình khó hơn, chẳng hạn hình tròn và mảnh chênh kích thước.

Kết quả này dùng spyrrow đã vá, cài bằng `bash scripts/build_spyrrow.sh` (cần Rust và mạng). Nếu chỉ cài `requirements.txt`, solver vẫn chạy nhưng bỏ qua bước ép dải, nên có thể xếp được ít bộ hơn.

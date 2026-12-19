# TileSqueeze: xếp rập cắt vải

Bài dự thi IT Hackathon 2026 của đội **Khô Gà Xé Sợi**.

Cho một tấm vải 6.000 × 1.500 mm và một bộ rập, chương trình tìm cách xếp được **nhiều bộ hoàn chỉnh nhất** trong 120 giây. Các mảnh được xoay tự do, cách nhau ít nhất 1 mm và không được lật.

![Bố trí 31 bộ của set_000000, mỗi màu là một bộ](docs/images/set_000000.svg)

*`set_000000` của ban tổ chức: 31 bộ, 372 mảnh, dùng 86,43% tấm vải. Mỗi màu là một bộ.*

## Kết quả

| Bộ đề | Ca hợp lệ trong 120 giây | Tổng số bộ | Vải sử dụng trung bình |
| --- | ---: | ---: | ---: |
| [1.000 đề huấn luyện của ban tổ chức](docs/benchmark.md#kết-quả-1000-test-ban-tổ-chức) | 1.000/1.000 | **19.237** | **83,00%** |
| [1.000 đề luyện tập đội tự sinh](docs/benchmark.md#kết-quả-1000-đề-luyện-tập) | 1.000/1.000 | **37.596** | **77,47%** |

Đo ngày 18/12/2026 trên GitHub Actions (Ubuntu 24.04), chấm bằng checker của repo này, không phải checker chính thức. So với bản ngày 12/12 trên đề ban tổ chức, bản này thêm 1.279 bộ, nhiều hơn ở 902 ca và không kém ca nào.

Bộ đề tự sinh cố ý có nhiều hình khó, như hình tròn và mảnh chênh kích thước. Nhóm chênh kích thước là điểm yếu nhất, chỉ dùng được 42,57% tấm vải.

## Cài đặt và chạy thử

Cần Python 3.13. Chạy các lệnh từ thư mục gốc của repo.

```sh
python -m pip install -r requirements.txt
python solve_layout.py --timed examples/vi_du_input.json ket_qua.json
python validate_layout.py examples/vi_du_input.json ket_qua.json
```

Lệnh thứ hai chạy tối đa 120 giây. Bỏ `--timed` để có ngay một bố trí đơn giản. Solver không ghi đè tệp đã có, nên hãy đổi tên đầu ra khi chạy lại.

**Để đạt kết quả như bảng trên**, cài thêm bản spyrrow đã vá. Bước này cần Bash, Git, Rust và mạng:

```sh
bash scripts/build_spyrrow.sh
```

Nếu bỏ qua, solver vẫn chạy nhưng không có pha nén, nên có thể xếp được ít bộ hơn. Sau khi cài xong, mọi lệnh đều chạy ngoại tuyến.

### Giao diện 3D

```sh
python web/server.py
```

Mở <http://127.0.0.1:8130> để xem trang giới thiệu, hoặc <http://127.0.0.1:8130/demo> để vào bàn cắt. Ở bàn cắt, bạn có thể mở JSON của mình, xem bố trí được cải thiện dần, tua lại, đo khe giữa hai mảnh và chấm một đáp án có sẵn.

Muốn đưa trang lên mạng, xem [docs/cloud-run.md](docs/cloud-run.md). Có thể đưa lên kèm BOLT hoặc chỉ dùng thuật toán ghép ô cũ.

#### Chạy web bằng BOLT

Nút "Xếp vải, 2 phút" mặc định gọi BOLT HYBRID V1 trong repo riêng tư ITHackPackingSolver của nhóm. BOLT cần Linux x86-64 có AVX2 và ít nhất ba nhân CPU; trên Windows nó chạy trong WSL. Clone repo đó cạnh repo này rồi cài một lần:

```powershell
wsl --install -d Ubuntu-24.04 --no-launch
```

```powershell
wsl -d Ubuntu-24.04 -u root -- bash scripts/setup_bolt.sh ../ITHackPackingSolver
```

Số liệu 1.000 test trên trang giới thiệu lấy từ lượt đo của BOLT (999 test kịp giờ, 19.217 bộ). Riêng `set_000125` quá giờ ở lượt đó nên được chạy lại ba lần trên máy của nhóm, lần nào cũng hợp lệ với 24 bộ ([kết quả](docs/bolt-set_000125-chay-lai-2026-12-19.jsonl)). Vì vậy trang ghi 1.000/1.000 và 19.241 bộ.

Muốn quay lại thuật toán ghép ô cũ:

```sh
python web/server.py --solver cu
```

Tag `web-thuat-toan-cu` giữ nguyên trang web trước khi đổi sang BOLT.

## Cách hoạt động

Xếp cả tấm vải cùng lúc nghĩa là tìm chỗ cho hàng trăm mảnh, quá khó để làm tốt trong 120 giây. TileSqueeze xếp thật chặt một nhóm nhỏ rồi nhân ra:

```mermaid
flowchart LR
    A[Đọc JSON] --> B[Xếp vài bộ<br>thành ô mẫu]
    B --> C[Lặp ô mẫu<br>theo chiều dài vải]
    C --> D[Lấp phần dư<br>bằng ô nhỏ]
    D --> E[Nén dãy<br>n + 1 bộ]
    E --> F[Kiểm tra trên<br>hình học gốc]
    F --> G[Bố trí tốt nhất]
```

1. **Tìm ô mẫu.** Sparrow xếp khoảng 56 mảnh, tức vài bộ, vào một dải ngắn nhất. Vài cỡ ô được thử song song và ô dày nhất được chọn. Bước này dùng 60% thời gian của TileSqueeze.
2. **Ghép ô.** Ô sau trượt vào ô trước theo đường biên thật cho đến khi còn khe 1,02 mm. Ô có thể xoay 180° nếu hai mép ăn khớp hơn. Phần vải dư được lấp bằng ô nhỏ hơn.
3. **Nén.** Khi đã có `n` bộ, solver dựng dãy `n + 1` bộ dài hơn tấm vải tối đa 2%. Dãy được chia thành nhiều vùng và nén song song. Nếu dãy co lại vừa tấm vải, ta có thêm một bộ.
4. **Kiểm tra.** Mỗi bố trí mới phải qua checker trên tọa độ gốc trước khi thay bản tốt nhất.

Một tiến trình khác chạy song song với MaxRects, No-Fit Polygon và quét lưới. Các cách này hỗ trợ những đề mà ô mẫu không hợp. Hết giờ, chương trình trả về bố trí hợp lệ tốt nhất đã tìm được.

## Luật chấm

Checker trả về `valid` (hợp lệ hay không), `n` (số bộ hoàn chỉnh), `WA` (vải thừa, mm²) và `utilization_pct` (tỷ lệ vải được dùng). Mỗi bộ thêm được làm `WA` giảm đúng bằng diện tích một bộ.

Xếp được ít bộ vẫn có điểm, còn một lỗi nhỏ làm cả tấm vải về 0. Ba bố trí sau dùng chung [một đầu vào](examples/vi_du_input.json):

| Bố trí | Kết quả |
| --- | --- |
| [Hai bộ đủ mảnh, khe nhỏ nhất đúng 1 mm](examples/khe_1mm.json) | Hợp lệ, 2 bộ |
| [Khe giữa hai mảnh chỉ còn 0,99 mm](examples/khe_0_99mm.json) | Không hợp lệ, 0 bộ |
| [Bộ thứ hai thiếu một mảnh](examples/bo_do_dang.json) | Không hợp lệ, 0 bộ |

## Cấu trúc repo

| Đường dẫn | Nội dung |
| --- | --- |
| [solve_layout.py](solve_layout.py) | Lệnh tạo bố trí từ JSON |
| [validate_layout.py](validate_layout.py) | Lệnh kiểm tra và tính điểm |
| [algorithms/](algorithms/) | Các thuật toán. TileSqueeze nằm trong [tile_layout.py](algorithms/tile_layout.py), điều phối thời gian trong [timed_layout.py](algorithms/timed_layout.py) |
| [web/](web/) | Trang giới thiệu và bàn cắt 3D |
| [benchmarks/](benchmarks/) | Script đo kết quả, chọn cấu hình và sinh đề luyện tập |
| [scripts/](scripts/) | Vá và build spyrrow |
| [examples/](examples/) | Đầu vào mẫu và ba bố trí ở trên |
| [Demo_Hackathon/](Demo_Hackathon/) | 1.000 đề luyện tập |
| [docs/benchmark.md](docs/benchmark.md) | Cách đo lại và kết quả chi tiết từng ca |

## Thư viện và giấy phép

| Thành phần | Dùng để | Giấy phép |
| --- | --- | --- |
| [spyrrow](https://github.com/PaulDL-RS/spyrrow) và [Sparrow](https://github.com/JeroenGar/sparrow) | Xếp ô mẫu và nén dãy. Đội vá thêm bằng [patch_spyrrow.py](scripts/patch_spyrrow.py) để nén tiếp từ bố trí có sẵn | MIT |
| [Shapely](https://github.com/shapely/shapely), [SciPy](https://github.com/scipy/scipy), [NumPy](https://github.com/numpy/numpy) | Hình học và quét lưới | BSD-3-Clause |
| [three.js](web/static/vendor/three-LICENSE.txt), [Lenis](web/static/vendor/lenis-LICENSE.txt) | Giao diện 3D | MIT |
| [Bricolage Grotesque](web/static/fonts/BricolageGrotesque-OFL.txt), [Shrikhand VN](web/static/fonts/ShrikhandVN-OFL.txt) | Phông chữ | OFL |

## Sử dụng AI

Đội dùng **Claude Code** (Claude Opus 5.5) để hỗ trợ viết mã, chạy thử nghiệm và soạn tài liệu. Các commit có AI tham gia được ghi `Co-Authored-By`. Solver chạy ngoại tuyến và không gọi mô hình AI.

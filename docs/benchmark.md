# Benchmark bộ giải 120 giây

Chạy từ thư mục gốc sau khi [cài thư viện](../README.md#chạy-thử). Benchmark đọc trực tiếp [bộ luyện tập của nhóm](../Demo_Hackathon/luyen-tap-1000.zip).

## Chạy benchmark

```sh
# 100 ca được chọn theo nhóm và đặc điểm hình học
python benchmark_practice_timed.py ket_qua_100.jsonl --workers 1

# Toàn bộ 1.000 ca
python benchmark_practice_timed.py ket_qua_1000.jsonl --all --workers 1
```

Mỗi ca gọi `solve_layout.py --timed` và chấm lại JSON kết quả. `--workers 1` chạy tuần tự từng ca. Mỗi lượt solver có thể dùng hai tiến trình tìm kiếm. Tăng số worker để chạy nhiều ca đồng thời nếu máy còn tài nguyên. Khi so sánh phiên bản, dùng cùng số worker, cấu hình máy và bộ đầu vào.

## Kết quả và chạy tiếp

- Tệp `.jsonl` ghi một dòng mỗi ca, gồm số bộ `n`, diện tích thừa `WA`, thời gian `seconds`, tính hợp lệ `valid` và thông tin đối chiếu đầu vào.
- Tệp `.selection.json` ghi danh sách ca và mã SHA-256 của từng đầu vào. Benchmark kiểm tra danh sách này khi tiếp tục.
- Khi bị gián đoạn, giữ cả hai tệp và chạy lại cùng lệnh. Các ca đã có trong JSONL được bỏ qua. Dùng tên đầu ra mới khi đổi phiên bản solver hoặc cấu hình đo.
- Ca sai hoặc quá 120 giây được tính 0 bộ. Diện tích vải thừa khi đó bằng toàn bộ diện tích tấm vải.

## Đối chiếu với dữ liệu ban tổ chức

`benchmark_random_timed.py` chọn 60 ca từ bộ huấn luyện công khai. Để chạy, đặt ZIP có tên `ITHackathon-train-74dc598.zip` vào `Demo_Hackathon/`. Các JSON trong ZIP nằm dưới thư mục `train/`. [Nguồn bộ huấn luyện](https://github.com/miqua2308/ITHackathon/tree/74dc598ba24ae50e4b483cc6d452a932927db66c)

```sh
python benchmark_random_timed.py ket_qua_train_60.jsonl --workers 1
```

Dùng `--solver` để chỉ định đường dẫn tới một bản `solve_layout.py` khác. Lệnh đo 60 ca yêu cầu tên đầu ra mới cho mỗi lần chạy.

Workflow **Benchmark 1.000 test ban tổ chức** tải bộ huấn luyện từ commit ở trên và build spyrrow đã vá rồi chạy 20 phần song song, mỗi phần 50 ca với một worker. Khi hoàn tất, tải **benchmark-btc-1000** trong mục **Artifacts** của lượt chạy GitHub Actions. Gói chứa 20 tệp JSONL, mỗi tệp ghi kết quả từng ca. Khi chạy cục bộ, thêm `--all` để đo cả bộ hoặc `--all --shard 1 20` để đo phần đầu tiên.

### Kết quả 1.000 test ban tổ chức

Lượt đo hoàn tất ngày 18/12/2026 (giờ Việt Nam) trên Ubuntu 24.04, Python 3.13, spyrrow 0.10.0 đã vá và commit `cedf9da`. Đã đối chiếu đủ 1.000 mã test từ `set_000000` đến `set_000999`, mỗi mã xuất hiện đúng một lần. Kết quả dùng checker luyện tập trong repo. [Lượt chạy GitHub Actions](https://github.com/VinhTg/xep-rap-song-song/actions/runs/50298557324)

| Chỉ số | 18/12/2026 | [12/12/2026](https://github.com/VinhTg/xep-rap-song-song/actions/runs/48796638517) (`5498750`) |
| --- | ---: | ---: |
| Ca hợp lệ và trong 120 giây | 1.000/1.000 | 1.000/1.000 |
| Tổng số bộ hoàn chỉnh | **19.237** | 17.958 |
| Tổng WA (mm²) | **1.530.036.255,99** | 2.028.166.462,21 |
| Tỷ lệ sử dụng vải trung bình | **83,00%** | 77,46% |
| Thời gian trung vị mỗi ca | 111,01 giây | 111,78 giây |
| Ca lâu nhất | 113,05 giây | 114,30 giây |
| Thời gian chạy workflow, gồm chờ runner | 1 giờ 33 phút | 6 giờ 14 phút |

So từng ca với bản 12/12, bản mới xếp nhiều bộ hơn ở 902 ca, bằng ở 98 ca và không kém ca nào. Ví dụ, `set_000000` tăng từ 29 lên 31 bộ hợp lệ, tức từ 80,85% lên 86,43% tấm vải.

Cấu hình được chọn bằng các benchmark trên một phần của 960 ca, không dùng 40 ca so sánh (`set_000000`, `set_000025`, …, `set_000975`). 40 ca này vẫn được chạy lại nhiều lần để theo dõi tiến độ. Tính riêng, 40 ca đạt 83,03% và 960 ca còn lại đạt 83,00%.

Kết quả từng ca: [18/12/2026](benchmark-btc-1000-2026-12-18.jsonl), [12/12/2026](benchmark-btc-1000.jsonl).

## Đối chiếu với Khánh trên 100 test bổ sung

Workflow **Đối chiếu 100 test đa giác và hình tròn** dùng đúng `lt_bien_nhieu_dinh_001` đến `lt_bien_nhieu_dinh_100` trong ZIP luyện tập. Hai solver chạy lần lượt trên cùng runner Windows cho mỗi ca, với cùng hạn 120 giây và cùng checker. Workflow cần secret `KHANH_READ_TOKEN` có quyền đọc repo của Khánh.

Khi đo đủ 100 ca, workflow lưu báo cáo và JSONL trong artifact **benchmark-doi-chieu-100** rồi ghi `docs/benchmark-doi-chieu-100.md` và `docs/benchmark-doi-chieu-100.jsonl` lên `main`.

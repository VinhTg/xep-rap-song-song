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

Workflow **Benchmark 1.000 test ban tổ chức** tải bộ huấn luyện từ commit ở trên và chạy 10 phần song song, mỗi phần 100 ca với một worker. Khi hoàn tất, tải **benchmark-btc-1000** trong mục **Artifacts** của lượt chạy GitHub Actions. Gói chứa 10 tệp JSONL, mỗi tệp ghi kết quả từng ca. Khi chạy cục bộ, thêm `--all` để đo cả bộ hoặc `--all --shard 1 10` để đo phần đầu tiên.

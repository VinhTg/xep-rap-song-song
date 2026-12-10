# Xếp rập song song trong 120 giây

Bản luyện tập để nhóm so sánh solver trên cùng máy. Lệnh `--timed` chạy cùng thuật toán với mục **Tối ưu song song (120 giây)** trong giao diện, dùng hai tiến trình tìm kiếm. Chạy từ thư mục gốc của repo.

## Chạy và chấm một đề

```sh
python -m pip install -r requirements.txt
python solve_layout.py --timed Demo_Hackathon/Test_Inputs/04_rap_chu_L.json ket_qua.json
python validate_layout.py Demo_Hackathon/Test_Inputs/04_rap_chu_L.json ket_qua.json
```

Checker cục bộ báo tính hợp lệ, số bộ hoàn chỉnh n, diện tích vải thừa WA và tỉ lệ sử dụng. Bỏ trọn một bộ có thể cho ít bộ hơn nhưng vẫn hợp lệ. Để sót một mảnh của bộ dở dang khiến cả test nhận 0 bộ.

## So sánh trên server

```sh
python benchmark_practice_timed.py ket_qua_luyen_tap.jsonl --workers 1
python benchmark_random_timed.py ket_qua_btc.jsonl --workers 1
```

Lệnh đầu chọn 100 đề từ 1.000 đề tự tạo trong `Demo_Hackathon/luyen-tap-1000.zip`. Lệnh sau chọn 60 đề với seed cố định từ bộ huấn luyện BTC. Thư mục `Demo_Hackathon/Test_Inputs/` có thêm 5 đề nhỏ. Giữ nguyên đường dẫn hai ZIP khi clone.

`--workers 1` chạy từng đề lần lượt. Bên trong mỗi đề, solver vẫn tìm song song. Khi so sánh các phiên bản, dùng cùng máy, danh sách đề và số worker. Đặt tên kết quả riêng cho mỗi phiên bản vì benchmark luyện tập tiếp tục từ tệp đã có. So sánh tổng WA (thấp hơn tốt hơn), đồng thời kiểm tra số ca hợp lệ và thời gian chạy. Benchmark áp hạn 120 giây mỗi đề.

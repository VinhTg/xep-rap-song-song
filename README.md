# Xếp rập song song trong 120 giây

Bộ 1.000 đề của nhóm nằm trong [luyen-tap-1000.zip](Demo_Hackathon/luyen-tap-1000.zip). Trong ZIP, mỗi tệp JSON ở `luyen-tap/train/` là đầu vào cho một lượt chạy.

## Chạy benchmark trên server

Từ thư mục gốc của repo, chạy hai lệnh sau. Benchmark đọc trực tiếp từ ZIP và chạy đủ 1.000 đề khi có cờ `--all`.

```sh
python -m pip install -r requirements.txt
python benchmark_practice_timed.py ket_qua_1000.jsonl --all --workers 1
```

`--workers 1` chạy từng đề lần lượt. Với mỗi đề, benchmark gọi `solve_layout.py --timed`, tương ứng với **Tối ưu song song (120 giây)** trong giao diện. Kết quả từng đề gồm tính hợp lệ, số bộ hoàn chỉnh, diện tích vải thừa và thời gian. Dùng tên tệp kết quả riêng cho mỗi phiên bản vì benchmark tiếp tục từ các kết quả đã ghi.

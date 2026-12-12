# Xác nhận bản mới của Khánh (13/12/2026)

Bản mới = canh góc `hybrid` (mảnh thẳng trục giữ 0/180, mảnh nghiêng canh theo hộp bao nhỏ nhất) + khe dựng 1,02 mm + xoay cực nhỏ (≤ 1e-6 rad) chống báo sai cạnh song song + engine 100 s / hậu xử lý 5 s.

GitHub Actions, 100 ca BTC holdout, mỗi ca chạy cả hai bản trên cùng một máy (3 CPU), hạn 120 s, checker của repo Khánh.

| | Bản cũ (0/180, khe 1,0, 120 s) | Bản mới |
|---|---:|---:|
| Tổng số bộ | 1.842 | **1.850** |
| Vải thừa | mốc | **−1,58%** (CI 95% [−2,98; −0,31]) |
| Hơn/bằng/kém | | 10/88/2 |
| Hợp lệ | 100/100 | 100/100 |
| Khe nhỏ nhất | ~1,0002 mm | 1,0198 mm |

Bản mới vừa tốt hơn, vừa tránh được lỗi checker website báo sai khe (ở pilot: bản cũ bị báo sai 8/8 lượt, bản khe an toàn hợp lệ 8/8). Đang chạy đủ 1.000 ca BTC cho bản mới.

Dòng kết quả: `xac-nhan-ban-moi-100ca.jsonl`.

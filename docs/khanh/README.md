# Đối chiếu Khánh ↔ Vinh (12/12/2026)

Đo bằng GitHub Actions (Ubuntu 24.04, 2 CPU/job), hạn 120 s, chấm bằng checker của repo Khánh. Hai solver chạy trên cùng loại máy.

## 1. Data BTC: 100 ca chưa dùng để tune (phân tầng theo diện tích bộ)

| | Vinh (số trong `docs/benchmark-btc-1000.jsonl`) | Khánh (`final_solver`, góc 0/180) |
|---|---:|---:|
| Tổng số bộ | 1.791 | **1.839** |
| Vải thừa | mốc | **−9,46%** |
| Hơn/bằng/kém | | 48/50/2 |

Các ca: `btc-holdout-100ca.jsonl`.

## 2. Bộ luyện tập của Vinh: 50 ca (5 ca × 10 nhóm, seed 20261212)

| Nhóm (tổng 5 ca) | Vinh | Khánh 0/180 | Khánh canh góc theo mảnh (`mrr180`) |
|---|---:|---:|---:|
| tròn trong rập L | **616** | 423 | 375 |
| chênh kích thước | **99** | 51 | 51 |
| biên nhiều đỉnh | **265** | 234 | 235 |
| tròn khe 1 mm | **14** | 11 | 11 |
| răng lõm | **133** | 121 | 131 |
| xoay chéo | 160 | **0** | **162** |
| 4 nhóm còn lại | ≈ | ≈ | ≈ |
| **Tổng** | **2.383** | 1.939 | 2.066 |

Toàn bộ dòng kết quả: `luyen-tap-50ca.jsonl` (cột `variant`: `vinh`, `r180`, `mrr180`, `mix`).

## 3. Kết luận

- Mỗi engine mạnh ở một loại input. Khánh mạnh trên rập thật (không có hình tròn, 6–16 loại mảnh). Vinh mạnh trên input nhiều hình tròn hoặc ít loại mảnh.
- Bản 0/180 của Khánh hỏng khi mảnh nằm nghiêng (nhóm xoay chéo được 0 bộ). Bản `mrr180` sửa được lỗi này.
- Thử luật ghép: **có hình tròn hoặc ≤ 3 loại mảnh → solver Vinh, còn lại → Khánh `mrr180`**. Kết quả: luyện tập 2.383 bộ (trần 2.404), BTC 1.839 (trần 1.841).
- Luật này rút ra từ chính các ca trên, **chưa kiểm trên ca mới**. Bước tiếp: chạy trên 50 ca luyện tập khác + 50 ca BTC còn lại.

## Pilot bước 3.1 (13/12/2026)

[Báo cáo và cổng chấp nhận](2026-12-13-buoc31-pilot.md): dev8 × 2seed × 3bản, đủ48lượt; chia giờ mới501bộ, khối cũ502, mặc định488. Chấm lại48output; chưa đổi mặc định, chưa chuyển3.2.

## Bước3.1 lần2: deadline và đóng góp khối

[Báo cáo144lượt đã chấm lại](2026-12-13-buoc31-v2.md): cùng8dev ×6seed ×3bản; bản sửa1500bộ, khối cũ1495, chia giờ cũ1501. Mặc định chưa thay; đợt lỗi schema được lưu và loại riêng.

## Bước3.1 lần3: ổn định tạo khối

[Báo cáo96lượt đã chấm lại](2026-12-13-buoc31-v3.md):8ca dev ×6seed ×2bản, cùng runner từng cặp; bản ổn định1508bộ, khối cũ1500. Đã giữ sửa timeout và kiểm riêng ca mất5bộ. Default chưa đổi.

## Bước3.1 lần4: chia giờ thích ứng k4

[Báo cáo144lượt trên3tài khoản](2026-12-13-buoc31-v4.md):8ca dev ×6seed ×3bản; thích ứng1526bộ, hiện tại1508, khối cũ1514. Hơn hiện tại18bộ, W/T/L8/40/0; so khối cũ vẫn có cặp thua3bộ. Chưa đổi default.

# Xếp khối bằng Sparrow (13/12/2026)

Sparrow (xoay tự do, khe 1,021 mm) xếp khối k bộ trong dải cao 1500, ghép khối bằng quy hoạch động, trượt biên giữa các khối; xoay cực nhỏ chống báo sai cạnh song song. GitHub Actions, hạn 120 s, mỗi ca chạy các bản trên cùng một máy.

## 20 ca `set_000000, 000050, …, 000950` (bộ minhkoytech dùng)

| Bản | Số bộ | Vải TB | Hơn/bằng/kém so với mặc định |
|---|---:|---:|---|
| minhkoytech v11 (tự báo, máy 16 nhân) | 397 | 82,8% | |
| **Sparrow khối, 90% thời gian, ≤ 96 mảnh/khối** | **390** | **81,47%** | 6/14/0 |
| Khánh mặc định (`hybrid` + khe 1,02) | 384 | 80,24% | |

## 100 ca holdout (chưa dùng để chỉnh)

| | Mặc định | Sparrow khối |
|---|---:|---:|
| Số bộ | 1.850 | 1.857 |
| Vải thừa | mốc | −0,90% (CI 95% [−3,09; +1,38]) |
| Hơn/bằng/kém | | 16/75/9 |

Kết luận: Sparrow khối nhỉnh hơn trên 20 ca nhưng **chưa thắng chắc chắn** trên holdout (CI chứa 0, thua 9 ca). Hai cách mạnh ở các ca khác nhau: lấy tốt nhất của cả hai từng ca được 1.866 bộ (+16). Giữ mặc định; hướng tiếp là chạy cả hai song song trong 120 s.

Dòng kết quả: `sparrow-khoi-20ca.jsonl`, `sparrow-khoi-holdout100.jsonl`.

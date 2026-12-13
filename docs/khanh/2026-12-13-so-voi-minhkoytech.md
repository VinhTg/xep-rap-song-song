# So với minhkoytech v11 trên cùng máy (13/12)

Chạy lại solver v11 của minhkoytech (commit `eceb083`, Sparrow 6186a79 + patch của họ, bản SIMD) trên GitHub Actions.
Mỗi ca chạy 3 bản trên cùng máy, cùng 3 CPU, cùng checker. 40 ca: 20 ca họ dùng để chỉnh (`set_000000`, 050, …, 950) và 20 ca họ chưa dùng để chỉnh (`set_000025`, 075, …, 975).
Code của họ chỉ clone lúc chạy để đo (repo không có LICENSE), không chép vào repo nào.

| 40 ca | Mặc định (`hybrid` + khe 1,02) | Sparrow xếp khối | minhkoytech v11 (3 luồng) |
|---|---:|---:|---:|
| Tổng bộ | 782 | 788 | **805** |
| Dùng vải TB | 80,57% | 81,19% | **82,73%** |
| Thắng/hòa/thua so với họ | 0/19/21 | 0/24/16 | |
| Vải thừa so với họ | +14,4% [9,5; 20,0] | +10,4% [6,0; 15,2] | |
| Không hợp lệ | 0 | 0 | 0 |
| Lâu nhất | 92 s | 98 s | 105 s |

- Họ được 396 bộ trên 20 ca chỉnh, 409 bộ trên 20 ca chưa chỉnh. Trên 3 CPU họ vẫn sát số tự báo (397 và 412), nên chênh lệch đến từ thuật, không phải từ máy.
- Mình không thắng họ ở ca nào. Họ cũng dùng khe 1,02 mm, nên khe an toàn không phải lý do.
- Chỗ họ hơn: nén cả dải n+1 bộ ở nhiều vùng song song (`--windows`), Sparrow SIMD, khoảng 30 hằng số Sparrow đã chỉnh.

File kết quả từng ca: `so-voi-minhkoytech-40ca.jsonl`.

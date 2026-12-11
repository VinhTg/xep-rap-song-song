# Dữ liệu luyện tập

[Bộ 1.000 đề của nhóm](luyen-tap-1000.zip) dùng tấm vải 6.000 × 1.500 mm. Các ca bao gồm đa giác lõm, hình tròn, cặp rập trái và phải, bộ nhiều mảnh và trường hợp sát khe 1 mm.

| Đường dẫn trong ZIP | Nội dung |
| --- | --- |
| `luyen-tap/train/` | 1.000 đầu vào JSON cho solver |
| `luyen-tap/previews/` | Bố trí minh họa đã qua checker luyện tập |
| `luyen-tap/manifest.json` | Danh mục ca, nhóm, số bộ minh họa và diện tích vải thừa |
| `luyen-tap/checker-cases.json` | 21 ca đối chứng với đầu vào, bố trí và kết quả kỳ vọng |

Số bộ trong bản minh họa là mốc đã đạt được trên từng đầu vào. Cận theo diện tích có thể cao hơn vì cận đó chưa xét hình dạng và khe cắt.

Benchmark đọc ZIP trực tiếp. Xem [hướng dẫn chạy benchmark](../docs/benchmark.md) hoặc dùng [ví dụ JSON nhỏ](../examples/) để chạy thử solver và checker.

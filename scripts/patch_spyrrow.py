"""Vá mã nguồn spyrrow v0.10.0 (MIT, https://github.com/PaulDL-RS/spyrrow) cho hai việc:

1. Dựng `StripPackingSolution` và `PlacedItem` từ Python, để Sparrow nén tiếp một bố trí tự ghép
   (các ô mẫu đặt cạnh nhau) thay vì chỉ nối tiếp lời giải của chính nó.
2. Thêm feature `simd` chuyển tiếp sang sparrow (cần RUSTC_BOOTSTRAP=1 và CPU có AVX2).

    python scripts/patch_spyrrow.py <thư mục spyrrow>
"""

import sys
from pathlib import Path


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"Không tìm thấy đúng một chỗ để vá: {old[:60]!r}")
    return text.replace(old, new)


def main(root):
    lib = root / "src" / "lib.rs"
    text = lib.read_text(encoding="utf-8")
    text = replace_once(text, '#[pyclass(name = "PlacedItem", get_all, skip_from_py_object)]',
                        '#[pyclass(name = "PlacedItem", get_all, from_py_object)]')
    text = replace_once(text, "#[pymethods]\nimpl PlacedItemPy {\n", """#[pymethods]
impl PlacedItemPy {
    #[new]
    #[pyo3(signature = (id, translation, rotation, reflected=false))]
    fn new(id: String, translation: (f32, f32), rotation: f32, reflected: bool) -> Self {
        PlacedItemPy { id, translation, rotation, reflected }
    }
""")
    text = replace_once(text, "#[pymethods]\nimpl StripPackingSolutionPy {\n", """#[pymethods]
impl StripPackingSolutionPy {
    #[new]
    fn new(width: f32, placed_items: Vec<PlacedItemPy>) -> Self {
        StripPackingSolutionPy { width, placed_items, density: 0.0 }
    }
""")
    lib.write_text(text, encoding="utf-8")

    cargo = root / "Cargo.toml"
    manifest = cargo.read_text(encoding="utf-8")
    manifest = replace_once(manifest, "[features]\n", '[features]\nsimd = ["sparrow/simd"]\n')
    cargo.write_text(manifest, encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

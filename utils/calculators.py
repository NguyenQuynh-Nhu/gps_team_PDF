# -*- coding: utf-8 -*-
"""
calculators.py
---------------
Bọc (wrap) hàm compute() của từng loại tài liệu (định nghĩa trong config.py)
bằng try...except để một lỗi tính toán (vd. chia cho 0, ép kiểu sai) không
làm crash toàn bộ chương trình mà chỉ khiến dòng đó bị đánh dấu lỗi.
"""


class ComputationError(Exception):
    """Lỗi xảy ra trong quá trình tính toán giá trị cho một dòng dữ liệu."""


def compute_row(cfg: dict, row: dict) -> dict:
    """
    Áp dụng hàm compute của cấu hình `cfg` lên dữ liệu `row`.

    Trả về dict các giá trị tính toán thêm.
    Raises ComputationError nếu tính toán thất bại.
    """
    try:
        result = cfg["compute"](row)
        if result is None:
            result = {}
        return result
    except ZeroDivisionError as e:
        raise ComputationError(f"Lỗi chia cho 0 khi tính toán: {e}") from e
    except (ValueError, TypeError, KeyError) as e:
        raise ComputationError(f"Lỗi tính toán giá trị: {e}") from e

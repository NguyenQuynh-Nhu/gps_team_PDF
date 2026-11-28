# -*- coding: utf-8 -*-
"""
validators.py
--------------
Kiểm tra dữ liệu đầu vào ở 2 mức:
  1. Mức DataFrame: các cột bắt buộc có tồn tại trong file hay không.
  2. Mức từng dòng: giá trị có bị thiếu (NaN/rỗng) hay không đúng kiểu số hay không.

Thiết kế theo hướng "1 dòng lỗi không làm hỏng cả batch": mỗi dòng được
kiểm tra độc lập, dòng nào lỗi sẽ bị bỏ qua và ghi log, các dòng còn lại
vẫn được xử lý bình thường.
"""

import math
import pandas as pd


class MissingColumnsError(Exception):
    """File dữ liệu thiếu hẳn một hoặc nhiều cột bắt buộc."""


def validate_columns(df: pd.DataFrame, required_cols):
    """
    Kiểm tra DataFrame có đủ các cột bắt buộc không.
    Raises MissingColumnsError nếu thiếu.
    """
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise MissingColumnsError(
            "File dữ liệu thiếu các cột bắt buộc: " + ", ".join(missing)
        )


def _is_blank(value) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    if isinstance(value, str) and value.strip() == "":
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    return False


def validate_row(row: dict, cfg: dict):
    """
    Kiểm tra một dòng dữ liệu (dict) theo cấu hình loại tài liệu `cfg`.

    Trả về:
        (is_valid: bool, errors: list[str])
    """
    errors = []

    # 1. Kiểm tra id_col không được rỗng (dùng để đặt tên file)
    id_col = cfg["id_col"]
    if _is_blank(row.get(id_col)):
        errors.append(f"Thiếu giá trị mã định danh ('{id_col}')")

    # 2. Kiểm tra các trường bắt buộc không được rỗng
    for col in cfg["required_cols"]:
        if col == id_col:
            continue
        if _is_blank(row.get(col)):
            label = cfg["field_labels"].get(col, col)
            errors.append(f"Thiếu dữ liệu bắt buộc: '{label}' ({col})")

    # 3. Kiểm tra các trường số phải ép kiểu được sang float
    for col in cfg.get("numeric_cols", []):
        val = row.get(col)
        if _is_blank(val):
            continue  # đã báo lỗi thiếu dữ liệu ở bước 2
        try:
            float(val)
        except (ValueError, TypeError):
            label = cfg["field_labels"].get(col, col)
            errors.append(f"Giá trị không hợp lệ (phải là số) cho '{label}': {val!r}")

    return (len(errors) == 0, errors)

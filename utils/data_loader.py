# -*- coding: utf-8 -*-
"""
data_loader.py
---------------
Đọc dữ liệu đầu vào từ CSV / Excel (.xlsx, .xls) / JSON thành một
pandas.DataFrame duy nhất, không quan tâm định dạng gốc.
"""

import os
import pandas as pd


class UnsupportedFileTypeError(Exception):
    """Định dạng file không được hỗ trợ."""


def load_data(file_path: str) -> pd.DataFrame:
    """
    Đọc file dữ liệu và trả về DataFrame.
    Hỗ trợ: .csv, .xlsx, .xls, .json

    Raises:
        UnsupportedFileTypeError: nếu phần mở rộng không được hỗ trợ.
        Exception: các lỗi đọc file khác (file hỏng, sai định dạng, v.v.)
    """
    ext = os.path.splitext(file_path)[1].lower()

    # Đọc mọi cột dưới dạng chuỗi (dtype=str). Lý do: nếu để pandas tự suy
    # luận kiểu dữ liệu, các cột như "số điện thoại" hay "mã đối tượng" toàn
    # số (vd. 0901234567, 001) sẽ bị hiểu nhầm thành số và MẤT SỐ 0 ở đầu.
    # Các cột thật sự cần tính toán (numeric_cols trong config.py) sẽ được
    # ép sang float() ở bước validate/compute phía sau.
    if ext == ".csv":
        # thử utf-8-sig trước để xử lý tốt file CSV xuất từ Excel có BOM
        try:
            df = pd.read_csv(file_path, encoding="utf-8-sig", dtype=str, keep_default_na=True)
        except UnicodeDecodeError:
            df = pd.read_csv(file_path, encoding="latin1", dtype=str, keep_default_na=True)

    elif ext in (".xlsx", ".xls"):
        df = pd.read_excel(file_path, dtype=str)

    elif ext == ".json":
        df = pd.read_json(file_path, orient="records")
        # Ép từng ô về chuỗi (giữ nguyên giá trị rỗng/None) để tránh mất số 0
        # đầu chuỗi, đồng thời vẫn giữ được các ô thiếu dữ liệu là "rỗng".
        df = df.map(lambda x: None if pd.isna(x) else str(x))

    else:
        raise UnsupportedFileTypeError(
            f"Không hỗ trợ định dạng file '{ext}'. "
            "Chỉ chấp nhận .csv, .xlsx, .xls, .json"
        )

    if df is None or df.empty:
        raise ValueError("File dữ liệu rỗng, không có dòng nào để xử lý.")

    # Chuẩn hoá tên cột: bỏ khoảng trắng thừa
    df.columns = [str(c).strip() for c in df.columns]

    return df

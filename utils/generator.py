# -*- coding: utf-8 -*-
"""
generator.py
-------------
Điều phối toàn bộ quy trình:
    đọc dữ liệu -> kiểm tra -> tính toán -> sinh PDF -> ghi log
cho TỪNG dòng dữ liệu độc lập, đảm bảo một dòng lỗi không làm dừng
toàn bộ tiến trình (yêu cầu: xử lý lỗi bằng try...except).
"""

import os
import re
import unicodedata

from .data_loader import load_data, UnsupportedFileTypeError
from .validators import validate_columns, validate_row, MissingColumnsError
from .calculators import compute_row, ComputationError
from .pdf_generator import generate_pdf


def _slugify_filename(value: str) -> str:
    """
    Chuẩn hoá một chuỗi (thường là mã đối tượng) thành tên file an toàn:
    bỏ dấu tiếng Việt, thay khoảng trắng/ký tự đặc biệt bằng '_'.
    """
    value = str(value).strip()
    # Bỏ dấu tiếng Việt
    normalized = unicodedata.normalize("NFKD", value)
    ascii_str = "".join(c for c in normalized if not unicodedata.combining(c))
    # Chỉ giữ chữ, số, gạch dưới, gạch ngang
    ascii_str = re.sub(r"[^A-Za-z0-9_\-]+", "_", ascii_str)
    ascii_str = re.sub(r"_+", "_", ascii_str).strip("_")
    return ascii_str or "unknown"


def run_batch_generation(file_path: str, cfg: dict, output_root: str, logger):
    """
    Chạy toàn bộ quy trình sinh PDF hàng loạt cho 1 file dữ liệu.

    Args:
        file_path: đường dẫn file dữ liệu đầu vào (csv/xlsx/json)
        cfg: cấu hình loại tài liệu (config.py)
        output_root: thư mục gốc chứa các thư mục con theo loại tài liệu
        logger: logger đã cấu hình (utils/logger_setup.py)

    Returns:
        dict tóm tắt kết quả:
            {
                "total": int,
                "success": int,
                "failed": int,
                "output_dir": str,
                "results": [ {index, id, status, message, filename}, ... ]
            }
    """
    output_dir = os.path.join(output_root, cfg["folder"])
    os.makedirs(output_dir, exist_ok=True)
    logger.info(f"Đã tạo/xác nhận thư mục lưu kết quả: {output_dir}")

    results = []

    # --- Bước 1: đọc dữ liệu ---
    try:
        df = load_data(file_path)
        logger.info(f"Đọc dữ liệu thành công: {len(df)} dòng, {len(df.columns)} cột.")
    except (UnsupportedFileTypeError, ValueError) as e:
        logger.error(f"Đọc dữ liệu thất bại: {e}")
        raise
    except Exception as e:
        logger.error(f"Lỗi không xác định khi đọc dữ liệu: {e}")
        raise

    # --- Bước 2: kiểm tra cấu trúc cột ---
    try:
        validate_columns(df, cfg["required_cols"])
    except MissingColumnsError as e:
        logger.error(str(e))
        raise

    used_filenames = set()

    # --- Bước 3: xử lý từng dòng ---
    for idx, row_series in df.iterrows():
        row = row_series.to_dict()
        row_no = idx + 2  # +2 vì dòng 1 là header, index pandas bắt đầu từ 0
        raw_id = row.get(cfg["id_col"], f"row{row_no}")

        try:
            # 3.1 Kiểm tra dữ liệu dòng
            is_valid, errors = validate_row(row, cfg)
            if not is_valid:
                msg = "; ".join(errors)
                logger.warning(f"[Dòng {row_no}] Mã '{raw_id}' — BỎ QUA (lỗi dữ liệu): {msg}")
                results.append({
                    "index": row_no, "id": str(raw_id), "status": "failed",
                    "message": msg, "filename": None,
                })
                continue

            # 3.2 Tính toán giá trị
            computed = compute_row(cfg, row)

            # 3.3 Sinh tên file tự động, tránh trùng lặp
            base_name = _slugify_filename(raw_id)
            filename = f"{base_name}.pdf"
            counter = 2
            while filename in used_filenames:
                filename = f"{base_name}_{counter}.pdf"
                counter += 1
            used_filenames.add(filename)

            output_path = os.path.join(output_dir, filename)

            # 3.4 Sinh PDF
            generate_pdf(cfg, row, computed, output_path)

            logger.info(f"[Dòng {row_no}] Mã '{raw_id}' — THÀNH CÔNG -> {filename}")
            results.append({
                "index": row_no, "id": str(raw_id), "status": "success",
                "message": "Tạo PDF thành công", "filename": filename,
            })

        except ComputationError as e:
            logger.error(f"[Dòng {row_no}] Mã '{raw_id}' — LỖI TÍNH TOÁN: {e}")
            results.append({
                "index": row_no, "id": str(raw_id), "status": "failed",
                "message": f"Lỗi tính toán: {e}", "filename": None,
            })
        except Exception as e:
            # Bắt mọi lỗi phát sinh khi sinh PDF (lỗi ghi file, lỗi font, v.v.)
            # để không làm dừng toàn bộ tiến trình xử lý các dòng còn lại.
            logger.error(f"[Dòng {row_no}] Mã '{raw_id}' — LỖI KHÔNG XÁC ĐỊNH: {e}")
            results.append({
                "index": row_no, "id": str(raw_id), "status": "failed",
                "message": f"Lỗi không xác định: {e}", "filename": None,
            })

    success_count = sum(1 for r in results if r["status"] == "success")
    failed_count = len(results) - success_count

    logger.info(
        f"HOÀN TẤT: {success_count}/{len(results)} file tạo thành công, "
        f"{failed_count} dòng lỗi."
    )

    return {
        "total": len(results),
        "success": success_count,
        "failed": failed_count,
        "output_dir": output_dir,
        "results": results,
    }

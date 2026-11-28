# -*- coding: utf-8 -*-
"""
logger_setup.py
-----------------
Cấu hình logging cho mỗi lần chạy sinh PDF: ghi ra cả console (để dev xem
khi chạy `python app.py`) và ra 1 file .log riêng cho mỗi lượt chạy để
người dùng có thể tải về xem lại danh sách file thành công / thất bại.
"""

import logging
import os


def get_run_logger(run_id: str, logs_dir: str) -> tuple:
    """
    Tạo một logger riêng cho lượt chạy `run_id`.

    Trả về (logger, log_file_path)
    """
    os.makedirs(logs_dir, exist_ok=True)
    log_file_path = os.path.join(logs_dir, f"log_{run_id}.log")

    logger = logging.getLogger(f"pdf_report.{run_id}")
    logger.setLevel(logging.INFO)
    logger.propagate = False  # tránh log trùng lặp ra root logger

    # Xoá handler cũ nếu logger bị tái sử dụng (phòng trường hợp Flask debug reload)
    logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_file_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger, log_file_path

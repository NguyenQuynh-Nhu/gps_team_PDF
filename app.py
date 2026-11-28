import os
import re
import time
import uuid
import zipfile
import webbrowser
from datetime import datetime

from flask import (
    Flask, render_template, request, send_file, redirect,
    url_for, flash, abort, jsonify,
)
from werkzeug.utils import secure_filename

from config import DOCUMENT_TYPES, get_config
from utils.data_loader import UnsupportedFileTypeError, load_data
from utils.validators import MissingColumnsError, validate_row
from utils.generator import run_batch_generation
from utils.logger_setup import get_run_logger

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
SAMPLE_DIR = os.path.join(BASE_DIR, "sample_data")

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".json"}
MAX_CONTENT_LENGTH = 20 * 1024 * 1024  # 20 MB

for d in (UPLOAD_DIR, OUTPUT_DIR, LOGS_DIR, SAMPLE_DIR):
    os.makedirs(d, exist_ok=True)

app = Flask(__name__)
# Khi đưa lên web, đặt biến môi trường SECRET_KEY trên Render; chạy trên máy thì dùng giá trị mặc định
app.secret_key = os.environ.get("SECRET_KEY", "pdf-report-generator-demo-secret-key")
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

# Lưu tạm thông tin các lượt chạy trong bộ nhớ (demo). Với hệ thống thật
# nên lưu vào database hoặc file để bền vững qua các lần restart.
RUN_REGISTRY = {}


def _allowed_file(filename: str) -> bool:
    ext = os.path.splitext(filename)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def _read_log_lines(log_path):
    """Đọc file log và tách thành (thời gian, mức, nội dung) để hiển thị
    dạng terminal trên trang kết quả. Lỗi đọc file không làm hỏng trang."""
    lines = []
    try:
        with open(log_path, encoding="utf-8") as f:
            for raw in f:
                m = re.match(r"^(\S+ \S+) \[(\w+)\] (.*)$", raw.rstrip("\n"))
                if m:
                    lines.append({"time": m.group(1).split(" ")[1], "level": m.group(2), "msg": m.group(3)})
                elif raw.strip():
                    lines.append({"time": "", "level": "INFO", "msg": raw.rstrip()})
    except OSError as e:
        lines.append({"time": "", "level": "ERROR", "msg": f"Không đọc được file log: {e}"})
    return lines


def _stats():
    """Thống kê tổng hợp các lượt chạy (dùng cho trang chủ và trang Thống kê)."""
    runs = sorted(RUN_REGISTRY.items(), key=lambda kv: kv[0], reverse=True)
    by_type = {}
    for _, r in runs:
        t = by_type.setdefault(r["doc_type"], {"label": r["cfg_label"], "runs": 0, "success": 0, "failed": 0})
        t["runs"] += 1
        t["success"] += r["success"]
        t["failed"] += r["failed"]
    latest = None
    if runs:
        latest = {"run_id": runs[0][0], **{k: v for k, v in runs[0][1].items() if k != "summary"}}
    return {
        "runs": len(runs),
        "rows": sum(r["total"] for _, r in runs),
        "success": sum(r["success"] for _, r in runs),
        "failed": sum(r["failed"] for _, r in runs),
        "by_type": by_type,
        "latest": latest,
        "recent": [{"run_id": k, **{kk: vv for kk, vv in v.items() if kk != "summary"}} for k, v in runs[:3]],
    }


@app.context_processor
def inject_globals():
    return {"nav_runs": len(RUN_REGISTRY)}


@app.route("/")
def index():
    return render_template(
        "index.html",
        doc_types=list(DOCUMENT_TYPES.values()),
        selected=request.args.get("type", "invoice"),
        stats=_stats(),
        now=datetime.now().strftime("%d/%m/%Y %H:%M"),
    )


def _sample_path(doc_type, cfg):
    """Đường dẫn file CSV mẫu; tự sinh từ config nếu chưa có."""
    sample_path = os.path.join(SAMPLE_DIR, f"{doc_type}_mau.csv")
    if not os.path.exists(sample_path):
        import pandas as pd
        pd.DataFrame(cfg["sample_rows"]).to_csv(sample_path, index=False, encoding="utf-8-sig")
    return sample_path


@app.route("/sample/<doc_type>")
def download_sample(doc_type):
    """Tải file CSV mẫu tương ứng với loại tài liệu."""
    try:
        cfg = get_config(doc_type)
    except ValueError:
        abort(404)
    path = _sample_path(doc_type, cfg)
    if request.args.get("fmt") == "xlsx":
        import pandas as pd
        xlsx_path = os.path.join(SAMPLE_DIR, f"{doc_type}_mau.xlsx")
        if not os.path.exists(xlsx_path):
            pd.read_csv(path, dtype=str, encoding="utf-8-sig").to_excel(xlsx_path, index=False)
        return send_file(xlsx_path, as_attachment=True, download_name=f"{doc_type}_mau.xlsx")
    return send_file(path, as_attachment=True, download_name=f"{doc_type}_mau.csv")


@app.route("/preview", methods=["POST"])
def preview():
    """
    Xem trước dữ liệu trước khi tạo PDF: đọc file bằng chính data_loader +
    validators của chương trình, trả về JSON gồm các cột, tối đa 50 dòng đầu
    và lỗi của từng dòng để giao diện hiển thị.
    """
    doc_type = request.form.get("doc_type", "")
    f = request.files.get("data_file")
    try:
        cfg = get_config(doc_type)
        if f is None or f.filename == "":
            raise ValueError("Chưa chọn file.")
        if not _allowed_file(f.filename):
            raise UnsupportedFileTypeError("Chỉ nhận file .csv, .xlsx, .xls hoặc .json.")
        tmp_dir = os.path.join(UPLOAD_DIR, "_preview")
        os.makedirs(tmp_dir, exist_ok=True)
        ext = os.path.splitext(f.filename)[1].lower()
        tmp_path = os.path.join(tmp_dir, uuid.uuid4().hex + ext)
        f.save(tmp_path)
        try:
            df = load_data(tmp_path)
        finally:
            try:
                os.remove(tmp_path)
            except OSError:
                pass

        missing = [c for c in cfg["required_cols"] if c not in df.columns]
        # Thiếu cột -> hiển thị nguyên các cột đang có trong file để người dùng so sánh
        show_cols = list(df.columns) if missing else cfg["required_cols"]
        rows, ok_count = [], 0
        for idx, s in df.iterrows():
            row = s.to_dict()
            if missing:
                errors = []
            else:
                _, errors = validate_row(row, cfg)
            if not errors:
                ok_count += 1
            if len(rows) < 50:
                rows.append({
                    "line": idx + 2,
                    "cells": ["" if v is None or (isinstance(v, float) and v != v) else str(v)
                              for v in (row.get(c) for c in show_cols)],
                    "errors": errors,
                })
        return jsonify({
            "ok": True,
            "columns": [{"key": c, "label": cfg["field_labels"].get(c, c)} for c in show_cols],
            "missing": [{"key": c, "label": cfg["field_labels"].get(c, c)} for c in missing],
            "total": len(df),
            "valid": ok_count if not missing else 0,
            "rows": rows,
        })
    except Exception as e:  # mọi lỗi đọc file đều trả về thông báo dễ hiểu
        return jsonify({"ok": False, "error": _friendly_error(e)})


def _friendly_error(e):
    """Chuyển lỗi kỹ thuật thành câu dễ hiểu cho người dùng."""
    if isinstance(e, MissingColumnsError):
        return str(e) + ". Có thể bạn đã chọn nhầm loại tài liệu — hãy tải file mẫu để xem đúng tên cột."
    if isinstance(e, UnsupportedFileTypeError):
        return str(e)
    msg = str(e)
    if "rỗng" in msg:
        return "File không có dòng dữ liệu nào."
    return f"Không đọc được file. Hãy kiểm tra file có đúng định dạng CSV/Excel/JSON không. (Chi tiết: {msg})"


def _run_generation(saved_path, source_name, cfg, run_id):
    """Chạy sinh PDF cho 1 file đã lưu, đóng gói .zip và ghi vào RUN_REGISTRY."""
    run_output_root = os.path.join(OUTPUT_DIR, run_id)
    logger, log_file_path = get_run_logger(run_id, LOGS_DIR)
    logger.info(f"Bắt đầu lượt chạy {run_id} | Loại tài liệu: {cfg['label']} | File: {source_name}")

    t0 = time.perf_counter()
    summary = run_batch_generation(saved_path, cfg, run_output_root, logger)

    # Đóng gói toàn bộ PDF thành 1 file .zip để tải về
    zip_path = os.path.join(run_output_root, f"{cfg['folder']}.zip")
    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for r in summary["results"]:
                if r["status"] == "success":
                    zf.write(os.path.join(summary["output_dir"], r["filename"]), arcname=r["filename"])
        logger.info(f"Đã nén {summary['success']} file PDF vào {os.path.basename(zip_path)}")
    except OSError as e:
        logger.error(f"Không tạo được file zip: {e}")

    RUN_REGISTRY[run_id] = {
        "doc_type": cfg["key"],
        "cfg_label": cfg["label"],
        "folder": cfg["folder"],
        "output_dir": summary["output_dir"],
        "zip_path": zip_path,
        "log_path": log_file_path,
        "source_file": source_name,
        "created_at": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "total": summary["total"],
        "success": summary["success"],
        "failed": summary["failed"],
        "summary": summary,
        "elapsed": time.perf_counter() - t0,
    }


def _new_run_id():
    return datetime.now().strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]


@app.route("/generate", methods=["POST"])
def generate():
    doc_type = request.form.get("doc_type", "")
    uploaded_file = request.files.get("data_file")

    try:
        cfg = get_config(doc_type)
    except ValueError:
        flash("Bạn chưa chọn loại tài liệu.", "error")
        return redirect(url_for("index"))

    if uploaded_file is None or uploaded_file.filename == "":
        flash("Bạn chưa chọn file dữ liệu. Hãy chọn file CSV, Excel hoặc JSON, hoặc bấm “Dùng thử dữ liệu mẫu”.", "error")
        return redirect(url_for("index", type=doc_type))

    if not _allowed_file(uploaded_file.filename):
        flash("File này không đúng định dạng. Chương trình chỉ nhận .csv, .xlsx, .xls hoặc .json.", "error")
        return redirect(url_for("index", type=doc_type))

    run_id = _new_run_id()
    run_upload_dir = os.path.join(UPLOAD_DIR, run_id)
    os.makedirs(run_upload_dir, exist_ok=True)
    safe_name = secure_filename(uploaded_file.filename) or "data" + os.path.splitext(uploaded_file.filename)[1]
    saved_path = os.path.join(run_upload_dir, safe_name)
    uploaded_file.save(saved_path)

    try:
        _run_generation(saved_path, safe_name, cfg, run_id)
    except Exception as e:
        flash(_friendly_error(e), "error")
        return redirect(url_for("index", type=doc_type))
    return redirect(url_for("result", run_id=run_id))


@app.route("/try/<doc_type>", methods=["POST"])
def try_sample(doc_type):
    """Chạy thử ngay với file dữ liệu mẫu — không cần chuẩn bị file."""
    try:
        cfg = get_config(doc_type)
    except ValueError:
        abort(404)
    run_id = _new_run_id()
    try:
        _run_generation(_sample_path(doc_type, cfg), f"{doc_type}_mau.csv", cfg, run_id)
    except Exception as e:
        flash(_friendly_error(e), "error")
        return redirect(url_for("index", type=doc_type))
    return redirect(url_for("result", run_id=run_id))


@app.route("/result/<run_id>")
def result(run_id):
    info = RUN_REGISTRY.get(run_id)
    if not info:
        flash("Không tìm thấy lượt chạy này (có thể ứng dụng vừa khởi động lại).", "error")
        return redirect(url_for("history"))
    cfg = get_config(info["doc_type"])
    summary = info["summary"]
    return render_template(
        "result.html",
        run_id=run_id,
        cfg=cfg,
        info=info,
        summary=summary,
        log_lines=_read_log_lines(info["log_path"]),
        rate=round(summary["success"] * 100 / summary["total"]) if summary["total"] else 0,
    )


@app.route("/download/zip/<run_id>")
def download_zip(run_id):
    info = RUN_REGISTRY.get(run_id)
    if not info or not os.path.exists(info["zip_path"]):
        abort(404)
    return send_file(
        info["zip_path"], as_attachment=True,
        download_name=f"{info['folder']}_{run_id}.zip",
    )


@app.route("/download/log/<run_id>")
def download_log(run_id):
    info = RUN_REGISTRY.get(run_id)
    if not info or not os.path.exists(info["log_path"]):
        abort(404)
    return send_file(
        info["log_path"], as_attachment=True,
        download_name=f"log_{run_id}.log",
    )


@app.route("/view/pdf/<run_id>/<filename>")
def view_pdf(run_id, filename):
    """Xem trước PDF ngay trên trình duyệt (không tải về)."""
    info = RUN_REGISTRY.get(run_id)
    if not info:
        abort(404)
    full_path = os.path.join(info["output_dir"], secure_filename(filename))
    if not os.path.exists(full_path):
        abort(404)
    return send_file(full_path, mimetype="application/pdf")


@app.route("/download/pdf/<run_id>/<filename>")
def download_pdf(run_id, filename):
    info = RUN_REGISTRY.get(run_id)
    if not info:
        abort(404)
    safe_name = secure_filename(filename)
    full_path = os.path.join(info["output_dir"], safe_name)
    if not os.path.exists(full_path):
        abort(404)
    return send_file(full_path, as_attachment=True, download_name=safe_name)


@app.route("/history")
def history():
    runs = sorted(
        [{"run_id": k, **{kk: vv for kk, vv in v.items() if kk != "summary"}} for k, v in RUN_REGISTRY.items()],
        key=lambda r: r["run_id"], reverse=True,
    )
    return render_template("history.html", runs=runs)

@app.route("/stats")
def stats():
    return render_template("stats.html", stats=_stats(), doc_types=list(DOCUMENT_TYPES.values()))


@app.route("/guide")
def guide():
    return render_template("guide.html", doc_types=list(DOCUMENT_TYPES.values()))


if __name__ == "__main__":
    # Chỉ mở trình duyệt 1 lần (chế độ debug khởi động lại tiến trình con)
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true" and not os.environ.get("NO_BROWSER"):
        webbrowser.open("http://127.0.0.1:5000")
    app.run(debug=True)
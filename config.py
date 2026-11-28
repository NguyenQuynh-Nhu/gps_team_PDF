from datetime import datetime


def _vnd(x):
    """Định dạng số tiền kiểu Việt Nam: 1234567 -> 1.234.567"""
    try:
        return f"{float(x):,.0f}".replace(",", ".")
    except (ValueError, TypeError):
        return str(x)


# -------------------------------------------------------
# 1. HOÁ ĐƠN BÁN HÀNG
# -------------------------------------------------------
def _compute_invoice(row):
    so_luong = float(row["so_luong"])
    don_gia = float(row["don_gia"])
    thanh_tien = so_luong * don_gia
    thue = thanh_tien * 0.10
    tong_thanh_toan = thanh_tien + thue
    return {
        "thanh_tien": thanh_tien,
        "thue_vat": thue,
        "tong_thanh_toan": tong_thanh_toan,
    }


INVOICE = {
    "key": "invoice",
    "label": "Hóa đơn",
    "folder": "invoices",
    "id_col": "ma_hd",
    "required_cols": ["ma_hd", "khach_hang", "ngay", "san_pham", "so_luong", "don_gia"],
    "numeric_cols": ["so_luong", "don_gia"],
    "field_labels": {
        "ma_hd": "Mã hóa đơn",
        "khach_hang": "Khách hàng",
        "ngay": "Ngày lập",
        "san_pham": "Sản phẩm / Dịch vụ",
        "so_luong": "Số lượng",
        "don_gia": "Đơn giá (VNĐ)",
        "thanh_tien": "Thành tiền (VNĐ)",
        "thue_vat": "Thuế VAT 10% (VNĐ)",
        "tong_thanh_toan": "Tổng thanh toán (VNĐ)",
    },
    "money_fields": ["don_gia", "thanh_tien", "thue_vat", "tong_thanh_toan"],
    "compute": _compute_invoice,
    "style": "table",
    "title": "HÓA ĐƠN BÁN HÀNG",
    "highlight_field": "tong_thanh_toan",
    "highlight_label": "TỔNG THANH TOÁN",
    "sample_rows": [
        {"ma_hd": "HD001", "khach_hang": "Nguyễn Văn An", "ngay": "01/09/2026", "san_pham": "Laptop Dell XPS 13", "so_luong": 1, "don_gia": 25000000},
        {"ma_hd": "HD002", "khach_hang": "Trần Thị Bình", "ngay": "02/09/2026", "san_pham": "Chuột không dây", "so_luong": 3, "don_gia": 350000},
        {"ma_hd": "HD003", "khach_hang": "Lê Văn Cường", "ngay": "03/09/2026", "san_pham": "Bàn phím cơ", "so_luong": 2, "don_gia": 1200000},
        {"ma_hd": "HD004", "khach_hang": "Phạm Thị Dung", "ngay": "04/09/2026", "san_pham": "Màn hình 27 inch", "so_luong": "", "don_gia": 4500000},  # lỗi: thiếu số lượng
        {"ma_hd": "HD005", "khach_hang": "Hoàng Văn Em", "ngay": "05/09/2026", "san_pham": "Ổ cứng SSD 1TB", "so_luong": 1, "don_gia": 2200000},
    ],
}


# ---------------------------------
# 2. PHIẾU ĐIỂM HỌC SINH
# ---------------------------------
def _xep_loai(diem_tb):
    if diem_tb >= 8:
        return "Giỏi"
    if diem_tb >= 6.5:
        return "Khá"
    if diem_tb >= 5:
        return "Trung bình"
    return "Yếu"


def _compute_score(row):
    diem = [float(row["toan"]), float(row["van"]), float(row["anh"])]
    diem_tb = round(sum(diem) / len(diem), 2)
    return {"diem_tb": diem_tb, "xep_loai": _xep_loai(diem_tb)}


SCORE = {
    "key": "score",
    "label": "Phiếu điểm",
    "folder": "scores",
    "id_col": "ma_hs",
    "required_cols": ["ma_hs", "ho_ten", "lop", "toan", "van", "anh"],
    "numeric_cols": ["toan", "van", "anh"],
    "field_labels": {
        "ma_hs": "Mã học sinh",
        "ho_ten": "Họ và tên",
        "lop": "Lớp",
        "toan": "Điểm Toán",
        "van": "Điểm Văn",
        "anh": "Điểm Tiếng Anh",
        "diem_tb": "Điểm trung bình",
        "xep_loai": "Xếp loại",
    },
    "money_fields": [],
    "compute": _compute_score,
    "style": "table",
    "title": "PHIẾU ĐIỂM HỌC SINH",
    "highlight_field": "diem_tb",
    "highlight_label": "ĐIỂM TRUNG BÌNH",
    "sample_rows": [
        {"ma_hs": "HS001", "ho_ten": "Nguyễn Văn An", "lop": "10A1", "toan": 8.5, "van": 7.0, "anh": 9.0},
        {"ma_hs": "HS002", "ho_ten": "Trần Thị Bình", "lop": "10A1", "toan": 6.0, "van": 6.5, "anh": 5.5},
        {"ma_hs": "HS003", "ho_ten": "Lê Văn Cường", "lop": "10A2", "toan": 4.0, "van": 5.0, "anh": 4.5},
        {"ma_hs": "HS004", "ho_ten": "Phạm Thị Dung", "lop": "10A2", "toan": "", "van": 8.0, "anh": 7.5},  # lỗi: thiếu điểm Toán
        {"ma_hs": "HS005", "ho_ten": "Hoàng Văn Em", "lop": "10A1", "toan": 9.5, "van": 9.0, "anh": 8.5},
    ],
}


# --------------------
# 3. PHIẾU LƯƠNG
# --------------------
def _compute_salary(row):
    luong_cb = float(row["luong_cb"])
    phu_cap = float(row["phu_cap"])
    khoan_tru = float(row["khoan_tru"])
    tong_thu_nhap = luong_cb + phu_cap
    bhxh = round(luong_cb * 0.08, 0)  # BHXH người lao động đóng 8% lương cơ bản
    thuc_nhan = tong_thu_nhap - khoan_tru - bhxh
    return {
        "tong_thu_nhap": tong_thu_nhap,
        "bhxh": bhxh,
        "thuc_nhan": thuc_nhan,
    }


SALARY = {
    "key": "salary",
    "label": "Phiếu lương",
    "folder": "salary",
    "id_col": "ma_nv",
    "required_cols": ["ma_nv", "ho_ten", "chuc_vu", "thang", "luong_cb", "phu_cap", "khoan_tru"],
    "numeric_cols": ["luong_cb", "phu_cap", "khoan_tru"],
    "field_labels": {
        "ma_nv": "Mã nhân viên",
        "ho_ten": "Họ và tên",
        "chuc_vu": "Chức vụ",
        "thang": "Tháng lương",
        "luong_cb": "Lương cơ bản (VNĐ)",
        "phu_cap": "Phụ cấp (VNĐ)",
        "khoan_tru": "Khoản trừ khác (VNĐ)",
        "tong_thu_nhap": "Tổng thu nhập (VNĐ)",
        "bhxh": "Bảo hiểm XH 8% (VNĐ)",
        "thuc_nhan": "Lương thực nhận (VNĐ)",
    },
    "money_fields": ["luong_cb", "phu_cap", "khoan_tru", "tong_thu_nhap", "bhxh", "thuc_nhan"],
    "compute": _compute_salary,
    "style": "table",
    "title": "PHIẾU LƯƠNG",
    "highlight_field": "thuc_nhan",
    "highlight_label": "LƯƠNG THỰC NHẬN",
    "sample_rows": [
        {"ma_nv": "NV001", "ho_ten": "Nguyễn Văn An", "chuc_vu": "Trưởng phòng", "thang": "09/2026", "luong_cb": 20000000, "phu_cap": 3000000, "khoan_tru": 500000},
        {"ma_nv": "NV002", "ho_ten": "Trần Thị Bình", "chuc_vu": "Nhân viên", "thang": "09/2026", "luong_cb": 12000000, "phu_cap": 1500000, "khoan_tru": 200000},
        {"ma_nv": "NV003", "ho_ten": "Lê Văn Cường", "chuc_vu": "Nhân viên", "thang": "09/2026", "luong_cb": 11000000, "phu_cap": 1000000, "khoan_tru": 0},
        {"ma_nv": "NV004", "ho_ten": "Phạm Thị Dung", "chuc_vu": "Kế toán", "thang": "09/2026", "luong_cb": "", "phu_cap": 2000000, "khoan_tru": 300000},  # lỗi: thiếu lương cơ bản
        {"ma_nv": "NV005", "ho_ten": "Hoàng Văn Em", "chuc_vu": "Nhân viên", "thang": "09/2026", "luong_cb": 10500000, "phu_cap": 800000, "khoan_tru": 100000},
    ],
}


# ------------------------
# 4. SAO KÊ TÀI KHOẢN
# -----------------------
def _compute_statement(row):
    so_du_dau = float(row["so_du_dau_ky"])
    tong_thu = float(row["tong_thu"])
    tong_chi = float(row["tong_chi"])
    so_du_cuoi = so_du_dau + tong_thu - tong_chi
    return {"so_du_cuoi_ky": so_du_cuoi}


STATEMENT = {
    "key": "statement",
    "label": "Sao kê",
    "folder": "statements",
    "id_col": "ma_tk",
    "required_cols": ["ma_tk", "chu_tk", "ky_sao_ke", "so_du_dau_ky", "tong_thu", "tong_chi"],
    "numeric_cols": ["so_du_dau_ky", "tong_thu", "tong_chi"],
    "field_labels": {
        "ma_tk": "Số tài khoản",
        "chu_tk": "Chủ tài khoản",
        "ky_sao_ke": "Kỳ sao kê",
        "so_du_dau_ky": "Số dư đầu kỳ (VNĐ)",
        "tong_thu": "Tổng phát sinh Có (VNĐ)",
        "tong_chi": "Tổng phát sinh Nợ (VNĐ)",
        "so_du_cuoi_ky": "Số dư cuối kỳ (VNĐ)",
    },
    "money_fields": ["so_du_dau_ky", "tong_thu", "tong_chi", "so_du_cuoi_ky"],
    "compute": _compute_statement,
    "style": "table",
    "title": "SAO KÊ TÀI KHOẢN",
    "highlight_field": "so_du_cuoi_ky",
    "highlight_label": "SỐ DƯ CUỐI KỲ",
    "sample_rows": [
        {"ma_tk": "TK00123456", "chu_tk": "Nguyễn Văn An", "ky_sao_ke": "08/2026", "so_du_dau_ky": 15000000, "tong_thu": 30000000, "tong_chi": 25000000},
        {"ma_tk": "TK00123457", "chu_tk": "Trần Thị Bình", "ky_sao_ke": "08/2026", "so_du_dau_ky": 5000000, "tong_thu": 10000000, "tong_chi": 12000000},
        {"ma_tk": "TK00123458", "chu_tk": "Lê Văn Cường", "ky_sao_ke": "08/2026", "so_du_dau_ky": 0, "tong_thu": 20000000, "tong_chi": 5000000},
        {"ma_tk": "TK00123459", "chu_tk": "Phạm Thị Dung", "ky_sao_ke": "08/2026", "so_du_dau_ky": 8000000, "tong_thu": "", "tong_chi": 3000000},  # lỗi: thiếu tổng thu
        {"ma_tk": "TK00123460", "chu_tk": "Hoàng Văn Em", "ky_sao_ke": "08/2026", "so_du_dau_ky": 2000000, "tong_thu": 4000000, "tong_chi": 1000000},
    ],
}


# --------------------
# 5. GIẤY CHỨNG NHẬN
# --------------------
def _compute_certificate(row):
    return {}


CERTIFICATE = {
    "key": "certificate",
    "label": "Giấy chứng nhận",
    "folder": "certificates",
    "id_col": "ma_hv",
    "required_cols": ["ma_hv", "ho_ten", "ngay_sinh", "khoa_hoc", "ngay_cap", "ket_qua"],
    "numeric_cols": [],
    "field_labels": {
        "ma_hv": "Mã học viên",
        "ho_ten": "Họ và tên",
        "ngay_sinh": "Ngày sinh",
        "khoa_hoc": "Khóa học",
        "ngay_cap": "Ngày cấp",
        "ket_qua": "Kết quả / Xếp loại",
    },
    "money_fields": [],
    "compute": _compute_certificate,
    "style": "certificate",
    "title": "GIẤY CHỨNG NHẬN",
    "highlight_field": "ket_qua",
    "highlight_label": "XẾP LOẠI",
    "sample_rows": [
        {"ma_hv": "HV001", "ho_ten": "Nguyễn Văn An", "ngay_sinh": "12/05/1998", "khoa_hoc": "Lập trình Python cơ bản", "ngay_cap": "10/09/2026", "ket_qua": "Xuất sắc"},
        {"ma_hv": "HV002", "ho_ten": "Trần Thị Bình", "ngay_sinh": "20/03/1999", "khoa_hoc": "Lập trình Python cơ bản", "ngay_cap": "10/09/2026", "ket_qua": "Giỏi"},
        {"ma_hv": "HV003", "ho_ten": "Lê Văn Cường", "ngay_sinh": "01/01/2000", "khoa_hoc": "Phân tích dữ liệu", "ngay_cap": "10/09/2026", "ket_qua": "Khá"},
        {"ma_hv": "HV004", "ho_ten": "", "ngay_sinh": "15/07/1997", "khoa_hoc": "Phân tích dữ liệu", "ngay_cap": "10/09/2026", "ket_qua": "Đạt"},  # lỗi: thiếu họ tên
        {"ma_hv": "HV005", "ho_ten": "Hoàng Văn Em", "ngay_sinh": "09/09/1998", "khoa_hoc": "Thiết kế UI/UX", "ngay_cap": "10/09/2026", "ket_qua": "Giỏi"},
    ],
}


# ------------------------------
# 6. PHIẾU ĐĂNG KÝ
# --------------------------
def _compute_registration(row):
    return {"trang_thai": "Đã tiếp nhận"}


REGISTRATION = {
    "key": "registration",
    "label": "Phiếu đăng ký",
    "folder": "registrations",
    "id_col": "ma_dk",
    "required_cols": ["ma_dk", "ho_ten", "ngay_sinh", "sdt", "khoa_hoc_dk", "ngay_dk"],
    "numeric_cols": [],
    "field_labels": {
        "ma_dk": "Mã đăng ký",
        "ho_ten": "Họ và tên",
        "ngay_sinh": "Ngày sinh",
        "sdt": "Số điện thoại",
        "khoa_hoc_dk": "Khóa học đăng ký",
        "ngay_dk": "Ngày đăng ký",
        "trang_thai": "Trạng thái",
    },
    "money_fields": [],
    "compute": _compute_registration,
    "style": "form",
    "title": "PHIẾU ĐĂNG KÝ",
    "highlight_field": "trang_thai",
    "highlight_label": "TRẠNG THÁI",
    "sample_rows": [
        {"ma_dk": "DK001", "ho_ten": "Nguyễn Văn An", "ngay_sinh": "12/05/1998", "sdt": "0901234567", "khoa_hoc_dk": "Lập trình Python cơ bản", "ngay_dk": "01/09/2026"},
        {"ma_dk": "DK002", "ho_ten": "Trần Thị Bình", "ngay_sinh": "20/03/1999", "sdt": "0912345678", "khoa_hoc_dk": "Phân tích dữ liệu", "ngay_dk": "02/09/2026"},
        {"ma_dk": "DK003", "ho_ten": "Lê Văn Cường", "ngay_sinh": "01/01/2000", "sdt": "", "khoa_hoc_dk": "Thiết kế UI/UX", "ngay_dk": "03/09/2026"},  # lỗi: thiếu SĐT
        {"ma_dk": "DK004", "ho_ten": "Phạm Thị Dung", "ngay_sinh": "15/07/1997", "sdt": "0934567890", "khoa_hoc_dk": "Lập trình Python cơ bản", "ngay_dk": "04/09/2026"},
        {"ma_dk": "DK005", "ho_ten": "Hoàng Văn Em", "ngay_sinh": "09/09/1998", "sdt": "0945678901", "khoa_hoc_dk": "Marketing số", "ngay_dk": "05/09/2026"},
    ],
}


# ----------------------------
# 7. BÁO CÁO BÁN HÀNG (theo nhân viên)
# ------------------------------
def _compute_sales_report(row):
    so_luong_ban = float(row["so_luong_ban"])
    don_gia_tb = float(row["don_gia_tb"])
    chi_tieu = float(row["chi_tieu"])
    doanh_thu = so_luong_ban * don_gia_tb
    ty_le_dat = round((doanh_thu / chi_tieu) * 100, 1) if chi_tieu > 0 else 0
    return {"doanh_thu": doanh_thu, "ty_le_dat_chi_tieu": ty_le_dat}


SALES_REPORT = {
    "key": "sales_report",
    "label": "Báo cáo bán hàng",
    "folder": "sales_reports",
    "id_col": "ma_nv",
    "required_cols": ["ma_nv", "ten_nv", "ky_bao_cao", "so_luong_ban", "don_gia_tb", "chi_tieu"],
    "numeric_cols": ["so_luong_ban", "don_gia_tb", "chi_tieu"],
    "field_labels": {
        "ma_nv": "Mã nhân viên",
        "ten_nv": "Nhân viên kinh doanh",
        "ky_bao_cao": "Kỳ báo cáo",
        "so_luong_ban": "Số lượng bán (SP)",
        "don_gia_tb": "Đơn giá trung bình (VNĐ)",
        "chi_tieu": "Chỉ tiêu doanh thu (VNĐ)",
        "doanh_thu": "Doanh thu đạt được (VNĐ)",
        "ty_le_dat_chi_tieu": "Tỷ lệ đạt chỉ tiêu (%)",
    },
    "money_fields": ["don_gia_tb", "chi_tieu", "doanh_thu"],
    "compute": _compute_sales_report,
    "style": "table",
    "title": "BÁO CÁO BÁN HÀNG CÁ NHÂN",
    "highlight_field": "doanh_thu",
    "highlight_label": "DOANH THU ĐẠT ĐƯỢC",
    "sample_rows": [
        {"ma_nv": "NV001", "ten_nv": "Nguyễn Văn An", "ky_bao_cao": "Tháng 08/2026", "so_luong_ban": 120, "don_gia_tb": 500000, "chi_tieu": 50000000},
        {"ma_nv": "NV002", "ten_nv": "Trần Thị Bình", "ky_bao_cao": "Tháng 08/2026", "so_luong_ban": 80, "don_gia_tb": 450000, "chi_tieu": 40000000},
        {"ma_nv": "NV003", "ten_nv": "Lê Văn Cường", "ky_bao_cao": "Tháng 08/2026", "so_luong_ban": 60, "don_gia_tb": 600000, "chi_tieu": 45000000},
        {"ma_nv": "NV004", "ten_nv": "Phạm Thị Dung", "ky_bao_cao": "Tháng 08/2026", "so_luong_ban": 100, "don_gia_tb": "", "chi_tieu": 30000000},  # lỗi: thiếu đơn giá TB
        {"ma_nv": "NV005", "ten_nv": "Hoàng Văn Em", "ky_bao_cao": "Tháng 08/2026", "so_luong_ban": 150, "don_gia_tb": 350000, "chi_tieu": 48000000},
    ],
}


DOCUMENT_TYPES = {
    cfg["key"]: cfg
    for cfg in [INVOICE, SCORE, SALARY, STATEMENT, CERTIFICATE, REGISTRATION, SALES_REPORT]
}


def get_config(doc_type_key):
    if doc_type_key not in DOCUMENT_TYPES:
        raise ValueError(f"Loại tài liệu không hợp lệ: {doc_type_key}")
    return DOCUMENT_TYPES[doc_type_key]


APP_ROOT_TITLE = "Hệ thống tự động sinh báo cáo PDF"
GENERATED_AT_LABEL = "Ngày tạo: " + datetime.now().strftime("%d/%m/%Y")

# -*- coding: utf-8 -*-
"""
pdf_generator.py
------------------
Sinh file PDF cho một đối tượng (1 dòng dữ liệu) dựa theo cấu hình loại
tài liệu (config.py). Dùng reportlab (Platypus + Canvas) để dựng layout và
nhúng font DejaVu Sans (Unicode) để hiển thị đúng tiếng Việt có dấu — font
mặc định (Helvetica) của reportlab KHÔNG hỗ trợ tiếng Việt.

Phong cách trình bày (bản nâng cấp giao diện):
  * Dải tiêu đề (header band) màu xanh đậm + vạch nhấn cyan -> tím.
  * Hàng "thẻ thông tin" (mã tài liệu, đối tượng, ngày tạo).
  * Bảng dữ liệu kẻ sọc, cột số căn phải.
  * Ô nổi bật cho giá trị quan trọng nhất, số tiền kèm "Bằng chữ".
  * Biểu đồ nhỏ cho phiếu điểm (điểm từng môn) và báo cáo bán hàng (% chỉ tiêu).
  * Chân trang: thời điểm sinh, số trang, mã xác thực + mã QR.
  * Giấy chứng nhận khổ ngang, viền trang trí, con dấu vẽ bằng vector.
"""

import hashlib
import os
from datetime import datetime

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Flowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

_FONTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "fonts")
_FONTS_REGISTERED = False

# ---- Bảng màu (đồng bộ với giao diện web) ----
NAVY = colors.HexColor("#0b1220")
NAVY_2 = colors.HexColor("#17233d")
CYAN = colors.HexColor("#06b6d4")
CYAN_DK = colors.HexColor("#0e7490")
INK = colors.HexColor("#0f172a")
MUTED = colors.HexColor("#64748b")
LINE = colors.HexColor("#e2e8f0")
ZEBRA = colors.HexColor("#f5f8fc")
OK = colors.HexColor("#059669")
WARN = colors.HexColor("#d97706")
BAD = colors.HexColor("#dc2626")
GOLD = colors.HexColor("#b8892b")

BRAND = "PDF HÀNG LOẠT · TẠO TỰ ĐỘNG BẰNG PYTHON"
BAND = colors.HexColor("#3b5bdb")
BAND_2 = colors.HexColor("#5571e3")
ACCENT = colors.HexColor("#ffd43b")


def _register_fonts():
    """Đăng ký font Unicode (chỉ chạy 1 lần) để PDF hiển thị đúng tiếng Việt."""
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    pdfmetrics.registerFont(TTFont("VN", os.path.join(_FONTS_DIR, "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("VN-Bold", os.path.join(_FONTS_DIR, "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFont(TTFont("VN-Oblique", os.path.join(_FONTS_DIR, "DejaVuSans-Oblique.ttf")))
    # Gom 3 kiểu thành 1 họ font để thẻ <b>, <i> trong Paragraph hoạt động
    pdfmetrics.registerFontFamily("VN", normal="VN", bold="VN-Bold",
                                  italic="VN-Oblique", boldItalic="VN-Bold")
    _FONTS_REGISTERED = True


# ---------------------------------------------------------------------------
# Tiện ích định dạng
# ---------------------------------------------------------------------------
def _is_nan(value):
    return isinstance(value, float) and value != value


def _fmt_value(col, value, cfg):
    """Định dạng giá trị hiển thị: số tiền có dấu chấm ngăn cách hàng nghìn."""
    if value is None or _is_nan(value):
        return ""
    if col in cfg.get("money_fields", []):
        try:
            return f"{float(value):,.0f}".replace(",", ".")
        except (ValueError, TypeError):
            return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


_DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _read_triple(n, full):
    """Đọc một nhóm 3 chữ số (0..999) thành chữ tiếng Việt."""
    tram, chuc, dv = n // 100, (n // 10) % 10, n % 10
    words = []
    if full or tram:
        words += [_DIGITS[tram], "trăm"]
    if chuc == 0:
        if dv and (full or tram):
            words.append("lẻ")
    elif chuc == 1:
        words.append("mười")
    else:
        words += [_DIGITS[chuc], "mươi"]
    if dv:
        if dv == 1 and chuc > 1:
            words.append("mốt")
        elif dv == 5 and chuc > 0:
            words.append("lăm")
        elif dv == 4 and chuc > 1:
            words.append("tư")
        else:
            words.append(_DIGITS[dv])
    return words


def so_thanh_chu(number):
    """Đổi số tiền sang chữ: 1250000 -> 'Một triệu hai trăm năm mươi nghìn đồng'."""
    try:
        n = int(round(float(number)))
    except (ValueError, TypeError):
        return ""
    if n == 0:
        return "Không đồng"
    negative = n < 0
    n = abs(n)
    units = ["", "nghìn", "triệu", "tỷ", "nghìn tỷ", "triệu tỷ"]
    groups = []
    while n > 0:
        groups.append(n % 1000)
        n //= 1000
    words = []
    for i in range(len(groups) - 1, -1, -1):
        g = groups[i]
        if g == 0:
            continue
        words += _read_triple(g, full=(i != len(groups) - 1))
        if units[i]:
            words.append(units[i])
    text = " ".join(words) + " đồng"
    if negative:
        text = "âm " + text
    return text[0].upper() + text[1:]


def _doc_hash(cfg, all_values):
    """Mã xác thực ngắn (SHA-1 rút gọn) sinh từ nội dung dữ liệu của tài liệu."""
    raw = cfg["key"] + "|" + "|".join(f"{k}={all_values.get(k)}" for k in sorted(all_values))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12].upper()


# ---------------------------------------------------------------------------
# Kiểu chữ
# ---------------------------------------------------------------------------
def _styles():
    return {
        "h_section": ParagraphStyle(
            "h_section", fontName="VN-Bold", fontSize=8.5, leading=11,
            textColor=BAND, spaceAfter=6,
        ),
        "label": ParagraphStyle(
            "label", fontName="VN", fontSize=9.5, leading=13, textColor=MUTED,
        ),
        "value": ParagraphStyle(
            "value", fontName="VN-Bold", fontSize=10, leading=13, textColor=INK,
        ),
        "value_r": ParagraphStyle(
            "value_r", fontName="VN-Bold", fontSize=10, leading=13, textColor=INK, alignment=2,
        ),
        "meta_k": ParagraphStyle(
            "meta_k", fontName="VN", fontSize=7.5, leading=10, textColor=MUTED,
        ),
        "meta_v": ParagraphStyle(
            "meta_v", fontName="VN-Bold", fontSize=10.5, leading=14, textColor=INK,
        ),
        "hl_label": ParagraphStyle(
            "hl_label", fontName="VN-Bold", fontSize=9, leading=12,
            textColor=colors.HexColor("#ffd84d"),
        ),
        "hl_value": ParagraphStyle(
            "hl_value", fontName="VN-Bold", fontSize=22, leading=27, textColor=colors.white,
        ),
        "hl_words": ParagraphStyle(
            "hl_words", fontName="VN-Oblique", fontSize=8.5, leading=11,
            textColor=colors.HexColor("#cbd5e1"),
        ),
        "note": ParagraphStyle(
            "note", fontName="VN-Oblique", fontSize=8.5, leading=12, textColor=MUTED,
        ),
        "sig": ParagraphStyle(
            "sig", fontName="VN", fontSize=9.5, leading=13, alignment=1, textColor=INK,
        ),
        "cert_small": ParagraphStyle(
            "cert_small", fontName="VN", fontSize=10, leading=14, alignment=1, textColor=MUTED,
        ),
        "cert_body": ParagraphStyle(
            "cert_body", fontName="VN", fontSize=13, leading=20, alignment=1, textColor=INK,
        ),
        "cert_name": ParagraphStyle(
            "cert_name", fontName="VN-Bold", fontSize=30, leading=38, alignment=1,
            textColor=NAVY,
        ),
    }


# ---------------------------------------------------------------------------
# Flowable tự vẽ: thanh tiến độ & biểu đồ cột ngang
# ---------------------------------------------------------------------------
class ProgressBar(Flowable):
    """Thanh tiến độ % (dùng cho tỷ lệ đạt chỉ tiêu)."""

    def __init__(self, percent, width=17 * cm, label="Tỷ lệ đạt chỉ tiêu"):
        super().__init__()
        try:
            self.percent = max(0.0, float(percent))
        except (TypeError, ValueError):
            self.percent = 0.0
        self.width = width
        self.height = 1.2 * cm
        self.label = label

    def draw(self):
        c = self.canv
        p = self.percent
        color = OK if p >= 100 else (WARN if p >= 70 else BAD)
        c.setFont("VN-Bold", 8.5)
        c.setFillColor(CYAN_DK)
        c.drawString(0, self.height - 8, self.label.upper())
        c.setFont("VN-Bold", 10)
        c.setFillColor(color)
        c.drawRightString(self.width, self.height - 9, f"{p:.1f}%")
        y, h = 2, 9
        c.setFillColor(LINE)
        c.roundRect(0, y, self.width, h, 4.5, stroke=0, fill=1)
        c.setFillColor(color)
        c.roundRect(0, y, max(h, self.width * min(p, 100) / 100), h, 4.5, stroke=0, fill=1)


class ScoreBars(Flowable):
    """Biểu đồ cột ngang thể hiện điểm từng môn (thang 10)."""

    def __init__(self, items, width=17 * cm):
        super().__init__()
        self.items = items  # [(tên môn, điểm), ...]
        self.width = width
        self.row_h = 0.75 * cm
        self.height = self.row_h * len(items) + 0.2 * cm

    def draw(self):
        c = self.canv
        label_w = 3.2 * cm
        bar_w = self.width - label_w - 1.4 * cm
        for i, (name, score) in enumerate(self.items):
            y = self.height - (i + 1) * self.row_h
            c.setFont("VN", 9)
            c.setFillColor(MUTED)
            c.drawString(0, y + 4, name)
            c.setFillColor(LINE)
            c.roundRect(label_w, y + 2, bar_w, 9, 4.5, stroke=0, fill=1)
            color = OK if score >= 8 else (CYAN_DK if score >= 6.5 else (WARN if score >= 5 else BAD))
            c.setFillColor(color)
            c.roundRect(label_w, y + 2, max(9, bar_w * max(0, min(score, 10)) / 10), 9, 4.5, stroke=0, fill=1)
            c.setFont("VN-Bold", 9.5)
            c.setFillColor(INK)
            c.drawRightString(self.width, y + 3, f"{score:g}")


# ---------------------------------------------------------------------------
# Vẽ nền trang (header band, footer, QR) — dùng cho các tài liệu A4 dọc
# ---------------------------------------------------------------------------
def _qr_drawing(text, size):
    widget = qr.QrCodeWidget(text)
    x1, y1, x2, y2 = widget.getBounds()
    w, h = x2 - x1, y2 - y1
    d = Drawing(size, size, transform=[size / w, 0, 0, size / h, 0, 0])
    d.add(widget)
    return d


def _gradient_rule(c, x, y, width, height, steps=48):
    """Vạch màu chuyển từ cyan (#06b6d4) sang tím (#7c3aed)."""
    seg = width / steps
    for i in range(steps):
        t = i / (steps - 1)
        c.setFillColorRGB(0.024 + (0.486 - 0.024) * t,
                          0.714 + (0.227 - 0.714) * t,
                          0.831 + (0.929 - 0.831) * t)
        c.rect(x + i * seg, y, seg + 0.6, height, stroke=0, fill=1)


def _make_page_painter(cfg, doc_id, doc_hash, created_at):
    def paint(c, doc):
        W, H = doc.pagesize
        c.saveState()

        # ---- Header band ----
        band_h = 3.3 * cm
        c.setFillColor(BAND)
        c.rect(0, H - band_h, W, band_h, stroke=0, fill=1)
        # lưới mờ trang trí
        c.setStrokeColor(BAND_2)
        c.setLineWidth(0.5)
        step = 0.6 * cm
        x0 = W * 0.55
        x = x0
        while x < W:
            c.line(x, H - band_h, x, H)
            x += step
        y = H - band_h
        while y < H:
            c.line(x0, y, W, y)
            y += step
        c.setFillColor(ACCENT)
        c.rect(0, H - band_h - 3, W, 3, stroke=0, fill=1)

        c.setFillColor(colors.HexColor("#ffd84d"))
        c.setFont("VN-Bold", 7.5)
        c.drawString(2 * cm, H - 1.05 * cm, BRAND)
        c.setFillColor(colors.white)
        c.setFont("VN-Bold", 19)
        c.drawString(2 * cm, H - 2.0 * cm, cfg["title"])
        c.setFont("VN", 8.5)
        c.setFillColor(colors.HexColor("#dbe6ff"))
        c.drawString(2 * cm, H - 2.6 * cm, f"Loại tài liệu: {cfg['label']}  ·  Thư mục: {cfg['folder']}/")

        # badge mã tài liệu
        badge_txt = f"# {doc_id}"
        c.setFont("VN-Bold", 10)
        tw = c.stringWidth(badge_txt, "VN-Bold", 10)
        bw = tw + 0.8 * cm
        bx = W - 2 * cm - bw
        by = H - 2.15 * cm
        c.setFillColor(colors.white)
        c.roundRect(bx, by, bw, 0.75 * cm, 4, stroke=0, fill=1)
        c.setFillColor(BAND)
        c.drawString(bx + 0.4 * cm, by + 0.24 * cm, badge_txt)

        # ---- Footer ----
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        c.line(2 * cm, 2.4 * cm, W - 2 * cm, 2.4 * cm)
        c.setFont("VN", 7.5)
        c.setFillColor(MUTED)
        c.drawString(2 * cm, 1.85 * cm, f"Tài liệu được sinh tự động lúc {created_at} — không tạo thủ công.")
        c.drawString(2 * cm, 1.45 * cm, f"Mã xác thực: {doc_hash}  ·  Trang {doc.page}")
        c.setFont("VN-Bold", 7.5)
        c.setFillColor(CYAN_DK)
        c.drawString(2 * cm, 1.05 * cm, BRAND)

        qr_size = 1.7 * cm
        d = _qr_drawing(f"{cfg['key']}:{doc_id}:{doc_hash}", qr_size)
        renderPDF.draw(d, c, W - 2 * cm - qr_size, 0.6 * cm)
        c.restoreState()

    return paint


# ---------------------------------------------------------------------------
# Các khối nội dung dùng chung
# ---------------------------------------------------------------------------
def _meta_cards(items, styles, total_w=17 * cm):
    """Hàng thẻ thông tin ngắn (nhãn nhỏ phía trên, giá trị đậm phía dưới)."""
    row_k = [Paragraph(str(k).upper(), styles["meta_k"]) for k, _ in items]
    row_v = [Paragraph(str(v), styles["meta_v"]) for _, v in items]
    col_w = total_w / len(items)
    t = Table([row_k, row_v], colWidths=[col_w] * len(items))
    style = [
        ("BACKGROUND", (0, 0), (-1, -1), ZEBRA),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 9),
        ("LINEBEFORE", (0, 0), (0, -1), 2.2, BAND),
    ]
    for i in range(1, len(items)):
        style.append(("LINEBEFORE", (i, 0), (i, -1), 0.6, LINE))
    t.setStyle(TableStyle(style))
    return t


def _data_table(rows, cfg, styles, total_w=17 * cm):
    data = []
    for col, label, value in rows:
        is_num = (col in cfg.get("money_fields", []) or col in cfg.get("numeric_cols", [])
                  or value.replace(".", "").replace(",", "").isdigit())
        data.append([
            Paragraph(label, styles["label"]),
            Paragraph(value, styles["value_r"] if is_num else styles["value"]),
        ])
    t = Table(data, colWidths=[total_w * 0.5, total_w * 0.5])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, ZEBRA]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("LINEABOVE", (0, 0), (-1, 0), 1.2, NAVY),
        ("LINEBELOW", (0, -1), (-1, -1), 1.2, NAVY),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    return t


def _highlight_box(cfg, all_values, styles, total_w=17 * cm):
    field = cfg.get("highlight_field")
    label = cfg.get("highlight_label", field)
    value = _fmt_value(field, all_values.get(field), cfg)
    is_money = field in cfg.get("money_fields", [])
    rows = [
        [Paragraph(label, styles["hl_label"])],
        [Paragraph(value + (" VNĐ" if is_money else ""), styles["hl_value"])],
    ]
    if is_money:
        rows.append([Paragraph("Bằng chữ: " + so_thanh_chu(all_values.get(field)), styles["hl_words"])])
    t = Table(rows, colWidths=[total_w])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#141b4d")),
        ("LINEBEFORE", (0, 0), (0, -1), 4, ACCENT),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (-1, 0), 12),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
        ("TOPPADDING", (0, 1), (-1, -1), 1),
    ]))
    return t


def _signature_block(left_title, right_title, styles, total_w=17 * cm):
    hint = "<br/><font size=8 color='#64748b'>(Ký, ghi rõ họ tên)</font>"
    return Table(
        [[Paragraph(f"<b>{left_title}</b>{hint}", styles["sig"]),
          Paragraph(f"<b>{right_title}</b>{hint}", styles["sig"])],
         ["", ""]],
        colWidths=[total_w / 2, total_w / 2],
        rowHeights=[None, 1.5 * cm],
    )


_SIGNERS = {
    "invoice": ("Người mua hàng", "Người bán hàng"),
    "salary": ("Người lao động", "Kế toán trưởng"),
    "statement": ("Chủ tài khoản", "Giao dịch viên"),
    "score": ("Phụ huynh học sinh", "Giáo viên chủ nhiệm"),
    "sales_report": ("Nhân viên kinh doanh", "Trưởng phòng kinh doanh"),
    "registration": ("Người đăng ký", "Cán bộ tiếp nhận"),
}


# ---------------------------------------------------------------------------
# Layout 1: dạng bảng (hóa đơn, phiếu điểm, phiếu lương, sao kê, báo cáo BH)
# ---------------------------------------------------------------------------
def _build_table_style_doc(cfg, row, computed, all_values, created_at):
    styles = _styles()
    story = []

    id_col = cfg["id_col"]
    highlight_field = cfg.get("highlight_field")

    # Thẻ thông tin: mã + 2 trường mô tả đầu tiên (không phải số) + ngày tạo
    text_cols = [c for c in cfg["required_cols"]
                 if c != id_col and c not in cfg.get("numeric_cols", [])][:2]
    meta = [(cfg["field_labels"].get(id_col, id_col), all_values.get(id_col, ""))]
    meta += [(cfg["field_labels"].get(c, c), _fmt_value(c, all_values.get(c), cfg)) for c in text_cols]
    meta.append(("Ngày tạo", created_at.split(" ")[0]))
    story.append(_meta_cards(meta, styles))
    story.append(Spacer(1, 18))

    # Bảng chi tiết
    story.append(Paragraph("CHI TIẾT", styles["h_section"]))
    shown = {id_col, highlight_field, *text_cols}
    rows = []
    for col in cfg["required_cols"] + list(computed.keys()):
        if col in shown:
            continue
        shown.add(col)
        rows.append((col, cfg["field_labels"].get(col, col), _fmt_value(col, all_values.get(col), cfg)))
    story.append(_data_table(rows, cfg, styles))

    # Biểu đồ minh họa theo loại tài liệu
    if cfg["key"] == "score":
        items = []
        for col in cfg["numeric_cols"]:
            try:
                items.append((cfg["field_labels"].get(col, col).replace("Điểm ", ""),
                              float(all_values.get(col))))
            except (TypeError, ValueError):
                pass
        if items:
            story.append(Spacer(1, 16))
            story.append(Paragraph("BIỂU ĐỒ ĐIỂM", styles["h_section"]))
            story.append(ScoreBars(items))
    elif cfg["key"] == "sales_report" and "ty_le_dat_chi_tieu" in all_values:
        story.append(Spacer(1, 16))
        story.append(ProgressBar(all_values.get("ty_le_dat_chi_tieu")))

    if highlight_field and highlight_field in all_values:
        story.append(Spacer(1, 18))
        story.append(_highlight_box(cfg, all_values, styles))

    story.append(Spacer(1, 22))
    signers = _SIGNERS.get(cfg["key"])
    if signers:
        story.append(_signature_block(*signers, styles))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Tài liệu này được hệ thống sinh tự động từ dữ liệu nguồn. "
        "Vui lòng liên hệ bộ phận phụ trách nếu phát hiện sai sót.",
        styles["note"],
    ))
    return story


# ---------------------------------------------------------------------------
# Layout 2: phiếu đăng ký (dạng form có ô)
# ---------------------------------------------------------------------------
def _build_form_doc(cfg, row, computed, all_values, created_at):
    styles = _styles()
    story = []
    id_col = cfg["id_col"]

    meta = [
        (cfg["field_labels"].get(id_col, id_col), all_values.get(id_col, "")),
        (cfg.get("highlight_label", "Trạng thái").capitalize(), all_values.get(cfg.get("highlight_field"), "")),
        ("Ngày tạo", created_at.split(" ")[0]),
    ]
    story.append(_meta_cards(meta, styles))
    story.append(Spacer(1, 18))
    story.append(Paragraph("THÔNG TIN NGƯỜI ĐĂNG KÝ", styles["h_section"]))

    data = []
    for col in cfg["required_cols"]:
        if col == id_col:
            continue
        data.append([Paragraph(cfg["field_labels"].get(col, col), styles["label"]),
                     Paragraph(_fmt_value(col, all_values.get(col), cfg), styles["value"])])
    t = Table(data, colWidths=[5.5 * cm, 11.5 * cm])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (-1, -1), 1, NAVY),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, LINE),
        ("BACKGROUND", (0, 0), (0, -1), ZEBRA),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(t)
    story.append(Spacer(1, 18))

    story.append(Paragraph("CAM KẾT", styles["h_section"]))
    story.append(Paragraph(
        "Tôi xin cam đoan những thông tin trên là đúng sự thật và đồng ý tuân thủ "
        "các quy định của khóa học đã đăng ký.", styles["label"]))
    story.append(Spacer(1, 22))
    story.append(_signature_block(*_SIGNERS["registration"], styles))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Phiếu đăng ký được ghi nhận tự động bởi hệ thống. "
        "Bộ phận tiếp nhận sẽ liên hệ xác nhận trong thời gian sớm nhất.",
        styles["note"],
    ))
    return story


# ---------------------------------------------------------------------------
# Layout 3: giấy chứng nhận (A4 ngang, nền vẽ trực tiếp lên canvas)
# ---------------------------------------------------------------------------
def _make_certificate_painter(cfg, all_values, doc_hash, created_at):
    def paint(c, doc):
        W, H = doc.pagesize
        c.saveState()
        c.setFillColor(colors.HexColor("#fbfcfe"))
        c.rect(0, 0, W, H, stroke=0, fill=1)
        # viền ngoài đậm + viền trong mảnh
        c.setStrokeColor(NAVY)
        c.setLineWidth(6)
        c.rect(0.8 * cm, 0.8 * cm, W - 1.6 * cm, H - 1.6 * cm)
        c.setStrokeColor(GOLD)
        c.setLineWidth(1)
        c.rect(1.25 * cm, 1.25 * cm, W - 2.5 * cm, H - 2.5 * cm)
        # góc trang trí cyan
        c.setStrokeColor(CYAN)
        c.setLineWidth(3)
        L = 2.2 * cm
        for (x, y, dx, dy) in [(1.25 * cm, 1.25 * cm, 1, 1), (W - 1.25 * cm, 1.25 * cm, -1, 1),
                               (1.25 * cm, H - 1.25 * cm, 1, -1), (W - 1.25 * cm, H - 1.25 * cm, -1, -1)]:
            c.line(x, y, x + dx * L, y)
            c.line(x, y, x, y + dy * L)
        _gradient_rule(c, W / 2 - 4 * cm, H - 1.25 * cm - 2, 8 * cm, 4)

        # con dấu (vector)
        sx, sy, r = W - 6.0 * cm, 3.8 * cm, 1.55 * cm
        c.setStrokeColor(colors.HexColor("#c2410c"))
        c.setFillColor(colors.HexColor("#c2410c"))
        c.setLineWidth(2)
        c.circle(sx, sy, r)
        c.setLineWidth(0.8)
        c.circle(sx, sy, r - 0.22 * cm)
        c.setFont("VN-Bold", 5.6)
        c.drawCentredString(sx, sy + 0.55 * cm, "TRUNG TÂM ĐÀO TẠO")
        c.setFont("VN-Bold", 11)
        c.drawCentredString(sx, sy - 0.12 * cm, "ĐÃ CẤP")
        c.setFont("VN", 6.5)
        c.drawCentredString(sx, sy - 0.65 * cm, doc_hash[:8])

        # QR xác thực + thông tin số hiệu
        qr_size = 2.0 * cm
        d = _qr_drawing(f"{cfg['key']}:{all_values.get(cfg['id_col'])}:{doc_hash}", qr_size)
        renderPDF.draw(d, c, 2.1 * cm, 1.9 * cm)
        c.setFont("VN", 7)
        c.setFillColor(MUTED)
        c.drawString(4.3 * cm, 3.4 * cm, f"Số hiệu: {all_values.get(cfg['id_col'], '')}")
        c.drawString(4.3 * cm, 3.0 * cm, f"Mã xác thực: {doc_hash}")
        c.drawString(4.3 * cm, 2.6 * cm, f"Sinh tự động: {created_at}")
        c.restoreState()

    return paint


def _build_certificate_doc(cfg, row, computed, all_values, created_at):
    styles = _styles()
    story = [Spacer(1, 0.2 * cm)]
    story.append(Paragraph("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", styles["cert_small"]))
    story.append(Paragraph("<b>Độc lập - Tự do - Hạnh phúc</b>", styles["cert_small"]))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph(
        f"<font name='VN-Bold' size=34 color='#0b1220'>{cfg['title']}</font>",
        ParagraphStyle("ct", alignment=1, leading=42)))
    story.append(Paragraph(
        "<font name='VN-Bold' size=9 color='#0e7490'>C E R T I F I C A T E &nbsp; O F &nbsp; C O M P L E T I O N</font>",
        ParagraphStyle("ct2", alignment=1, leading=14)))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("Trân trọng chứng nhận Ông/Bà", styles["cert_body"]))
    story.append(Spacer(1, 0.15 * cm))
    story.append(Paragraph(all_values.get("ho_ten", ""), styles["cert_name"]))
    story.append(Paragraph(f"Ngày sinh: {all_values.get('ngay_sinh', '')}", styles["cert_small"]))
    story.append(Spacer(1, 0.35 * cm))
    story.append(Paragraph(
        f"Đã hoàn thành chương trình <b>{all_values.get('khoa_hoc', '')}</b>",
        styles["cert_body"]))
    story.append(Paragraph(
        f"Xếp loại: <font color='#0e7490'><b>{all_values.get('ket_qua', '')}</b></font>",
        styles["cert_body"]))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Table(
        [["", Paragraph(f"Cấp ngày {all_values.get('ngay_cap', '')}<br/><b>GIÁM ĐỐC TRUNG TÂM</b>",
                        styles["sig"])]],
        colWidths=[15 * cm, 9 * cm],
    ))
    return story


# ---------------------------------------------------------------------------
# Hàm chính
# ---------------------------------------------------------------------------
def generate_pdf(cfg: dict, row: dict, computed: dict, output_path: str) -> None:
    """
    Sinh 1 file PDF cho một đối tượng dữ liệu.

    Args:
        cfg: cấu hình loại tài liệu (từ config.py)
        row: dict dữ liệu gốc của dòng (đã ép kiểu số nếu cần)
        computed: dict các giá trị đã tính toán thêm (từ calculators.py)
        output_path: đường dẫn file .pdf đích

    Raises:
        Exception: bất kỳ lỗi nào trong quá trình dựng PDF (để caller log lại)
    """
    _register_fonts()

    all_values = dict(row)
    all_values.update(computed)
    created_at = datetime.now().strftime("%d/%m/%Y %H:%M")
    doc_hash = _doc_hash(cfg, all_values)
    doc_id = str(all_values.get(cfg["id_col"], ""))

    style = cfg.get("style", "table")

    if style == "certificate":
        doc = SimpleDocTemplate(
            output_path, pagesize=landscape(A4),
            topMargin=2.0 * cm, bottomMargin=1.8 * cm,
            leftMargin=2.4 * cm, rightMargin=2.4 * cm,
            title=f"{cfg['title']} - {doc_id}", author=BRAND,
        )
        story = _build_certificate_doc(cfg, row, computed, all_values, created_at)
        painter = _make_certificate_painter(cfg, all_values, doc_hash, created_at)
    else:
        doc = SimpleDocTemplate(
            output_path, pagesize=A4,
            topMargin=4.2 * cm, bottomMargin=2.9 * cm,
            leftMargin=2 * cm, rightMargin=2 * cm,
            title=f"{cfg['title']} - {doc_id}", author=BRAND,
        )
        if style == "form":
            story = _build_form_doc(cfg, row, computed, all_values, created_at)
        else:
            story = _build_table_style_doc(cfg, row, computed, all_values, created_at)
        painter = _make_page_painter(cfg, doc_id, doc_hash, created_at)

    doc.build(story, onFirstPage=painter, onLaterPages=painter)

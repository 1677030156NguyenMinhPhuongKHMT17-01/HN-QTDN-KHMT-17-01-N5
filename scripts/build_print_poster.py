from pathlib import Path
import textwrap

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(r"C:\Users\Long\OneDrive\Documents\Odoo\HN-QTDN-17-01-N1-upload")
IMG = ROOT / "image"
OUT_PNG = IMG / "Poster_QLKH_QLCV_A3_Print.png"
OUT_PDF = IMG / "Poster_QLKH_QLCV_A3_Print.pdf"
OUT_PNG_V2 = IMG / "Poster_QLKH_QLCV_A3_Print_v2.png"
OUT_PDF_V2 = IMG / "Poster_QLKH_QLCV_A3_Print_v2.pdf"

QR_PLATFORM = Path(r"D:\Games\tooltk\HN-QTDN-17-01-N1_QR.png")
QR_FIT = Path(r"D:\Games\tooltk\FIT-DNU.png")

W, H = 3508, 4961  # A3 portrait at 300 DPI
M = 90
BLUE = (22, 63, 158)
BLUE_DARK = (17, 48, 130)
ORANGE = (232, 126, 37)
INK = (35, 45, 60)
MUTED = (85, 95, 110)
LINE = (34, 52, 88)
BG = (255, 255, 255)
SOFT = (244, 247, 252)


def font(name="arial.ttf", size=42):
    candidates = [
        Path(r"C:\Windows\Fonts") / name,
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\tahoma.ttf"),
    ]
    for p in candidates:
        if p.exists():
            return ImageFont.truetype(str(p), size=size)
    return ImageFont.load_default()


F = {
    "uni": font("arialbd.ttf", 56),
    "uni2": font("arialbd.ttf", 44),
    "title": font("arialbd.ttf", 52),
    "subtitle": font("arial.ttf", 32),
    "section": font("arialbd.ttf", 40),
    "h": font("arialbd.ttf", 34),
    "body": font("arial.ttf", 30),
    "bodyb": font("arialbd.ttf", 30),
    "small": font("arial.ttf", 24),
    "smallb": font("arialbd.ttf", 24),
    "tiny": font("arial.ttf", 20),
    "chip": font("arialbd.ttf", 25),
}


def text_size(draw, text, fnt):
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def draw_center(draw, xywh, text, fnt, fill=INK, spacing=8):
    x, y, w, h = xywh
    lines = text.split("\n")
    line_heights = [text_size(draw, line, fnt)[1] for line in lines]
    total_h = sum(line_heights) + spacing * (len(lines) - 1)
    yy = y + (h - total_h) / 2
    for i, line in enumerate(lines):
        tw, th = text_size(draw, line, fnt)
        draw.text((x + (w - tw) / 2, yy), line, font=fnt, fill=fill)
        yy += th + spacing


def wrap_text(draw, text, fnt, max_w):
    lines = []
    for raw in text.split("\n"):
        if not raw.strip():
            lines.append("")
            continue
        words = raw.split()
        cur = ""
        for word in words:
            test = word if not cur else cur + " " + word
            if text_size(draw, test, fnt)[0] <= max_w:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    return lines


def draw_wrapped(draw, xy, text, fnt, fill=INK, max_w=600, line_gap=8):
    x, y = xy
    yy = y
    for line in wrap_text(draw, text, fnt, max_w):
        if line:
            draw.text((x, yy), line, font=fnt, fill=fill)
        yy += text_size(draw, "Ag", fnt)[1] + line_gap
    return yy


def section(draw, x, y, w, h, title):
    draw.rectangle([x, y, x + w, y + h], fill=BG, outline=LINE, width=4)
    head_h = 74
    draw.rectangle([x, y, x + w, y + head_h], fill=BLUE, outline=BLUE_DARK, width=2)
    draw_center(draw, (x, y + 5, w, head_h - 8), title, F["section"], fill=(255, 255, 255))
    return (x + 28, y + head_h + 22, w - 56, h - head_h - 42)


def contain_image(path, box, bg=(255, 255, 255), border=True):
    x, y, w, h = box
    img = Image.open(path).convert("RGB")
    img.thumbnail((int(w), int(h)), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (int(w), int(h)), bg)
    canvas.paste(img, ((int(w) - img.width) // 2, (int(h) - img.height) // 2))
    if border:
        dd = ImageDraw.Draw(canvas)
        dd.rectangle([0, 0, int(w) - 1, int(h) - 1], outline=(205, 210, 220), width=2)
    return canvas


def paste_contain(base, path, box, border=True):
    x, y, w, h = [int(v) for v in box]
    base.paste(contain_image(path, (x, y, w, h), border=border), (x, y))


def paste_cover(base, path, box):
    x, y, w, h = [int(v) for v in box]
    img = Image.open(path).convert("RGB")
    scale = max(w / img.width, h / img.height)
    resized = img.resize((int(img.width * scale), int(img.height * scale)), Image.Resampling.LANCZOS)
    crop_x = (resized.width - w) // 2
    crop_y = (resized.height - h) // 2
    base.paste(resized.crop((crop_x, crop_y, crop_x + w, crop_y + h)), (x, y))


def paste_fit_width_crop(base, path, box, y_focus=0.0, border=True):
    """Resize to full box width, crop vertically. y_focus 0=top, .5=center, 1=bottom."""
    x, y, w, h = [int(v) for v in box]
    img = Image.open(path).convert("RGB")
    scale = w / img.width
    resized = img.resize((w, int(img.height * scale)), Image.Resampling.LANCZOS)
    if resized.height <= h:
        canvas = Image.new("RGB", (w, h), (255, 255, 255))
        canvas.paste(resized, (0, (h - resized.height) // 2))
    else:
        crop_y = int((resized.height - h) * y_focus)
        canvas = resized.crop((0, crop_y, w, crop_y + h))
    if border:
        dd = ImageDraw.Draw(canvas)
        dd.rectangle([0, 0, w - 1, h - 1], outline=(180, 190, 205), width=3)
    base.paste(canvas, (x, y))


def qr_block(base, draw, path, x, y, label):
    size = 245
    paste_contain(base, path, (x, y, size, size), border=False)
    draw_center(draw, (x - 30, y + size + 8, size + 60, 62), label, F["smallb"], fill=INK, spacing=0)


def chip(draw, x, y, text, color):
    pad_x = 18
    tw, th = text_size(draw, text, F["chip"])
    draw.rounded_rectangle([x, y, x + tw + pad_x * 2, y + 48], radius=8, fill=color)
    draw.text((x + pad_x, y + 10), text, font=F["chip"], fill=(255, 255, 255))
    return x + tw + pad_x * 2 + 12


def arrow(draw, x1, y1, x2, y2, color=BLUE, width=5):
    draw.line([x1, y1, x2, y2], fill=color, width=width)
    if abs(x2 - x1) >= abs(y2 - y1):
        sign = 1 if x2 >= x1 else -1
        draw.polygon([(x2, y2), (x2 - sign * 18, y2 - 12), (x2 - sign * 18, y2 + 12)], fill=color)
    else:
        sign = 1 if y2 >= y1 else -1
        draw.polygon([(x2, y2), (x2 - 12, y2 - sign * 18), (x2 + 12, y2 - sign * 18)], fill=color)


def arch_box(draw, x, y, w, h, title, body, fill, outline):
    draw.rounded_rectangle([x, y, x + w, y + h], radius=14, fill=fill, outline=outline, width=3)
    draw_center(draw, (x + 10, y + 10, w - 20, 40), title, F["smallb"], fill=outline)
    draw_center(draw, (x + 14, y + 56, w - 28, h - 66), body, F["tiny"], fill=INK, spacing=4)


def draw_architecture(draw, x, y, w, h):
    draw_center(draw, (x, y, w, 42), "Luồng nghiệp vụ liên thông QLNS → QLKH → QLCV", F["smallb"], fill=BLUE_DARK)
    top = y + 58
    box_h = 132
    b_w = (w - 70) // 3
    arch_box(draw, x, top, b_w, box_h, "QLNS", "Nhân viên\nChức vụ\nTài khoản Odoo", (232, 244, 255), BLUE)
    arch_box(draw, x + b_w + 35, top, b_w, box_h, "QLKH", "Khách hàng\nCơ hội\nAI nhu cầu", (238, 235, 255), (98, 78, 170))
    arch_box(draw, x + 2 * (b_w + 35), top, b_w, box_h, "QLCV", "Task\nDự án\nSLA", (230, 247, 236), (54, 139, 78))
    arrow(draw, x + b_w, top + box_h // 2, x + b_w + 35, top + box_h // 2)
    arrow(draw, x + 2 * b_w + 35, top + box_h // 2, x + 2 * b_w + 70, top + box_h // 2)

    mid = top + box_h + 70
    arch_box(draw, x + 45, mid, b_w + 80, 120, "Nhân viên tư vấn", "Ghi nhận nhu cầu\nGửi phương án", (255, 248, 230), ORANGE)
    arch_box(draw, x + w - b_w - 125, mid, b_w + 80, 120, "Trưởng phòng", "Nhận task duyệt\nPhê duyệt/Từ chối", (255, 236, 238), (190, 60, 80))
    arrow(draw, x + 45 + b_w + 80, mid + 60, x + w - b_w - 125, mid + 60, ORANGE)

    bot = mid + 175
    arch_box(draw, x + 20, bot, w - 40, 118, "PostgreSQL + Audit Log + Chatter", "Lưu dữ liệu model, trao đổi nội bộ, lịch sử thao tác và bằng chứng kiểm thử thật", (245, 247, 252), (70, 85, 120))
    arrow(draw, x + w // 2, top + box_h, x + w // 2, bot, BLUE)


def main():
    poster = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(poster)

    # Border
    d.rectangle([M - 26, M - 26, W - M + 26, H - M + 26], outline=(225, 225, 225), width=6)
    d.rectangle([M - 8, M - 8, W - M + 8, H - M + 8], outline=(230, 230, 230), width=2)

    # Header
    header_y = M
    d.rectangle([M, header_y, W - M, header_y + 400], fill=BLUE)
    # simple line art bands inspired by the school template
    for side in [0, 1]:
        sx = M + 135 if side == 0 else W - M - 870
        d.line([sx, header_y + 305, sx + 700, header_y + 305], fill=(234, 138, 72), width=4)
        d.rectangle([sx + 70, header_y + 85, sx + 560, header_y + 305], outline=(234, 138, 72), width=3)
        for i in range(5):
            d.line([sx + 95 + i * 85, header_y + 92, sx + 95 + i * 85, header_y + 305], fill=(234, 138, 72), width=2)
        d.text((sx + 155, header_y + 245), "DAI NAM UNIVERSITY", font=F["smallb"], fill=(244, 151, 70))
    draw_center(d, (M, header_y + 42, W - 2 * M, 125), "TRƯỜNG ĐẠI HỌC ĐẠI NAM\nKHOA CÔNG NGHỆ THÔNG TIN", F["uni2"], fill=(255, 255, 255), spacing=5)
    d.ellipse([W / 2 - 58, header_y + 178, W / 2 + 58, header_y + 294], outline=(244, 151, 70), width=5)
    d.text((W / 2 - 34, header_y + 218), "DNU", font=F["smallb"], fill=(244, 151, 70))

    # Title strip
    title_y = header_y + 420
    qr_block(poster, d, QR_PLATFORM, M + 70, title_y + 30, "GitHub\nPlatform")
    qr_block(poster, d, QR_FIT, W - M - 315, title_y + 30, "GitHub\nFIT-DNU")
    draw_center(
        d,
        (M + 390, title_y + 10, W - 2 * M - 780, 105),
        "ERP: HỆ THỐNG QLKH - QLCV CHO PHÒNG TƯ VẤN GIẢI PHÁP IT",
        F["title"],
        fill=ORANGE,
    )
    draw_center(d, (M + 390, title_y + 115, W - 2 * M - 780, 54), "Nhóm HN-QTDN-17-01-N1", F["subtitle"], fill=INK)
    draw_center(d, (M + 1040, title_y + 180, W - 2 * M - 2080, 92), "IoT Lab  |  FIT-DNU  |  DaiNam University", F["smallb"], fill=BLUE)

    main_top = title_y + 375
    main_h = H - main_top - M - 75
    gap = 22
    left_w = 1940
    right_w = W - 2 * M - gap - left_w
    left_x = M
    right_x = M + left_w + gap

    # Intro
    intro_box = section(d, left_x, main_top, left_w, 520, "Giới thiệu")
    ix, iy, iw, ih = intro_box
    intro = (
        "Hệ thống xây dựng cho phòng tư vấn bán thiết bị và giải pháp IT. Ba module liên kết với nhau: "
        "QLNS quản lý nhân sự; QLKH quản lý khách hàng, cơ hội, nhu cầu và phê duyệt; QLCV quản lý công việc, dự án, SLA và nhật ký thao tác."
    )
    y = draw_wrapped(d, (ix, iy), intro, F["body"], max_w=iw, line_gap=9)
    bullets = [
        "QLKH: pipeline cơ hội, AI phân tích nhu cầu, lịch sử tư vấn, phê duyệt phương án.",
        "QLCV: tự sinh công việc từ cơ hội, phân công Sales/Presales/Trưởng phòng, theo dõi SLA.",
        "QLNS: ánh xạ tài khoản Odoo với nhân viên, chức vụ và đơn vị để giao việc đúng người.",
        "AI nội bộ: hỏi nhanh dữ liệu doanh thu, công việc quá hạn, hiệu quả nhân viên và hồ sơ cần xử lý.",
    ]
    y += 8
    for b in bullets:
        d.text((ix + 8, y + 3), "•", font=F["bodyb"], fill=BLUE)
        y = draw_wrapped(d, (ix + 40, y), b, F["body"], max_w=iw - 48, line_gap=7)
        y += 4

    # App UI section
    app_y = main_top + 520 + gap
    app_h = main_h - 520 - gap
    ax, ay, aw, ah = section(d, left_x, app_y, left_w, app_h, "Giao diện ứng dụng")
    # Primary screenshots: fit full width then crop vertically so text remains large when printed.
    paste_fit_width_crop(poster, IMG / "qlkh.png", (ax, ay, aw, 560), y_focus=0.05)
    d.text((ax, ay + 572), "QLKH - Chi tiết cơ hội, doanh thu, nhân viên phụ trách và tab tư vấn IT", font=F["smallb"], fill=INK)
    paste_fit_width_crop(poster, IMG / "qlkh_ai_task.png", (ax, ay + 625, aw, 560), y_focus=0.72)
    d.text((ax, ay + 1198), "QLKH - AI/API, JSON phân tích và công việc liên kết sang QLCV", font=F["smallb"], fill=INK)
    paste_fit_width_crop(poster, IMG / "qlcv.png", (ax, ay + 1250, aw, 590), y_focus=0.0)
    d.text((ax, ay + 1852), "QLCV - Danh sách task IT, trạng thái nghiệp vụ, SLA và người phụ trách", font=F["smallb"], fill=INK)
    # Two bottom small shots
    half = (aw - 18) // 2
    paste_fit_width_crop(poster, IMG / "evidence_real" / "evidence_muc3_ai_chat_hoi_nhanh_du_lieu_noi_bo.png", (ax, ay + 1905, half, 335), y_focus=0.0)
    paste_fit_width_crop(poster, IMG / "evidence_real" / "evidence_muc3_nhat_ky_thao_tac_audit.png", (ax + half + 18, ay + 1905, half, 335), y_focus=0.0)
    d.text((ax, ay + 2252), "AI hỏi nhanh và nhật ký thao tác: bằng chứng hệ thống vận hành từ dữ liệu thật", font=F["smallb"], fill=INK)
    # Operational workflow proof
    wf_y = ay + 2310
    d.rounded_rectangle([ax, wf_y, ax + aw, wf_y + 470], radius=10, fill=SOFT, outline=(205, 215, 230), width=2)
    d.text((ax + 26, wf_y + 24), "Kiểm thử 2 tài khoản nhân viên - trưởng phòng", font=F["h"], fill=BLUE_DARK)
    steps = [
        ("1", "Nhân viên tư vấn", "Ghi nhận nhu cầu,\ngửi phương án"),
        ("2", "Trưởng phòng", "Nhận activity/task,\nduyệt hoặc từ chối"),
        ("3", "QLCV", "Tự cập nhật task,\nSLA và trạng thái"),
        ("4", "Nhật ký", "Lưu lịch sử thao tác\nvà bằng chứng xử lý"),
    ]
    sx = ax + 34
    box_w = (aw - 68 - 90) // 4
    for i, (num, head, body) in enumerate(steps):
        bx = sx + i * (box_w + 30)
        by = wf_y + 100
        d.rounded_rectangle([bx, by, bx + box_w, by + 205], radius=12, fill=(255, 255, 255), outline=BLUE, width=3)
        d.ellipse([bx + 18, by + 18, bx + 68, by + 68], fill=ORANGE)
        draw_center(d, (bx + 18, by + 15, 50, 50), num, F["smallb"], fill=(255, 255, 255))
        draw_center(d, (bx + 12, by + 78, box_w - 24, 45), head, F["smallb"], fill=INK)
        draw_center(d, (bx + 12, by + 126, box_w - 24, 80), body, F["tiny"], fill=MUTED, spacing=4)
        if i < len(steps) - 1:
            x1 = bx + box_w + 5
            y1 = by + 112
            d.line([x1, y1, x1 + 21, y1], fill=BLUE, width=5)
            d.polygon([(x1 + 21, y1), (x1 + 6, y1 - 12), (x1 + 6, y1 + 12)], fill=BLUE)
    proof = [
        "Tài khoản test: demo.sales3.it@itsolution.local / demo.manager@itsolution.local",
        "Hồ sơ dùng test: Demo - Server và NAS backup cho Logistics Minh Long",
        "Minh chứng: nhân viên gửi ghi chú, trưởng phòng duyệt, task QLCV đổi trạng thái và log được ghi lại.",
    ]
    py = wf_y + 325
    for line in proof:
        d.text((ax + 36, py + 2), "•", font=F["small"], fill=BLUE)
        py = draw_wrapped(d, (ax + 68, py), line, F["small"], max_w=aw - 100, line_gap=4)
        py += 2

    # Right column
    r_y = main_top
    arch_h = 930
    tx, ty, tw, th = section(d, right_x, r_y, right_w, arch_h, "Kiến trúc hệ thống")
    draw_architecture(d, tx, ty, tw, 650)
    y = ty + 675
    arch_lines = [
        "Luồng chính: nhân viên tư vấn ghi nhu cầu → trưởng phòng duyệt → QLCV sinh task/SLA.",
        "Mọi thay đổi đều lưu chatter và it.operation.log để kiểm chứng.",
    ]
    for line in arch_lines:
        d.text((tx + 6, y), "•", font=F["small"], fill=BLUE)
        y = draw_wrapped(d, (tx + 34, y), line, F["small"], max_w=tw - 40, line_gap=5)
        y += 3

    tech_y = r_y + arch_h + gap
    tech_h = 655
    tx, ty, tw, th = section(d, right_x, tech_y, right_w, tech_h, "Công nghệ sử dụng")
    draw_center(d, (tx, ty + 8, tw, 54), "Hệ điều hành", F["h"], fill=MUTED)
    x = tx + 330
    chip(d, x, ty + 72, "UBUNTU", (235, 95, 45))
    draw_center(d, (tx, ty + 150, tw, 54), "Công nghệ chính", F["h"], fill=MUTED)
    x = tx + 140
    x = chip(d, x, ty + 218, "ODOO 15", (123, 69, 113))
    x = chip(d, x, ty + 218, "PYTHON", (52, 129, 186))
    x = chip(d, x, ty + 218, "JAVASCRIPT", (232, 184, 42))
    chip(d, x, ty + 218, "XML", (242, 117, 50))
    draw_center(d, (tx, ty + 315, tw, 54), "Cơ sở dữ liệu", F["h"], fill=MUTED)
    chip(d, tx + 370, ty + 390, "POSTGRESQL", (45, 105, 160))
    draw_center(d, (tx, ty + 475, tw, 62), "Docker Compose | Odoo Mail/Activity | Chatter | Cron SLA", F["smallb"], fill=INK)

    platform_y = tech_y + tech_h + gap
    platform_h = 675
    tx, ty, tw, th = section(d, right_x, platform_y, right_w, platform_h, "Platform")
    qr_block(poster, d, QR_PLATFORM, tx + 155, ty + 35, "GitHub\nPlatform")
    qr_block(poster, d, QR_FIT, tx + tw - 400, ty + 35, "GitHub\nFIT-DNU")
    draw_wrapped(d, (tx + 40, ty + 360), "Mã nguồn kế thừa nền Odoo/FIT-DNU và phần phát triển riêng của nhóm được quản lý trên GitHub.", F["small"], max_w=tw - 80, line_gap=6)

    future_y = platform_y + platform_h + gap
    future_h = H - M - 75 - future_y
    tx, ty, tw, th = section(d, right_x, future_y, right_w, future_h, "Hướng phát triển")
    future = [
        "Hoàn thiện kiểm thử đa tài khoản: nhân viên tư vấn, presales, trưởng phòng.",
        "Mở rộng báo cáo KPI: tỷ lệ chuyển đổi, doanh thu kỳ vọng, SLA theo nhân viên.",
        "Tích hợp API AI thật, Google Calendar và thông báo Telegram/Zalo.",
        "Bổ sung phân quyền chi tiết, audit log và tài liệu hướng dẫn vận hành.",
    ]
    y = ty + 8
    for item in future:
        d.text((tx + 10, y + 2), "•", font=F["body"], fill=BLUE)
        y = draw_wrapped(d, (tx + 46, y), item, F["body"], max_w=tw - 60, line_gap=7)
        y += 8
    y += 18
    d.rounded_rectangle([tx, y, tx + tw, y + 430], radius=10, fill=SOFT, outline=(205, 215, 230), width=2)
    d.text((tx + 24, y + 22), "Kết quả kiểm chứng model", font=F["h"], fill=BLUE_DARK)
    stats = [
        ("QLNS", "7 nhân viên"),
        ("QLKH", "6 cơ hội tư vấn IT"),
        ("QLCV", "22 công việc IT"),
        ("SLA", "17 đúng hạn - 2 quá hạn"),
        ("AI", "5 hồ sơ đã xử lý"),
        ("Audit", "1.389 nhật ký thao tác"),
    ]
    st_y = y + 90
    col_w = (tw - 60) // 2
    for i, (label, value) in enumerate(stats):
        cx = tx + 24 + (i % 2) * (col_w + 16)
        cy = st_y + (i // 2) * 92
        d.rounded_rectangle([cx, cy, cx + col_w, cy + 68], radius=8, fill=(255, 255, 255), outline=(220, 225, 235), width=2)
        d.text((cx + 16, cy + 10), label, font=F["smallb"], fill=BLUE)
        d.text((cx + 135, cy + 10), value, font=F["small"], fill=INK)

    # Footer
    d.text((right_x, H - M - 55), "©AIoTLab, Faculty of Information Technology, DaiNam University", font=F["small"], fill=INK)

    poster.save(OUT_PNG, dpi=(300, 300), quality=95)
    poster.save(OUT_PDF, "PDF", resolution=300.0)
    poster.save(OUT_PNG_V2, dpi=(300, 300), quality=95)
    poster.save(OUT_PDF_V2, "PDF", resolution=300.0)
    print(OUT_PNG)
    print(OUT_PDF)
    print(OUT_PNG_V2)
    print(OUT_PDF_V2)


if __name__ == "__main__":
    main()

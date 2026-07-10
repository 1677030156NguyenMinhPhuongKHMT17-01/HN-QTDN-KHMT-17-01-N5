from pathlib import Path
from math import cos, sin, radians

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(r"C:\Users\Long\OneDrive\Documents\Odoo\HN-QTDN-17-01-N1-upload")
IMG = ROOT / "image"
EVID = IMG / "evidence_real"
QR_PLATFORM = Path(r"D:\Games\tooltk\HN-QTDN-17-01-N1_QR.png")
QR_FIT = Path(r"D:\Games\tooltk\FIT-DNU.png")

OUT_PNG = IMG / "Poster_QLKH_QLCV_A3_Print_v3.png"
OUT_PDF = IMG / "Poster_QLKH_QLCV_A3_Print_v3.pdf"

W, H = 3508, 4961
M = 88
BLUE = (22, 63, 158)
BLUE2 = (29, 78, 181)
ORANGE = (232, 126, 37)
INK = (33, 43, 58)
MUTED = (82, 92, 108)
LINE = (22, 38, 74)
SOFT = (244, 247, 252)


def font(name, size):
    for p in [Path(r"C:\Windows\Fonts") / name, Path(r"C:\Windows\Fonts\arial.ttf")]:
        if p.exists():
            return ImageFont.truetype(str(p), size=size)
    return ImageFont.load_default()


F = {
    "uni": font("arialbd.ttf", 50),
    "title": font("arialbd.ttf", 49),
    "subtitle": font("arial.ttf", 30),
    "sec": font("arialbd.ttf", 39),
    "h": font("arialbd.ttf", 31),
    "body": font("arial.ttf", 29),
    "bodyb": font("arialbd.ttf", 29),
    "small": font("arial.ttf", 23),
    "smallb": font("arialbd.ttf", 23),
    "tiny": font("arial.ttf", 19),
    "tinyb": font("arialbd.ttf", 19),
}


def size(d, text, f):
    b = d.textbbox((0, 0), text, font=f)
    return b[2] - b[0], b[3] - b[1]


def center(d, box, text, f, fill=INK, gap=6):
    x, y, w, h = box
    lines = text.split("\n")
    hs = [size(d, line, f)[1] for line in lines]
    yy = y + (h - sum(hs) - gap * (len(lines) - 1)) / 2
    for i, line in enumerate(lines):
        tw, th = size(d, line, f)
        d.text((x + (w - tw) / 2, yy), line, font=f, fill=fill)
        yy += th + gap


def wrap(d, text, f, width):
    out = []
    for raw in text.split("\n"):
        words = raw.split()
        cur = ""
        for word in words:
            test = word if not cur else cur + " " + word
            if size(d, test, f)[0] <= width:
                cur = test
            else:
                if cur:
                    out.append(cur)
                cur = word
        if cur:
            out.append(cur)
    return out


def text(d, x, y, value, f, width, fill=INK, gap=6):
    yy = y
    for line in wrap(d, value, f, width):
        d.text((x, yy), line, font=f, fill=fill)
        yy += size(d, "Ag", f)[1] + gap
    return yy


def section(d, x, y, w, h, title):
    d.rectangle([x, y, x + w, y + h], fill=(255, 255, 255), outline=LINE, width=4)
    d.rectangle([x, y, x + w, y + 68], fill=BLUE, outline=BLUE, width=2)
    center(d, (x, y + 2, w, 64), title, F["sec"], fill=(255, 255, 255))
    return x + 26, y + 88, w - 52, h - 104


def paste_crop_width(base, path, box, focus=0.0):
    x, y, w, h = [int(v) for v in box]
    im = Image.open(path).convert("RGB")
    scale = w / im.width
    im = im.resize((w, int(im.height * scale)), Image.Resampling.LANCZOS)
    if im.height > h:
        top = int((im.height - h) * focus)
        im = im.crop((0, top, w, top + h))
    else:
        canvas = Image.new("RGB", (w, h), "white")
        canvas.paste(im, (0, (h - im.height) // 2))
        im = canvas
    dd = ImageDraw.Draw(im)
    dd.rectangle([0, 0, w - 1, h - 1], outline=(180, 190, 205), width=3)
    base.paste(im, (x, y))


def paste_contain(base, path, box, border=False):
    x, y, w, h = [int(v) for v in box]
    im = Image.open(path).convert("RGB")
    im.thumbnail((w, h), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (w, h), "white")
    canvas.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    if border:
        dd = ImageDraw.Draw(canvas)
        dd.rectangle([0, 0, w - 1, h - 1], outline=(180, 190, 205), width=3)
    base.paste(canvas, (x, y))


def qr(base, d, path, x, y, label):
    paste_contain(base, path, (x, y, 230, 230), False)
    center(d, (x - 40, y + 232, 310, 48), label, F["smallb"], fill=INK, gap=0)


def pill(d, x, y, label, color):
    tw, _ = size(d, label, F["smallb"])
    d.rounded_rectangle([x, y, x + tw + 34, y + 42], radius=8, fill=color)
    d.text((x + 17, y + 9), label, font=F["smallb"], fill="white")
    return x + tw + 46


def arrow(d, x1, y1, x2, y2, color=BLUE2):
    d.line([x1, y1, x2, y2], fill=color, width=5)
    d.polygon([(x2, y2), (x2 - 18, y2 - 12), (x2 - 18, y2 + 12)], fill=color)


def arch_node(d, box, title, body, fill, outline):
    x, y, w, h = box
    d.rounded_rectangle([x, y, x + w, y + h], radius=14, fill=fill, outline=outline, width=3)
    center(d, (x + 8, y + 8, w - 16, 35), title, F["smallb"], fill=outline)
    center(d, (x + 12, y + 48, w - 24, h - 55), body, F["tiny"], fill=INK, gap=2)


def draw_architecture(d, x, y, w, h):
    center(d, (x, y, w, 42), "Kiến trúc nghiệp vụ tích hợp", F["h"], fill=BLUE)
    y += 58
    client = (x + 20, y, 230, 120)
    server = (x + 350, y, 430, 275)
    db = (x + 455, y + 330, 220, 92)
    ai = (x + 40, y + 210, 250, 105)
    notify = (x + 835, y + 210, 255, 105)
    arch_node(d, client, "Odoo Client", "Trình duyệt\nNhân viên/Sếp", (232, 244, 255), BLUE2)
    arch_node(d, server, "Odoo 15 Server", "QLNS\nQLKH\nQLCV\nAI Chat\nAudit Log", (235, 239, 255), (92, 76, 176))
    arch_node(d, db, "PostgreSQL", "Dữ liệu ERP", (234, 246, 237), (46, 135, 75))
    arch_node(d, ai, "AI/API", "Phân tích nhu cầu\nHỏi nhanh dữ liệu", (255, 248, 230), ORANGE)
    arch_node(d, notify, "Mail/Activity", "Giao việc\nTrao đổi\nNhắc hạn", (255, 237, 240), (190, 65, 82))
    arrow(d, client[0] + client[2], client[1] + 60, server[0], server[1] + 60)
    arrow(d, server[0] + server[2] // 2, server[1] + server[3], db[0] + db[2] // 2, db[1])
    arrow(d, ai[0] + ai[2], ai[1] + 52, server[0], server[1] + 200, ORANGE)
    arrow(d, server[0] + server[2], server[1] + 200, notify[0], notify[1] + 52, (190, 65, 82))
    note = "Luồng chính: QLNS định danh nhân viên → QLKH xử lý cơ hội/nhu cầu → QLCV sinh task, SLA và nhật ký."
    text(d, x + 20, y + 465, note, F["small"], w - 40, fill=INK, gap=4)
    flow_y = y + 560
    d.text((x + 20, flow_y), "Quy trình tư vấn IT", font=F["smallb"], fill=BLUE)
    stages = [
        ("Mới", (232, 244, 255)),
        ("Xác minh", (238, 235, 255)),
        ("Khảo sát", (255, 248, 230)),
        ("Thiết kế", (230, 247, 236)),
        ("Duyệt", (255, 237, 240)),
        ("Báo giá", (235, 242, 255)),
    ]
    sx = x + 20
    sw = (w - 40 - 50) // 6
    for i, (label, fill) in enumerate(stages):
        bx = sx + i * (sw + 10)
        by = flow_y + 45
        d.rounded_rectangle([bx, by, bx + sw, by + 70], radius=10, fill=fill, outline=(120, 135, 170), width=2)
        center(d, (bx + 4, by + 8, sw - 8, 54), label, F["tinyb"], fill=INK)
        if i < len(stages) - 1:
            arrow(d, bx + sw, by + 35, bx + sw + 10, by + 35, BLUE2)
    text(
        d,
        x + 20,
        flow_y + 135,
        "Mỗi bước tạo/cập nhật công việc tương ứng trong QLCV; trưởng phòng duyệt tại bước Duyệt.",
        F["small"],
        w - 40,
        fill=INK,
        gap=4,
    )


def draw_dashboard(d, x, y, w, h):
    d.rounded_rectangle([x, y, x + w, y + h], radius=12, fill=(250, 252, 255), outline=(185, 198, 220), width=3)
    d.text((x + 24, y + 18), "Dashboard/Báo cáo tổng hợp từ model thật", font=F["h"], fill=BLUE)
    cards = [
        ("Nhân viên", "7", (219, 238, 255)),
        ("Cơ hội IT", "6", (232, 245, 236)),
        ("Công việc", "22", (255, 244, 224)),
        ("Quá hạn", "2", (255, 229, 235)),
        ("AI xử lý", "5", (239, 235, 255)),
    ]
    cx = x + 24
    cy = y + 78
    card_w = (w - 68) // 5
    for label, value, fill in cards:
        d.rounded_rectangle([cx, cy, cx + card_w, cy + 112], radius=12, fill=fill, outline=(220, 226, 235), width=2)
        center(d, (cx, cy + 14, card_w, 46), value, font("arialbd.ttf", 48), fill=BLUE)
        center(d, (cx, cy + 68, card_w, 34), label, F["smallb"], fill=INK)
        cx += card_w + 5
    # Pie SLA
    px, py = x + 70, y + 250
    r = 118
    total = 22
    vals = [(17, (42, 139, 92), "Đúng hạn"), (3, (238, 180, 52), "Trong hạn"), (2, (204, 72, 90), "Quá hạn")]
    start = -90
    for val, color, _ in vals:
        end = start + 360 * val / total
        d.pieslice([px, py, px + 2 * r, py + 2 * r], start, end, fill=color)
        start = end
    d.ellipse([px + 45, py + 45, px + 2 * r - 45, py + 2 * r - 45], fill=(250, 252, 255))
    center(d, (px, py + 78, 2 * r, 55), "SLA\n22 task", F["smallb"], fill=INK)
    ly = py
    for val, color, label in vals:
        d.rectangle([px + 300, ly + 8, px + 330, ly + 38], fill=color)
        d.text((px + 344, ly + 5), f"{label}: {val}", font=F["small"], fill=INK)
        ly += 48
    # Bar by state
    bx, by = x + 760, y + 245
    d.text((bx, by - 38), "Trạng thái công việc", font=F["smallb"], fill=INK)
    bars = [("Hoàn thành", 17, (42, 139, 92)), ("Chờ xử lý", 4, (238, 180, 52)), ("Đang xử lý", 1, (52, 129, 186))]
    for i, (label, val, color) in enumerate(bars):
        yy = by + i * 65
        d.text((bx, yy), label, font=F["small"], fill=INK)
        d.rounded_rectangle([bx + 190, yy + 4, bx + 190 + int(360 * val / 17), yy + 34], radius=7, fill=color)
        d.text((bx + 570, yy), str(val), font=F["smallb"], fill=INK)


def main():
    poster = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(poster)
    d.rectangle([M - 26, M - 26, W - M + 26, H - M + 26], outline=(225, 225, 225), width=6)
    d.rectangle([M, M, W - M, H - M], outline=LINE, width=4)

    # Header
    hy = M
    d.rectangle([M, hy, W - M, hy + 388], fill=BLUE)
    for sx in [M + 140, W - M - 860]:
        d.rectangle([sx + 55, hy + 82, sx + 585, hy + 300], outline=(238, 143, 70), width=3)
        d.line([sx, hy + 300, sx + 720, hy + 300], fill=(238, 143, 70), width=4)
        d.text((sx + 190, hy + 240), "DAI NAM UNIVERSITY", font=F["smallb"], fill=(245, 151, 70))
    center(d, (M, hy + 35, W - 2 * M, 120), "TRƯỜNG ĐẠI HỌC ĐẠI NAM\nKHOA CÔNG NGHỆ THÔNG TIN", F["uni"], fill="white")
    d.ellipse([W // 2 - 58, hy + 178, W // 2 + 58, hy + 294], outline=(245, 151, 70), width=5)
    center(d, (W // 2 - 58, hy + 178, 116, 116), "DNU", F["smallb"], fill=(245, 151, 70))

    # Title area
    ty = hy + 408
    qr(poster, d, QR_PLATFORM, M + 70, ty + 20, "GitHub\nPlatform")
    qr(poster, d, QR_FIT, W - M - 300, ty + 20, "GitHub\nFIT-DNU")
    center(d, (M + 370, ty + 4, W - 2 * M - 740, 88), "ERP: HỆ THỐNG QLKH - QLCV CHO PHÒNG TƯ VẤN GIẢI PHÁP IT", F["title"], fill=ORANGE)
    center(d, (M + 370, ty + 94, W - 2 * M - 740, 44), "Nhóm HN-QTDN-17-01-N1", F["subtitle"], fill=INK)
    center(d, (M + 370, ty + 146, W - 2 * M - 740, 44), "Odoo 15 | Python | PostgreSQL | Docker | AI nội bộ | Mail/Activity", F["smallb"], fill=BLUE)

    top = ty + 320
    gap = 20
    left_w = 1900
    right_w = W - 2 * M - gap - left_w
    left_x = M
    right_x = M + left_w + gap
    bottom = H - M - 78

    # Left: intro
    ix, iy, iw, ih = section(d, left_x, top, left_w, 515, "Giới thiệu")
    intro = "Hệ thống gồm 03 module liên kết: QLNS, QLKH và QLCV, tạo thành quy trình tư vấn bán thiết bị/giải pháp IT từ tiếp nhận nhu cầu đến giao việc, phê duyệt và theo dõi SLA."
    y = text(d, ix, iy, intro, F["body"], iw, gap=7)
    for b in [
        "QLNS: quản lý nhân viên, chức vụ, tài khoản Odoo để giao đúng người.",
        "QLKH: quản lý khách hàng, cơ hội, AI phân tích nhu cầu, phiên tư vấn và phê duyệt phương án.",
        "QLCV: tự sinh công việc từ cơ hội, theo dõi trạng thái, deadline, SLA và nhật ký thao tác.",
        "AI hỏi nhanh: tổng hợp doanh thu, công việc quá hạn, hiệu quả nhân viên từ dữ liệu nội bộ.",
    ]:
        d.text((ix + 8, y + 2), "•", font=F["bodyb"], fill=BLUE)
        y = text(d, ix + 40, y, b, F["body"], iw - 45, gap=6) + 3

    # Right architecture
    ax, ay, aw, ah = section(d, right_x, top, right_w, 920, "Kiến trúc hệ thống")
    draw_architecture(d, ax, ay, aw, ah)

    # Left app section
    gy = top + 515 + gap
    gx, gy2, gw, gh = section(d, left_x, gy, left_w, bottom - gy, "Giao diện ứng dụng")
    shot_h = 405
    paste_crop_width(poster, IMG / "qlkh.png", (gx, gy2, gw, shot_h), 0.05)
    d.text((gx, gy2 + shot_h + 8), "QLKH - Cơ hội khách hàng, doanh thu và nhân viên phụ trách", font=F["smallb"], fill=INK)
    paste_crop_width(poster, IMG / "qlkh_ai_task.png", (gx, gy2 + 455, gw, shot_h), 0.72)
    d.text((gx, gy2 + 455 + shot_h + 8), "QLKH - AI/API phân tích nhu cầu và task liên kết sang QLCV", font=F["smallb"], fill=INK)
    paste_crop_width(poster, IMG / "qlcv.png", (gx, gy2 + 910, gw, shot_h), 0.0)
    d.text((gx, gy2 + 910 + shot_h + 8), "QLCV - Danh sách công việc IT, trạng thái nghiệp vụ, SLA, assignee", font=F["smallb"], fill=INK)
    draw_dashboard(d, gx, gy2 + 1368, gw, 560)
    half = (gw - 18) // 2
    paste_crop_width(poster, EVID / "evidence_muc3_ai_chat_hoi_nhanh_du_lieu_noi_bo.png", (gx, gy2 + 1975, half, 300), 0.0)
    paste_crop_width(poster, EVID / "evidence_muc3_hieu_qua_nhan_vien_tu_van.png", (gx + half + 18, gy2 + 1975, half, 300), 0.0)
    d.text((gx, gy2 + 2285), "AI hỏi nhanh và hiệu quả nhân viên tư vấn - phần trình diễn chi tiết được quay video demo", font=F["smallb"], fill=INK)
    paste_crop_width(poster, EVID / "evidence_muc3_nhat_ky_thao_tac_audit.png", (gx, gy2 + 2340, gw, 330), 0.0)
    d.text((gx, gy2 + 2680), "Nhật ký thao tác - audit trail ghi lại cập nhật project.task, cơ hội và người thao tác", font=F["smallb"], fill=INK)
    paste_crop_width(poster, EVID / "evidence_muc1_qlns_nhan_su_nen_tang.png", (gx, gy2 + 2738, half, 315), 0.0)
    paste_crop_width(poster, EVID / "evidence_muc2_qlcv_du_an_tu_van_it.png", (gx + half + 18, gy2 + 2738, half, 315), 0.0)
    d.text((gx, gy2 + 3065), "QLNS cung cấp nhân sự; QLCV gom công việc theo dự án tư vấn IT", font=F["smallb"], fill=INK)

    # Right technology
    tech_y = top + 920 + gap
    tx, ty2, tw, th = section(d, right_x, tech_y, right_w, 650, "Công nghệ sử dụng")
    center(d, (tx, ty2 + 8, tw, 45), "Hệ điều hành", F["h"], fill=MUTED)
    pill(d, tx + 380, ty2 + 68, "UBUNTU", (235, 95, 45))
    center(d, (tx, ty2 + 145, tw, 45), "Công nghệ chính", F["h"], fill=MUTED)
    px = tx + 110
    for label, color in [("ODOO 15", (123, 69, 113)), ("PYTHON", (52, 129, 186)), ("JAVASCRIPT", (232, 184, 42)), ("XML", (242, 117, 50))]:
        px = pill(d, px, ty2 + 210, label, color)
    center(d, (tx, ty2 + 310, tw, 45), "Cơ sở dữ liệu", F["h"], fill=MUTED)
    pill(d, tx + 360, ty2 + 375, "POSTGRESQL", (45, 105, 160))
    center(d, (tx, ty2 + 475, tw, 70), "Docker Compose | Odoo Mail/Activity | Chatter | Cron SLA", F["smallb"], fill=INK)

    # Platform
    py = tech_y + 650 + gap
    px0, py2, pw, ph = section(d, right_x, py, right_w, 625, "Platform")
    qr(poster, d, QR_PLATFORM, px0 + 150, py2 + 30, "GitHub\nPlatform")
    qr(poster, d, QR_FIT, px0 + pw - 390, py2 + 30, "GitHub\nFIT-DNU")
    text(d, px0 + 40, py2 + 350, "Mã nguồn kế thừa nền Odoo/FIT-DNU và phần phát triển riêng của nhóm được quản lý trên GitHub.", F["small"], pw - 80, fill=INK)

    # Development
    fy = py + 625 + gap
    fx, fy2, fw, fh = section(d, right_x, fy, right_w, bottom - fy, "Hướng phát triển")
    for b in [
        "Quay video demo kiểm thử đa tài khoản: nhân viên tư vấn, presales, trưởng phòng.",
        "Mở rộng dashboard: biểu đồ chuyển đổi cơ hội, SLA theo nhân viên, doanh thu kỳ vọng.",
        "Tích hợp API AI thật, Google Calendar và thông báo Telegram/Zalo.",
        "Bổ sung phân quyền chi tiết, tài liệu vận hành và kịch bản kiểm thử nghiệm thu.",
    ]:
        d.text((fx + 8, fy2 + 2), "•", font=F["body"], fill=BLUE)
        fy2 = text(d, fx + 44, fy2, b, F["body"], fw - 50, gap=7) + 8
    d.rounded_rectangle([fx, fy2 + 25, fx + fw, fy2 + 430], radius=10, fill=SOFT, outline=(205, 215, 230), width=2)
    d.text((fx + 24, fy2 + 50), "Kết quả kiểm chứng model", font=F["h"], fill=BLUE)
    stats = [("QLNS", "7 nhân viên"), ("QLKH", "6 cơ hội IT"), ("QLCV", "22 công việc IT"), ("SLA", "17 đúng hạn - 2 quá hạn"), ("AI", "5 hồ sơ đã xử lý"), ("Audit", "1.389 nhật ký")]
    sy = fy2 + 112
    for i, (k, v) in enumerate(stats):
        cx = fx + 24 + (i % 2) * ((fw - 68) // 2 + 20)
        cy = sy + (i // 2) * 82
        cw = (fw - 68) // 2
        d.rounded_rectangle([cx, cy, cx + cw, cy + 58], radius=8, fill="white", outline=(220, 226, 235), width=2)
        d.text((cx + 15, cy + 15), k, font=F["smallb"], fill=BLUE)
        d.text((cx + 125, cy + 15), v, font=F["small"], fill=INK)
    demo_y = fy2 + 470
    d.rounded_rectangle([fx, demo_y, fx + fw, demo_y + 520], radius=10, fill=(250, 252, 255), outline=(205, 215, 230), width=2)
    d.text((fx + 24, demo_y + 26), "Nội dung video demo kiểm thử", font=F["h"], fill=BLUE)
    demo_items = [
        "Đăng nhập 2 tài khoản: nhân viên tư vấn và trưởng phòng.",
        "Nhân viên ghi nhu cầu, gửi ghi chú/báo cáo trong hồ sơ khách hàng.",
        "Trưởng phòng nhận task phê duyệt, duyệt/từ chối phương án.",
        "QLCV cập nhật trạng thái, SLA; nhật ký thao tác lưu bằng chứng.",
    ]
    yy = demo_y + 92
    for idx, item in enumerate(demo_items, 1):
        d.ellipse([fx + 28, yy + 1, fx + 58, yy + 31], fill=ORANGE)
        center(d, (fx + 28, yy - 1, 30, 30), str(idx), F["tinyb"], fill="white")
        yy = text(d, fx + 74, yy, item, F["small"], fw - 100, fill=INK, gap=6) + 12

    d.text((right_x, H - M - 52), "©AIoTLab, Faculty of Information Technology, DaiNam University", font=F["small"], fill=INK)
    poster.save(OUT_PNG, dpi=(300, 300), quality=95)
    poster.save(OUT_PDF, "PDF", resolution=300.0)
    print(OUT_PNG)
    print(OUT_PDF)


if __name__ == "__main__":
    main()

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(r"C:\Users\Long\OneDrive\Documents\Odoo\HN-QTDN-17-01-N1-upload")
IMG = ROOT / "image"
EVID = IMG / "evidence_real"
OUT = ROOT / "image" / "poster_assets"
OUT.mkdir(parents=True, exist_ok=True)

BLUE = (28, 72, 170)
BLUE_DARK = (20, 49, 125)
ORANGE = (232, 126, 37)
GREEN = (47, 139, 86)
RED = (198, 73, 92)
PURPLE = (104, 84, 184)
INK = (32, 42, 58)
MUTED = (88, 98, 115)
LINE = (116, 132, 162)
BG = (255, 255, 255)
SOFT = (247, 249, 253)


def font(name: str, size: int):
    for path in [
        Path(r"C:\Windows\Fonts") / name,
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\tahoma.ttf"),
    ]:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


F = {
    "title": font("arialbd.ttf", 58),
    "subtitle": font("arialbd.ttf", 38),
    "h": font("arialbd.ttf", 32),
    "body": font("arial.ttf", 27),
    "bodyb": font("arialbd.ttf", 27),
    "small": font("arial.ttf", 23),
    "smallb": font("arialbd.ttf", 23),
    "tiny": font("arial.ttf", 20),
    "tinyb": font("arialbd.ttf", 20),
}


def text_size(draw, text, fnt):
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def center(draw, box, text, fnt, fill=INK, gap=7):
    x, y, w, h = box
    lines = text.split("\n")
    heights = [text_size(draw, line, fnt)[1] for line in lines]
    yy = y + (h - sum(heights) - gap * (len(lines) - 1)) / 2
    for line, lh in zip(lines, heights):
        tw, _ = text_size(draw, line, fnt)
        draw.text((x + (w - tw) / 2, yy), line, font=fnt, fill=fill)
        yy += lh + gap


def wrap(draw, text, fnt, max_width):
    lines = []
    for raw in text.split("\n"):
        words = raw.split()
        current = ""
        for word in words:
            test = word if not current else current + " " + word
            if text_size(draw, test, fnt)[0] <= max_width:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def draw_wrapped(draw, x, y, text, fnt, max_width, fill=INK, gap=6):
    yy = y
    for line in wrap(draw, text, fnt, max_width):
        draw.text((x, yy), line, font=fnt, fill=fill)
        yy += text_size(draw, "Ag", fnt)[1] + gap
    return yy


def box(draw, xywh, title, body, fill, outline, title_fill=None):
    x, y, w, h = xywh
    draw.rounded_rectangle([x, y, x + w, y + h], radius=22, fill=fill, outline=outline, width=4)
    draw.rounded_rectangle([x, y, x + w, y + 58], radius=22, fill=outline, outline=outline, width=0)
    draw.rectangle([x, y + 32, x + w, y + 58], fill=outline)
    center(draw, (x + 12, y + 6, w - 24, 42), title, F["h"], fill=title_fill or (255, 255, 255))
    center(draw, (x + 22, y + 76, w - 44, h - 88), body, F["body"], fill=INK, gap=7)


def arrow(draw, start, end, color=BLUE, width=7):
    x1, y1 = start
    x2, y2 = end
    draw.line([x1, y1, x2, y2], fill=color, width=width)
    if abs(x2 - x1) >= abs(y2 - y1):
        sign = 1 if x2 >= x1 else -1
        draw.polygon([(x2, y2), (x2 - sign * 26, y2 - 16), (x2 - sign * 26, y2 + 16)], fill=color)
    else:
        sign = 1 if y2 >= y1 else -1
        draw.polygon([(x2, y2), (x2 - 16, y2 - sign * 26), (x2 + 16, y2 - sign * 26)], fill=color)


def dashed_arrow(draw, start, end, color=MUTED):
    x1, y1 = start
    x2, y2 = end
    segments = 18
    for i in range(segments):
        if i % 2 == 0:
            xa = x1 + (x2 - x1) * i / segments
            ya = y1 + (y2 - y1) * i / segments
            xb = x1 + (x2 - x1) * (i + 1) / segments
            yb = y1 + (y2 - y1) * (i + 1) / segments
            draw.line([xa, ya, xb, yb], fill=color, width=5)
    arrow(draw, (x2 - 1, y2), (x2, y2), color=color, width=1)


def layer_title(draw, x, y, label):
    draw.rounded_rectangle([x, y, x + 280, y + 50], radius=12, fill=(234, 240, 255), outline=(190, 202, 230), width=2)
    center(draw, (x, y, 280, 50), label, F["smallb"], fill=BLUE_DARK)


def build_architecture():
    w, h = 2400, 1550
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, w - 1, h - 1], outline=LINE, width=5)
    d.rectangle([0, 0, w, 92], fill=BLUE_DARK)
    center(d, (0, 0, w, 92), "KIẾN TRÚC TỔNG THỂ HỆ THỐNG QLKH - QLCV", F["title"], fill=(255, 255, 255))

    # Layer guides
    layer_title(d, 70, 145, "Người dùng")
    layer_title(d, 70, 425, "Ứng dụng Odoo")
    layer_title(d, 70, 850, "Dữ liệu & tích hợp")
    layer_title(d, 70, 1185, "Đầu ra quản trị")

    # Users
    box(d, (400, 135, 365, 175), "Nhân viên tư vấn", "Tiếp nhận khách\nGhi nhu cầu\nGửi phương án", (235, 245, 255), BLUE)
    box(d, (885, 135, 365, 175), "Presales", "Khảo sát\nThiết kế giải pháp\nƯớc lượng kỹ thuật", (238, 236, 255), PURPLE)
    box(d, (1370, 135, 365, 175), "Trưởng phòng", "Nhận báo cáo\nDuyệt/Từ chối\nTheo dõi KPI", (255, 237, 241), RED)
    box(d, (1855, 135, 365, 175), "Admin", "Cấu hình user\nPhân quyền\nKiểm tra log", (255, 248, 230), ORANGE)

    # Odoo apps
    qlns = (365, 430, 420, 220)
    qlkh = (990, 430, 420, 220)
    qlcv = (1615, 430, 420, 220)
    box(d, qlns, "QLNS", "Nhân viên\nChức vụ - đơn vị\nTài khoản Odoo", (232, 244, 255), BLUE)
    box(d, qlkh, "QLKH", "Khách hàng - cơ hội\nAI phân tích nhu cầu\nTư vấn - phê duyệt", (238, 236, 255), PURPLE)
    box(d, qlcv, "QLCV", "Dự án tư vấn IT\nCông việc - SLA\nNhật ký thao tác", (230, 247, 236), GREEN)

    arrow(d, (785, 540), (990, 540), BLUE)
    arrow(d, (1410, 540), (1615, 540), GREEN)
    dashed_arrow(d, (580, 310), (580, 430), BLUE)
    dashed_arrow(d, (1068, 310), (1130, 430), PURPLE)
    dashed_arrow(d, (1552, 310), (1765, 430), RED)
    dashed_arrow(d, (2038, 310), (1900, 430), ORANGE)

    # Integrations and data
    db = (905, 815, 590, 185)
    box(d, db, "PostgreSQL Database", "Lưu model thật: nhan_vien, crm.lead, project.task,\nit.consultation.session, it.operation.log", (245, 247, 252), (76, 88, 120))
    box(d, (290, 850, 390, 155), "AI nội bộ/API", "Phân loại nhu cầu\nHỏi nhanh dữ liệu", (255, 248, 230), ORANGE)
    box(d, (1715, 850, 390, 155), "Mail/Activity", "Giao việc\nTrao đổi\nNhắc hạn SLA", (255, 237, 241), RED)
    arrow(d, (1200, 650), (1200, 815), (76, 88, 120))
    arrow(d, (485, 850), (1030, 650), ORANGE)
    arrow(d, (1810, 650), (1910, 850), RED)

    # Business process
    d.text((365, 1070), "Luồng nghiệp vụ tư vấn IT", font=F["subtitle"], fill=BLUE_DARK)
    stages = [
        ("Mới", BLUE),
        ("Xác minh", PURPLE),
        ("Khảo sát", ORANGE),
        ("Thiết kế", GREEN),
        ("Duyệt", RED),
        ("Báo giá", BLUE),
        ("Khách đồng ý", GREEN),
    ]
    sx, sy = 365, 1130
    sw = 235
    for i, (label, color) in enumerate(stages):
        x = sx + i * (sw + 18)
        d.rounded_rectangle([x, sy, x + sw, sy + 78], radius=16, fill=(255, 255, 255), outline=color, width=4)
        center(d, (x + 8, sy + 8, sw - 16, 62), label, F["smallb"], fill=INK)
        if i < len(stages) - 1:
            arrow(d, (x + sw, sy + 39), (x + sw + 18, sy + 39), color, width=4)

    # Outputs
    outputs = [
        ("Dashboard/Báo cáo", "6 cơ hội IT\n22 công việc\nSLA theo trạng thái", BLUE),
        ("Video demo", "Nhân viên gửi báo cáo\nTrưởng phòng duyệt\nQLCV đổi trạng thái", ORANGE),
        ("Audit trail", "1.389 nhật ký\nChatter/Activity\nTruy vết thao tác", GREEN),
    ]
    ox = 410
    for title, body, color in outputs:
        box(d, (ox, 1285, 470, 190), title, body, (250, 252, 255), color)
        ox += 625

    # Footer note
    center(
        d,
        (0, 1495, w, 46),
        "Thông điệp kiến trúc: QLNS định danh người làm - QLKH quản lý cơ hội/nhu cầu - QLCV quản lý việc, SLA và bằng chứng vận hành.",
        F["smallb"],
        fill=INK,
    )
    out = OUT / "kien_truc_tong_the_QLKH_QLCV.png"
    img.save(out, dpi=(300, 300), quality=95)
    print(out)


def build_dashboard_asset():
    w, h = 2200, 1150
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], outline=LINE, width=5)
    d.rectangle([0, 0, w, 84], fill=BLUE_DARK)
    center(d, (0, 0, w, 84), "BẢNG BÁO CÁO TỔNG HỢP TỪ MODEL THẬT", F["title"], fill="white")

    cards = [
        ("Nhân viên", "7", (219, 238, 255)),
        ("Cơ hội IT", "6", (232, 245, 236)),
        ("Công việc", "22", (255, 244, 224)),
        ("Quá hạn", "2", (255, 229, 235)),
        ("AI xử lý", "5", (239, 235, 255)),
        ("Nhật ký", "1.389", (245, 247, 252)),
    ]
    x, y = 70, 130
    cw = (w - 140 - 5 * 25) // 6
    for label, value, fill in cards:
        d.rounded_rectangle([x, y, x + cw, y + 155], radius=18, fill=fill, outline=(213, 222, 238), width=3)
        center(d, (x, y + 25, cw, 62), value, font("arialbd.ttf", 58), fill=BLUE_DARK)
        center(d, (x, y + 92, cw, 40), label, F["bodyb"], fill=INK)
        x += cw + 25

    # SLA pie
    px, py, r = 120, 410, 185
    vals = [(17, GREEN, "Đúng hạn"), (3, (238, 180, 52), "Trong hạn"), (2, RED, "Quá hạn")]
    start = -90
    total = 22
    for val, color, _ in vals:
        end = start + 360 * val / total
        d.pieslice([px, py, px + 2 * r, py + 2 * r], start, end, fill=color)
        start = end
    d.ellipse([px + 68, py + 68, px + 2 * r - 68, py + 2 * r - 68], fill="white")
    center(d, (px, py + 125, 2 * r, 95), "SLA\n22 task", F["h"], fill=INK)
    d.text((px + 440, py + 20), "Phân bố SLA", font=F["subtitle"], fill=BLUE_DARK)
    ly = py + 90
    for val, color, label in vals:
        d.rectangle([px + 445, ly + 8, px + 485, ly + 48], fill=color)
        d.text((px + 505, ly + 5), f"{label}: {val}", font=F["body"], fill=INK)
        ly += 72

    # Task status bars
    bx, by = 1080, 410
    d.text((bx, by + 20), "Trạng thái công việc", font=F["subtitle"], fill=BLUE_DARK)
    bars = [
        ("Hoàn thành", 17, GREEN),
        ("Chờ xử lý", 4, (238, 180, 52)),
        ("Đang xử lý", 1, (52, 129, 186)),
    ]
    for i, (label, value, color) in enumerate(bars):
        yy = by + 110 + i * 105
        d.text((bx, yy), label, font=F["body"], fill=INK)
        d.rounded_rectangle([bx + 260, yy + 5, bx + 260 + 560, yy + 48], radius=9, fill=(235, 239, 247))
        d.rounded_rectangle([bx + 260, yy + 5, bx + 260 + int(560 * value / 17), yy + 48], radius=9, fill=color)
        d.text((bx + 850, yy), str(value), font=F["bodyb"], fill=INK)

    d.text((80, 1048), "Nguồn dữ liệu: nhan_vien, crm.lead, project.task, it.consultation.session, it.operation.log", font=F["bodyb"], fill=MUTED)
    out = OUT / "bao_cao_bieu_do_model_that.png"
    img.save(out, dpi=(300, 300), quality=95)
    print(out)


def build_architecture_clean():
    w, h = 2400, 1550
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, w - 1, h - 1], outline=LINE, width=5)
    d.rectangle([0, 0, w, 92], fill=BLUE_DARK)
    center(d, (0, 0, w, 92), "KIẾN TRÚC HỆ THỐNG QLKH - QLCV", F["title"], fill="white")

    # User layer
    center(d, (80, 140, 260, 52), "NGƯỜI DÙNG", F["smallb"], fill=BLUE_DARK)
    users = [
        ("Nhân viên tư vấn", "Tiếp nhận khách\nGhi nhu cầu\nGửi phương án", BLUE),
        ("Presales", "Khảo sát\nThiết kế giải pháp", PURPLE),
        ("Trưởng phòng", "Nhận báo cáo\nDuyệt/Từ chối", RED),
        ("Admin", "Cấu hình user\nPhân quyền", ORANGE),
    ]
    ux, uy, uw, uh = 390, 125, 390, 170
    for i, (title, body, color) in enumerate(users):
        box(d, (ux + i * 455, uy, uw, uh), title, body, (250, 252, 255), color)

    # Client layer
    center(d, (80, 355, 260, 52), "TRUY CẬP", F["smallb"], fill=BLUE_DARK)
    d.rounded_rectangle([390, 345, 2210, 455], radius=20, fill=(235, 245, 255), outline=BLUE, width=4)
    center(d, (390, 345, 1820, 110), "Odoo Web Client - trình duyệt trên máy nhân viên và trưởng phòng", F["h"], fill=BLUE_DARK)
    for x in [585, 1040, 1495, 1950]:
        arrow(d, (x, 295), (x, 345), BLUE, width=5)

    # Server layer
    center(d, (80, 590, 260, 52), "XỬ LÝ ERP", F["smallb"], fill=BLUE_DARK)
    d.rounded_rectangle([390, 540, 2210, 860], radius=24, fill=(248, 248, 255), outline=PURPLE, width=5)
    center(d, (390, 560, 1820, 54), "Odoo 15 Server", F["subtitle"], fill=PURPLE)
    module_y = 640
    modules = [
        ("QLNS", "Nhân sự\nChức vụ\nTài khoản", BLUE),
        ("QLKH", "Khách hàng\nCơ hội\nAI nhu cầu", PURPLE),
        ("QLCV", "Dự án\nTask\nSLA", GREEN),
        ("Audit/Chat", "Chatter\nActivity\nNhật ký", RED),
    ]
    mx = 460
    mw = 385
    for title, body, color in modules:
        box(d, (mx, module_y, mw, 165), title, body, (255, 255, 255), color)
        mx += 425
    arrow(d, (845, module_y + 82), (885, module_y + 82), BLUE, width=5)
    arrow(d, (1270, module_y + 82), (1310, module_y + 82), GREEN, width=5)
    arrow(d, (1695, module_y + 82), (1735, module_y + 82), RED, width=5)
    arrow(d, (1300, 455), (1300, 540), PURPLE, width=6)

    # Data/integration layer
    center(d, (80, 980, 260, 52), "DỮ LIỆU", F["smallb"], fill=BLUE_DARK)
    box(d, (500, 945, 560, 180), "PostgreSQL", "Lưu model thật:\nnhan_vien, crm.lead,\nproject.task, operation.log", (245, 247, 252), (76, 88, 120))
    box(d, (1220, 945, 390, 180), "AI/API", "Phân tích nhu cầu\nHỏi nhanh dữ liệu", (255, 248, 230), ORANGE)
    box(d, (1770, 945, 390, 180), "Mail/Activity", "Giao việc\nTrao đổi\nNhắc hạn SLA", (255, 237, 241), RED)
    arrow(d, (780, 860), (780, 945), (76, 88, 120), width=6)
    arrow(d, (1415, 860), (1415, 945), ORANGE, width=6)
    arrow(d, (1965, 860), (1965, 945), RED, width=6)

    # Process layer
    center(d, (80, 1225, 260, 52), "QUY TRÌNH", F["smallb"], fill=BLUE_DARK)
    d.text((390, 1202), "Luồng nghiệp vụ tư vấn IT", font=F["subtitle"], fill=BLUE_DARK)
    stages = [
        ("Mới", BLUE),
        ("Xác minh", PURPLE),
        ("Khảo sát", ORANGE),
        ("Thiết kế", GREEN),
        ("Duyệt", RED),
        ("Báo giá", BLUE),
        ("Khách đồng ý", GREEN),
    ]
    sx, sy, sw = 390, 1265, 238
    for i, (label, color) in enumerate(stages):
        x = sx + i * (sw + 18)
        d.rounded_rectangle([x, sy, x + sw, sy + 86], radius=16, fill="white", outline=color, width=4)
        center(d, (x + 8, sy + 10, sw - 16, 66), label, F["smallb"], fill=INK)
        if i < len(stages) - 1:
            arrow(d, (x + sw, sy + 43), (x + sw + 18, sy + 43), color, width=4)

    center(
        d,
        (360, 1403, 1680, 70),
        "Thông điệp: QLNS định danh người làm → QLKH quản lý cơ hội/nhu cầu → QLCV quản lý việc, SLA và bằng chứng vận hành.",
        F["smallb"],
        fill=INK,
    )

    out = OUT / "kien_truc_tong_the_QLKH_QLCV_clean.png"
    img.save(out, dpi=(300, 300), quality=95)
    print(out)


def build_interface_collage():
    w, h = 2200, 1700
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], outline=LINE, width=5)
    d.rectangle([0, 0, w, 84], fill=BLUE_DARK)
    center(d, (0, 0, w, 84), "GIAO DIỆN ỨNG DỤNG", F["title"], fill="white")

    def paste(path, box, focus=0):
        x, y, bw, bh = box
        im = Image.open(path).convert("RGB")
        scale = bw / im.width
        im = im.resize((bw, int(im.height * scale)), Image.Resampling.LANCZOS)
        if im.height > bh:
            top = int((im.height - bh) * focus)
            im = im.crop((0, top, bw, top + bh))
        canvas = Image.new("RGB", (bw, bh), "white")
        canvas.paste(im, (0, 0))
        dd = ImageDraw.Draw(canvas)
        dd.rectangle([0, 0, bw - 1, bh - 1], outline=(180, 190, 205), width=3)
        img.paste(canvas, (x, y))

    paste(IMG / "qlkh.png", (70, 125, 1010, 420), 0.04)
    paste(IMG / "qlkh_ai_task.png", (1120, 125, 1010, 420), 0.72)
    d.text((70, 560), "QLKH: cơ hội, doanh thu, nhân viên phụ trách", font=F["smallb"], fill=INK)
    d.text((1120, 560), "QLKH: AI/API và task liên kết sang QLCV", font=F["smallb"], fill=INK)
    paste(IMG / "qlcv.png", (70, 625, 2060, 430), 0.0)
    d.text((70, 1070), "QLCV: công việc tư vấn IT, trạng thái nghiệp vụ, SLA, assignee", font=F["smallb"], fill=INK)
    paste(EVID / "evidence_muc3_ai_chat_hoi_nhanh_du_lieu_noi_bo.png", (70, 1135, 650, 360), 0.0)
    paste(EVID / "evidence_muc3_hieu_qua_nhan_vien_tu_van.png", (775, 1135, 650, 360), 0.0)
    paste(EVID / "evidence_muc3_nhat_ky_thao_tac_audit.png", (1480, 1135, 650, 360), 0.0)
    d.text((70, 1518), "AI hỏi nhanh", font=F["smallb"], fill=INK)
    d.text((775, 1518), "Hiệu quả nhân viên tư vấn", font=F["smallb"], fill=INK)
    d.text((1480, 1518), "Nhật ký thao tác/audit trail", font=F["smallb"], fill=INK)

    out = OUT / "giao_dien_ung_dung_collage.png"
    img.save(out, dpi=(300, 300), quality=95)
    print(out)


def build_ai_feature_asset():
    w, h = 2200, 1280
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], outline=LINE, width=5)
    d.rectangle([0, 0, w, 86], fill=BLUE_DARK)
    center(d, (0, 0, w, 86), "AI HỖ TRỢ TƯ VẤN VÀ TRA CỨU DỮ LIỆU NỘI BỘ", F["title"], fill="white")

    intro = (
        "AI trong QLKH - QLCV không thay thế nhân viên, mà hỗ trợ đọc nhanh nhu cầu, "
        "gợi ý phương án kỹ thuật, hỏi nhanh dữ liệu nội bộ và tạo dấu vết xử lý để quản lý kiểm tra."
    )
    draw_wrapped(d, 70, 115, intro, F["bodyb"], 2060, fill=INK, gap=8)

    steps = [
        ("1. Nhập nhu cầu", "Nhân viên tư vấn ghi nội dung trao đổi với khách hàng."),
        ("2. AI phân tích", "Hệ thống phân loại nhu cầu, độ tin cậy và gợi ý câu hỏi cần xác minh."),
        ("3. Liên kết QLCV", "Kết quả được đưa vào hồ sơ cơ hội và sinh công việc theo dõi SLA."),
    ]
    sx, sy, sw, sh = 85, 235, 620, 128
    for i, (title, body) in enumerate(steps):
        x = sx + i * 735
        color = [PURPLE, ORANGE, GREEN][i]
        d.rounded_rectangle([x, sy, x + sw, sy + sh], radius=18, fill=(250, 252, 255), outline=color, width=4)
        d.text((x + 28, sy + 22), title, font=F["h"], fill=color)
        draw_wrapped(d, x + 28, sy + 68, body, F["smallb"], sw - 56, fill=INK, gap=5)
        if i < 2:
            arrow(d, (x + sw + 18, sy + sh // 2), (x + sw + 105, sy + sh // 2), color, width=5)

    def paste(path, box, focus=0):
        x, y, bw, bh = box
        im = Image.open(path).convert("RGB")
        scale = bw / im.width
        im = im.resize((bw, int(im.height * scale)), Image.Resampling.LANCZOS)
        if im.height > bh:
            top = int((im.height - bh) * focus)
            im = im.crop((0, top, bw, top + bh))
        canvas = Image.new("RGB", (bw, bh), "white")
        canvas.paste(im, (0, 0))
        dd = ImageDraw.Draw(canvas)
        dd.rectangle([0, 0, bw - 1, bh - 1], outline=(178, 188, 205), width=3)
        img.paste(canvas, (x, y))

    paste(EVID / "evidence_muc3_qlkh_ai_phan_tich_form.png", (70, 430, 650, 430), 0.02)
    paste(EVID / "evidence_muc3_qlkh_tu_van_it_ai_va_task_link.png", (775, 430, 650, 430), 0.42)
    paste(EVID / "evidence_muc3_ai_chat_hoi_nhanh_du_lieu_noi_bo.png", (1480, 430, 650, 430), 0.00)

    captions = [
        ("Màn hình AI phân tích nhu cầu", "Dữ liệu đầu vào: nội dung trao đổi với khách hàng."),
        ("Kết quả gắn vào cơ hội QLKH", "Có nhóm giải pháp, độ tin cậy, gợi ý và công việc liên kết."),
        ("Trợ lý AI hỏi nhanh", "Tra cứu nhanh số công việc quá hạn, doanh thu, nhân sự phụ trách."),
    ]
    for i, (title, body) in enumerate(captions):
        x = 70 + i * 705
        d.text((x, 885), title, font=F["smallb"], fill=BLUE_DARK)
        draw_wrapped(d, x, 920, body, F["small"], 650, fill=INK, gap=4)

    d.rounded_rectangle([70, 1040, 2130, 1195], radius=22, fill=(245, 247, 252), outline=(190, 202, 230), width=3)
    d.text((105, 1075), "Ý nghĩa nghiệp vụ khi báo cáo:", font=F["h"], fill=BLUE_DARK)
    notes = [
        "Nhân viên tư vấn có công cụ chuẩn hóa thông tin trước khi chuyển Presales.",
        "Trưởng phòng xem được kết quả AI, công việc và nhật ký để duyệt/tái phân công.",
        "Dữ liệu AI không đứng riêng lẻ: nó ánh xạ sang QLKH, QLCV, SLA và báo cáo."
    ]
    nx, ny = 105, 1122
    for note in notes:
        d.ellipse([nx, ny + 9, nx + 13, ny + 22], fill=ORANGE)
        draw_wrapped(d, nx + 28, ny, note, F["bodyb"], 610, fill=INK, gap=4)
        nx += 660

    out = OUT / "ai_tro_ly_va_phan_tich.png"
    img.save(out, dpi=(300, 300), quality=95)
    print(out)


if __name__ == "__main__":
    build_architecture_clean()
    build_dashboard_asset()
    build_interface_collage()
    build_ai_feature_asset()

from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(r"C:\Users\Long\OneDrive\Documents\Odoo\HN-QTDN-17-01-N1-upload")
IMG = ROOT / "image"
RAW = IMG / "video_steps" / "raw"
EVID = IMG / "evidence_real"
POSTER = IMG / "poster_assets"
OUT = IMG / "video_steps" / "annotated"
OUT.mkdir(parents=True, exist_ok=True)
DOC_OUT = EVID / "Kich_ban_quay_video_thao_tac_chi_tiet_QLKH_QLCV.docx"


RED = (220, 30, 45)
BLUE = (31, 78, 157)
GREEN = (40, 140, 80)
ORANGE = (238, 126, 34)
DARK = (25, 35, 55)
WHITE = (255, 255, 255)
YELLOW = (255, 247, 190)


def font(name="arial.ttf", size=28):
    for base in [Path(r"C:\Windows\Fonts"), Path("/usr/share/fonts/truetype/dejavu")]:
        p = base / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


F_TITLE = font("arialbd.ttf", 34)
F_BODY = font("arial.ttf", 25)
F_BODY_B = font("arialbd.ttf", 25)
F_SMALL = font("arial.ttf", 21)


def rect(draw, xy, label, color=RED, pos="above"):
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle(xy, radius=8, outline=color, width=5)
    tw = draw.textbbox((0, 0), label, font=F_BODY_B)[2]
    th = draw.textbbox((0, 0), label, font=F_BODY_B)[3]
    if pos == "below":
        lx, ly = x1, y2 + 8
    else:
        lx, ly = x1, max(5, y1 - th - 18)
    draw.rounded_rectangle([lx - 8, ly - 6, lx + tw + 16, ly + th + 12], radius=8, fill=YELLOW, outline=color, width=2)
    draw.text((lx, ly), label, font=F_BODY_B, fill=DARK)


def arrow(draw, start, end, color=RED):
    draw.line([start, end], fill=color, width=6)
    x1, y1 = start
    x2, y2 = end
    dx, dy = x2 - x1, y2 - y1
    if abs(dx) > abs(dy):
        sign = 1 if dx >= 0 else -1
        pts = [(x2, y2), (x2 - sign * 24, y2 - 14), (x2 - sign * 24, y2 + 14)]
    else:
        sign = 1 if dy >= 0 else -1
        pts = [(x2, y2), (x2 - 14, y2 - sign * 24), (x2 + 14, y2 - sign * 24)]
    draw.polygon(pts, fill=color)


def note(draw, xy, text, fill=WHITE, outline=BLUE, width=420):
    x, y = xy
    lines = []
    for para in text.split("\n"):
        lines.extend(wrap(para, width=34))
    line_h = 30
    h = 28 + line_h * len(lines)
    draw.rounded_rectangle([x, y, x + width, y + h], radius=12, fill=fill, outline=outline, width=3)
    yy = y + 14
    for line in lines:
        draw.text((x + 16, yy), line, font=F_SMALL, fill=DARK)
        yy += line_h


def make_canvas(src_path, title):
    im = Image.open(src_path).convert("RGB")
    w, h = im.size
    top = 76
    canvas = Image.new("RGB", (w, h + top), WHITE)
    canvas.paste(im, (0, top))
    d = ImageDraw.Draw(canvas)
    d.rectangle([0, 0, w, top], fill=BLUE)
    d.text((24, 18), title, font=F_TITLE, fill=WHITE)
    return canvas, d, top


def save(canvas, name):
    path = OUT / name
    canvas.save(path, dpi=(160, 160), quality=95)
    return path


def build_images():
    results = []

    # Generated login instruction card.
    im = Image.new("RGB", (1280, 720), (245, 247, 252))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1280, 78], fill=BLUE)
    d.text((24, 20), "Bước 0 - Đăng nhập đúng vai trò", font=F_TITLE, fill=WHITE)
    d.rounded_rectangle([410, 145, 870, 510], radius=18, fill=WHITE, outline=(210, 220, 235), width=3)
    d.text((535, 185), "Odoo Login", font=F_TITLE, fill=DARK)
    d.text((455, 255), "Email", font=F_BODY_B, fill=DARK)
    d.rounded_rectangle([455, 290, 825, 335], radius=6, fill=(250, 250, 255), outline=(170, 180, 200), width=2)
    d.text((465, 300), "admin / demo.sales3... / demo.manager...", font=F_SMALL, fill=(80, 80, 80))
    d.text((455, 360), "Password", font=F_BODY_B, fill=DARK)
    d.rounded_rectangle([455, 395, 825, 440], radius=6, fill=(250, 250, 255), outline=(170, 180, 200), width=2)
    d.text((465, 405), "admin hoặc 123456", font=F_SMALL, fill=(80, 80, 80))
    d.rounded_rectangle([595, 465, 735, 510], radius=8, fill=BLUE)
    d.text((634, 475), "Log in", font=F_BODY_B, fill=WHITE)
    note(d, (70, 170), "Quay lần 1: admin/admin để giới thiệu.\nQuay lần 2: demo.sales3.../123456 để test nhân viên.\nQuay lần 3: demo.manager.../123456 để test trưởng phòng.", width=300)
    results.append((save(im, "00_dang_nhap_theo_vai_tro.png"), "Đăng nhập theo vai trò"))

    im, d, t = make_canvas(RAW / "02_admin_app_switcher_qlkh_qlcv.png", "Bước 1 - Admin mở app switcher, chọn module cần giới thiệu")
    rect(d, (6, t + 2, 180, t + 132), "Menu app: QLNS / QLKH / QLCV", RED, "below")
    arrow(d, (225, t + 108), (70, t + 91), RED)
    note(d, (760, t + 80), "Lời thoại: Admin chỉ dùng để giới thiệu module, dữ liệu và phân quyền. Nghiệp vụ thật sẽ test bằng tài khoản nhân viên.", width=470)
    results.append((save(im, "01_admin_chon_module.png"), "Admin chọn module"))

    im, d, t = make_canvas(RAW / "01_admin_qlns_nhan_su.png", "Bước 2 - Mức 1: QLNS là nền nhân sự và tài khoản")
    rect(d, (10, t + 132, 1265, t + 355), "Danh sách nhân sự nền: Sales, Presales, Trưởng phòng", RED)
    rect(d, (1010, t + 165, 1255, t + 345), "Email đăng nhập Odoo", ORANGE, "below")
    note(d, (720, t + 420), "Nói rõ: QLNS giúp ánh xạ người phụ trách trong QLKH/QLCV. Đây là bằng chứng mức 1: dữ liệu nền + phân quyền.", width=510)
    results.append((save(im, "02_muc1_qlns_nhan_su.png"), "Mức 1 QLNS"))

    im, d, t = make_canvas(RAW / "03_admin_qlkh_pipeline.png", "Bước 3 - Mức 2: mở pipeline QLKH và chọn hồ sơ Minh Long")
    rect(d, (125, t + 12, 270, t + 39), "Menu QLKH", ORANGE, "below")
    rect(d, (18, t + 535, 255, t + 630), "Bấm hồ sơ Minh Long", RED)
    arrow(d, (420, t + 505), (185, t + 585), RED)
    note(d, (675, t + 145), "Thao tác: click thẻ 'Demo - Server và NAS backup cho Logistics Minh Long'.\nLời thoại: QLKH quản lý cơ hội và nhu cầu khách hàng.", width=520)
    results.append((save(im, "03_qlkh_chon_ho_so_minh_long.png"), "Chọn hồ sơ QLKH"))

    im, d, t = make_canvas(RAW / "04_admin_qlkh_minh_long_detail.png", "Bước 4 - Xem chi tiết cơ hội, nút phê duyệt và vùng trao đổi")
    rect(d, (14, t + 92, 328, t + 122), "Nút nghiệp vụ: Won/Lost/AI/Phê duyệt", RED, "below")
    rect(d, (845, t + 105, 1128, t + 133), "Pipeline xử lý tư vấn", ORANGE, "below")
    rect(d, (785, t + 250, 1065, t + 292), "Bước đang chờ phê duyệt", ORANGE, "below")
    note(d, (780, t + 385), "Giải thích: hồ sơ có Salesperson, pipeline nghiệp vụ, nút Phê duyệt và 4 công việc liên quan. Sau cảnh này kéo xuống cuối form để ghi Log note.", width=430)
    results.append((save(im, "04_qlkh_chi_tiet_va_chatter.png"), "Chi tiết hồ sơ và chatter"))

    im = Image.new("RGB", (1280, 720), (245, 247, 252))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1280, 78], fill=BLUE)
    d.text((24, 20), "Bước 5 - Nhân viên tư vấn nhập báo cáo ở Log note", font=F_TITLE, fill=WHITE)
    d.rounded_rectangle([70, 125, 1210, 620], radius=18, fill=WHITE, outline=(200, 210, 225), width=3)
    d.text((110, 160), "Sau khi mở hồ sơ Minh Long:", font=F_BODY_B, fill=DARK)
    d.text((110, 210), "1. Kéo xuống cuối form để thấy khu vực chatter.", font=F_BODY, fill=DARK)
    d.text((110, 255), "2. Bấm tab/nút: Log note.", font=F_BODY, fill=DARK)
    d.text((110, 300), "3. Dán nội dung báo cáo dưới đây rồi bấm Post/Send.", font=F_BODY, fill=DARK)
    d.rounded_rectangle([110, 365, 1170, 545], radius=12, fill=YELLOW, outline=RED, width=4)
    d.text((140, 390), "Nội dung nhập mẫu:", font=F_BODY_B, fill=RED)
    sample = "Báo cáo trưởng phòng: khách Minh Long cần phương án server và NAS backup, đã có nhu cầu kỹ thuật, đề nghị duyệt bước khảo sát/thiết kế giải pháp."
    yy = 435
    for line in wrap(sample, width=78):
        d.text((140, yy), line, font=F_BODY, fill=DARK)
        yy += 35
    note(d, (750, 145), "Đây là cảnh test bằng tài khoản:\ndemo.sales3.it@itsolution.local / 123456", fill=(235, 245, 255), outline=BLUE, width=430)
    results.append((save(im, "05_nhan_vien_log_note_bao_cao.png"), "Nhân viên nhập Log note"))

    im, d, t = make_canvas(EVID / "evidence_muc2_qlcv_cong_viec_sla_mapping_crm.png", "Bước 6 - QLKH ánh xạ sang QLCV: mở công việc liên quan")
    rect(d, (0, t + 10, 370, t + 45), "Menu QLCV / Công việc", RED, "below")
    rect(d, (25, t + 540, 1225, t + 665), "Công việc có assignee, deadline, SLA, nguồn CRM", ORANGE)
    note(d, (740, t + 120), "Lời thoại: từ nhu cầu QLKH sinh/gắn công việc sang QLCV để Presales và trưởng phòng theo dõi SLA.", width=470)
    results.append((save(im, "06_qlcv_cong_viec_lien_ket_sla.png"), "QLCV công việc liên kết"))

    im, d, t = make_canvas(EVID / "evidence_muc3_qlkh_ai_phan_tich_form.png", "Bước 7 - Mức 3: AI phân tích nhu cầu khách hàng")
    rect(d, (258, t + 215, 1145, t + 270), "Ô nhập nội dung trao đổi với khách", RED)
    rect(d, (0, t + 665, 135, t + 720), "Bấm AI phân tích nhu cầu", ORANGE)
    note(d, (705, t + 330), "Nhập mẫu: Khách hàng có 80 nhân sự, Wi-Fi tầng 4 yếu, cần tách mạng khách và mạng nội bộ, muốn có báo giá trong tuần này.", width=500)
    results.append((save(im, "07_ai_nhap_va_phan_tich_nhu_cau.png"), "AI phân tích nhu cầu"))

    im, d, t = make_canvas(EVID / "evidence_muc3_ai_chat_hoi_nhanh_du_lieu_noi_bo.png", "Bước 8 - Mức 3: Trợ lý AI hỏi nhanh dữ liệu nội bộ")
    rect(d, (720, t + 150, 905, t + 195), "Bấm Hỏi trợ lý", RED)
    rect(d, (115, t + 400, 710, t + 655), "Kết quả trả lời từ dữ liệu nội bộ", ORANGE)
    note(d, (770, t + 430), "Câu hỏi demo: 'có bao nhiêu công việc quá hạn?'\nÝ nghĩa: tra cứu nhanh dữ liệu QLKH/QLCV.", width=430)
    results.append((save(im, "08_ai_hoi_nhanh_du_lieu.png"), "AI hỏi nhanh dữ liệu"))

    im, d, t = make_canvas(EVID / "evidence_muc3_hieu_qua_nhan_vien_tu_van.png", "Bước 9 - Trưởng phòng xem hiệu quả nhân viên tư vấn")
    rect(d, (125, t + 135, 1235, t + 360), "Bảng hiệu quả nhân viên: cơ hội, doanh thu, trạng thái", RED)
    note(d, (680, t + 425), "Tài khoản trưởng phòng dùng màn này để theo dõi nhân viên, không cần đăng nhập admin.", width=500)
    results.append((save(im, "09_truong_phong_xem_hieu_qua.png"), "Trưởng phòng xem hiệu quả"))

    im, d, t = make_canvas(EVID / "evidence_muc3_nhat_ky_thao_tac_audit.png", "Bước 10 - Kết thúc quy trình bằng nhật ký thao tác")
    rect(d, (120, t + 130, 1255, t + 650), "Audit log: ai thao tác, thao tác gì, trên model nào", RED)
    note(d, (690, t + 70), "Lời thoại: ERP cần dấu vết quản trị. Nhật ký chứng minh quy trình không xử lý ngoài hệ thống.", width=520)
    results.append((save(im, "10_nhat_ky_thao_tac_audit.png"), "Nhật ký thao tác"))

    im = Image.new("RGB", (1280, 720), (245, 247, 252))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1280, 78], fill=BLUE)
    d.text((24, 20), "Kịch bản 2 trình duyệt - Hai chức vụ tương tác cùng một quy trình", font=F_TITLE, fill=WHITE)
    d.rounded_rectangle([70, 130, 590, 575], radius=18, fill=WHITE, outline=BLUE, width=4)
    d.rounded_rectangle([690, 130, 1210, 575], radius=18, fill=WHITE, outline=GREEN, width=4)
    d.text((105, 165), "Trình duyệt A", font=F_TITLE, fill=BLUE)
    d.text((725, 165), "Trình duyệt B", font=F_TITLE, fill=GREEN)
    d.text((105, 220), "Tài khoản:", font=F_BODY_B, fill=DARK)
    d.text((105, 260), "demo.sales3.it@itsolution.local", font=F_BODY, fill=DARK)
    d.text((105, 300), "Mật khẩu: 123456", font=F_BODY, fill=DARK)
    d.text((105, 355), "Chức vụ:", font=F_BODY_B, fill=DARK)
    d.text((105, 395), "Nhân viên tư vấn IT", font=F_BODY, fill=DARK)
    d.text((105, 450), "Việc làm:", font=F_BODY_B, fill=DARK)
    d.text((105, 490), "Mở QLKH -> hồ sơ Minh Long", font=F_SMALL, fill=DARK)
    d.text((105, 522), "-> Log note báo cáo", font=F_SMALL, fill=DARK)
    d.text((725, 220), "Tài khoản:", font=F_BODY_B, fill=DARK)
    d.text((725, 260), "demo.manager@itsolution.local", font=F_BODY, fill=DARK)
    d.text((725, 300), "Mật khẩu: 123456", font=F_BODY, fill=DARK)
    d.text((725, 355), "Chức vụ:", font=F_BODY_B, fill=DARK)
    d.text((725, 395), "Trưởng phòng tư vấn", font=F_BODY, fill=DARK)
    d.text((725, 450), "Việc làm:", font=F_BODY_B, fill=DARK)
    d.text((725, 490), "Mở QLCV/QLKH -> xem báo cáo", font=F_SMALL, fill=DARK)
    d.text((725, 522), "-> phản hồi/duyệt", font=F_SMALL, fill=DARK)
    arrow(d, (590, 350), (690, 350), ORANGE)
    d.text((605, 310), "báo cáo", font=F_SMALL, fill=ORANGE)
    arrow(d, (690, 425), (590, 425), RED)
    d.text((595, 445), "phản hồi", font=F_SMALL, fill=RED)
    results.append((save(im, "11_kich_ban_2_trinh_duyet.png"), "Sơ đồ 2 trình duyệt"))

    im = Image.new("RGB", (1280, 720), (245, 247, 252))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1280, 78], fill=BLUE)
    d.text((24, 20), "Kịch bản 2 trình duyệt - Nội dung trao đổi mẫu", font=F_TITLE, fill=WHITE)
    d.rounded_rectangle([70, 125, 1210, 615], radius=18, fill=WHITE, outline=(200, 210, 225), width=3)
    d.text((110, 165), "Luồng tương tác khi quay:", font=F_TITLE, fill=DARK)
    flow = [
        "1. Trình duyệt A - Nhân viên tư vấn: mở hồ sơ Minh Long và ghi Log note báo cáo.",
        "2. Trình duyệt B - Trưởng phòng: mở QLCV hoặc chính hồ sơ Minh Long để đọc nội dung nhân viên gửi.",
        "3. Trưởng phòng ghi phản hồi: 'Đã nhận báo cáo, yêu cầu Presales kiểm tra phương án và cập nhật SLA trước khi gửi báo giá.'",
        "4. Quay lại trình duyệt A: nhân viên thấy phản hồi và tiếp tục xử lý theo chỉ đạo.",
        "5. Mở Nhật ký thao tác để chốt: hệ thống lưu được trao đổi, người thao tác và quy trình xử lý."
    ]
    yy = 220
    for item in flow:
        for line in wrap(item, width=98):
            d.text((115, yy), line, font=F_SMALL, fill=DARK)
            yy += 29
        yy += 5
    d.rounded_rectangle([110, 545, 1170, 665], radius=12, fill=YELLOW, outline=RED, width=3)
    d.text((135, 565), "Mục tiêu cảnh này:", font=F_BODY_B, fill=RED)
    goal = "chứng minh hệ thống có phân quyền và phối hợp thật giữa nhân viên tư vấn - trưởng phòng."
    yy = 600
    for line in wrap(goal, width=68):
        d.text((135, yy), line, font=F_SMALL, fill=RED)
        yy += 28
    results.append((save(im, "12_noi_dung_tuong_tac_2_tai_khoan.png"), "Nội dung tương tác 2 tài khoản"))

    return results


def add_heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        run.font.color.rgb = RGBColor(31, 78, 157)


def add_label(doc, label, text):
    p = doc.add_paragraph()
    r = p.add_run(label + ": ")
    r.bold = True
    r.font.color.rgb = RGBColor(31, 78, 157)
    p.add_run(text)


def build_doc(images):
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Inches(0.65)
    sec.bottom_margin = Inches(0.65)
    sec.left_margin = Inches(0.75)
    sec.right_margin = Inches(0.75)
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("KỊCH BẢN THAO TÁC CHI TIẾT QUAY VIDEO QLKH - QLCV")
    r.bold = True
    r.font.size = Pt(18)
    r.font.color.rgb = RGBColor(23, 54, 93)
    add_label(doc, "Mục tiêu", "Mở file này khi quay. Mỗi ảnh là một bước: bấm ở vùng khoanh đỏ/cam, nhập đúng nội dung gợi ý, rồi đọc lời thoại bên dưới.")
    add_label(doc, "Luồng quay", "Admin giới thiệu 3 mức -> nhân viên tư vấn gửi báo cáo -> trưởng phòng xem/duyệt/theo dõi -> kết luận bằng audit log.")

    accounts = [
        ("Admin", "admin", "admin", "Giới thiệu module, phân quyền, dữ liệu nền"),
        ("Nhân viên tư vấn", "demo.sales3.it@itsolution.local", "123456", "Mở hồ sơ Minh Long và ghi Log note báo cáo"),
        ("Trưởng phòng", "demo.manager@itsolution.local", "123456", "Xem báo cáo/công việc, kiểm tra hiệu quả và nhật ký"),
    ]
    add_heading(doc, "1. Tài khoản dùng trong video")
    table = doc.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    for i, h in enumerate(["Vai trò", "Tài khoản", "Mật khẩu", "Dùng để làm gì"]):
        table.cell(0, i).text = h
    for row in accounts:
        cells = table.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = v

    add_heading(doc, "2. Storyboard thao tác từng bước")
    scripts = [
        ("Đăng nhập", "Mở `http://127.0.0.1:8069`. Lần đầu nhập `admin/admin`; phần test nghiệp vụ đăng xuất rồi nhập tài khoản nhân viên/trưởng phòng.", "Em dùng admin để giới thiệu tổng quan hệ thống. Sau đó em chuyển sang tài khoản nhân viên và trưởng phòng để chứng minh phân quyền, không dùng admin thao tác toàn bộ."),
        ("Admin chọn module", "Bấm biểu tượng app góc trái, chọn QLKH hoặc QLCV theo vùng khoanh.", "Hệ thống có các module QLNS, QLKH và QLCV. QLNS là nền nhân sự, QLKH quản lý khách hàng/cơ hội, QLCV quản lý công việc tư vấn."),
        ("Mức 1 - QLNS", "Chỉ vào danh sách nhân sự và cột email đăng nhập.", "Mức 1 thể hiện dữ liệu nền: nhân viên, tài khoản Odoo và phân quyền. Các tài khoản này sẽ được dùng trong phần test."),
        ("Mức 2 - Pipeline QLKH", "Trong QLKH, bấm hồ sơ `Demo - Server và NAS backup cho Logistics Minh Long`.", "QLKH là đầu vào nghiệp vụ: ghi nhận khách hàng, cơ hội và nhu cầu tư vấn thiết bị IT."),
        ("Chi tiết cơ hội", "Chỉ nút nghiệp vụ, pipeline xử lý, vùng chatter/Log note.", "Hồ sơ có người phụ trách, công việc liên quan, trạng thái và lịch sử trao đổi."),
        ("Nhân viên ghi báo cáo", "Đăng nhập `demo.sales3...`, mở hồ sơ Minh Long, bấm `Log note`, nhập nội dung mẫu trong ảnh.", "Nhân viên tư vấn gửi báo cáo ngay trong hồ sơ, giúp trưởng phòng xem được ngữ cảnh và không bị rời rạc ngoài hệ thống."),
        ("QLCV liên kết", "Mở QLCV/Công việc, chỉ assignee, deadline, SLA, trạng thái.", "QLKH ánh xạ sang QLCV: nhu cầu khách hàng trở thành công việc nội bộ có người xử lý và SLA."),
        ("AI phân tích", "Mở menu AI phân tích nhu cầu, nhập mẫu trong ảnh, bấm nút AI phân tích.", "Mức 3: AI hỗ trợ đọc nhanh nhu cầu, gợi ý xác minh và gắn kết quả vào nghiệp vụ."),
        ("AI hỏi nhanh", "Mở Trợ lý AI hỏi nhanh, dùng câu hỏi mẫu về công việc quá hạn.", "AI giúp quản lý tra cứu nhanh dữ liệu nội bộ QLKH/QLCV."),
        ("Trưởng phòng xem hiệu quả", "Đăng nhập `demo.manager...`, mở Hiệu quả nhân viên tư vấn.", "Trưởng phòng theo dõi nhân viên, cơ hội và kết quả vận hành."),
        ("Nhật ký thao tác", "Mở Nhật ký thao tác/audit log.", "Kết thúc bằng dấu vết quản trị: ai thao tác, thao tác gì, trên model nào."),
    ]
    for idx, ((path, caption), (name, action, speech)) in enumerate(zip(images, scripts), start=0):
        add_heading(doc, f"Bước {idx}. {name}", level=2)
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(path), width=Inches(6.7))
        cap = doc.add_paragraph(caption)
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.runs[0].italic = True
        add_label(doc, "Thao tác", action)
        add_label(doc, "Lời thoại", speech)

    add_heading(doc, "3. Kịch bản riêng: test tương tác bằng 2 trình duyệt")
    two_browser_image_paths = [p for p, _ in images if p.name in {"11_kich_ban_2_trinh_duyet.png", "12_noi_dung_tuong_tac_2_tai_khoan.png"}]
    for pth in two_browser_image_paths:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(pth), width=Inches(6.7))
    add_label(doc, "Mục tiêu", "Chứng minh đây là quy trình nhiều vai trò: nhân viên tư vấn gửi báo cáo, trưởng phòng xem và phản hồi/duyệt, hệ thống lưu dấu vết.")
    add_label(doc, "Cách mở", "Dùng 2 trình duyệt khác nhau, ví dụ Chrome thường và Edge/Chrome ẩn danh. Không dùng cùng một trình duyệt vì Odoo sẽ dùng chung session.")
    add_label(doc, "Trình duyệt A", "Đăng nhập `demo.sales3.it@itsolution.local` / `123456` - vai trò Nhân viên tư vấn IT.")
    add_label(doc, "Trình duyệt B", "Đăng nhập `demo.manager@itsolution.local` / `123456` - vai trò Trưởng phòng tư vấn.")
    add_label(doc, "Hồ sơ dùng chung", "`Demo - Server và NAS backup cho Logistics Minh Long`.")

    two_browser_steps = [
        ("A1 - Nhân viên mở hồ sơ", "Trình duyệt A vào QLKH -> Khách hàng và cơ hội -> bấm hồ sơ Minh Long.", "Em đang đứng ở vai trò nhân viên tư vấn, người trực tiếp phụ trách khách hàng Minh Long."),
        ("A2 - Nhân viên gửi báo cáo", "Kéo xuống chatter -> bấm Log note -> nhập nội dung báo cáo mẫu -> Post/Send.", "Nhân viên gửi báo cáo ngay trên hồ sơ cơ hội để trưởng phòng xem được đầy đủ ngữ cảnh."),
        ("B1 - Trưởng phòng kiểm tra", "Trình duyệt B vào QLCV/Công việc và SLA hoặc mở lại hồ sơ Minh Long.", "Trưởng phòng đăng nhập bằng tài khoản khác, chức vụ khác, để xem công việc cần duyệt và báo cáo nhân viên vừa gửi."),
        ("B2 - Trưởng phòng phản hồi", "Ở chatter hoặc ghi chú công việc, nhập: `Đã nhận báo cáo, yêu cầu Presales kiểm tra phương án và cập nhật SLA trước khi gửi báo giá.`", "Trưởng phòng phản hồi lại trong hệ thống, thay vì trao đổi ngoài hệ thống."),
        ("A3 - Nhân viên nhận phản hồi", "Quay lại trình duyệt A, tải lại hồ sơ Minh Long nếu cần, kiểm tra phản hồi của trưởng phòng.", "Nhân viên thấy phản hồi và tiếp tục xử lý theo chỉ đạo, chứng minh hai tài khoản phối hợp trên cùng dữ liệu."),
        ("Kết thúc - Audit log", "Mở Nhật ký thao tác để chỉ dấu vết thao tác.", "Hệ thống lưu được lịch sử, người thao tác và quy trình xử lý. Đây là đặc trưng quản trị của ERP.")
    ]
    for title, action, speech in two_browser_steps:
        add_heading(doc, title, level=3)
        add_label(doc, "Thao tác", action)
        add_label(doc, "Lời thoại", speech)

    add_heading(doc, "4. Nội dung nhập mẫu khi quay")
    add_label(doc, "Log note nhân viên", "Báo cáo trưởng phòng: khách Minh Long cần phương án server và NAS backup, đã có nhu cầu kỹ thuật, đề nghị duyệt bước khảo sát/thiết kế giải pháp.")
    add_label(doc, "Phản hồi trưởng phòng", "Đã nhận báo cáo, yêu cầu Presales kiểm tra phương án và cập nhật SLA trước khi gửi báo giá.")
    add_label(doc, "AI phân tích nhu cầu", "Khách hàng có 80 nhân sự, Wi-Fi tầng 4 yếu, cần tách mạng khách và mạng nội bộ, muốn có báo giá trong tuần này.")
    add_label(doc, "AI hỏi nhanh", "Có bao nhiêu công việc quá hạn?")

    add_heading(doc, "5. Câu kết video")
    doc.add_paragraph(
        "Như vậy hệ thống đã thể hiện đủ 3 mức: mức 1 có dữ liệu nền, tài khoản và phân quyền; "
        "mức 2 có quy trình QLKH ánh xạ sang QLCV với công việc và SLA; mức 3 có AI, báo cáo, "
        "hiệu quả nhân viên và nhật ký thao tác để hỗ trợ quản trị."
    )
    doc.save(DOC_OUT)
    return DOC_OUT


if __name__ == "__main__":
    images = build_images()
    doc = build_doc(images)
    print(doc)
    for p, _ in images:
        print(p)

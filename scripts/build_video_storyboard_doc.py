from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(r"C:\Users\Long\OneDrive\Documents\Odoo\HN-QTDN-17-01-N1-upload")
IMG = ROOT / "image"
EVID = IMG / "evidence_real"
ASSETS = IMG / "poster_assets"
OUT = EVID / "Kich_ban_quay_video_gioi_thieu_QLKH_QLCV.docx"


BLUE = "1F4E9D"
DARK = "17365D"
LIGHT_BLUE = "E8EEF8"
LIGHT_ORANGE = "FFF2CC"
LIGHT_GREEN = "E2F0D9"
LIGHT_RED = "FCE4D6"
GRAY = "F2F4F7"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_text(cell, text, bold=False, color=None, size=10):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run(text)
    r.bold = bold
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = RGBColor.from_string(color)


def add_tagged_paragraph(doc, tag, text, fill=GRAY):
    table = doc.add_table(rows=1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.columns[0].width = Cm(3.0)
    table.columns[1].width = Cm(13.2)
    table.cell(0, 0).width = Cm(3.0)
    table.cell(0, 1).width = Cm(13.2)
    set_cell_shading(table.cell(0, 0), fill)
    set_cell_shading(table.cell(0, 1), "FFFFFF")
    set_cell_text(table.cell(0, 0), tag, bold=True, color=DARK, size=10)
    set_cell_text(table.cell(0, 1), text, size=10)
    for cell in table.rows[0].cells:
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    doc.add_paragraph()


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(item)


def add_numbered(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Number")
        p.add_run(item)


def add_image(doc, path, caption, width=6.2):
    if not path.exists():
        add_tagged_paragraph(doc, "Ảnh thiếu", f"Không tìm thấy ảnh: {path}", LIGHT_RED)
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Inches(width))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = cap.add_run(caption)
    run.italic = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(90, 90, 90)


def add_scene(doc, no, title, duration, image_path, image_caption, thao_tac, loi_thoai, diem_nhan=None):
    doc.add_heading(f"Cảnh {no}. {title}", level=1)
    add_tagged_paragraph(doc, "Thời lượng", duration, LIGHT_BLUE)
    add_image(doc, image_path, image_caption, width=6.15)
    add_tagged_paragraph(doc, "Thao tác quay", thao_tac, LIGHT_GREEN)
    add_tagged_paragraph(doc, "Lời thoại", loi_thoai, LIGHT_ORANGE)
    if diem_nhan:
        add_tagged_paragraph(doc, "Điểm chốt", diem_nhan, GRAY)


def build_doc():
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)

    styles = doc.styles
    styles["Normal"].font.name = "Calibri"
    styles["Normal"].font.size = Pt(11)
    styles["Normal"].paragraph_format.space_after = Pt(6)
    styles["Normal"].paragraph_format.line_spacing = 1.18
    for style_name, size, color in [
        ("Heading 1", 15, BLUE),
        ("Heading 2", 13, BLUE),
        ("Heading 3", 12, DARK),
    ]:
        st = styles[style_name]
        st.font.name = "Calibri"
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = RGBColor.from_string(color)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("KỊCH BẢN QUAY VIDEO GIỚI THIỆU MODULE QLKH - QLCV")
    r.bold = True
    r.font.size = Pt(20)
    r.font.color.rgb = RGBColor.from_string(DARK)
    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    s = sub.add_run("Dùng để quay demo báo cáo: giới thiệu module, chứng minh 3 mức, kiểm thử quy trình bằng 2 tài khoản")
    s.italic = True
    s.font.size = Pt(10)

    doc.add_heading("1. Tổng quan video", level=1)
    add_tagged_paragraph(
        doc,
        "Mục tiêu",
        "Video cần chứng minh hệ thống không chỉ có giao diện, mà có nghiệp vụ rõ: QLKH nhận khách hàng/cơ hội, QLCV xử lý công việc nội bộ, QLNS làm nền nhân sự, AI/báo cáo/audit là phần mở rộng mức 3.",
        LIGHT_BLUE,
    )
    add_tagged_paragraph(
        doc,
        "Cấu trúc video",
        "Phần 1: đăng nhập admin để giới thiệu module và dữ liệu. Phần 2: trình bày 3 mức đạt được. Phần 3: đăng nhập 2 tài khoản khác nhau để test quy trình nhân viên tư vấn gửi báo cáo và trưởng phòng theo dõi/duyệt.",
        LIGHT_GREEN,
    )
    add_tagged_paragraph(
        doc,
        "Câu mở đầu",
        "Em xin trình bày hệ thống ERP phục vụ phòng tư vấn bán giải pháp, thiết bị IT. Hệ thống gồm hai module chính là QLKH và QLCV, có kế thừa dữ liệu nhân sự nền từ QLNS để ánh xạ người phụ trách, tài khoản và phân quyền.",
        LIGHT_ORANGE,
    )

    doc.add_heading("2. Tài khoản dùng khi quay", level=1)
    table = doc.add_table(rows=1, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    headers = ["Vai trò", "Tài khoản", "Mật khẩu", "Chức vụ", "Dùng để quay cảnh"]
    for i, h in enumerate(headers):
        set_cell_shading(table.cell(0, i), LIGHT_BLUE)
        set_cell_text(table.cell(0, i), h, bold=True, color=DARK, size=9)
    rows = [
        ["Admin", "admin", "admin", "Quản trị hệ thống", "Giới thiệu module, dữ liệu, phân quyền, menu"],
        ["Nhân viên tư vấn", "demo.sales3.it@itsolution.local", "123456", "Tư vấn IT", "Ghi nhu cầu, gửi báo cáo/ghi chú"],
        ["Trưởng phòng", "demo.manager@itsolution.local", "123456", "Trưởng phòng tư vấn", "Xem báo cáo, duyệt/phản hồi, kiểm tra SLA"],
        ["Presales dự phòng", "demo.presales@itsolution.local", "123456", "Kỹ sư Presales", "Nếu muốn quay thêm cảnh nhận việc kỹ thuật"],
    ]
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            set_cell_text(cells[i], val, size=8)

    doc.add_page_break()

    add_scene(
        doc,
        "1",
        "Mở thư mục dự án và nêu phạm vi sản phẩm",
        "45-60 giây",
        ASSETS / "kien_truc_tong_the_QLKH_QLCV_clean.png",
        "Ảnh gợi ý: kiến trúc tổng thể để mở đầu trước khi vào Odoo.",
        "Mở thư mục dự án, chỉ vào `custom_addons/it_solution_crm` và `custom_addons/nhan_su`, sau đó mở ảnh kiến trúc hoặc poster.",
        "Đầu tiên em giới thiệu cấu trúc dự án. Phần em phát triển tập trung vào module `it_solution_crm`, trong đó có QLKH và QLCV. Module `nhan_su` là dữ liệu nền để biết nhân viên nào phụ trách khách hàng, công việc và tài khoản Odoo tương ứng. Lý do em trình bày từ thư mục dự án là để chứng minh đây là module cài vào Odoo thật, không chỉ là màn hình demo rời.",
        "Chốt: nói rõ đề tài là phòng tư vấn bán giải pháp/thết bị IT, không nói chung chung là CRM.",
    )

    add_scene(
        doc,
        "2",
        "Đăng nhập admin và giới thiệu vai trò admin",
        "45 giây",
        IMG / "qlkh_pipeline.png",
        "Ảnh gợi ý: màn hình admin nhìn thấy pipeline QLKH.",
        "Đăng nhập `admin/admin`, vào module QLKH. Chỉ thanh menu: Khách hàng và cơ hội, Phiên tư vấn, AI phân tích nhu cầu, Hồ sơ AI đã xử lý, Hiệu quả nhân viên, Báo cáo, Nhật ký thao tác.",
        "Ở bước đầu em dùng tài khoản admin. Admin không đại diện cho nhân viên bán hàng, mà là người quản trị hệ thống ERP. Admin dùng để kiểm tra module đã cài, menu đã có, dữ liệu demo đã nạp và quyền người dùng đã được cấu hình. Sau phần giới thiệu, em sẽ chuyển sang tài khoản nhân viên thật để kiểm thử nghiệp vụ.",
        "Chốt: admin chỉ để giới thiệu và cấu hình, không dùng admin để chứng minh quy trình nhân viên.",
    )

    add_scene(
        doc,
        "3",
        "Chứng minh mức 1: dữ liệu nền QLNS và phân quyền",
        "60 giây",
        EVID / "evidence_muc1_qlns_nhan_su_nen_tang.png",
        "Ảnh gợi ý: dữ liệu nhân sự nền dùng để ánh xạ người phụ trách.",
        "Từ admin mở QLNS hoặc nêu nhanh file tài khoản kiểm thử trong module: `custom_addons/it_solution_crm/docs/TAI_KHOAN_KIEM_THU_QLKH_QLCV.md`.",
        "Mức 1 của hệ thống là có dữ liệu nền và module chạy được trong Odoo. Ở đây em kế thừa nền nhân sự từ module QLNS: mỗi nhân viên có hồ sơ nhân sự và được gắn với tài khoản Odoo. Nhờ đó QLKH biết ai là nhân viên tư vấn, QLCV biết ai nhận công việc Presales, còn trưởng phòng có quyền xem và duyệt.",
        "Chốt: mức 1 = có module, có model dữ liệu, có nhân sự nền, có tài khoản và phân quyền.",
    )

    add_scene(
        doc,
        "4",
        "Chứng minh mức 2: quy trình nghiệp vụ QLKH",
        "75 giây",
        EVID / "evidence_muc2_qlkh_chi_tiet_co_hoi_va_lich_su.png",
        "Ảnh gợi ý: chi tiết cơ hội QLKH và lịch sử trao đổi.",
        "Mở một cơ hội, ví dụ `Demo - Thiết bị văn phòng BlueStart` hoặc `Demo - Server và NAS backup cho Logistics Minh Long`. Chỉ các trường: khách hàng, doanh thu, nhân viên tư vấn, tab tư vấn giải pháp IT, lịch sử.",
        "Mức 2 là có quy trình nghiệp vụ cụ thể. Với QLKH, đầu vào là khách hàng và cơ hội tư vấn thiết bị IT. Nhân viên tư vấn ghi nhu cầu, xác định nhóm giải pháp, người phụ trách, Presales và trạng thái xử lý. Lịch sử trao đổi ở dưới giúp chứng minh các bước thay đổi trạng thái đều có dấu vết.",
        "Chốt: QLKH không chỉ là danh sách khách hàng; nó là nơi bắt đầu quy trình tư vấn.",
    )

    add_scene(
        doc,
        "5",
        "Chứng minh mức 2: QLKH ánh xạ sang QLCV",
        "75 giây",
        EVID / "evidence_muc2_qlcv_cong_viec_sla_mapping_crm.png",
        "Ảnh gợi ý: công việc QLCV có liên kết từ cơ hội QLKH và SLA.",
        "Từ cơ hội QLKH chuyển sang QLCV, mở công việc liên quan. Chỉ các trường: người được giao, deadline, trạng thái nghiệp vụ, SLA, nguồn liên kết CRM.",
        "Sau khi nhu cầu khách hàng được ghi nhận ở QLKH, phần xử lý nội bộ được chuyển sang QLCV. QLCV quản lý các công việc như liên hệ lần đầu, khảo sát hiện trạng, thiết kế phương án, chờ phê duyệt và gửi báo giá. Nhờ đó hệ thống tách rõ đầu vào kinh doanh và phần xử lý công việc nội bộ.",
        "Chốt: đây là điểm quan trọng nhất của nghiệp vụ: QLKH sinh/gắn việc sang QLCV.",
    )

    add_scene(
        doc,
        "6",
        "Chứng minh mức 3: AI hỗ trợ và báo cáo quản trị",
        "90 giây",
        ASSETS / "ai_tro_ly_va_phan_tich.png",
        "Ảnh gợi ý: AI phân tích nhu cầu, gắn kết quả vào QLKH/QLCV, hỏi nhanh dữ liệu.",
        "Mở menu AI phân tích nhu cầu hoặc Trợ lý AI hỏi nhanh. Sau đó mở thêm báo cáo/hiệu quả nhân viên/nhật ký thao tác nếu quay đủ thời gian.",
        "Mức 3 là phần mở rộng hỗ trợ quản trị. AI ở đây không thay thế nhân viên, mà giúp đọc nhanh nội dung trao đổi với khách hàng, phân loại nhu cầu, gợi ý câu hỏi cần xác minh và tra cứu nhanh dữ liệu nội bộ như công việc quá hạn. Kết quả AI được gắn lại vào hồ sơ QLKH và công việc QLCV, nên nó phục vụ trực tiếp quy trình chứ không đứng riêng lẻ.",
        "Chốt: mức 3 = AI, dashboard/báo cáo, hiệu quả nhân viên, audit log.",
    )

    add_scene(
        doc,
        "7",
        "Chứng minh mức 3: báo cáo, biểu đồ, nhật ký thao tác",
        "60-75 giây",
        ASSETS / "bao_cao_bieu_do_model_that.png",
        "Ảnh gợi ý: báo cáo tổng hợp từ model thật.",
        "Mở Báo cáo QLKH, Hiệu quả nhân viên tư vấn hoặc Nhật ký thao tác. Chỉ số liệu tổng: cơ hội, công việc, SLA, AI xử lý, nhật ký.",
        "Phần báo cáo lấy từ model thật của hệ thống, không phải số liệu gõ lên poster. Quản lý có thể xem số cơ hội IT, số công việc, trạng thái SLA, AI đã xử lý bao nhiêu hồ sơ và nhật ký thao tác. Đây là cơ sở để đánh giá hiệu quả vận hành của phòng tư vấn.",
        "Chốt: báo cáo dùng để chứng minh dữ liệu vận hành, không chỉ giao diện.",
    )

    doc.add_page_break()
    doc.add_heading("3. Kịch bản test quy trình bằng 2 tài khoản", level=1)
    add_tagged_paragraph(
        doc,
        "Bối cảnh test",
        "Dùng 2 trình duyệt khác nhau trên cùng máy. Trình duyệt 1 đăng nhập nhân viên tư vấn `demo.sales3.it@itsolution.local`. Trình duyệt 2 đăng nhập trưởng phòng `demo.manager@itsolution.local`. Cùng làm trên hồ sơ `Demo - Server và NAS backup cho Logistics Minh Long`.",
        LIGHT_BLUE,
    )

    add_scene(
        doc,
        "8",
        "Tài khoản nhân viên tư vấn: mở hồ sơ khách hàng/cơ hội",
        "60 giây",
        EVID / "evidence_muc2_qlkh_pipeline_doanh_thu_that.png",
        "Ảnh gợi ý: pipeline QLKH có doanh thu/cơ hội thật.",
        "Ở trình duyệt 1, đăng nhập `demo.sales3.it@itsolution.local` / `123456`. Vào QLKH, tìm cơ hội `Demo - Server và NAS backup cho Logistics Minh Long`.",
        "Bây giờ em chuyển sang tài khoản nhân viên tư vấn. Tài khoản này không có ý nghĩa quản trị hệ thống, mà đóng vai người trực tiếp làm việc với khách hàng. Nhân viên mở danh sách cơ hội, chọn hồ sơ khách hàng cần xử lý và kiểm tra nhu cầu tư vấn IT.",
        "Chốt: bắt đầu quy trình bằng vai trò nghiệp vụ thật, không phải admin.",
    )

    add_scene(
        doc,
        "9",
        "Nhân viên tư vấn ghi báo cáo/gửi thông tin cho trưởng phòng",
        "75 giây",
        EVID / "evidence_muc2_qlkh_chi_tiet_co_hoi_va_lich_su.png",
        "Ảnh gợi ý: hồ sơ cơ hội và vùng lịch sử/chatter để ghi nhận trao đổi.",
        "Trong hồ sơ cơ hội, bấm `Log note` hoặc ghi chú ở chatter. Nội dung gợi ý: `Báo cáo trưởng phòng: khách Minh Long cần phương án server và NAS backup, đã có nhu cầu kỹ thuật, đề nghị duyệt bước khảo sát/thiết kế giải pháp.`",
        "Tại đây nhân viên tư vấn gửi báo cáo ngay trên hồ sơ cơ hội. Ý nghĩa là thông tin trao đổi không nằm ngoài hệ thống như chat riêng, mà được lưu cùng khách hàng, cơ hội và lịch sử xử lý. Khi trưởng phòng đăng nhập, trưởng phòng có thể nhìn lại báo cáo này và ra quyết định tiếp theo.",
        "Chốt: chứng minh trao đổi nội bộ gắn với hồ sơ nghiệp vụ.",
    )

    add_scene(
        doc,
        "10",
        "Tài khoản trưởng phòng: xem báo cáo và công việc cần duyệt",
        "75 giây",
        EVID / "evidence_muc2_qlcv_cong_viec_sla_mapping_crm.png",
        "Ảnh gợi ý: công việc QLCV gắn với cơ hội và trạng thái SLA.",
        "Ở trình duyệt 2, đăng nhập `demo.manager@itsolution.local` / `123456`. Vào QLCV hoặc mở lại hồ sơ QLKH. Tìm công việc/hồ sơ Minh Long đang ở bước chờ phê duyệt.",
        "Em đăng nhập bằng tài khoản trưởng phòng. Vai trò này không trực tiếp nhập nhu cầu ban đầu, mà xem báo cáo của nhân viên, kiểm tra công việc liên quan, deadline và SLA. Nếu phương án đã đủ thông tin, trưởng phòng có thể duyệt; nếu thiếu, trưởng phòng phản hồi lại cho nhân viên hoặc Presales.",
        "Chốt: chứng minh khác biệt quyền và trách nhiệm giữa nhân viên tư vấn và trưởng phòng.",
    )

    add_scene(
        doc,
        "11",
        "Trưởng phòng phản hồi/duyệt và hệ thống để lại dấu vết",
        "60-75 giây",
        EVID / "evidence_muc3_nhat_ky_thao_tac_audit.png",
        "Ảnh gợi ý: nhật ký thao tác/audit trail.",
        "Trưởng phòng ghi phản hồi ở chatter hoặc cập nhật trạng thái duyệt. Sau đó mở Nhật ký thao tác để chỉ dấu vết hệ thống.",
        "Sau khi trưởng phòng thao tác, hệ thống lưu lại lịch sử. Đây là phần quan trọng khi vận hành doanh nghiệp: không chỉ biết kết quả cuối cùng, mà còn biết ai đã xử lý, xử lý lúc nào, chuyển trạng thái ra sao. Nhật ký này giúp kiểm soát quy trình và giảm việc xử lý ngoài hệ thống.",
        "Chốt: kết thúc quy trình bằng dấu vết quản trị, đúng yêu cầu ERP.",
    )

    add_scene(
        doc,
        "12",
        "Kết luận video",
        "45 giây",
        ASSETS / "giao_dien_ung_dung_collage.png",
        "Ảnh gợi ý: tổng hợp giao diện QLKH, QLCV, AI, báo cáo, nhật ký.",
        "Quay lại màn hình tổng hợp hoặc poster, kết luận ngắn.",
        "Tóm lại, hệ thống của em gồm QLKH và QLCV cho phòng tư vấn bán giải pháp/thết bị IT. QLKH quản lý khách hàng, cơ hội và nhu cầu. QLCV quản lý công việc nội bộ, Presales, SLA và phê duyệt. QLNS là nền nhân sự để phân công đúng người. Hệ thống đã thể hiện ba mức: có dữ liệu và phân quyền nền, có quy trình nghiệp vụ QLKH-QLCV, và có phần mở rộng AI, báo cáo, nhật ký để hỗ trợ quản trị.",
        "Chốt: nói lại 3 mức bằng một câu rõ ràng trước khi dừng quay.",
    )

    doc.add_page_break()
    doc.add_heading("4. Checklist trước khi bấm quay", level=1)
    add_bullets(
        doc,
        [
            "Docker/Odoo đã chạy và truy cập được `http://127.0.0.1:8069`.",
            "Chuẩn bị 2 trình duyệt: một trình duyệt cho nhân viên tư vấn, một trình duyệt cho trưởng phòng.",
            "Không demo toàn bộ bằng admin. Admin chỉ dùng phần giới thiệu/cấu hình.",
            "Mở sẵn file tài khoản kiểm thử: `custom_addons/it_solution_crm/docs/TAI_KHOAN_KIEM_THU_QLKH_QLCV.md`.",
            "Khi nói về 3 mức, luôn gắn với bằng chứng: QLNS/phân quyền, QLKH-QLCV/SLA, AI-báo cáo-nhật ký.",
            "Nếu thao tác thật bị chậm, vẫn giữ lời thoại theo kịch bản và chuyển sang ảnh minh chứng trong tài liệu này.",
        ],
    )

    doc.add_heading("5. Câu trả lời nhanh nếu thầy hỏi", level=1)
    q_table = doc.add_table(rows=1, cols=2)
    q_table.style = "Table Grid"
    q_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(["Câu thầy có thể hỏi", "Cách trả lời ngắn"]):
        set_cell_shading(q_table.cell(0, i), LIGHT_BLUE)
        set_cell_text(q_table.cell(0, i), h, bold=True, color=DARK, size=9)
    qa = [
        ("Admin trong video là ai?", "Admin là quản trị hệ thống ERP, dùng để cài module, cấu hình user, phân quyền và kiểm tra dữ liệu. Nghiệp vụ thật được demo bằng tài khoản nhân viên."),
        ("QLKH và QLCV khác nhau thế nào?", "QLKH quản lý đầu vào khách hàng/cơ hội/nhu cầu. QLCV quản lý công việc xử lý nội bộ, Presales, SLA và phê duyệt."),
        ("Tại sao cần QLNS?", "QLNS là nền nhân sự để ánh xạ người phụ trách, tài khoản Odoo và phân quyền cho QLKH/QLCV."),
        ("AI dùng làm gì?", "AI hỗ trợ phân tích nhu cầu, gợi ý câu hỏi xác minh, hỏi nhanh dữ liệu nội bộ và kết quả được gắn lại vào QLKH/QLCV."),
        ("Ba mức đạt được là gì?", "Mức 1: dữ liệu nền, module, phân quyền. Mức 2: quy trình QLKH ánh xạ QLCV. Mức 3: AI, báo cáo, hiệu quả nhân viên và nhật ký thao tác."),
    ]
    for q, a in qa:
        cells = q_table.add_row().cells
        set_cell_text(cells[0], q, bold=True, size=9)
        set_cell_text(cells[1], a, size=9)

    doc.core_properties.title = "Kịch bản quay video giới thiệu module QLKH - QLCV"
    doc.core_properties.subject = "Storyboard demo nghiệp vụ Odoo QLKH QLCV"
    doc.core_properties.author = "HN-QTDN-17-01-N1"
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build_doc()

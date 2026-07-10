from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(r"C:\Users\Long\OneDrive\Documents\Odoo\HN-QTDN-17-01-N1-upload")
IMG = ROOT / "image"
STEPS = IMG / "video_steps" / "annotated"
EVID = IMG / "evidence_real"
OUT = EVID / "Kich_ban_quay_video_2_phan_Admin_va_2_Vai.docx"


BLUE = RGBColor(31, 78, 157)
DARK = RGBColor(23, 54, 93)
RED = RGBColor(190, 30, 45)


def heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    for r in p.runs:
        r.font.color.rgb = BLUE
        r.font.bold = True
    return p


def label(doc, title, text):
    p = doc.add_paragraph()
    r = p.add_run(title + ": ")
    r.bold = True
    r.font.color.rgb = DARK
    p.add_run(text)
    return p


def add_img(doc, filename, caption=None):
    path = STEPS / filename
    if path.exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(path), width=Inches(6.55))
        if caption:
            c = doc.add_paragraph(caption)
            c.alignment = WD_ALIGN_PARAGRAPH.CENTER
            c.runs[0].italic = True
            c.runs[0].font.size = Pt(9)


def step(doc, title, image, thao_tac, loi_thoai):
    heading(doc, title, level=2)
    add_img(doc, image)
    label(doc, "Thao tác quay", thao_tac)
    label(doc, "Lời thoại đọc theo", loi_thoai)


def build():
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Inches(0.7)
    sec.bottom_margin = Inches(0.7)
    sec.left_margin = Inches(0.78)
    sec.right_margin = Inches(0.78)
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("KỊCH BẢN QUAY VIDEO MODULE QLKH - QLCV")
    r.bold = True
    r.font.size = Pt(19)
    r.font.color.rgb = DARK

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sr = sub.add_run("Bản gọn gồm 2 phần: Admin giới thiệu hệ thống và diễn 2 vai nhân viên - trưởng phòng")
    sr.italic = True
    sr.font.size = Pt(10)

    label(doc, "Thời lượng gợi ý", "8-12 phút.")
    label(doc, "Thông điệp chính", "QLKH quản lý khách hàng/cơ hội/nhu cầu; QLCV quản lý công việc nội bộ, SLA và phê duyệt; QLNS là nền nhân sự; AI, báo cáo và audit log là phần mở rộng mức 3.")

    heading(doc, "PHẦN 1 - VAI TRÒ ADMIN: GIỚI THIỆU MODULE VÀ CHỨNG MINH 3 MỨC", level=1)
    label(doc, "Tài khoản", "`admin` / `admin`.")
    label(doc, "Mục tiêu phần này", "Admin không đại diện cho nhân viên nghiệp vụ. Admin dùng để giới thiệu module, dữ liệu, phân quyền, menu và chứng minh hệ thống đạt đủ 3 mức.")
    label(doc, "Câu mở đầu", "Em xin trình bày hệ thống ERP phục vụ phòng tư vấn bán giải pháp, thiết bị IT. Hệ thống tập trung vào hai module QLKH và QLCV, kế thừa dữ liệu nhân sự nền từ QLNS để ánh xạ người phụ trách và phân quyền.")

    step(
        doc,
        "1.1. Đăng nhập admin và mở danh sách module",
        "01_admin_chon_module.png",
        "Đăng nhập `admin/admin`. Bấm biểu tượng app góc trái, chỉ ra các module QLNS, QLKH, QLCV.",
        "Ở phần đầu em dùng tài khoản admin để giới thiệu tổng quan. Admin là người quản trị hệ thống ERP, dùng để kiểm tra module đã cài, menu đã có, dữ liệu demo và phân quyền người dùng.",
    )
    step(
        doc,
        "1.2. Mức 1 - QLNS làm nền nhân sự và tài khoản",
        "02_muc1_qlns_nhan_su.png",
        "Ở QLNS, chỉ danh sách nhân viên và cột email tài khoản đăng nhập.",
        "Mức 1 thể hiện hệ thống có dữ liệu nền: nhân viên tư vấn, Presales, trưởng phòng và tài khoản Odoo tương ứng. Dữ liệu này giúp QLKH và QLCV biết ai phụ trách hồ sơ, ai nhận việc và ai có quyền duyệt.",
    )
    step(
        doc,
        "1.3. Mức 2 - QLKH quản lý pipeline khách hàng/cơ hội",
        "03_qlkh_chon_ho_so_minh_long.png",
        "Vào QLKH, chỉ pipeline cơ hội. Bấm hồ sơ `Demo - Server và NAS backup cho Logistics Minh Long`.",
        "QLKH là đầu vào của quy trình nghiệp vụ: ghi nhận khách hàng, cơ hội và nhu cầu tư vấn thiết bị IT. Em chọn hồ sơ Minh Long vì hồ sơ này có nhân viên phụ trách, công việc liên quan và bước chờ phê duyệt.",
    )
    step(
        doc,
        "1.4. Mức 2 - Chi tiết hồ sơ, pipeline xử lý và công việc liên quan",
        "04_qlkh_chi_tiet_va_chatter.png",
        "Trong hồ sơ Minh Long, chỉ các nút nghiệp vụ, pipeline, Salesperson và số công việc liên quan.",
        "Trong hồ sơ có người phụ trách là nhân viên tư vấn, có pipeline nghiệp vụ từ mới, khảo sát, thiết kế giải pháp đến chờ phê duyệt, gửi báo giá và khách đồng ý. Đây là bằng chứng QLKH không chỉ là danh sách khách hàng, mà là quy trình tư vấn.",
    )
    step(
        doc,
        "1.5. Mức 2 - QLKH ánh xạ sang QLCV",
        "06_qlcv_cong_viec_lien_ket_sla.png",
        "Mở QLCV/Công việc và SLA, chỉ các cột công việc, cơ hội CRM, trạng thái, SLA, người phụ trách.",
        "Sau khi nhu cầu được ghi nhận ở QLKH, phần xử lý nội bộ được quản lý ở QLCV. Mỗi công việc có người được giao, deadline, SLA và liên kết về cơ hội CRM. Đây là điểm nối nghiệp vụ giữa QLKH và QLCV.",
    )
    step(
        doc,
        "1.6. Mức 3 - AI hỗ trợ phân tích nhu cầu",
        "07_ai_nhap_va_phan_tich_nhu_cau.png",
        "Mở menu AI phân tích nhu cầu, chỉ ô nhập nội dung và nút AI phân tích. Có thể nhập mẫu trong ảnh.",
        "Mức 3 là phần mở rộng hỗ trợ quản trị. AI giúp đọc nhanh nội dung trao đổi với khách, phân loại nhu cầu, gợi ý câu hỏi xác minh và kết quả được gắn lại vào hồ sơ QLKH/QLCV.",
    )
    step(
        doc,
        "1.7. Mức 3 - Báo cáo, hiệu quả nhân viên và nhật ký thao tác",
        "09_truong_phong_xem_hieu_qua.png",
        "Mở Hiệu quả nhân viên tư vấn hoặc Báo cáo QLKH, sau đó có thể mở Nhật ký thao tác.",
        "Quản lý có thể xem hiệu quả nhân viên, số cơ hội, trạng thái xử lý và dữ liệu vận hành. Đây là phần giúp hệ thống phục vụ quản trị chứ không chỉ nhập liệu.",
    )
    step(
        doc,
        "1.8. Chốt phần admin bằng audit log",
        "10_nhat_ky_thao_tac_audit.png",
        "Mở Nhật ký thao tác, chỉ các dòng log có model, hành động, người thao tác.",
        "Nhật ký thao tác chứng minh hệ thống có dấu vết quản trị: ai thao tác, thao tác gì, trên dữ liệu nào. Đây là đặc trưng quan trọng của hệ thống ERP.",
    )

    doc.add_page_break()
    heading(doc, "PHẦN 2 - KỊCH BẢN DIỄN 2 VAI: NHÂN VIÊN TƯ VẤN VÀ TRƯỞNG PHÒNG", level=1)
    label(doc, "Cách quay", "Dùng 2 trình duyệt khác nhau. Ví dụ: Chrome thường cho nhân viên tư vấn, Edge hoặc Chrome ẩn danh cho trưởng phòng. Không dùng cùng một trình duyệt vì Odoo sẽ dùng chung session.")
    add_img(doc, "11_kich_ban_2_trinh_duyet.png")
    label(doc, "Trình duyệt A", "`demo.sales3.it@itsolution.local` / `123456` - Vũ Đức Huy, Nhân viên tư vấn IT.")
    label(doc, "Trình duyệt B", "`demo.manager@itsolution.local` / `123456` - Lê Thu Hà, Trưởng phòng tư vấn.")
    label(doc, "Hồ sơ dùng chung", "`Demo - Server và NAS backup cho Logistics Minh Long`.")
    label(doc, "Mục tiêu phần này", "Chứng minh hai tài khoản có chức vụ khác nhau phối hợp trên cùng hồ sơ nghiệp vụ: nhân viên gửi báo cáo, trưởng phòng xem và phản hồi/duyệt, hệ thống lưu dấu vết.")

    step(
        doc,
        "2.1. Trình duyệt A - Nhân viên tư vấn mở hồ sơ Minh Long",
        "03_qlkh_chon_ho_so_minh_long.png",
        "Ở trình duyệt A, đăng nhập nhân viên tư vấn. Vào QLKH -> Khách hàng và cơ hội -> bấm hồ sơ Minh Long.",
        "Bây giờ em chuyển sang tài khoản nhân viên tư vấn. Đây là người trực tiếp làm việc với khách hàng, mở hồ sơ Minh Long để cập nhật tình hình tư vấn.",
    )
    step(
        doc,
        "2.2. Trình duyệt A - Nhân viên ghi Log note báo cáo",
        "05_nhan_vien_log_note_bao_cao.png",
        "Kéo xuống cuối form, bấm Log note, nhập: `Báo cáo trưởng phòng: khách Minh Long cần phương án server và NAS backup, đã có nhu cầu kỹ thuật, đề nghị duyệt bước khảo sát/thiết kế giải pháp.` Sau đó bấm Post/Send.",
        "Nhân viên gửi báo cáo ngay trên hồ sơ cơ hội. Ý nghĩa là thông tin trao đổi được lưu cùng khách hàng và quy trình, không nằm rời rạc ngoài hệ thống.",
    )
    step(
        doc,
        "2.3. Trình duyệt B - Trưởng phòng xem báo cáo/công việc",
        "06_qlcv_cong_viec_lien_ket_sla.png",
        "Ở trình duyệt B, đăng nhập trưởng phòng. Mở QLCV/Công việc và SLA hoặc mở chính hồ sơ Minh Long để xem nội dung nhân viên gửi.",
        "Trưởng phòng đăng nhập bằng tài khoản khác và chức vụ khác. Vai trò này không nhập nhu cầu ban đầu, mà xem báo cáo, kiểm tra công việc, deadline, SLA và tình trạng phê duyệt.",
    )
    heading(doc, "2.4. Trình duyệt B - Trưởng phòng phản hồi", level=2)
    add_img(doc, "12_noi_dung_tuong_tac_2_tai_khoan.png")
    label(doc, "Thao tác quay", "Ở chatter hoặc ghi chú công việc, nhập: `Đã nhận báo cáo, yêu cầu Presales kiểm tra phương án và cập nhật SLA trước khi gửi báo giá.`")
    label(doc, "Lời thoại đọc theo", "Trưởng phòng phản hồi lại ngay trong hệ thống. Điều này chứng minh module hỗ trợ phối hợp nội bộ giữa nhân viên tư vấn và quản lý, thay vì xử lý bằng trao đổi ngoài.")
    heading(doc, "2.5. Trình duyệt A - Nhân viên nhận phản hồi và tiếp tục xử lý", level=2)
    label(doc, "Thao tác quay", "Quay lại trình duyệt A, tải lại hồ sơ Minh Long nếu cần, kiểm tra phản hồi của trưởng phòng trong chatter/hoạt động.")
    label(doc, "Lời thoại đọc theo", "Nhân viên thấy phản hồi của trưởng phòng và tiếp tục xử lý theo chỉ đạo. Như vậy cùng một hồ sơ có thể được nhiều vai trò phối hợp xử lý, đúng bản chất quy trình nghiệp vụ.")
    heading(doc, "2.6. Kết thúc bằng nhật ký thao tác", level=2)
    add_img(doc, "10_nhat_ky_thao_tac_audit.png")
    label(doc, "Thao tác quay", "Mở Nhật ký thao tác để chốt dấu vết hệ thống.")
    label(doc, "Lời thoại đọc theo", "Cuối cùng em mở nhật ký thao tác để chứng minh hệ thống lưu được ai thao tác, thao tác gì và trên dữ liệu nào. Đây là bằng chứng quy trình được vận hành trong ERP, không phải chỉ là giao diện.")

    heading(doc, "Câu kết video", level=1)
    p = doc.add_paragraph()
    p.add_run("Tóm lại, hệ thống đã thể hiện đủ 3 mức: ").bold = True
    p.add_run("mức 1 có dữ liệu nền, tài khoản và phân quyền; mức 2 có quy trình QLKH ánh xạ sang QLCV với công việc và SLA; mức 3 có AI, báo cáo, hiệu quả nhân viên và nhật ký thao tác. Phần test bằng 2 trình duyệt chứng minh quy trình có nhiều vai trò phối hợp thật: nhân viên tư vấn gửi báo cáo, trưởng phòng xem và phản hồi/duyệt.")

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()

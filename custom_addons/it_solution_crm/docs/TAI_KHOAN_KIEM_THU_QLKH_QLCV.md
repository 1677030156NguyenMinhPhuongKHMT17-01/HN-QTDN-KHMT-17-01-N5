# Danh sách tài khoản kiểm thử module QLKH - QLCV

Tài liệu này dùng để báo cáo và kiểm thử nghiệp vụ trên hệ thống Odoo.
Module nghiệp vụ chính: `it_solution_crm` - quản lý khách hàng, cơ hội tư vấn IT, công việc tư vấn, SLA, AI hỗ trợ và nhật ký thao tác.

## Thông tin đăng nhập chung

- Địa chỉ Odoo local: `http://127.0.0.1:8069`
- Database demo: `it_solution_crm_demo`
- Tài khoản quản trị hệ thống: `admin`
- Mật khẩu quản trị hệ thống: `admin`

## Danh sách tài khoản nghiệp vụ

| STT | Tài khoản đăng nhập | Mật khẩu | Nhân sự / Tên hiển thị | Chức vụ nghiệp vụ | Nhóm quyền chính | Vai trò khi kiểm thử |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `demo.sales.it@itsolution.local` | `123456` | Nguyễn Minh Anh - Kinh doanh CNTT | Nhân viên kinh doanh CNTT | QLKH - Nhân viên tư vấn | Tiếp nhận khách hàng, tạo/cập nhật cơ hội, ghi nhu cầu, theo dõi lịch sử tư vấn |
| 2 | `demo.sales2.it@itsolution.local` | `123456` | Phạm Quỳnh Trang - Tư vấn giải pháp | Nhân viên tư vấn giải pháp | QLKH - Nhân viên tư vấn | Kiểm thử tình huống nhân viên tư vấn thứ hai, phân biệt người phụ trách và lịch sử trao đổi |
| 3 | `demo.sales3.it@itsolution.local` | `123456` | Vũ Đức Huy - Tư vấn giải pháp | Nhân viên tư vấn giải pháp | QLKH - Nhân viên tư vấn | Gửi báo cáo/ghi chú cho trưởng phòng trên hồ sơ cơ hội, theo dõi công việc liên quan |
| 4 | `demo.presales@itsolution.local` | `123456` | Trần Hoàng Nam - Kỹ sư giải pháp | Kỹ sư giải pháp | QLCV - Kỹ sư giải pháp | Nhận công việc khảo sát, lập phương án kỹ thuật, cập nhật tiến độ và SLA |
| 5 | `demo.presales2@itsolution.local` | `123456` | Đặng Quốc Bảo - Kỹ sư giải pháp | Kỹ sư giải pháp | QLCV - Kỹ sư giải pháp | Kiểm thử phân công công việc cho nhân sự kỹ sư giải pháp khác nhau |
| 6 | `demo.manager@itsolution.local` | `123456` | Lê Thu Hà - Trưởng phòng | Trưởng phòng tư vấn giải pháp CNTT | Quản lý tư vấn giải pháp CNTT | Duyệt phương án, xem báo cáo, theo dõi hiệu quả nhân viên, giám sát toàn bộ hồ sơ/công việc |

## Ý nghĩa phân quyền

### Admin hệ thống

Tài khoản `admin/admin` đại diện cho người quản trị Odoo, không phải nhân viên nghiệp vụ hằng ngày.
Admin dùng để:

- Cài đặt/nâng cấp module.
- Tạo tài khoản người dùng.
- Gán nhóm quyền.
- Kiểm tra dữ liệu, log, menu, security rule.
- Chạy kiểm thử tổng thể khi cần can thiệp cấu hình.

Khi báo cáo, không nên nói admin là nhân viên bán hàng. Nên nói: admin là người quản trị hệ thống ERP, dùng để cấu hình và kiểm thử toàn quyền.

### Nhân viên tư vấn IT

Nhân viên tư vấn là người làm việc chính trên QLKH:

- Tiếp nhận thông tin khách hàng.
- Tạo hồ sơ khách hàng/cơ hội.
- Ghi nhu cầu thiết bị IT.
- Sử dụng AI phân tích nhu cầu ban đầu.
- Chuyển thông tin sang Presales khi cần khảo sát/tư vấn kỹ thuật.
- Ghi chú, gửi báo cáo, trao đổi với trưởng phòng qua chatter/activity.

### Kỹ sư Presales

Presales là người làm việc chính trên QLCV:

- Nhận công việc sinh ra từ cơ hội QLKH.
- Khảo sát hiện trạng.
- Đề xuất phương án kỹ thuật.
- Cập nhật tiến độ công việc và trạng thái SLA.
- Phản hồi lại cho nhân viên tư vấn và trưởng phòng.

### Trưởng phòng tư vấn

Trưởng phòng là người quản lý quy trình:

- Xem danh sách cơ hội và công việc.
- Kiểm tra báo cáo của nhân viên.
- Duyệt hoặc từ chối phương án.
- Theo dõi hiệu quả nhân viên tư vấn.

Trưởng phòng không dùng để xem nhật ký hệ thống. Nhật ký thao tác là phần kiểm tra kỹ thuật/quản trị, chỉ tài khoản admin hệ thống được mở.

## Nhóm quyền trong module

| Nhóm quyền | Mã kỹ thuật | Dùng cho |
| --- | --- | --- |
| QLKH - Nhân viên tư vấn | `it_solution_crm.group_it_solution_user` | Nhân viên sales/tư vấn IT |
| QLCV - Kỹ sư giải pháp | `it_solution_crm.group_it_solution_presales` | Kỹ sư phân tích, khảo sát, thiết kế giải pháp |
| Quản lý tư vấn giải pháp CNTT | `it_solution_crm.group_it_solution_manager` | Trưởng phòng/quản lý nghiệp vụ |

## Kịch bản kiểm thử nhanh với 2 trình duyệt

### Kịch bản 1: Nhân viên tư vấn gửi báo cáo cho trưởng phòng

1. Trình duyệt 1 đăng nhập: `demo.sales3.it@itsolution.local` / `123456`.
2. Mở module QLKH.
3. Vào hồ sơ cơ hội: `Máy chủ và lưu trữ sao lưu NAS cho Logistics Minh Long`.
4. Ghi log note/chatter: nội dung báo cáo nhu cầu, tình trạng tư vấn và đề nghị trưởng phòng duyệt.
5. Trình duyệt 2 đăng nhập: `demo.manager@itsolution.local` / `123456`.
6. Mở cùng hồ sơ hoặc vào QLCV để xem công việc phê duyệt.
7. Kiểm tra trưởng phòng thấy được nội dung trao đổi/báo cáo và công việc liên quan.

Kết quả cần đạt: chứng minh hai tài khoản nhân viên và quản lý có thể trao đổi trên cùng hồ sơ nghiệp vụ, không phải admin tự thao tác tất cả.

### Kịch bản 2: QLKH ánh xạ sang QLCV

1. Đăng nhập nhân viên tư vấn.
2. Mở một cơ hội QLKH có nhu cầu giải pháp CNTT.
3. Kiểm tra tab tư vấn giải pháp CNTT: nhóm giải pháp, nhu cầu kỹ thuật, nhân sự phụ trách, kỹ sư giải pháp, trưởng phòng duyệt.
4. Đăng nhập tài khoản kỹ sư giải pháp.
5. Mở QLCV và tìm công việc liên quan đến cơ hội.
6. Cập nhật trạng thái công việc, tiến độ, SLA hoặc ghi chú xử lý.

Kết quả cần đạt: chứng minh QLKH không chỉ lưu khách hàng, mà sinh/gắn việc xử lý sang QLCV.

### Kịch bản 3: Trưởng phòng duyệt và theo dõi

1. Đăng nhập trưởng phòng: `demo.manager@itsolution.local`.
2. Vào QLCV, mở công việc đang chờ phê duyệt.
3. Xem người thực hiện, deadline, SLA và nội dung phương án.
4. Duyệt hoặc ghi phản hồi.
5. Vào báo cáo/hiệu quả nhân viên để xem tình hình xử lý của phòng.
6. Đăng nhập admin nếu cần kiểm chứng nhật ký thao tác hệ thống.

Kết quả cần đạt: chứng minh cấp quản lý có chức năng giám sát và phê duyệt; admin có chức năng truy vết nhật ký hệ thống.

## Cách giải thích ngắn khi thầy hỏi

Đề tài xây dựng hai module QLKH và QLCV cho phòng tư vấn bán giải pháp/thiết bị CNTT.
QLKH quản lý đầu vào kinh doanh: khách hàng, cơ hội, nhu cầu, AI phân tích và lịch sử trao đổi.
QLCV quản lý phần xử lý nội bộ: giao việc cho kỹ sư giải pháp, theo dõi tiến độ, cam kết SLA, phê duyệt và nhật ký thao tác.

QLNS là nền tảng nhân sự ban đầu, dùng để biết mỗi công việc/cơ hội thuộc về nhân viên nào và tài khoản Odoo nào.
Quản trị viên chỉ dùng để cấu hình hệ thống; khi trình diễn nghiệp vụ phải dùng tài khoản nhân viên tư vấn, kỹ sư giải pháp và trưởng phòng.


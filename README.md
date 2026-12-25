<img src="docs/logo/dnu_logo.png" alt="Trường Đại học Đại Nam" width="72">

# Quản lý khách hàng và công việc cho phòng tư vấn giải pháp CNTT

**Nhóm 5 · HN-QTDN-KHMT-17-01-N5 · Khoa Công nghệ thông tin, Trường Đại học Đại Nam**

Dự án kết nối **quản lý khách hàng (QLKH)** và **quản lý công việc (QLCV)** trên Odoo 20 Community. Khi một khách hàng cần triển khai Wi-Fi, camera hoặc máy chủ, nhân viên kinh doanh ghi nhu cầu vào cơ hội. Kỹ sư tiếp nhận việc khảo sát và thiết kế, trưởng phòng duyệt phương án, còn khách hàng xem báo giá và gửi phản hồi qua cổng riêng. Từ hồ sơ ban đầu, nhóm tư vấn có thể lần theo người phụ trách, tài liệu đã gửi và công việc còn chờ xử lý.

Dự án kế thừa nền tảng Business Internship của FIT-DNU và phân hệ nhân sự. Phần phát triển chính của nhóm nằm trong [module tích hợp QLKH – QLCV](custom_addons/it_solution_crm). Người muốn trải nghiệm lần đầu có thể bắt đầu ở [hướng dẫn chạy](#chạy-trên-ubuntu-wsl-2) hoặc [kịch bản demo](#kịch-bản-demo).

## Từ nhu cầu đến bàn giao

| Bước | Người thực hiện | Kết quả trong hệ thống |
| --- | --- | --- |
| 1. Tiếp nhận | Nhân viên kinh doanh | Tạo cơ hội, ghi nguồn khách và nhu cầu. Hệ thống chấm điểm tiềm năng, hỗ trợ phân bổ và tạo việc liên hệ ban đầu. |
| 2. Tư vấn và khảo sát | Kinh doanh, kỹ sư Presales | Ghi phiên tư vấn, phản hồi và lịch hẹn tiếp. Với hồ sơ cần khảo sát, đặt lịch và theo dõi công việc khảo sát trong QLCV. |
| 3. Thiết kế và duyệt | Presales, trưởng phòng | Lập phương án kỹ thuật, gửi duyệt hoặc yêu cầu chỉnh sửa. Công việc liên kết cho biết bước nào đang chờ và ai phụ trách. |
| 4. Báo giá | Kinh doanh, khách hàng | Theo dõi ngày hẹn gửi, ghi nhận báo giá đã gửi và lịch liên hệ lại. Phát hành phiên bản tài liệu cho khách khi muốn lấy xác nhận. |
| 5. Bàn giao và chăm sóc | Kinh doanh, đội kỹ thuật | Ghi kết quả cơ hội, tạo việc bàn giao khi khách đồng ý, theo dõi lịch sử mua hàng, lịch chăm sóc và khiếu nại. |

[Sơ đồ nghiệp vụ của đồ án (PDF)](docs/business-flow/Nhom01_BusinessFlow_QLKH_QLCV_IT.pdf)

## Các phân hệ

### QLKH – khách hàng và cơ hội

- **Hồ sơ khách hàng 360°** tập hợp thông tin liên hệ, lịch sử mua hàng và hợp đồng, cơ hội, phiên tư vấn, công việc và hoạt động chăm sóc liên quan. Lịch sử mua hàng được quản lý bằng bản ghi nghiệp vụ riêng của module.
- **Quy trình bán hàng** dùng thẻ cơ hội kéo thả qua sáu giai đoạn: *Khách hàng tiềm năng → Đã liên hệ → Đang tư vấn → Đang đàm phán → Thành công hoặc Thất bại*. Mỗi cơ hội có điểm tiềm năng, hạng A/B/C và người phụ trách kinh doanh, kỹ thuật.
- **Phiên tư vấn** ghi nhận kênh, thời lượng, nhu cầu, phương án trao đổi, kết quả mua, đánh giá của khách và lịch hẹn tiếp theo. Màn hình thẻ giúp nhân viên đọc lịch sử trước khi gọi lại.
- **Chăm sóc sau tư vấn** gồm nhật ký cuộc gọi, lịch chăm sóc định kỳ, nhắc gọi lại, email chăm sóc, tiếp nhận khiếu nại và theo dõi hạn phản hồi.

### QLCV – dự án và công việc

- Mỗi dự án tư vấn có thể gắn với cơ hội CRM. Thẻ dự án hiển thị thành viên, tỷ lệ hoàn thành và số việc trễ hạn; bấm vào chỉ báo trễ hạn để xem các việc liên quan.
- Bảng công việc có năm cột **Chưa thực hiện, Đang thực hiện, Chờ duyệt, Hoàn thành, Quá hạn**. Nhóm làm việc có người phụ trách chính, người phối hợp và người duyệt. Công việc hỗ trợ giao việc con, checklist, tệp đính kèm và ghi giờ tư vấn thực tế.
- Lịch công việc và biểu đồ Gantt giúp xem lịch theo thời gian. Quản lý sử dụng cảnh báo sắp đến hạn, quá hạn, báo cáo SLA và hiệu suất nhân viên để điều phối lại công việc.

### QLNS – nhân sự và phân quyền

[Module nhân sự](custom_addons/nhan_su) quản lý nhân viên, đơn vị, chức vụ, quá trình công tác và bằng cấp, chứng chỉ. Liên kết giữa hồ sơ nhân viên và tài khoản Odoo cho phép theo dõi cùng một người trong phân công tư vấn, dự án và báo cáo. Hệ thống phân biệt vai trò kinh doanh, kỹ sư Presales, trưởng phòng, quản trị viên và khách hàng portal. Dữ liệu demo có các tài khoản theo vai trò để kiểm tra phân quyền. [Danh sách tài khoản và kịch bản đăng nhập](custom_addons/it_solution_crm/docs/TAI_KHOAN_KIEM_THU_QLKH_QLCV.md)

### Trợ lý AI, cảnh báo và báo cáo

| Chức năng | Cách sử dụng kết quả |
| --- | --- |
| Phân tích nhu cầu và hỏi đáp | Từ nội dung khách cung cấp, gợi ý nhóm giải pháp, nhu cầu kỹ thuật và việc cần khảo sát. Chatbot tra cứu dữ liệu nghiệp vụ theo quyền của người dùng; các hồ sơ được phân tích có màn hình tra cứu riêng. |
| Dự báo khả năng chốt | Trong cơ hội, tính lại ước lượng từ các hồ sơ cùng nhóm giải pháp, điểm tiềm năng, phiên tư vấn, tiến độ và phản hồi về báo giá. Kết quả kèm căn cứ, rủi ro và ngày nên liên hệ. |
| Cảnh báo trễ hẹn báo giá | So sánh ngày hẹn với số bước khảo sát, thiết kế, phê duyệt và lập báo giá còn lại. Từ dashboard có thể mở công việc đang vướng trước khi lỡ cam kết với khách. |
| Hiệu quả nguồn khách | So sánh số cơ hội thắng, thua và giờ tư vấn đã ghi theo nguồn. Chỉ số giờ trên một hợp đồng thắng tính cả công sức dành cho hồ sơ thua, loại trừ việc bàn giao. |
| Phân tích khách hàng | Theo dõi nhóm VIP, khách mới và quay lại, tỷ lệ thắng trên cơ hội đã đóng, doanh thu dự báo cho tháng hiện tại và hai tháng tiếp theo. Danh sách khách có nguy cơ rời bỏ hiển thị lý do để lên lịch chăm sóc. |

Các chức năng AI có chế độ xử lý nội bộ. Để dùng mô hình ngoài, cấu hình endpoint tương thích Chat Completions, API key và tên model trong cài đặt của module. Google Calendar dùng mã lịch và access token để đồng bộ khảo sát; Telegram dùng bot token và chat ID cho thông báo công việc. [Hướng dẫn cấu hình và thử trợ lý AI](docs/AI_ASSISTANT_SETUP.md)

### Cổng khách hàng

Trên một cơ hội, chọn đúng liên hệ đã được cấp tài khoản portal, mở tab **Cổng khách hàng**, bật chia sẻ rồi phát hành tài liệu. Khách đăng nhập để xem tiến độ, lịch khảo sát, công việc và các phiên bản **phương án kỹ thuật, báo giá, biên bản nghiệm thu**. Khách có thể xác nhận hoặc yêu cầu chỉnh sửa phiên bản hiện hành. Phản hồi được lưu trên hồ sơ; yêu cầu chỉnh sửa tạo hoạt động nhắc xử lý trên công việc tư vấn. [Mở cổng khách hàng trên máy đang chạy Odoo](http://localhost:8069/my/it-consulting)

## Chạy trên Ubuntu WSL 2

Chuẩn bị Ubuntu WSL 2 có Git, quyền dùng `sudo` và systemd để khởi động PostgreSQL. Trong terminal Ubuntu, chạy:

```bash
mkdir -p ~/ttdn
cd ~/ttdn
git clone https://github.com/1677030156NguyenMinhPhuongKHMT17-01/HN-QTDN-KHMT-17-01-N5.git
cd HN-QTDN-KHMT-17-01-N5
./start.sh
```

Nếu đã có bản sao, mở terminal ngay trong thư mục dự án rồi chạy `./start.sh`. Lần đầu, script chuẩn bị PostgreSQL, môi trường Python 3.12 trong `venv/`, cài thư viện, nạp tiếng Việt, hai module và dữ liệu demo. Cấu hình mặc định dùng database `it_solution_crm_demo` và cổng `8069`. Giữ terminal mở khi sử dụng. [Đăng nhập Odoo](http://localhost:8069/web/login)

| Lệnh | Khi dùng |
| --- | --- |
| `./status.sh` | Kiểm tra Odoo của bản sao này đang chạy hay đã dừng. |
| `./stop.sh` | Dừng tiến trình từ một terminal khác. |
| `./restart.sh` | Khởi động lại dịch vụ khi thay đổi mã Python. |

**Sau khi lấy code có thay đổi model, view hoặc dữ liệu module**, chạy trong đúng thư mục WSL dùng để khởi động Odoo. Tham số `-u` cập nhật cấu trúc và giao diện vào database đã cài.

```bash
git pull --ff-only
./stop.sh
venv/bin/python odoo-bin.py -c odoo-wsl.conf -d it_solution_crm_demo -u nhan_su,it_solution_crm --no-http --stop-after-init && ./start.sh
```

Nếu cổng bị chiếm, xem `./status.sh` và `http_port` trong `odoo-wsl.conf`. Nếu Odoo không kết nối được PostgreSQL, kiểm tra bằng `pg_isready`. Khi gặp lỗi thiếu bảng hoặc cột sau khi pull, kiểm tra database đang dùng và thực hiện bước cập nhật module ở trên.

### Phương án Docker

- **Cả Odoo và PostgreSQL trong container:** từ thư mục dự án chạy `docker compose -f docker-compose.local.yml up -d`. Cấu hình dùng image `odoo:20`, PostgreSQL 16, gắn `custom_addons/` vào Odoo và mở web tại cổng 8069. Dùng `docker compose -f docker-compose.local.yml logs -f odoo` để theo dõi khởi tạo. [Cấu hình đầy đủ](docker-compose.local.yml)
- **Chỉ PostgreSQL trong container:** chạy `docker compose up -d --wait`. Odoo chạy từ mã nguồn sẽ kết nối PostgreSQL qua `127.0.0.1:5431`; dùng `odoo.conf.template` làm mẫu cấu hình. [Cấu hình PostgreSQL](docker-compose.yml) · [Cấu hình mẫu của Odoo](odoo.conf.template)

## Kịch bản demo

1. Đăng nhập bằng tài khoản kinh doanh, tạo cơ hội triển khai Wi-Fi và ghi nguồn khách. Phân tích nhu cầu, đặt ngày hẹn báo giá rồi xác minh nhu cầu khảo sát.
2. Dùng tài khoản Presales mở công việc khảo sát liên kết, cập nhật tiến độ và giờ thực tế. Hoàn thành khảo sát, nhập phương án và gửi trưởng phòng phê duyệt.
3. Sau khi duyệt, ghi nhận gửi báo giá. Bật chia sẻ và phát hành báo giá cho đúng liên hệ khách hàng. Dùng cửa sổ riêng đăng nhập portal, mở tài liệu và yêu cầu chỉnh sửa.
4. Quay lại CRM xem phản hồi, mở công việc liên quan, tính lại dự báo chốt. Trên dashboard trưởng phòng, đối chiếu SLA, tiến độ dự án và chi phí thời gian theo nguồn khách.

## Mã nguồn và kiểm thử

| Đường dẫn | Nội dung |
| --- | --- |
| [odoo/](odoo/) và [addons/](addons/) | Lõi Odoo và các ứng dụng nền như CRM, Project, Mail, Calendar, Portal. |
| [custom_addons/it_solution_crm/](custom_addons/it_solution_crm/) | Model Python, controller HTTP/JSON-RPC, giao diện XML, dashboard Owl, SCSS, quy tắc truy cập, tác vụ định kỳ, dữ liệu demo và bản dịch. |
| [custom_addons/nhan_su/](custom_addons/nhan_su/) | Dữ liệu gốc về nhân sự và giao diện quản lý nhân viên. |
| [scripts/](scripts/) | Tiện ích quản lý tiến trình và công cụ chuẩn bị tài liệu trình diễn. |
| [docs/](docs/) và [image/evidence_real/](image/evidence_real/) | Sơ đồ nghiệp vụ, phân tích kiến trúc, ảnh minh chứng và kịch bản quay demo. |

Bộ kiểm thử bao phủ tự động hóa CRM, phân bổ và AI, dự án và SLA, chăm sóc khách hàng, phân quyền và hành trình khách phản hồi trên portal. Để chạy riêng bộ test của module sau khi đã thiết lập môi trường WSL, dùng một database kiểm thử mới và cổng HTTP khác với phiên demo:

```bash
venv/bin/python odoo-bin.py -c odoo-wsl.conf -d it_solution_crm_test -i nhan_su,it_solution_crm --with-demo --test-tags /it_solution_crm --http-port=8079 --stop-after-init
```

[Các bài kiểm thử](custom_addons/it_solution_crm/tests/) · [Phân tích phần kế thừa và phần phát triển](docs/analysis/AUDIT_AND_GAP_QLKH_QLCV.md) · [Poster giới thiệu đồ án](image/Poster_QLKH_QLCV_A3_Print_v3.pdf)

## Nguồn gốc và giấy phép

Dự án phát triển từ [FIT-DNU Business Internship](https://github.com/FIT-DNU/Business-Internship) của Khoa Công nghệ thông tin, Trường Đại học Đại Nam. Hai module tùy chỉnh khai báo giấy phép LGPL-3. Thông tin bản quyền của nền tảng và các thành phần đi kèm nằm trong [LICENSE](LICENSE) và [COPYRIGHT](COPYRIGHT).

<img src="docs/logo/dnu_logo.png" alt="Logo Trường Đại học Đại Nam" width="72">

# Business Internship

**Nền tảng ERP thực hành cho học phần Hội nhập và QT phần mềm DN**

Dự án của Khoa Công nghệ thông tin, Trường Đại học Đại Nam, xây dựng trên **Odoo 20 Community**. Sinh viên có thể chạy hệ thống trên máy cá nhân, thực hành các quy trình nghiệp vụ và phát triển module Odoo.

[Khoa Công nghệ thông tin](https://dainam.edu.vn/vi/khoa/khoa-cong-nghe-thong-tin) · [Trường Đại học Đại Nam](https://dainam.edu.vn) · [AIoTLab](https://www.facebook.com/DNUAIoTLab)

## Bắt đầu trên Ubuntu WSL 2

Trên Windows, cài [Ubuntu của Canonical từ Microsoft Store](https://apps.microsoft.com/detail/9pdxgncfsczv). Kiểm tra bằng `wsl -l -v` trong PowerShell. Dòng Ubuntu cần hiển thị `VERSION 2`. [Hướng dẫn WSL của Microsoft](https://learn.microsoft.com/windows/wsl/install)

Trong cửa sổ Ubuntu, cài Git nếu máy chưa có.

```bash
sudo apt update
sudo apt install -y git
```

Clone nhánh mặc định và chạy nền tảng.

```bash
mkdir -p ~/ttdn
cd ~/ttdn
git clone https://github.com/FIT-DNU/Business-Internship.git
cd Business-Internship
./start.sh
```

Lần đầu, [`start.sh`](start.sh) cài các gói hệ thống còn thiếu, tạo môi trường Python 3.12, chuẩn bị PostgreSQL và cài các module `nhan_su,it_solution_crm` trên cơ sở dữ liệu `it_solution_crm_demo` (hoặc chạy trực tiếp bằng Docker Odoo 20 qua `docker compose -f docker-compose.local.yml up -d`). Nhập mật khẩu Ubuntu nếu `sudo` yêu cầu.

Khi thấy `HTTP service running`, mở [trang đăng nhập Odoo](http://localhost:8069/web/login). Tài khoản ban đầu của cơ sở dữ liệu mới là `admin` / `admin`. Đổi mật khẩu sau lần đăng nhập đầu tiên.

## Quản lý Odoo trong Ubuntu

Chạy các lệnh sau từ thư mục repo. Nếu đã clone trước khi có bộ script này, chạy `git pull --ff-only` để lấy bản mới.

| Lệnh | Công dụng |
| --- | --- |
| [`./start.sh`](start.sh) | Cài các thành phần còn thiếu khi cần và chạy Odoo trong Terminal. |
| [`./status.sh`](status.sh) | Xem Odoo đang chạy, đang khởi tạo hay đã dừng. |
| [`./stop.sh`](stop.sh) | Dừng phiên Odoo của repo này. Có thể chạy từ một Terminal Ubuntu khác. |
| [`./restart.sh`](restart.sh) | Dừng phiên hiện tại rồi khởi động lại Odoo trong Terminal. |

Dùng `Ctrl+C` trong Terminal đang chạy Odoo hoặc `./stop.sh` trước khi đóng cửa sổ. Nếu đã đóng cửa sổ mà Odoo vẫn chạy, mở lại Ubuntu, vào thư mục repo và chạy `./stop.sh`. PostgreSQL và dữ liệu thực hành vẫn sẵn sàng cho lần chạy sau.

## Module thực hành

| Module | Nội dung |
| --- | --- |
| [Nhân sự](addons/nhan_su) | Quản lý hồ sơ nhân viên, đơn vị, chức vụ, lịch sử công tác và chứng chỉ. |
| [Quản lý văn bản](addons/quan_ly_van_ban) | Theo dõi văn bản đến, văn bản đi và danh mục loại văn bản. |
| [Auto Backup](addons/auto_backup) | Cấu hình lịch sao lưu cơ sở dữ liệu vào máy cục bộ hoặc qua SFTP. |
| [MuK Backend Theme](addons/muk_web_theme) | Giao diện quản trị và thanh điều hướng cho Odoo Community. |

## Cập nhật bản đã cài

Chạy các lệnh sau trong thư mục repo để nạp lại định nghĩa giao diện của hai module nghiệp vụ trên cơ sở dữ liệu hiện có.

```bash
git pull --ff-only
./stop.sh
./venv/bin/python odoo-bin.py -c odoo-wsl.conf \
  -u nhan_su,quan_ly_van_ban --no-http --stop-after-init
./start.sh
```

Nếu chỉ sửa một module trong đồ án, truyền tên module đó cho `-u`. Tệp `odoo-wsl.conf` là cấu hình cục bộ do script tạo.

## Xử lý lỗi thường gặp

| Triệu chứng | Cách kiểm tra |
| --- | --- |
| Cổng `8069` đang được dùng | Thử `./status.sh` và `./stop.sh` trong thư mục repo đang chạy Odoo. Nếu cổng thuộc ứng dụng khác, đổi `http_port` trong `odoo-wsl.conf` rồi dùng cổng mới trên trình duyệt. |
| Odoo báo lỗi kết nối PostgreSQL | Trong Ubuntu, chạy `pg_isready`. Nếu dịch vụ chưa chạy, dùng `sudo systemctl start postgresql`. |
| Ubuntu báo chưa chạy systemd | Kiểm tra distro đang dùng WSL 2 và làm theo [hướng dẫn bật systemd](https://learn.microsoft.com/windows/wsl/systemd). |

<details>
<summary>Dùng PostgreSQL trong Docker</summary>

Phương án này dùng [Docker Compose](docker-compose.yml) cho PostgreSQL 16 và chạy Odoo từ mã nguồn, hoặc dùng [docker-compose.local.yml](docker-compose.local.yml) để chạy cả PostgreSQL 16 và `odoo:20` trong Docker. Chuẩn bị Docker Compose v2, Python 3.12 và các thư viện hệ thống theo [tài liệu cài đặt Odoo 20](https://www.odoo.com/documentation/20.0/administration/on_premise/source.html).

```bash
# Hoặc chạy trực tiếp bằng Docker (odoo:20 + postgres:16-alpine):
docker compose -f docker-compose.local.yml up -d

# Hoặc chạy từ mã nguồn với PostgreSQL trong Docker:
python3.12 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
docker compose up -d --wait
cp -n odoo.conf.template odoo.conf

python odoo-bin.py -c odoo.conf -d it_solution_crm_demo \
  --with-demo -i nhan_su,it_solution_crm \
  --stop-after-init
python odoo-bin.py -c odoo.conf -d it_solution_crm_demo
```

Compose mở PostgreSQL tại `127.0.0.1:5431`. Nếu dùng chức năng sao lưu, hãy cài `pg_dump` cùng phiên bản chính với PostgreSQL.

</details>

## Bài tập lớn: Tích hợp QLKH - QLCV cho phòng tư vấn giải pháp IT

### Đề tài và phạm vi

Nhóm chọn cặp module **Quản lý khách hàng + Quản lý công việc** theo yêu cầu bài tập lớn. Bối cảnh nghiệp vụ là phòng tư vấn giải pháp IT, nơi mọi tương tác với khách hàng như tiếp nhận nhu cầu, tư vấn, khảo sát, thiết kế giải pháp, phê duyệt và báo giá được chuyển hóa thành các đầu việc cụ thể để theo dõi trong QLCV.

Các module tham gia:

- `nhan_su` (`custom_addons/nhan_su`): HRM, dữ liệu gốc về nhân viên, đơn vị, chức vụ và tài khoản Odoo của nhân viên.
- `it_solution_crm` (`custom_addons/it_solution_crm`): phân hệ tích hợp QLKH - QLCV IT, mở rộng `crm.lead`, `project.task`, `project.project`.
- Module chuẩn Odoo: `crm`, `project`, `mail`, `calendar`.

### Nguồn kế thừa và cải tiến

Sản phẩm được phát triển trên nền tảng ERP/Odoo do Khoa CNTT cung cấp trong kho học phần FIT-DNU Business-Internship (đã nâng cấp từ Odoo 15 lên **Odoo 20.0**). Nhóm kế thừa platform gốc và module HRM `nhan_su`, sau đó bổ sung module `it_solution_crm` để tích hợp QLKH, QLCV, HRM, tự động hóa quy trình và AI/API ngoài.

Các cải tiến chính:

- Bổ sung quy trình tư vấn giải pháp IT end-to-end trên hồ sơ khách hàng/cơ hội CRM.
- Liên kết nhân sự HRM với tài khoản Odoo qua `nhan_vien.user_id`.
- Tự động sinh/cập nhật công việc QLCV từ các bước xử lý QLKH.
- Theo dõi SLA, trạng thái nghiệp vụ, người phụ trách và nhật ký thao tác.
- Tích hợp AI phân tích nhu cầu khách hàng, Google Calendar cho lịch khảo sát và Telegram cho cảnh báo công việc.

### Đối chiếu tiêu chí mức độ hoàn thiện

- **Mức 1 - Tích hợp hệ thống:** Đạt. QLKH/QLCV dùng HRM `nhan_su` làm nguồn dữ liệu nhân sự gốc thông qua `nhan_vien.user_id`.
- **Mức 2 - Tự động hóa quy trình:** Đạt. Các sự kiện như tạo cơ hội, xác minh nhu cầu, đặt lịch khảo sát, gửi phê duyệt, phê duyệt, gửi báo giá và khách đồng ý tự động tạo/cập nhật task QLCV.
- **Mức 3 - AI & External API:** Có triển khai. Hệ thống có AI phân tích nhu cầu, cấu hình endpoint tương thích OpenAI Chat Completions, đồng bộ Google Calendar và gửi thông báo Telegram.

### Audit Code và Gap Analysis

Tài liệu đánh giá hiện trạng, phần kế thừa và phần phát triển mới:

`docs/analysis/AUDIT_AND_GAP_QLKH_QLCV.md`

### Luồng nghiệp vụ bắt buộc

Sơ đồ happy path end-to-end được lưu tại:

`docs/business-flow/Nhom01_BusinessFlow_QLKH_QLCV_IT.pdf`

Luồng mô tả quá trình từ khi khách hàng gửi nhu cầu đến khi Sales/Presales xử lý, trưởng phòng phê duyệt, hệ thống tạo task QLCV, theo dõi SLA, tích hợp HRM và đánh dấu các điểm AI/API.

### Kịch bản kiểm thử nhanh

1. **Không cần khảo sát:** tạo cơ hội thiết bị văn phòng, AI phân tích nhu cầu, xác minh nhu cầu, thiết kế giải pháp, gửi phê duyệt, duyệt, gửi báo giá, khách đồng ý.
2. **Cần khảo sát:** tạo cơ hội Wi-Fi/camera/server, bật cần khảo sát hiện trạng, xác minh nhu cầu, kiểm tra task khảo sát trong QLCV, hoàn thành khảo sát để chuyển sang thiết kế giải pháp.
3. **Phê duyệt và SLA:** gửi phương án cho trưởng phòng, kiểm tra task phê duyệt trong QLCV, duyệt/từ chối, theo dõi task báo giá, follow-up và cảnh báo quá hạn SLA.

### Trợ lý AI hỏi nhanh

Menu `QLKH > Trợ lý AI hỏi nhanh` hỗ trợ tra cứu cơ hội, doanh thu, phân công HRM, công việc và SLA bằng hội thoại. Trợ lý chạy được bằng dữ liệu nội bộ khi chưa có API key và tự chuyển sang LLM/API ngoài khi được cấu hình.

Hướng dẫn cấu hình và kiểm thử: `docs/AI_ASSISTANT_SETUP.md`.

## Bài tập lớn sinh viên

- [Khóa 15](docs/projects/K15/README.md)
- [Khóa 16](docs/projects/K16/README.md)
- [Khóa 17](docs/projects/K17/README.md)

## Giấy phép và ghi công

Xem [LICENSE](LICENSE) và [COPYRIGHT](COPYRIGHT) của mã nguồn. Giao diện MuK và các module phụ thuộc được lấy từ [MuK IT 20.0](https://github.com/muk-it/odoo-modules/tree/974a74e57b678c82d976fa1addc96a7aa5203e54).

© 2024 AIoTLab, Khoa Công nghệ thông tin, Trường Đại học Đại Nam.

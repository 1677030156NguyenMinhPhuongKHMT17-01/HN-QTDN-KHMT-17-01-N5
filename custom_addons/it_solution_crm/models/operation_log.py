import json

from odoo import api, fields, models


class ItOperationLog(models.Model):
    _name = "it.operation.log"
    _description = "Nhật ký thao tác nghiệp vụ phòng tư vấn IT"
    _order = "occurred_at desc, id desc"
    _rec_name = "record_name"

    occurred_at = fields.Datetime("Thời điểm", required=True, readonly=True, default=fields.Datetime.now)
    user_id = fields.Many2one("res.users", "Người thao tác", required=True, readonly=True)
    employee_id = fields.Many2one("nhan_vien", "Nhân viên phụ trách", readonly=True)
    action = fields.Selection(
        [
            ("create", "Tạo mới"),
            ("update", "Cập nhật"),
            ("state", "Chuyển trạng thái"),
            ("complete", "Hoàn thành"),
            ("message", "Ghi chú/trao đổi"),
        ],
        string="Thao tác", required=True, readonly=True,
    )
    model_name = fields.Char("Mô hình", required=True, readonly=True, index=True)
    record_id = fields.Integer("ID bản ghi", required=True, readonly=True, index=True)
    record_name = fields.Char("Tên bản ghi", readonly=True)
    detail = fields.Text("Chi tiết kỹ thuật (JSON)", readonly=True)
    model_label = fields.Char("Phân hệ", compute="_compute_readable_summary")
    detail_summary = fields.Char("Nội dung thao tác", compute="_compute_readable_summary")

    _MODEL_LABELS = {
        "crm.lead": "Khách hàng & Cơ hội",
        "res.partner": "Khách hàng 360°",
        "it.customer.purchase": "Lịch sử mua hàng",
        "it.customer.care": "Chăm sóc khách hàng",
        "it.customer.ticket": "Khiếu nại & Phản hồi",
        "it.consultation.session": "Phiên tư vấn",
        "project.task": "Công việc kỹ thuật",
        "project.project": "Dự án IT",
        "it.solution.ai.assistant": "AI phân tích",
    }

    _FIELD_LABELS = {
        "consulting_state": "Giai đoạn",
        "approval_state": "Phê duyệt",
        "it_status": "Trạng thái việc",
        "sla_status": "SLA",
        "sla_alerted": "Cảnh báo SLA",
        "state": "Trạng thái",
        "outcome": "Kết quả tư vấn",
        "purchase_outcome": "Mua hàng",
        "user_id": "Kinh doanh",
        "presales_user_id": "Kỹ sư giải pháp",
        "manager_user_id": "Trưởng phòng",
        "owner_id": "Người phụ trách",
        "salesperson_id": "Nhân viên kinh doanh",
        "lead_id": "Cơ hội",
        "it_task_kind": "Loại công việc",
        "site_survey_at": "Lịch khảo sát",
        "expected_revenue": "Doanh thu dự kiến",
        "amount": "Giá trị hợp đồng",
        "lead_score": "Điểm tiềm năng",
        "lead_grade": "Xếp hạng",
        "quotation_sent_at": "Gửi báo giá",
        "solution_summary": "Phương án kỹ thuật",
        "requirements_summary": "Nhu cầu khách hàng",
        "ai_provider_status": "AI API",
        "customer_rating": "Đánh giá",
        "probability": "Xác suất (%)",
        "access_token": "Mã truy cập portal",
        "stage_id": "Giai đoạn Kanban",
        "user_ids": "Người phụ trách",
        "date_deadline": "Hạn hoàn thành",
        "partner_id": "Khách hàng",
        "project_id": "Dự án",
        "priority": "Mức ưu tiên",
        "active": "Hiệu lực",
        "kanban_state": "Trạng thái thẻ",
        "kanban_board_status": "Cột Kanban",
        "task_group_id": "Nhóm thực hiện",
        "responsible_user_id": "Người chịu trách nhiệm chính",
        "collaborator_ids": "Người phối hợp",
        "approver_id": "Người phê duyệt",
        "planned_date_start": "Ngày bắt đầu",
        "progress_percent": "Tiến độ (%)",
        "deadline_alert_level": "Cảnh báo thời hạn",
        "approval_note": "Ý kiến phê duyệt",
        "sequence": "Thứ tự",
        "care_type": "Loại chăm sóc",
        "call_result": "Kết quả cuộc gọi",
        "callback_at": "Lịch gọi lại",
        "customer_sentiment": "Thái độ khách hàng",
        "ticket_type": "Loại phản hồi",
        "severity": "Mức độ nghiêm trọng",
        "csat_score": "Đánh giá CSAT",
    }

    _STATIC_VALUE_LABELS = {
        "approval_state": {
            "draft": "Chưa gửi",
            "pending": "Chờ phê duyệt",
            "approved": "Đã phê duyệt",
            "rejected": "Từ chối",
        },
        "it_status": {
            "pending": "Chờ xử lý",
            "in_progress": "Đang xử lý",
            "waiting_approval": "Chờ duyệt",
            "done": "Hoàn thành",
            "cancelled": "Đã hủy",
        },
        "kanban_board_status": {
            "todo": "Chưa thực hiện",
            "in_progress": "Đang thực hiện",
            "waiting_approval": "Chờ duyệt",
            "done": "Hoàn thành",
            "overdue": "Quá hạn",
        },
        "sla_status": {
            "pending": "Trong hạn",
            "overdue": "Quá hạn",
            "on_time": "Đúng hạn",
            "late": "Hoàn thành trễ",
        },
        "state": {
            "draft": "Nháp",
            "confirmed": "Đã xác nhận",
            "delivered": "Đã nghiệm thu",
            "planned": "Đã lên lịch",
            "in_progress": "Đang thực hiện",
            "waiting_customer": "Chờ khách xác nhận",
            "resolved": "Đã giải quyết",
            "closed": "Đã đóng",
            "new": "Mới tiếp nhận",
            "done": "Đã hoàn tất",
            "cancelled": "Đã hủy",
        },
        "care_type": {
            "call": "Cuộc gọi",
            "periodic_care": "Chăm sóc định kỳ",
            "callback": "Nhắc gọi lại",
            "email": "Email chăm sóc",
            "meeting": "Cuộc hẹn",
        },
        "ticket_type": {
            "complaint": "Khiếu nại",
            "technical_issue": "Sự cố kỹ thuật",
            "billing": "Báo giá / Thanh toán",
            "feedback": "Góp ý",
            "praise": "Khen ngợi",
        },
        "severity": {
            "low": "Thấp",
            "medium": "Trung bình",
            "high": "Cao",
            "critical": "Khẩn cấp",
        },
        "ai_provider_status": {
            "success": "API thành công",
            "fallback": "Chế độ dự phòng",
            "error": "Lỗi kết nối",
        },
        "lead_grade": {
            "hot": "Hạng A",
            "warm": "Hạng B",
            "cold": "Hạng C",
        },
        "strategy": {
            "stratified": "Theo hạng A/B/C",
            "round_robin": "Xoay vòng đều",
        },
    }

    @api.depends("model_name", "detail")
    def _compute_readable_summary(self):
        parsed_by_id = {}
        user_ids = set()
        lead_ids = set()
        partner_ids = set()
        for record in self:
            payload = False
            if record.detail:
                try:
                    loaded = json.loads(record.detail)
                    if isinstance(loaded, dict):
                        payload = loaded
                except (TypeError, ValueError):
                    payload = False
            parsed_by_id[record.id] = payload
            if payload:
                for key in ("user_id", "presales_user_id", "manager_user_id", "owner_id", "salesperson_id"):
                    val = payload.get(key)
                    if isinstance(val, int) and val > 0:
                        user_ids.add(val)
                if isinstance(payload.get("lead_id"), int) and payload["lead_id"] > 0:
                    lead_ids.add(payload["lead_id"])
                if isinstance(payload.get("partner_id"), int) and payload["partner_id"] > 0:
                    partner_ids.add(payload["partner_id"])

        user_names = (
            {u.id: u.name for u in self.env["res.users"].browse(sorted(user_ids)).exists()}
            if user_ids
            else {}
        )
        lead_names = (
            {l.id: l.display_name for l in self.env["crm.lead"].browse(sorted(lead_ids)).exists()}
            if lead_ids
            else {}
        )
        partner_names = (
            {p.id: p.display_name for p in self.env["res.partner"].browse(sorted(partner_ids)).exists()}
            if partner_ids
            else {}
        )

        lead_model = self.env["crm.lead"]
        session_model = self.env["it.consultation.session"]
        task_model = self.env["project.task"]
        selection_maps = {
            "consulting_state": dict(lead_model._fields["consulting_state"].selection),
            "outcome": dict(session_model._fields["outcome"].selection),
            "purchase_outcome": dict(session_model._fields["purchase_outcome"].selection),
            "it_task_kind": dict(task_model._fields["it_task_kind"].selection),
            **self._STATIC_VALUE_LABELS,
        }

        for record in self:
            record.model_label = self._MODEL_LABELS.get(record.model_name, record.model_name or "")
            payload = parsed_by_id.get(record.id)
            if not payload:
                raw_text = (record.detail or "").strip()
                record.detail_summary = (raw_text[:137] + "...") if len(raw_text) > 140 else raw_text
                continue

            if payload.get("event") == "balanced_assign":
                strategy = selection_maps["strategy"].get(
                    payload.get("strategy"), payload.get("strategy") or ""
                )
                grade = selection_maps["lead_grade"].get(
                    payload.get("lead_grade"), payload.get("lead_grade") or ""
                )
                parts = [f"Phân bổ tự động ({strategy})" if strategy else "Phân bổ tự động"]
                if payload.get("user_id") in user_names:
                    parts.append(f"Kinh doanh: {user_names[payload['user_id']]}")
                if payload.get("presales_user_id") in user_names:
                    parts.append(f"Kỹ sư giải pháp: {user_names[payload['presales_user_id']]}")
                score = payload.get("lead_score")
                if score is not None:
                    score_txt = f"{score:.0f}đ ({grade})" if grade else f"{score:.0f}đ"
                    parts.append(score_txt)
                record.detail_summary = " · ".join(parts)
                continue

            if "message" in payload:
                snippet = (payload.get("message") or "").strip().replace("\n", " ")
                record.detail_summary = (
                    f"Ghi chú: {snippet[:127]}..." if len(snippet) > 130 else f"Ghi chú: {snippet}"
                )
                continue

            items = []
            for key, value in payload.items():
                label = self._FIELD_LABELS.get(key, key)
                if key in ("user_id", "presales_user_id", "manager_user_id", "owner_id", "salesperson_id"):
                    val_text = user_names.get(value, "Chưa gán" if not value else str(value))
                elif key == "lead_id":
                    val_text = lead_names.get(value, str(value or ""))
                elif key == "partner_id":
                    val_text = partner_names.get(value, str(value or ""))
                elif key in selection_maps:
                    val_text = selection_maps[key].get(value, str(value))
                elif key == "customer_rating" and value:
                    val_text = f"{value}/5"
                elif key == "expected_revenue" and isinstance(value, (int, float)):
                    val_text = f"{value:,.0f} đ".replace(",", ".")
                elif key == "lead_score" and isinstance(value, (int, float)):
                    val_text = f"{value:.0f}đ"
                elif key == "solution_summary" and value:
                    val_text = "Đã cập nhật"
                elif isinstance(value, bool):
                    if value is False and key != "sla_alerted" and key != "active":
                        val_text = "Trống"
                    else:
                        val_text = "Đã bật" if value else "Tắt"
                elif value is None or value == "":
                    val_text = "Trống"
                else:
                    text = str(value).strip().replace("\n", " ")
                    val_text = (text[:42] + "...") if len(text) > 45 else text
                items.append(f"{label}: {val_text}")

            if len(items) > 4:
                record.detail_summary = " · ".join(items[:4]) + f" (+{len(items) - 4} mục)"
            else:
                record.detail_summary = " · ".join(items)

    @api.model
    def log(self, record, action, changes=None):
        employee = self.env["nhan_vien"].sudo().search([("user_id", "=", self.env.user.id)], limit=1)
        detail = changes if isinstance(changes, str) else json.dumps(changes or {}, ensure_ascii=False, default=str)
        return self.sudo().create({
            "user_id": self.env.user.id,
            "employee_id": employee.id,
            "action": action,
            "model_name": record._name,
            "record_id": record.id,
            "record_name": record.display_name,
            "detail": detail,
        })

    def write(self, values):
        if not self.env.context.get("allow_audit_write"):
            return False
        return super().write(values)

    def unlink(self):
        return False

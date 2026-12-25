from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError


SEVERITY_SLA_HOURS = {
    "critical": 4,
    "high": 24,
    "medium": 48,
    "low": 72,
}


class ItCustomerTicket(models.Model):
    _name = "it.customer.ticket"
    _description = "Khiếu nại và phản hồi khách hàng"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "priority desc, create_date desc, id desc"

    name = fields.Char(
        "Mã phiếu",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("Mới"),
    )
    title = fields.Char("Tiêu đề khiếu nại / phản hồi", required=True, tracking=True)
    partner_id = fields.Many2one(
        "res.partner",
        string="Khách hàng",
        required=True,
        index=True,
        ondelete="cascade",
        tracking=True,
    )
    lead_id = fields.Many2one(
        "crm.lead",
        string="Cơ hội liên quan",
        index=True,
        ondelete="set null",
        tracking=True,
    )
    purchase_id = fields.Many2one(
        "it.customer.purchase",
        string="Hợp đồng liên quan",
        ondelete="set null",
        tracking=True,
    )
    ticket_type = fields.Selection(
        [
            ("complaint", "Khiếu nại dịch vụ"),
            ("technical_issue", "Sự cố kỹ thuật"),
            ("billing", "Phản ánh báo giá / thanh toán"),
            ("feedback", "Góp ý cải tiến"),
            ("praise", "Khen ngợi"),
        ],
        string="Phân loại",
        required=True,
        default="complaint",
        index=True,
        tracking=True,
    )
    severity = fields.Selection(
        [
            ("low", "Thấp"),
            ("medium", "Trung bình"),
            ("high", "Cao"),
            ("critical", "Khẩn cấp"),
        ],
        string="Mức độ",
        required=True,
        default="medium",
        index=True,
        tracking=True,
    )
    priority = fields.Selection(
        [
            ("0", "Bình thường"),
            ("1", "Quan trọng"),
            ("2", "Gấp"),
            ("3", "Rất gấp"),
        ],
        string="Độ ưu tiên",
        default="1",
    )
    channel = fields.Selection(
        [
            ("phone", "Điện thoại / Hotline"),
            ("email", "Email"),
            ("zalo", "Zalo / Chat"),
            ("portal", "Cổng khách hàng"),
            ("onsite", "Trực tiếp"),
        ],
        string="Kênh tiếp nhận",
        default="phone",
        tracking=True,
    )
    owner_id = fields.Many2one(
        "res.users",
        string="Người tiếp nhận & xử lý",
        required=True,
        default=lambda self: self.env.user,
        index=True,
        tracking=True,
    )
    sla_deadline = fields.Datetime(
        "Hạn xử lý SLA",
        index=True,
        tracking=True,
    )
    is_sla_overdue = fields.Boolean(
        "Quá hạn SLA",
        compute="_compute_is_sla_overdue",
    )
    description = fields.Text("Nội dung chi tiết", required=True)
    root_cause = fields.Text("Nguyên nhân gốc")
    resolution_note = fields.Text("Phương án xử lý & khắc phục", tracking=True)
    resolved_at = fields.Datetime("Giải quyết lúc", readonly=True, copy=False)
    csat_score = fields.Selection(
        [
            ("1", "1/5 - Rất không hài lòng"),
            ("2", "2/5 - Không hài lòng"),
            ("3", "3/5 - Bình thường"),
            ("4", "4/5 - Hài lòng"),
            ("5", "5/5 - Rất hài lòng"),
        ],
        string="Đánh giá CSAT",
        tracking=True,
    )
    state = fields.Selection(
        [
            ("new", "Mới tiếp nhận"),
            ("in_progress", "Đang xử lý"),
            ("waiting_customer", "Chờ khách xác nhận"),
            ("resolved", "Đã giải quyết"),
            ("closed", "Đã đóng"),
        ],
        string="Trạng thái",
        default="new",
        required=True,
        index=True,
        tracking=True,
    )

    @api.depends("state", "sla_deadline")
    def _compute_is_sla_overdue(self):
        now = fields.Datetime.now()
        for ticket in self:
            ticket.is_sla_overdue = bool(
                ticket.state in ("new", "in_progress", "waiting_customer")
                and ticket.sla_deadline
                and ticket.sla_deadline < now
            )

    @api.model_create_multi
    def create(self, values_list):
        seq_model = self.env["ir.sequence"]
        now = fields.Datetime.now()
        for values in values_list:
            if not values.get("name") or values.get("name") == _("Mới"):
                values["name"] = seq_model.next_by_code("it.customer.ticket") or _("Mới")
            if not values.get("sla_deadline"):
                hours = SEVERITY_SLA_HOURS.get(values.get("severity") or "medium", 48)
                values["sla_deadline"] = now + timedelta(hours=hours)
        records = super().create(values_list)
        partners_to_mark = records.mapped("partner_id").filtered(lambda p: not p.is_it_customer)
        if partners_to_mark:
            partners_to_mark.write({"is_it_customer": True})
        if not self.env.context.get("skip_operation_log"):
            for record in records:
                self.env["it.operation.log"].log(
                    record,
                    "create",
                    {
                        "partner_id": record.partner_id.id,
                        "ticket_type": record.ticket_type,
                        "severity": record.severity,
                        "state": record.state,
                    },
                )
        return records

    def write(self, values):
        result = super().write(values)
        if not self.env.context.get("skip_operation_log") and any(
            key in values for key in ("state", "severity", "owner_id", "csat_score")
        ):
            action = "state" if "state" in values else "update"
            for record in self:
                self.env["it.operation.log"].log(record, action, values)
        return result

    def action_start_processing(self):
        """Move new customer ticket to in-progress."""
        self.write({"state": "in_progress"})
        return True

    def action_wait_customer(self):
        """Mark ticket as awaiting customer confirmation."""
        self.write({"state": "waiting_customer"})
        return True

    def action_resolve(self):
        """Resolve ticket after recording a clear resolution note."""
        now = fields.Datetime.now()
        for ticket in self:
            if not (ticket.resolution_note or "").strip():
                raise UserError(_("Vui lòng nhập phương án xử lý trước khi xác nhận đã giải quyết."))
            ticket.write({"state": "resolved", "resolved_at": now})
            if ticket.partner_id:
                ticket.partner_id.message_post(
                    body=_("Đã giải quyết phiếu phản hồi %s (%s): %s")
                    % (ticket.name, ticket.title, ticket.resolution_note)
                )
        return True

    def action_close(self):
        """Close resolved customer ticket."""
        for ticket in self:
            updates = {"state": "closed"}
            if not ticket.resolved_at:
                updates["resolved_at"] = fields.Datetime.now()
            ticket.write(updates)
        return True

    def action_reopen(self):
        """Reopen resolved or closed ticket if customer raises follow-up issue."""
        self.write({"state": "in_progress", "resolved_at": False})
        return True

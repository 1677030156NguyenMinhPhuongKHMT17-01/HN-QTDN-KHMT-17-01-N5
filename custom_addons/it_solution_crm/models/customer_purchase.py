from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


SOLUTION_TYPE_SELECTION = [
    ("network", "Mạng LAN/Wi-Fi"),
    ("camera", "Camera giám sát"),
    ("server", "Máy chủ/Lưu trữ"),
    ("device", "Thiết bị văn phòng"),
    ("maintenance", "Bảo trì hệ thống"),
    ("other", "Khác"),
]


class ItCustomerPurchase(models.Model):
    _name = "it.customer.purchase"
    _description = "Lịch sử mua hàng và hợp đồng khách hàng"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "purchase_date desc, id desc"

    name = fields.Char(
        "Mã đơn hàng / HĐ",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("Mới"),
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Khách hàng",
        required=True,
        index=True,
        ondelete="restrict",
        tracking=True,
    )
    lead_id = fields.Many2one(
        "crm.lead",
        string="Cơ hội nguồn",
        index=True,
        ondelete="set null",
        tracking=True,
    )
    purchase_date = fields.Date(
        "Ngày ký / Mua hàng",
        required=True,
        default=fields.Date.context_today,
        index=True,
        tracking=True,
    )
    solution_type = fields.Selection(
        SOLUTION_TYPE_SELECTION,
        string="Nhóm giải pháp",
        required=True,
        default="network",
        tracking=True,
    )
    summary = fields.Char(
        "Nội dung hợp đồng / Gói giải pháp",
        required=True,
        tracking=True,
    )
    amount = fields.Monetary(
        "Giá trị hợp đồng",
        currency_field="currency_id",
        required=True,
        tracking=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Tiền tệ",
        required=True,
        default=lambda self: self.env.company.currency_id,
    )
    salesperson_id = fields.Many2one(
        "res.users",
        string="Kinh doanh phụ trách",
        default=lambda self: self.env.user,
        index=True,
        tracking=True,
    )
    state = fields.Selection(
        [
            ("draft", "Nháp"),
            ("confirmed", "Đã xác nhận"),
            ("delivered", "Đã nghiệm thu"),
            ("cancelled", "Đã hủy"),
        ],
        string="Trạng thái",
        default="confirmed",
        required=True,
        index=True,
        tracking=True,
    )
    warranty_end_date = fields.Date("Hết hạn bảo hành / SLA", tracking=True)
    notes = fields.Text("Ghi chú thanh toán & bàn giao")

    @api.constrains("amount")
    def _check_amount(self):
        if any((rec.amount or 0.0) < 0.0 for rec in self):
            raise ValidationError(_("Giá trị hợp đồng phải lớn hơn hoặc bằng 0."))

    @api.model_create_multi
    def create(self, values_list):
        seq_model = self.env["ir.sequence"]
        for values in values_list:
            if not values.get("name") or values.get("name") == _("Mới"):
                values["name"] = seq_model.next_by_code("it.customer.purchase") or _("Mới")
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
                        "amount": record.amount,
                        "state": record.state,
                    },
                )
        return records

    def write(self, values):
        result = super().write(values)
        if not self.env.context.get("skip_operation_log") and any(
            key in values for key in ("state", "amount", "salesperson_id", "partner_id")
        ):
            action = "state" if "state" in values else "update"
            for record in self:
                self.env["it.operation.log"].log(record, action, values)
        return result

    def action_confirm(self):
        """Confirm draft purchase orders."""
        self.write({"state": "confirmed"})
        return True

    def action_mark_delivered(self):
        """Mark purchase contracts as accepted and delivered."""
        self.write({"state": "delivered"})
        for record in self:
            if record.partner_id:
                record.partner_id.message_post(
                    body=_("Đã nghiệm thu hợp đồng %s (%s).") % (record.name, record.summary)
                )
        return True

    def action_cancel(self):
        """Cancel purchase orders."""
        self.write({"state": "cancelled"})
        return True

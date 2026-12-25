from datetime import timedelta

from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.mail import html2plaintext


class ItCustomerCare(models.Model):
    _name = "it.customer.care"
    _description = "Hoạt động chăm sóc khách hàng"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "scheduled_at desc, id desc"

    name = fields.Char(
        "Mã chăm sóc",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("Mới"),
    )
    subject = fields.Char("Tiêu đề hoạt động", required=True, tracking=True)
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
    owner_id = fields.Many2one(
        "res.users",
        string="Nhân viên phụ trách",
        required=True,
        default=lambda self: self.env.user,
        index=True,
        tracking=True,
    )
    care_type = fields.Selection(
        [
            ("call", "Ghi nhận cuộc gọi"),
            ("periodic_care", "Chăm sóc định kỳ"),
            ("callback", "Nhắc lịch gọi lại"),
            ("email", "Email chăm sóc"),
            ("meeting", "Cuộc hẹn gặp"),
        ],
        string="Loại chăm sóc",
        required=True,
        default="call",
        index=True,
        tracking=True,
    )
    direction = fields.Selection(
        [
            ("outbound", "Chủ động liên hệ"),
            ("inbound", "Khách hàng gọi đến"),
        ],
        string="Chiều liên hệ",
        default="outbound",
    )
    scheduled_at = fields.Datetime(
        "Thời điểm thực hiện / Hẹn",
        required=True,
        default=fields.Datetime.now,
        index=True,
        tracking=True,
    )
    completed_at = fields.Datetime("Hoàn tất lúc", readonly=True, copy=False)
    duration_minutes = fields.Integer("Thời lượng (phút)", default=15)
    call_result = fields.Selection(
        [
            ("connected", "Đã trao đổi"),
            ("no_answer", "Không nghe máy"),
            ("busy", "Máy bận"),
            ("callback_requested", "Hẹn gọi lại"),
            ("voicemail", "Để lại lời nhắn"),
        ],
        string="Kết quả cuộc gọi",
        tracking=True,
    )
    callback_at = fields.Datetime("Lịch nhắc gọi lại", index=True, tracking=True)
    callback_reminded = fields.Boolean("Đã nhắc lịch gọi lại", default=False, copy=False)
    is_recurring = fields.Boolean("Lặp chăm sóc định kỳ", default=False)
    recurrence_days = fields.Integer("Chu kỳ lặp (ngày)", default=30)
    email_to = fields.Char("Email người nhận")
    email_subject = fields.Char("Tiêu đề Email chăm sóc")
    email_body = fields.Html("Nội dung Email chăm sóc")
    email_sent_at = fields.Datetime("Đã gửi email lúc", readonly=True, copy=False)
    calendar_event_id = fields.Many2one(
        "calendar.event",
        string="Sự kiện lịch hẹn",
        readonly=True,
        ondelete="set null",
        copy=False,
    )
    summary = fields.Text("Nội dung trao đổi / Ghi chú", tracking=True)
    customer_sentiment = fields.Selection(
        [
            ("positive", "Hài lòng / Tích cực"),
            ("neutral", "Trung lập"),
            ("negative", "Chưa hài lòng"),
        ],
        string="Thái độ khách hàng",
        default="positive",
        tracking=True,
    )
    state = fields.Selection(
        [
            ("planned", "Đã lên lịch"),
            ("in_progress", "Đang thực hiện"),
            ("done", "Hoàn tất"),
            ("cancelled", "Đã hủy"),
        ],
        string="Trạng thái",
        default="planned",
        required=True,
        index=True,
        tracking=True,
    )
    is_overdue_callback = fields.Boolean(
        "Quá hẹn nhắc",
        compute="_compute_is_overdue_callback",
    )

    @api.depends("state", "callback_at", "scheduled_at")
    def _compute_is_overdue_callback(self):
        now = fields.Datetime.now()
        for record in self:
            due = record.callback_at or record.scheduled_at
            record.is_overdue_callback = bool(
                record.state in ("planned", "in_progress") and due and due < now
            )

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        if self.partner_id:
            if not self.email_to:
                self.email_to = self.partner_id.email
            if not self.lead_id:
                latest_lead = self.env["crm.lead"].search(
                    [
                        ("partner_id", "=", self.partner_id.id),
                        ("type", "=", "opportunity"),
                        ("solution_type", "!=", False),
                    ],
                    order="id desc",
                    limit=1,
                )
                self.lead_id = latest_lead

    @api.constrains("duration_minutes", "is_recurring", "recurrence_days")
    def _check_care_values(self):
        for record in self:
            if (record.duration_minutes or 0) < 0:
                raise ValidationError(_("Thời lượng liên hệ không được âm."))
            if record.is_recurring and (record.recurrence_days or 0) <= 0:
                raise ValidationError(_("Chu kỳ chăm sóc định kỳ phải lớn hơn 0 ngày."))

    @api.model_create_multi
    def create(self, values_list):
        seq_model = self.env["ir.sequence"]
        for values in values_list:
            if not values.get("name") or values.get("name") == _("Mới"):
                values["name"] = seq_model.next_by_code("it.customer.care") or _("Mới")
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
                        "care_type": record.care_type,
                        "state": record.state,
                    },
                )
        return records

    def write(self, values):
        result = super().write(values)
        if not self.env.context.get("skip_operation_log") and any(
            key in values for key in ("state", "care_type", "callback_at", "owner_id", "customer_sentiment")
        ):
            action = "state" if "state" in values else "update"
            for record in self:
                self.env["it.operation.log"].log(record, action, values)
        return result

    def _schedule_callback_activity(self, summary_text=None):
        call_type = self.env.ref("mail.mail_activity_data_call", raise_if_not_found=False)
        summary_label = summary_text or _("Nhắc lịch gọi lại khách hàng")
        for record in self:
            due_dt = record.callback_at or record.scheduled_at or fields.Datetime.now()
            due_date = fields.Datetime.to_datetime(due_dt).date()
            existing = record.activity_ids.filtered(
                lambda act: act.summary == summary_label and act.active
            )
            if existing:
                continue
            record.activity_schedule(
                activity_type_id=call_type.id if call_type else False,
                summary=summary_label,
                note=_(
                    "Khách hàng: %(partner)s · Hoạt động: %(subject)s"
                )
                % {
                    "partner": record.partner_id.display_name,
                    "subject": record.subject,
                },
                date_deadline=due_date,
                user_id=record.owner_id.id,
            )

    def action_start(self):
        """Move planned customer care activity into in-progress."""
        self.write({"state": "in_progress"})
        return True

    def action_complete(self):
        """Complete customer care activity, schedule callback follow-ups, and advance periodic care."""
        now = fields.Datetime.now()
        for record in self:
            record.write({"state": "done", "completed_at": now})
            if record.partner_id:
                note_body = record.summary or record.subject
                record.partner_id.message_post(
                    body=_("Hoàn tất chăm sóc [%s - %s]: %s")
                    % (
                        record.name,
                        dict(record._fields["care_type"].selection).get(record.care_type, ""),
                        note_body,
                    )
                )
            if record.callback_at and record.callback_at >= now:
                record._schedule_callback_activity()
            if record.is_recurring and (record.recurrence_days or 0) > 0:
                base_dt = fields.Datetime.to_datetime(record.scheduled_at or now)
                next_dt = base_dt + timedelta(days=record.recurrence_days)
                self.create(
                    {
                        "subject": record.subject,
                        "partner_id": record.partner_id.id,
                        "lead_id": record.lead_id.id,
                        "owner_id": record.owner_id.id,
                        "care_type": "periodic_care",
                        "direction": "outbound",
                        "scheduled_at": next_dt,
                        "is_recurring": True,
                        "recurrence_days": record.recurrence_days,
                        "email_to": record.email_to or record.partner_id.email,
                        "summary": _("Lịch chăm sóc định kỳ kế tiếp được tạo tự động."),
                        "state": "planned",
                    }
                )
                if record.partner_id:
                    record.partner_id.write({"next_care_date": next_dt.date()})
        return True

    def action_send_care_email(self):
        """Queue a care email and log the outreach onto the 360 customer timeline."""
        now = fields.Datetime.now()
        for record in self:
            record.check_access("write")
            recipient = (record.email_to or record.partner_id.email or "").strip()
            if not recipient:
                raise UserError(_("Vui lòng nhập Email người nhận trước khi gửi email chăm sóc."))
            email_subject = (record.email_subject or record.subject or "").strip()
            if not email_subject:
                raise UserError(_("Vui lòng nhập tiêu đề Email chăm sóc."))
            raw_html = record.email_body or ""
            plain_html = html2plaintext(str(raw_html)).strip()
            plain_summary = (record.summary or "").strip()
            if not plain_html and not plain_summary:
                raise UserError(_("Vui lòng nhập nội dung Email chăm sóc."))

            if plain_html:
                safe_html = raw_html
            else:
                safe_html = Markup("<p>%s</p>") % escape(plain_summary)

            email_from = record.owner_id.email_formatted or self.env.company.email or False
            self.env["mail.mail"].sudo().create(
                {
                    "subject": email_subject,
                    "body_html": str(safe_html),
                    "email_to": recipient,
                    "email_from": email_from,
                    "model": "it.customer.care",
                    "res_id": record.id,
                    "auto_delete": False,
                    "state": "outgoing",
                }
            )
            record.write(
                {
                    "care_type": "email",
                    "email_to": recipient,
                    "email_subject": email_subject,
                    "email_sent_at": now,
                    "completed_at": now,
                    "state": "done",
                }
            )
            if record.partner_id:
                record.partner_id.message_post(
                    subject=email_subject,
                    body=Markup("<p><strong>Email chăm sóc đã gửi tới %s:</strong></p>%s")
                    % (escape(recipient), safe_html if plain_html else Markup("<p>%s</p>") % escape(plain_summary)),
                    message_type="comment",
                    subtype_xmlid="mail.mt_comment",
                )
        return True

    def action_create_calendar_meeting(self):
        """Create or open the linked Calendar meeting for this customer care record."""
        self.ensure_one()
        self.check_access("write")
        if not self.calendar_event_id:
            start_dt = fields.Datetime.to_datetime(self.scheduled_at or fields.Datetime.now())
            duration = max(15, self.duration_minutes or 30)
            stop_dt = start_dt + timedelta(minutes=duration)
            attendee_partners = (self.partner_id | self.owner_id.partner_id).ids
            event = self.env["calendar.event"].create(
                {
                    "name": self.subject or _("Hẹn trao đổi - %s") % self.partner_id.display_name,
                    "start": start_dt,
                    "stop": stop_dt,
                    "partner_ids": [(6, 0, attendee_partners)],
                    "user_id": self.owner_id.id,
                    "opportunity_id": self.lead_id.id if self.lead_id else False,
                    "description": self.summary or "",
                }
            )
            self.write({"calendar_event_id": event.id, "care_type": "meeting"})
        return {
            "type": "ir.actions.act_window",
            "name": _("Cuộc hẹn khách hàng"),
            "res_model": "calendar.event",
            "res_id": self.calendar_event_id.id,
            "views": [[False, "form"]],
        }

    def action_cancel(self):
        """Cancel scheduled customer care."""
        self.write({"state": "cancelled"})
        return True

    @api.model
    def _cron_remind_callbacks(self):
        """Schedule reminder activities for callbacks due within 24 hours."""
        now = fields.Datetime.now()
        horizon = now + timedelta(hours=24)
        due_records = self.search(
            [
                ("state", "in", ("planned", "in_progress")),
                ("callback_reminded", "=", False),
                "|",
                ("callback_at", "<=", horizon),
                "&",
                ("care_type", "=", "callback"),
                ("scheduled_at", "<=", horizon),
            ]
        )
        if due_records:
            due_records._schedule_callback_activity(_("Nhắc lịch gọi lại khách hàng"))
            due_records.write({"callback_reminded": True})
        return True

    @api.model
    def _cron_schedule_periodic_care(self):
        """Create upcoming periodic care tasks for customers whose cycle falls within 3 days."""
        today = fields.Date.context_today(self)
        horizon = today + timedelta(days=3)
        todo_type = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        partners = self.env["res.partner"].search(
            [
                ("is_it_customer", "=", True),
                ("care_cycle_days", ">", 0),
                ("next_care_date", "!=", False),
                ("next_care_date", "<=", horizon),
            ]
        )
        open_care_partner_ids = set(
            self.search(
                [
                    ("partner_id", "in", partners.ids),
                    ("care_type", "=", "periodic_care"),
                    ("state", "in", ("planned", "in_progress")),
                ]
            )
            .mapped("partner_id")
            .ids
        )
        for partner in partners:
            if partner.id in open_care_partner_ids:
                continue
            owner = partner.account_manager_id or self.env.user
            sched_dt = fields.Datetime.to_datetime(partner.next_care_date) + timedelta(hours=9)
            care = self.create(
                {
                    "subject": _("Chăm sóc định kỳ - %s") % partner.name,
                    "partner_id": partner.id,
                    "owner_id": owner.id,
                    "care_type": "periodic_care",
                    "direction": "outbound",
                    "scheduled_at": sched_dt,
                    "is_recurring": True,
                    "recurrence_days": partner.care_cycle_days,
                    "email_to": partner.email,
                    "summary": _("Hoạt động chăm sóc định kỳ tự động theo chu kỳ %s ngày.") % partner.care_cycle_days,
                    "state": "planned",
                }
            )
            care.activity_schedule(
                activity_type_id=todo_type.id if todo_type else False,
                summary=_("Chăm sóc khách hàng định kỳ"),
                note=_("Liên hệ kiểm tra vận hành & mức độ hài lòng cho %s.") % partner.name,
                date_deadline=partner.next_care_date,
                user_id=owner.id,
            )
            partner.write(
                {"next_care_date": partner.next_care_date + timedelta(days=partner.care_cycle_days)}
            )
        return True

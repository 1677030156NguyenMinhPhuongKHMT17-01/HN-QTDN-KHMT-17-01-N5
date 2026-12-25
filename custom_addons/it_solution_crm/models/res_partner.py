from datetime import date, timedelta

from odoo import _, api, fields, models


INDUSTRY_SELECTION = [
    ("healthcare", "Y tế / Phòng khám"),
    ("manufacturing", "Sản xuất / Nhà máy"),
    ("logistics", "Vận tải / Logistics"),
    ("hospitality", "Khách sạn / Du lịch"),
    ("retail", "Bán lẻ / Chuỗi cửa hàng"),
    ("education", "Giáo dục / Trường học"),
    ("tech", "Công nghệ / Văn phòng"),
    ("other", "Lĩnh vực khác"),
]


class ResPartner(models.Model):
    _inherit = "res.partner"

    is_it_customer = fields.Boolean("Khách hàng QLKH", default=False, index=True)
    customer_code = fields.Char("Mã khách hàng", index=True, copy=False)
    customer_industry = fields.Selection(
        INDUSTRY_SELECTION,
        string="Lĩnh vực kinh doanh",
        index=True,
    )
    company_size = fields.Selection(
        [
            ("small", "Nhỏ (<50 nhân sự)"),
            ("medium", "Vừa (50–200 nhân sự)"),
            ("enterprise", "Lớn (>200 nhân sự)"),
        ],
        string="Quy mô doanh nghiệp",
    )
    account_manager_id = fields.Many2one(
        "res.users",
        string="Nhân sự phụ trách chính",
        index=True,
        tracking=True,
    )
    customer_since = fields.Date("Khách hàng từ ngày")
    care_cycle_days = fields.Integer("Chu kỳ chăm sóc (ngày)", default=30)
    next_care_date = fields.Date("Ngày chăm sóc tiếp theo", index=True)
    is_vip_manual = fields.Boolean("Gắn hạng VIP thủ công", default=False, tracking=True)
    it_currency_id = fields.Many2one(
        "res.currency",
        string="Tiền tệ QLKH",
        compute="_compute_it_currency_id",
        store=True,
    )

    it_lead_ids = fields.One2many(
        "crm.lead",
        "partner_id",
        string="Cơ hội & Giao dịch",
        domain=[("type", "=", "opportunity"), ("solution_type", "!=", False)],
    )
    it_purchase_ids = fields.One2many(
        "it.customer.purchase",
        "partner_id",
        string="Lịch sử mua hàng",
    )
    it_consultation_ids = fields.One2many(
        "it.consultation.session",
        "partner_id",
        string="Lịch sử tư vấn",
    )
    it_care_log_ids = fields.One2many(
        "it.customer.care",
        "partner_id",
        string="Hoạt động chăm sóc",
    )
    it_ticket_ids = fields.One2many(
        "it.customer.ticket",
        "partner_id",
        string="Khiếu nại & Phản hồi",
    )
    it_task_ids = fields.One2many(
        "project.task",
        "partner_id",
        string="Công việc liên quan",
        domain=[("it_task_kind", "!=", False), ("parent_id", "=", False)],
    )

    it_opportunity_count = fields.Integer(
        "Số cơ hội", compute="_compute_customer_360_metrics", store=True
    )
    it_won_count = fields.Integer(
        "Cơ hội thành công", compute="_compute_customer_360_metrics", store=True
    )
    it_purchase_count = fields.Integer(
        "Số đơn mua hàng", compute="_compute_customer_360_metrics", store=True
    )
    it_consultation_count = fields.Integer(
        "Số phiên tư vấn", compute="_compute_customer_360_metrics", store=True
    )
    it_call_count = fields.Integer(
        "Số cuộc gọi", compute="_compute_customer_360_metrics", store=True
    )
    it_email_count = fields.Integer(
        "Số email chăm sóc", compute="_compute_customer_360_metrics", store=True
    )
    it_care_count = fields.Integer(
        "Hoạt động chăm sóc", compute="_compute_customer_360_metrics", store=True
    )
    it_task_count = fields.Integer(
        "Công việc liên quan", compute="_compute_customer_360_metrics", store=True
    )
    it_ticket_count = fields.Integer(
        "Tổng phản hồi / khiếu nại", compute="_compute_customer_360_metrics", store=True
    )
    it_open_ticket_count = fields.Integer(
        "Khiếu nại đang mở", compute="_compute_customer_360_metrics", store=True
    )
    it_total_spent = fields.Monetary(
        "Tổng giá trị đã mua",
        currency_field="it_currency_id",
        compute="_compute_customer_360_metrics",
        store=True,
    )
    it_open_pipeline_revenue = fields.Monetary(
        "Doanh thu đang theo đuổi",
        currency_field="it_currency_id",
        compute="_compute_customer_360_metrics",
        store=True,
    )
    last_interaction_at = fields.Datetime(
        "Tương tác gần nhất",
        compute="_compute_customer_360_metrics",
        store=True,
        index=True,
    )
    customer_tier = fields.Selection(
        [
            ("vip", "Khách hàng VIP"),
            ("loyal", "Khách hàng thân thiết"),
            ("standard", "Khách hàng tiêu chuẩn"),
            ("prospect", "Tiềm năng"),
        ],
        string="Phân hạng khách hàng",
        compute="_compute_customer_360_metrics",
        store=True,
        index=True,
    )
    customer_lifecycle = fields.Selection(
        [
            ("new", "Khách hàng mới"),
            ("returning", "Khách hàng cũ"),
            ("prospect", "Tiềm năng chưa mua"),
        ],
        string="Phân loại mới / cũ",
        compute="_compute_customer_360_metrics",
        store=True,
        index=True,
    )
    churn_risk_score = fields.Integer(
        "Điểm nguy cơ rời bỏ (0-100)",
        compute="_compute_customer_360_metrics",
        store=True,
        index=True,
    )
    churn_risk_level = fields.Selection(
        [
            ("low", "Thấp"),
            ("medium", "Trung bình"),
            ("high", "Cao"),
        ],
        string="Nguy cơ rời bỏ",
        compute="_compute_customer_360_metrics",
        store=True,
        index=True,
    )
    churn_risk_reasons = fields.Text(
        "Căn cứ phân tích rời bỏ",
        compute="_compute_customer_360_metrics",
        store=True,
    )

    @api.depends("company_id", "company_id.currency_id")
    def _compute_it_currency_id(self):
        fallback_currency = self.env.company.currency_id
        for partner in self:
            partner.it_currency_id = (
                partner.company_id.currency_id or fallback_currency
            )

    @api.depends(
        "is_vip_manual",
        "customer_since",
        "care_cycle_days",
        "next_care_date",
        "it_lead_ids.consulting_state",
        "it_lead_ids.expected_revenue",
        "it_lead_ids.lead_score",
        "it_purchase_ids.state",
        "it_purchase_ids.amount",
        "it_purchase_ids.purchase_date",
        "it_consultation_ids.state",
        "it_consultation_ids.consulted_at",
        "it_consultation_ids.customer_rating",
        "it_consultation_ids.purchase_outcome",
        "it_care_log_ids.state",
        "it_care_log_ids.care_type",
        "it_care_log_ids.scheduled_at",
        "it_care_log_ids.completed_at",
        "it_care_log_ids.customer_sentiment",
        "it_ticket_ids.state",
        "it_ticket_ids.severity",
        "it_ticket_ids.sla_deadline",
        "it_ticket_ids.csat_score",
        "it_task_ids.it_status",
        "it_task_ids.parent_id",
        "it_task_ids.it_task_kind",
    )
    def _compute_customer_360_metrics(self):
        today = fields.Date.context_today(self)
        now = fields.Datetime.now()
        for partner in self:
            leads = partner.it_lead_ids.filtered(
                lambda l: l.type == "opportunity" and l.solution_type
            )
            won_leads = leads.filtered(lambda l: l.consulting_state == "won")
            lost_leads = leads.filtered(lambda l: l.consulting_state == "lost")
            open_leads = leads.filtered(
                lambda l: l.consulting_state not in ("won", "lost")
            )

            valid_purchases = partner.it_purchase_ids.filtered(
                lambda p: p.state in ("confirmed", "delivered")
            )
            total_spent = sum((p.amount or 0.0) for p in valid_purchases)
            purchase_cnt = len(valid_purchases)
            won_cnt = len(won_leads)

            consultations = partner.it_consultation_ids.filtered(
                lambda c: c.state != "cancelled"
            )
            done_consultations = consultations.filtered(lambda c: c.state == "done")
            care_logs = partner.it_care_log_ids.filtered(
                lambda c: c.state != "cancelled"
            )
            done_care_logs = care_logs.filtered(lambda c: c.state == "done")
            tickets = partner.it_ticket_ids
            open_tickets = tickets.filtered(
                lambda t: t.state in ("new", "in_progress", "waiting_customer")
            )
            tasks = partner.it_task_ids.filtered(
                lambda t: t.it_task_kind and not t.parent_id
            )

            partner.it_opportunity_count = len(leads)
            partner.it_won_count = won_cnt
            partner.it_purchase_count = purchase_cnt
            partner.it_consultation_count = len(consultations)
            partner.it_call_count = len(
                care_logs.filtered(lambda c: c.care_type in ("call", "callback"))
            )
            partner.it_email_count = len(
                care_logs.filtered(lambda c: c.care_type == "email")
            )
            partner.it_care_count = len(care_logs)
            partner.it_task_count = len(tasks)
            partner.it_ticket_count = len(tickets)
            partner.it_open_ticket_count = len(open_tickets)
            partner.it_total_spent = total_spent
            partner.it_open_pipeline_revenue = sum(
                (l.expected_revenue or 0.0) for l in open_leads
            )

            interaction_timestamps = []
            for p in valid_purchases:
                if p.purchase_date:
                    interaction_timestamps.append(
                        fields.Datetime.to_datetime(p.purchase_date)
                    )
            for c in done_consultations:
                if c.consulted_at:
                    interaction_timestamps.append(
                        fields.Datetime.to_datetime(c.consulted_at)
                    )
            for c in done_care_logs:
                dt = c.completed_at or c.scheduled_at
                if dt:
                    interaction_timestamps.append(fields.Datetime.to_datetime(dt))
            for t in tickets:
                if t.create_date:
                    interaction_timestamps.append(
                        fields.Datetime.to_datetime(t.create_date)
                    )
            last_dt = max(interaction_timestamps) if interaction_timestamps else False
            partner.last_interaction_at = last_dt

            # Tier classification (VIP / Loyal / Standard / Prospect)
            if (
                partner.is_vip_manual
                or total_spent >= 300000000.0
                or (purchase_cnt >= 2 and total_spent >= 180000000.0)
            ):
                partner.customer_tier = "vip"
            elif total_spent >= 120000000.0 or purchase_cnt >= 2:
                partner.customer_tier = "loyal"
            elif purchase_cnt >= 1 or won_cnt >= 1:
                partner.customer_tier = "standard"
            else:
                partner.customer_tier = "prospect"

            # Lifecycle classification (New / Returning / Prospect)
            if purchase_cnt == 0 and won_cnt == 0:
                partner.customer_lifecycle = "prospect"
            else:
                purchase_dates = [p.purchase_date for p in valid_purchases if p.purchase_date]
                earliest_date = (
                    min([partner.customer_since] + purchase_dates)
                    if partner.customer_since and purchase_dates
                    else (
                        partner.customer_since
                        or (min(purchase_dates) if purchase_dates else today)
                    )
                )
                tenure_days = (today - earliest_date).days if earliest_date else 0
                if purchase_cnt >= 2 or tenure_days > 45:
                    partner.customer_lifecycle = "returning"
                else:
                    partner.customer_lifecycle = "new"

            # Churn risk scoring (0-100)
            risk_score = 0
            reasons = []

            if last_dt:
                days_inactive = max(0, (today - last_dt.date()).days)
                if days_inactive >= 90:
                    risk_score += 40
                    reasons.append(
                        _("Không phát sinh tương tác trong %s ngày qua.") % days_inactive
                    )
                elif days_inactive >= 45:
                    risk_score += 25
                    reasons.append(
                        _("Chưa có liên hệ chăm sóc trong %s ngày.") % days_inactive
                    )
                elif days_inactive >= 21:
                    risk_score += 12
                    reasons.append(
                        _("Tần suất tương tác giảm (%s ngày chưa liên hệ).") % days_inactive
                    )
            elif purchase_cnt >= 1 or won_cnt >= 1:
                risk_score += 25
                reasons.append(_("Khách đã mua hàng nhưng chưa ghi nhận lịch sử chăm sóc."))

            if open_tickets:
                urgent_tickets = open_tickets.filtered(
                    lambda t: t.severity == "critical"
                    or (t.sla_deadline and t.sla_deadline < now)
                )
                if urgent_tickets:
                    risk_score += 30
                    reasons.append(
                        _("Có %s khiếu nại khẩn cấp / quá hạn SLA chưa đóng.")
                        % len(urgent_tickets)
                    )
                else:
                    risk_score += 18
                    reasons.append(
                        _("Đang còn %s khiếu nại / phản hồi cần xử lý.")
                        % len(open_tickets)
                    )

            has_low_csat = any(
                t.csat_score in ("1", "2")
                for t in tickets.filtered(lambda t: t.csat_score)
            )
            latest_care = done_care_logs[:1]
            has_negative_sentiment = bool(
                latest_care and latest_care.customer_sentiment == "negative"
            )
            has_low_consult_rating = any(
                c.customer_rating in ("1", "2")
                for c in done_consultations.filtered(lambda c: c.customer_rating)
            )
            if has_low_csat or has_negative_sentiment or has_low_consult_rating:
                risk_score += 20
                reasons.append(_("Phản hồi gần đây thể hiện mức độ hài lòng thấp."))

            if lost_leads and (won_cnt == 0 or len(lost_leads) >= won_cnt):
                risk_score += 15
                reasons.append(
                    _("Có %s cơ hội thất bại chưa khắc phục lại.") % len(lost_leads)
                )

            overdue_cares = care_logs.filtered(
                lambda c: c.state in ("planned", "in_progress")
                and (c.callback_at or c.scheduled_at)
                and (c.callback_at or c.scheduled_at) < now
            )
            if overdue_cares:
                risk_score += 12
                reasons.append(
                    _("Có %s lịch chăm sóc / gọi lại bị quá hẹn.") % len(overdue_cares)
                )
            elif partner.next_care_date and partner.next_care_date < today and (
                purchase_cnt > 0 or open_leads
            ):
                risk_score += 10
                reasons.append(_("Quá hạn lịch chăm sóc định kỳ."))

            capped = min(100, risk_score)
            partner.churn_risk_score = capped
            if capped >= 60:
                partner.churn_risk_level = "high"
            elif capped >= 30:
                partner.churn_risk_level = "medium"
            else:
                partner.churn_risk_level = "low"
            partner.churn_risk_reasons = (
                "\n".join("- %s" % item for item in reasons)
                if reasons
                else _("Ổn định — chưa ghi nhận dấu hiệu rời bỏ.")
            )

    @api.model
    def _cron_recompute_customer_analytics(self):
        """Refresh time-dependent inactivity and churn scores daily."""
        partners = self.search([("is_it_customer", "=", True)])
        if partners:
            partners._compute_customer_360_metrics()
        return True

    def _safe_default_lead_id(self):
        self.ensure_one()
        lead = self.env["crm.lead"].search(
            [
                ("partner_id", "=", self.id),
                ("type", "=", "opportunity"),
                ("solution_type", "!=", False),
            ],
            order="id desc",
            limit=1,
        )
        return lead.id or False

    def action_open_customer_360(self):
        """Open the 360-degree Customer Profile form."""
        self.ensure_one()
        form_view = self.env.ref(
            "it_solution_crm.view_it_customer_360_form", raise_if_not_found=False
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("Hồ sơ khách hàng 360° - %s") % self.display_name,
            "res_model": "res.partner",
            "res_id": self.id,
            "views": [[form_view.id if form_view else False, "form"]],
        }

    def _open_new_care_form(self, care_type, title_prefix):
        self.ensure_one()
        form_view = self.env.ref(
            "it_solution_crm.view_it_customer_care_form", raise_if_not_found=False
        )
        return {
            "type": "ir.actions.act_window",
            "name": title_prefix,
            "res_model": "it.customer.care",
            "views": [[form_view.id if form_view else False, "form"]],
            "target": "new",
            "context": {
                "default_partner_id": self.id,
                "default_lead_id": self._safe_default_lead_id(),
                "default_owner_id": (self.account_manager_id or self.env.user).id,
                "default_care_type": care_type,
                "default_email_to": self.email or False,
                "default_is_recurring": care_type == "periodic_care",
                "default_recurrence_days": self.care_cycle_days or 30,
                "default_subject": "%s - %s" % (title_prefix, self.name),
            },
        }

    def action_log_customer_call(self):
        """Launch call logging form pre-linked to this customer."""
        return self._open_new_care_form("call", _("Ghi nhận cuộc gọi"))

    def action_schedule_periodic_care(self):
        """Launch periodic care scheduling form pre-linked to this customer."""
        return self._open_new_care_form("periodic_care", _("Chăm sóc định kỳ"))

    def action_send_care_email(self):
        """Launch care email composer pre-linked to this customer."""
        return self._open_new_care_form("email", _("Gửi email chăm sóc"))

    def action_create_customer_ticket(self):
        """Launch complaint/feedback ticket form pre-linked to this customer."""
        self.ensure_one()
        form_view = self.env.ref(
            "it_solution_crm.view_it_customer_ticket_form", raise_if_not_found=False
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("Tiếp nhận khiếu nại / phản hồi"),
            "res_model": "it.customer.ticket",
            "views": [[form_view.id if form_view else False, "form"]],
            "target": "new",
            "context": {
                "default_partner_id": self.id,
                "default_lead_id": self._safe_default_lead_id(),
                "default_owner_id": (self.account_manager_id or self.env.user).id,
            },
        }

    def action_schedule_customer_meeting(self):
        """Open Calendar events filtered to this customer for booking appointments."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Cuộc hẹn với %s") % self.name,
            "res_model": "calendar.event",
            "views": [[False, "calendar"], [False, "list"], [False, "form"]],
            "domain": [("partner_ids", "in", [self.id])],
            "context": {
                "default_partner_ids": [(6, 0, [self.id, self.env.user.partner_id.id])],
                "default_name": _("Trao đổi giải pháp - %s") % self.name,
            },
        }

    def action_create_it_opportunity(self):
        """Create a new IT consulting opportunity linked to this customer."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Tạo cơ hội mới - %s") % self.name,
            "res_model": "crm.lead",
            "views": [[False, "form"]],
            "context": {
                "default_type": "opportunity",
                "default_partner_id": self.id,
                "default_email_from": self.email or False,
                "default_phone": self.phone or False,
                "default_user_id": (self.account_manager_id or self.env.user).id,
                "default_solution_type": "network",
            },
        }

    def action_view_it_opportunities(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Cơ hội bán hàng - %s") % self.name,
            "res_model": "crm.lead",
            "views": [[False, "kanban"], [False, "list"], [False, "form"]],
            "domain": [
                ("partner_id", "=", self.id),
                ("type", "=", "opportunity"),
                ("solution_type", "!=", False),
            ],
            "context": {"default_partner_id": self.id, "default_type": "opportunity"},
        }

    def action_view_it_purchases(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Lịch sử mua hàng - %s") % self.name,
            "res_model": "it.customer.purchase",
            "views": [[False, "list"], [False, "form"]],
            "domain": [("partner_id", "=", self.id)],
            "context": {"default_partner_id": self.id},
        }

    def action_view_it_consultations(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Lịch sử tư vấn - %s") % self.name,
            "res_model": "it.consultation.session",
            "views": [[False, "list"], [False, "form"]],
            "domain": [("partner_id", "=", self.id)],
            "context": {"default_lead_id": self._safe_default_lead_id()},
        }

    def action_view_it_care_logs(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Chăm sóc khách hàng - %s") % self.name,
            "res_model": "it.customer.care",
            "views": [[False, "kanban"], [False, "list"], [False, "calendar"], [False, "form"]],
            "domain": [("partner_id", "=", self.id)],
            "context": {"default_partner_id": self.id},
        }

    def action_view_it_tickets(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Khiếu nại & Phản hồi - %s") % self.name,
            "res_model": "it.customer.ticket",
            "views": [[False, "kanban"], [False, "list"], [False, "form"]],
            "domain": [("partner_id", "=", self.id)],
            "context": {"default_partner_id": self.id},
        }

    def action_view_it_tasks(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Công việc liên quan - %s") % self.name,
            "res_model": "project.task",
            "views": [[False, "kanban"], [False, "list"], [False, "form"]],
            "domain": [
                ("partner_id", "=", self.id),
                ("it_task_kind", "!=", False),
                ("parent_id", "=", False),
            ],
            "context": {"default_partner_id": self.id, "default_it_task_kind": "site_survey"},
        }

    @api.model
    def _get_customer_analytics_summary(self, filters=None):
        """Return RBAC-safe Customer Analytics metrics: VIP, New/Returning, Conversion, Forecast & Churn."""
        filters = filters if isinstance(filters, dict) else {}
        user = self.env.user
        is_manager = (
            user.has_group("it_solution_crm.group_it_solution_manager")
            or user.has_group("base.group_system")
        )
        today = fields.Date.context_today(self)

        tier_filter = (filters.get("tier") or "").strip()
        risk_filter = (filters.get("risk") or "").strip()
        industry_filter = (filters.get("industry") or "").strip()
        search_text = (filters.get("search") or "").strip().lower()

        partner_domain = [("is_it_customer", "=", True)]
        if not is_manager:
            partner_domain.extend(
                [
                    "|",
                    ("account_manager_id", "=", user.id),
                    ("it_lead_ids.user_id", "=", user.id),
                ]
            )
        if tier_filter in ("vip", "loyal", "standard", "prospect"):
            partner_domain.append(("customer_tier", "=", tier_filter))
        if risk_filter in ("high", "medium", "low"):
            partner_domain.append(("churn_risk_level", "=", risk_filter))
        if industry_filter in dict(INDUSTRY_SELECTION):
            partner_domain.append(("customer_industry", "=", industry_filter))

        partners = self.search(partner_domain, order="it_total_spent desc, id desc")
        if search_text:
            partners = partners.filtered(
                lambda p: search_text in (p.name or "").lower()
                or search_text in (p.customer_code or "").lower()
            )

        tier_labels = dict(self._fields["customer_tier"].selection)
        lifecycle_labels = dict(self._fields["customer_lifecycle"].selection)
        risk_labels = dict(self._fields["churn_risk_level"].selection)
        industry_labels = dict(INDUSTRY_SELECTION)

        tier_keys = ["vip", "loyal", "standard", "prospect"]
        tier_buckets = {
            k: {"key": k, "label": tier_labels[k], "count": 0, "total_spent": 0.0}
            for k in tier_keys
        }
        lifecycle_keys = ["new", "returning", "prospect"]
        lifecycle_buckets = {
            k: {"key": k, "label": lifecycle_labels[k], "count": 0, "total_spent": 0.0}
            for k in lifecycle_keys
        }
        risk_counts = {"high": 0, "medium": 0, "low": 0}

        total_spent = 0.0
        open_pipeline = 0.0
        open_tickets_total = 0

        for p in partners:
            t_key = p.customer_tier if p.customer_tier in tier_buckets else "prospect"
            tier_buckets[t_key]["count"] += 1
            tier_buckets[t_key]["total_spent"] += p.it_total_spent or 0.0

            l_key = p.customer_lifecycle if p.customer_lifecycle in lifecycle_buckets else "prospect"
            lifecycle_buckets[l_key]["count"] += 1
            lifecycle_buckets[l_key]["total_spent"] += p.it_total_spent or 0.0

            r_key = p.churn_risk_level if p.churn_risk_level in risk_counts else "low"
            risk_counts[r_key] += 1

            total_spent += p.it_total_spent or 0.0
            open_pipeline += p.it_open_pipeline_revenue or 0.0
            open_tickets_total += p.it_open_ticket_count or 0

        total_customers = len(partners)
        tier_breakdown = [
            {
                **tier_buckets[k],
                "share_pct": round(100.0 * tier_buckets[k]["count"] / total_customers, 1)
                if total_customers
                else 0.0,
            }
            for k in tier_keys
        ]
        lifecycle_breakdown = [
            {
                **lifecycle_buckets[k],
                "share_pct": round(100.0 * lifecycle_buckets[k]["count"] / total_customers, 1)
                if total_customers
                else 0.0,
            }
            for k in lifecycle_keys
        ]
        vip_revenue = tier_buckets["vip"]["total_spent"]
        vip_revenue_share = round(100.0 * vip_revenue / total_spent, 1) if total_spent else 0.0

        # Opportunities funnel & revenue forecast (strictly RBAC-filtered via Lead.search)
        Lead = self.env["crm.lead"]
        lead_domain = [("type", "=", "opportunity"), ("solution_type", "!=", False)]
        if partners:
            lead_domain.append(("partner_id", "in", partners.ids))
        elif tier_filter or risk_filter or industry_filter or search_text:
            lead_domain.append(("id", "=", 0))
        leads = Lead.search(lead_domain) if Lead.has_access("read") else Lead.browse()

        won_leads = leads.filtered(lambda l: l.consulting_state == "won")
        lost_leads = leads.filtered(lambda l: l.consulting_state == "lost")
        open_leads = leads.filtered(lambda l: l.consulting_state not in ("won", "lost"))
        closed_count = len(won_leads) + len(lost_leads)
        conversion_rate = round(100.0 * len(won_leads) / closed_count, 1) if closed_count else 0.0

        stage_weights = {
            "new": 0.15,
            "qualified": 0.30,
            "survey": 0.45,
            "solution": 0.55,
            "approval": 0.70,
            "quotation": 0.85,
            "won": 1.0,
            "lost": 0.0,
        }
        weighted_forecast_revenue = 0.0
        for lead in open_leads:
            prob_pct = lead.probability if (lead.probability or 0.0) > 0 else (
                stage_weights.get(lead.consulting_state or "new", 0.2) * 100.0
            )
            weighted_forecast_revenue += (lead.expected_revenue or 0.0) * (prob_pct / 100.0)

        # Build 6-stage pipeline funnel
        stage_records = self.env["crm.stage"].search([], order="sequence asc, id asc")
        stage_funnel_map = {}
        for st in stage_records:
            stage_funnel_map[st.id] = {
                "stage_id": st.id,
                "name": st.name,
                "is_won": bool(st.is_won),
                "fold": bool(st.fold),
                "count": 0,
                "raw_revenue": 0.0,
                "weighted_revenue": 0.0,
            }
        for lead in leads:
            st = lead.stage_id
            if not st or st.id not in stage_funnel_map:
                continue
            row = stage_funnel_map[st.id]
            row["count"] += 1
            rev = lead.expected_revenue or 0.0
            row["raw_revenue"] += rev
            if lead.consulting_state == "won":
                row["weighted_revenue"] += rev
            elif lead.consulting_state != "lost":
                w = (lead.probability / 100.0) if (lead.probability or 0.0) > 0 else stage_weights.get(lead.consulting_state, 0.25)
                row["weighted_revenue"] += rev * w

        funnel_rows = list(stage_funnel_map.values())
        max_funnel_count = max([r["count"] for r in funnel_rows] or [0])
        total_leads_cnt = len(leads)
        for r in funnel_rows:
            r["bar_pct"] = round(100.0 * r["count"] / max_funnel_count, 1) if max_funnel_count else 0.0
            r["share_pct"] = round(100.0 * r["count"] / total_leads_cnt, 1) if total_leads_cnt else 0.0

        # 3-month forecast buckets (current month, +1 month, +2 months)
        month_buckets = []
        y, m = today.year, today.month
        for offset in range(3):
            mm = ((m - 1 + offset) % 12) + 1
            yy = y + ((m - 1 + offset) // 12)
            key = "%04d-%02d" % (yy, mm)
            label = "Tháng %02d/%04d" % (mm, yy)
            month_buckets.append(
                {
                    "key": key,
                    "label": label,
                    "deal_count": 0,
                    "raw_revenue": 0.0,
                    "weighted_revenue": 0.0,
                    "confirmed_revenue": 0.0,
                }
            )
        month_by_key = {b["key"]: b for b in month_buckets}
        for lead in open_leads:
            target_date = lead.quotation_due_date or (
                lead.date_deadline if lead.date_deadline else today + timedelta(days=15 * (1 + (lead.id % 3)))
            )
            if isinstance(target_date, date):
                target_dt = target_date
            else:
                target_dt = fields.Date.to_date(target_date) or today
            if target_dt < today:
                target_dt = today
            b_key = "%04d-%02d" % (target_dt.year, target_dt.month)
            bucket = month_by_key.get(b_key) or month_buckets[-1]
            rev = lead.expected_revenue or 0.0
            w = (lead.probability / 100.0) if (lead.probability or 0.0) > 0 else stage_weights.get(lead.consulting_state or "new", 0.25)
            bucket["deal_count"] += 1
            bucket["raw_revenue"] += rev
            bucket["weighted_revenue"] += rev * w
        for w_lead in won_leads:
            if w_lead.date_closed:
                c_date = fields.Datetime.context_timestamp(w_lead, w_lead.date_closed).date()
                b_key = "%04d-%02d" % (c_date.year, c_date.month)
                if b_key in month_by_key:
                    month_by_key[b_key]["confirmed_revenue"] += w_lead.expected_revenue or 0.0
        max_month_rev = max(
            [max(b["raw_revenue"], b["confirmed_revenue"]) for b in month_buckets] or [0.0]
        )
        for b in month_buckets:
            b["bar_pct"] = (
                round(100.0 * b["weighted_revenue"] / max_month_rev, 1)
                if max_month_rev
                else 0.0
            )

        vip_records = partners.filtered(lambda p: p.customer_tier == "vip").sorted(
            key=lambda p: (-(p.it_total_spent or 0.0), -(p.it_open_pipeline_revenue or 0.0), p.id)
        )[:8]
        vip_customers = [
            {
                "id": p.id,
                "code": p.customer_code or "",
                "name": p.name,
                "industry_label": industry_labels.get(p.customer_industry, _("Chưa phân loại")),
                "lifecycle_label": lifecycle_labels.get(p.customer_lifecycle, ""),
                "total_spent": p.it_total_spent or 0.0,
                "open_pipeline": p.it_open_pipeline_revenue or 0.0,
                "purchase_count": p.it_purchase_count,
                "account_manager": p.account_manager_id.name or _("Chưa gán"),
                "churn_risk_level": p.churn_risk_level or "low",
                "churn_risk_label": risk_labels.get(p.churn_risk_level, _("Thấp")),
                "churn_risk_score": p.churn_risk_score or 0,
            }
            for p in vip_records
        ]

        churn_candidates = partners.filtered(
            lambda p: (p.churn_risk_score or 0) >= 30
        ).sorted(key=lambda p: (-(p.churn_risk_score or 0), -(p.it_total_spent or 0.0), p.id))[:12]
        churn_watchlist = []
        for p in churn_candidates:
            days_inactive = (
                max(0, (today - p.last_interaction_at.date()).days)
                if p.last_interaction_at
                else None
            )
            churn_watchlist.append(
                {
                    "id": p.id,
                    "code": p.customer_code or "",
                    "name": p.name,
                    "tier": p.customer_tier or "prospect",
                    "tier_label": tier_labels.get(p.customer_tier, _("Tiềm năng")),
                    "account_manager": p.account_manager_id.name or _("Chưa gán"),
                    "days_inactive": days_inactive,
                    "open_tickets": p.it_open_ticket_count or 0,
                    "churn_risk_score": p.churn_risk_score or 0,
                    "churn_risk_level": p.churn_risk_level or "low",
                    "churn_risk_label": risk_labels.get(p.churn_risk_level, _("Thấp")),
                    "reasons": p.churn_risk_reasons or "",
                    "total_spent": p.it_total_spent or 0.0,
                }
            )

        return {
            "user": {
                "name": user.name,
                "is_manager": is_manager,
                "can_create_care": self.env["it.customer.care"].has_access("create"),
            },
            "filters": {
                "tiers": [{"key": k, "label": tier_labels[k]} for k in tier_keys],
                "risks": [{"key": k, "label": risk_labels[k]} for k in ("high", "medium", "low")],
                "industries": [{"key": k, "label": lbl} for k, lbl in INDUSTRY_SELECTION],
            },
            "kpis": {
                "total_customers": total_customers,
                "vip_count": tier_buckets["vip"]["count"],
                "vip_revenue": vip_revenue,
                "vip_revenue_share": vip_revenue_share,
                "new_customers": lifecycle_buckets["new"]["count"],
                "returning_customers": lifecycle_buckets["returning"]["count"],
                "prospect_customers": lifecycle_buckets["prospect"]["count"],
                "conversion_rate": conversion_rate,
                "won_count": len(won_leads),
                "lost_count": len(lost_leads),
                "closed_count": closed_count,
                "total_spent": total_spent,
                "open_pipeline_revenue": open_pipeline,
                "weighted_forecast_revenue": round(weighted_forecast_revenue, 0),
                "high_churn_count": risk_counts["high"],
                "medium_churn_count": risk_counts["medium"],
                "open_tickets": open_tickets_total,
            },
            "tier_breakdown": tier_breakdown,
            "lifecycle_breakdown": lifecycle_breakdown,
            "pipeline_funnel": funnel_rows,
            "revenue_forecast_months": month_buckets,
            "vip_customers": vip_customers,
            "churn_watchlist": churn_watchlist,
            "churn_distribution": {
                "high": risk_counts["high"],
                "medium": risk_counts["medium"],
                "low": risk_counts["low"],
                "high_pct": round(100.0 * risk_counts["high"] / total_customers, 1)
                if total_customers
                else 0.0,
                "medium_pct": round(100.0 * risk_counts["medium"] / total_customers, 1)
                if total_customers
                else 0.0,
                "low_pct": round(100.0 * risk_counts["low"] / total_customers, 1)
                if total_customers
                else 0.0,
            },
        }

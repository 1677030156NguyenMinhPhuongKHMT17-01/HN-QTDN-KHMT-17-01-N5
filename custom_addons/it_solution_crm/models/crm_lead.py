import json
from datetime import timedelta

import requests
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.mail import html2plaintext


class CrmLead(models.Model):
    _inherit = "crm.lead"

    solution_type = fields.Selection(
        [
            ("network", "Mạng LAN/Wi-Fi"),
            ("camera", "Camera giám sát"),
            ("server", "Máy chủ/Lưu trữ"),
            ("device", "Thiết bị văn phòng"),
            ("maintenance", "Bảo trì hệ thống"),
            ("other", "Khác"),
        ],
        string="Nhóm giải pháp",
        tracking=True,
    )
    requirements_summary = fields.Text("Nhu cầu kỹ thuật", tracking=True)
    site_address = fields.Char("Địa điểm khảo sát")
    site_survey_required = fields.Boolean("Cần khảo sát hiện trạng", tracking=True)
    site_survey_at = fields.Datetime("Lịch khảo sát", tracking=True)
    quotation_due_date = fields.Date("Ngày hẹn gửi báo giá", tracking=True, copy=False)
    quotation_sent_at = fields.Datetime("Thời điểm gửi báo giá", tracking=True)
    consulting_state = fields.Selection(
        [
            ("new", "Mới"),
            ("qualified", "Đã xác minh"),
            ("survey", "Khảo sát"),
            ("solution", "Thiết kế giải pháp"),
            ("approval", "Chờ phê duyệt"),
            ("quotation", "Đã gửi báo giá"),
            ("won", "Khách đồng ý"),
            ("lost", "Thất bại"),
        ],
        string="Quy trình tư vấn",
        default="new",
        required=True,
        tracking=True,
    )
    solution_summary = fields.Html("Phương án kỹ thuật")
    presales_user_id = fields.Many2one(
        "res.users", string="Kỹ sư giải pháp", tracking=True
    )
    manager_user_id = fields.Many2one(
        "res.users", string="Trưởng phòng phê duyệt", tracking=True
    )
    approval_state = fields.Selection(
        [
            ("draft", "Chưa gửi"),
            ("pending", "Chờ duyệt"),
            ("approved", "Đã duyệt"),
            ("rejected", "Từ chối"),
        ],
        string="Trạng thái phê duyệt",
        default="draft",
        required=True,
        tracking=True,
    )
    approval_note = fields.Text("Ý kiến phê duyệt", tracking=True)
    approved_by_id = fields.Many2one("res.users", string="Người phê duyệt", readonly=True)
    approved_at = fields.Datetime("Thời điểm phê duyệt", readonly=True)
    hr_employee_id = fields.Many2one(
        "nhan_vien",
        string="Nhân viên phụ trách",
        compute="_compute_hr_employee_id",
        store=True,
    )
    it_task_ids = fields.One2many("project.task", "crm_lead_id", string="Công việc")
    it_task_count = fields.Integer(compute="_compute_it_task_count")
    consultation_session_ids = fields.One2many("it.consultation.session", "lead_id", string="Lịch sử tư vấn")
    consultation_count = fields.Integer("Số lần tư vấn", compute="_compute_consultation_metrics", store=True)
    successful_consultation_count = fields.Integer("Số lần tư vấn đạt", compute="_compute_consultation_metrics", store=True)
    good_rating_count = fields.Integer("Số đánh giá tốt", compute="_compute_consultation_metrics", store=True)
    successful_no_order_count = fields.Integer("Tư vấn đạt nhưng chưa mua", compute="_compute_consultation_metrics", store=True)
    ai_requirement_input = fields.Text("Nội dung khách hàng để AI phân tích")
    ai_analysis_json = fields.Text("JSON phân tích AI", readonly=True)
    ai_provider_status = fields.Selection(
        [
            ("none", "Chưa phân tích"),
            ("fallback", "AI nội bộ"),
            ("success", "AI kết nối ngoài thành công"),
            ("failed", "Kết nối ngoài lỗi, dùng AI nội bộ"),
        ],
        string="Trạng thái AI",
        default="none",
        readonly=True,
    )
    ai_confidence = fields.Float("Độ tin cậy AI", readonly=True)
    ai_last_analyzed_at = fields.Datetime("Thời điểm AI phân tích", readonly=True)
    ai_error_message = fields.Text("Lỗi kết nối AI", readonly=True)
    calendar_event_id = fields.Char("Mã sự kiện Google Calendar", readonly=True)
    calendar_event_url = fields.Char("Liên kết Google Calendar", readonly=True)
    calendar_synced_at = fields.Datetime("Thời điểm đồng bộ lịch", readonly=True)
    partner_customer_tier = fields.Selection(
        related="partner_id.customer_tier",
        string="Hạng khách hàng",
    )
    lead_score = fields.Float(
        "Điểm tiềm năng (0-100)",
        compute="_compute_lead_score",
        store=True,
        index=True,
        aggregator="avg",
    )
    lead_grade = fields.Selection(
        [
            ("hot", "Rất tiềm năng (A)"),
            ("warm", "Tiềm năng (B)"),
            ("cold", "Cần nuôi dưỡng (C)"),
        ],
        string="Xếp hạng tiềm năng",
        compute="_compute_lead_score",
        store=True,
        index=True,
    )
    lead_score_summary = fields.Text(
        "Chi tiết chấm điểm",
        compute="_compute_lead_score",
        store=True,
    )
    auto_assigned_at = fields.Datetime(
        "Thời điểm phân bổ tự động",
        readonly=True,
        copy=False,
    )
    assignment_note = fields.Char(
        "Lý do phân bổ",
        readonly=True,
        copy=False,
    )

    @api.depends(
        "expected_revenue",
        "partner_id",
        "partner_id.is_company",
        "partner_id.phone",
        "partner_id.email",
        "phone",
        "email_from",
        "solution_type",
        "requirements_summary",
        "site_survey_required",
        "site_survey_at",
        "consulting_state",
        "approval_state",
        "ai_provider_status",
        "ai_confidence",
        "consultation_count",
        "successful_consultation_count",
        "good_rating_count",
        "successful_no_order_count",
    )
    def _compute_lead_score(self):
        stage_scores = {
            "won": 25,
            "quotation": 22,
            "approval": 18,
            "solution": 14,
            "survey": 12,
            "qualified": 8,
            "new": 4,
            "lost": 0,
        }
        for lead in self:
            revenue = lead.expected_revenue or 0.0
            if revenue >= 250000000:
                rev_pts = 30
            elif revenue >= 150000000:
                rev_pts = 24
            elif revenue >= 80000000:
                rev_pts = 18
            elif revenue > 0:
                rev_pts = 10
            else:
                rev_pts = 0

            partner = lead.partner_id
            company_pts = 6 if (partner and partner.is_company) else (3 if partner else 0)
            has_contact = bool(
                lead.phone
                or lead.email_from
                or (partner and (partner.phone or partner.email))
            )
            contact_pts = 4 if has_contact else 0
            solution_pts = 5 if lead.solution_type else 0
            req_text = (lead.requirements_summary or "").strip()
            req_pts = 5 if len(req_text) >= 20 else (2 if req_text else 0)
            profile_pts = company_pts + contact_pts + solution_pts + req_pts

            stage_base = stage_scores.get(lead.consulting_state or "new", 0)
            survey_bonus = (
                3
                if lead.site_survey_required
                and lead.site_survey_at
                and lead.consulting_state not in ("won", "lost")
                else 0
            )
            stage_pts = min(25, stage_base + survey_bonus)

            consult_pts = (
                10
                if lead.successful_consultation_count >= 1
                else (4 if lead.consultation_count >= 1 else 0)
            )
            rating_pts = 7 if lead.good_rating_count >= 1 else 0
            no_order_pts = (
                3
                if lead.successful_no_order_count >= 1
                and lead.consulting_state not in ("won", "lost")
                else 0
            )
            ai_pts = 0
            if lead.ai_provider_status in ("success", "fallback"):
                conf = lead.ai_confidence or 0.0
                if conf >= 0.8:
                    ai_pts = 8
                elif conf >= 0.5:
                    ai_pts = 5
            signal_pts = min(25, consult_pts + rating_pts + no_order_pts + ai_pts)

            raw_total = float(rev_pts + profile_pts + stage_pts + signal_pts)
            total = min(raw_total, 30.0) if lead.consulting_state == "lost" else min(raw_total, 100.0)

            if total >= 75.0:
                grade = "hot"
                grade_label = "Rất tiềm năng (A)"
            elif total >= 50.0:
                grade = "warm"
                grade_label = "Tiềm năng (B)"
            else:
                grade = "cold"
                grade_label = "Cần nuôi dưỡng (C)"

            lines = [
                "Tổng điểm: %.0f/100 (%s)" % (total, grade_label),
                "- Doanh thu kỳ vọng: %s/30" % rev_pts,
                "- Hồ sơ & nhu cầu kỹ thuật: %s/20" % profile_pts,
                "- Tiến độ quy trình & khảo sát: %s/25" % stage_pts,
                "- Tín hiệu tư vấn & AI: %s/25" % signal_pts,
            ]
            if lead.consulting_state == "lost":
                lines.append("- Giới hạn tối đa 30đ do cơ hội đã thất bại.")

            lead.lead_score = total
            lead.lead_grade = grade
            lead.lead_score_summary = "\n".join(lines)

    @api.depends("user_id")
    def _compute_hr_employee_id(self):
        employees = self.env["nhan_vien"].search(
            [("user_id", "in", self.mapped("user_id").ids)]
        )
        employee_by_user = {employee.user_id.id: employee for employee in employees}
        for lead in self:
            lead.hr_employee_id = employee_by_user.get(lead.user_id.id) or False

    def _compute_it_task_count(self):
        grouped = self.env["project.task"]._read_group(
            [("crm_lead_id", "in", self.ids)], ["crm_lead_id"], ["__count"]
        )
        counts = {lead.id: count for lead, count in grouped}
        for lead in self:
            lead.it_task_count = counts.get(lead.id, 0)

    @api.depends("consultation_session_ids.state", "consultation_session_ids.outcome", "consultation_session_ids.purchase_outcome", "consultation_session_ids.customer_rating")
    def _compute_consultation_metrics(self):
        for lead in self:
            sessions = lead.consultation_session_ids.filtered(lambda session: session.state == "done")
            lead.consultation_count = len(sessions)
            lead.successful_consultation_count = len(sessions.filtered(lambda session: session.outcome == "successful"))
            lead.good_rating_count = len(sessions.filtered(lambda session: session.customer_rating in ("4", "5")))
            lead.successful_no_order_count = len(sessions.filtered(lambda session: session.outcome == "successful" and session.purchase_outcome == "not_ordered"))

    def _config_param(self, key):
        return (
            self.env["ir.config_parameter"]
            .sudo()
            .get_str("it_solution_crm.%s" % key)
        )

    def _config_bool(self, key, default=False):
        return (
            self.env["ir.config_parameter"]
            .sudo()
            .get_bool("it_solution_crm.%s" % key, default=default)
        )

    @api.model
    def _filter_role_users(self, include_xmlid, exclude_xmlid=None):
        include_group = self.env.ref(include_xmlid, raise_if_not_found=False)
        if not include_group:
            return self.env["res.users"]
        excluded_ids = set()
        if exclude_xmlid:
            exclude_group = self.env.ref(exclude_xmlid, raise_if_not_found=False)
            if exclude_group:
                excluded_ids = set(exclude_group.sudo().all_user_ids.ids)
        pool = include_group.sudo().all_user_ids.filtered(
            lambda u: u.active and not u.share and u.id != 1 and u.id not in excluded_ids
        )
        if not pool:
            pool = include_group.sudo().all_user_ids.filtered(
                lambda u: u.active and not u.share and u.id != 1
            )
        return pool.sorted(key=lambda u: u.id)

    @api.model
    def _get_eligible_sales_users(self):
        return self._filter_role_users(
            "it_solution_crm.group_it_solution_user",
            "it_solution_crm.group_it_solution_presales",
        )

    @api.model
    def _get_eligible_presales_users(self):
        return self._filter_role_users(
            "it_solution_crm.group_it_solution_presales",
            "it_solution_crm.group_it_solution_manager",
        )

    @api.model
    def _build_workload_map(self, user_field, users, exclude_lead_ids=None):
        workload = {
            user.id: {
                "total": 0,
                "hot": 0,
                "warm": 0,
                "cold": 0,
                "score_sum": 0.0,
                "revenue": 0.0,
            }
            for user in users
        }
        if not users:
            return workload
        domain = [
            ("type", "=", "opportunity"),
            ("solution_type", "!=", False),
            ("consulting_state", "not in", ("won", "lost")),
            (user_field, "in", users.ids),
        ]
        if exclude_lead_ids:
            domain.append(("id", "not in", list(exclude_lead_ids)))
        open_leads = self.sudo().search(domain)
        for lead in open_leads:
            uid = getattr(lead, user_field).id
            bucket = workload.get(uid)
            if not bucket:
                continue
            bucket["total"] += 1
            grade = lead.lead_grade or "cold"
            if grade in ("hot", "warm", "cold"):
                bucket[grade] += 1
            bucket["score_sum"] += lead.lead_score or 0.0
            bucket["revenue"] += lead.expected_revenue or 0.0
        return workload

    @staticmethod
    def _choose_best_balanced_user(
        lead_grade, lead_score, expected_revenue, users, workload_map, strategy="stratified"
    ):
        grade = lead_grade if lead_grade in ("hot", "warm", "cold") else "cold"
        if strategy == "round_robin":
            chosen = min(
                users,
                key=lambda u: (
                    workload_map[u.id]["total"],
                    workload_map[u.id]["revenue"],
                    u.id,
                ),
            )
        else:
            chosen = min(
                users,
                key=lambda u: (
                    workload_map[u.id][grade],
                    workload_map[u.id]["total"],
                    workload_map[u.id]["score_sum"],
                    workload_map[u.id]["revenue"],
                    u.id,
                ),
            )
        bucket = workload_map[chosen.id]
        bucket["total"] += 1
        bucket[grade] += 1
        bucket["score_sum"] += lead_score or 0.0
        bucket["revenue"] += expected_revenue or 0.0
        return chosen

    def _sync_assigned_project_and_tasks(self):
        project_model = self.env["project.project"].sudo()
        for lead in self:
            project = project_model.search(
                [("crm_lead_id", "=", lead.id), ("is_it_consulting_project", "=", True)],
                limit=1,
            )
            if project:
                members = lead.user_id | lead.presales_user_id | lead.manager_user_id
                project.write({"team_member_ids": [(6, 0, members.ids)]})
            open_tasks = lead.it_task_ids.filtered(
                lambda task: task.it_status in ("pending", "in_progress")
            )
            for task in open_tasks:
                assignee = lead._task_assignee(task.it_task_kind)
                if assignee:
                    task.with_context(skip_operation_log=True).write(
                        {"user_ids": [(6, 0, assignee.ids)]}
                    )

    def _assign_leads_balanced(
        self,
        sales_users=None,
        presales_users=None,
        assign_sales=True,
        assign_presales=True,
        strategy="stratified",
        rebalance=False,
        sync_projects=True,
        log_action=True,
    ):
        if not self:
            return self
        sales_pool = sales_users if sales_users is not None else self._get_eligible_sales_users()
        presales_pool = (
            presales_users if presales_users is not None else self._get_eligible_presales_users()
        )
        do_sales = bool(assign_sales and sales_pool)
        do_presales = bool(assign_presales and presales_pool)
        if not do_sales and not do_presales:
            return self

        self._compute_lead_score()
        ordered_leads = self.sorted(
            key=lambda item: (item.lead_score or 0.0, item.expected_revenue or 0.0, -item.id),
            reverse=True,
        )
        exclude_ids = self.ids if rebalance else None
        sales_workload = (
            self._build_workload_map("user_id", sales_pool, exclude_lead_ids=exclude_ids)
            if do_sales
            else {}
        )
        presales_workload = (
            self._build_workload_map(
                "presales_user_id", presales_pool, exclude_lead_ids=exclude_ids
            )
            if do_presales
            else {}
        )

        grade_labels = dict(self._fields["lead_grade"].selection)
        short_grades = {
            "hot": "Hạng A",
            "warm": "Hạng B",
            "cold": "Hạng C",
        }
        now_ts = fields.Datetime.now()
        write_ctx = {
            "skip_it_task_triggers": True,
            "skip_operation_log": True,
        }
        for lead in ordered_leads:
            vals = {"auto_assigned_at": now_ts}
            note_parts = []
            if do_sales:
                chosen_sales = self._choose_best_balanced_user(
                    lead.lead_grade,
                    lead.lead_score,
                    lead.expected_revenue,
                    sales_pool,
                    sales_workload,
                    strategy=strategy,
                )
                vals["user_id"] = chosen_sales.id
                note_parts.append("Sales: %s" % chosen_sales.name)
            if do_presales:
                chosen_presales = self._choose_best_balanced_user(
                    lead.lead_grade,
                    lead.lead_score,
                    lead.expected_revenue,
                    presales_pool,
                    presales_workload,
                    strategy=strategy,
                )
                vals["presales_user_id"] = chosen_presales.id
                note_parts.append("Presales: %s" % chosen_presales.name)
            grade_text = short_grades.get(
                lead.lead_grade, grade_labels.get(lead.lead_grade, "Hạng C")
            )
            vals["assignment_note"] = "Phân bổ đồng đều (%s - %.0fđ | %s)" % (
                grade_text,
                lead.lead_score or 0.0,
                ", ".join(note_parts),
            )
            lead.with_context(**write_ctx).write(vals)

        if sync_projects:
            ordered_leads._sync_assigned_project_and_tasks()
        if log_action:
            for lead in ordered_leads:
                self.env["it.operation.log"].log(
                    lead,
                    "update",
                    {
                        "event": "balanced_assign",
                        "user_id": lead.user_id.id,
                        "presales_user_id": lead.presales_user_id.id,
                        "lead_score": lead.lead_score,
                        "lead_grade": lead.lead_grade,
                        "strategy": strategy,
                    },
                )
        return ordered_leads

    def action_recompute_lead_score(self):
        self._compute_lead_score()
        return True

    def action_auto_assign_lead(self):
        if not self.env.user.has_group("it_solution_crm.group_it_solution_manager"):
            raise AccessError(_("Chỉ quản lý tư vấn giải pháp IT được phân bổ khách hàng."))
        self._assign_leads_balanced(rebalance=True, sync_projects=True)
        return True

    @api.model
    def _cron_auto_score_and_assign_leads(self):
        sales_pool = self._get_eligible_sales_users()
        presales_pool = self._get_eligible_presales_users()
        open_domain = [
            ("type", "=", "opportunity"),
            ("solution_type", "!=", False),
            ("consulting_state", "not in", ("won", "lost")),
        ]
        if self._config_bool("auto_assign_leads", default=True) and sales_pool:
            unassigned_sales = self.search(
                open_domain
                + ["|", ("user_id", "=", False), ("user_id", "not in", sales_pool.ids)]
            )
            if unassigned_sales:
                unassigned_sales._assign_leads_balanced(
                    sales_users=sales_pool,
                    assign_sales=True,
                    assign_presales=False,
                    rebalance=True,
                    sync_projects=True,
                )
        if self._config_bool("auto_assign_presales", default=True) and presales_pool:
            unassigned_presales = self.search(
                open_domain + [("presales_user_id", "=", False)]
            )
            if unassigned_presales:
                unassigned_presales._assign_leads_balanced(
                    presales_users=presales_pool,
                    assign_sales=False,
                    assign_presales=True,
                    rebalance=False,
                    sync_projects=True,
                )
        return True

    def _fallback_ai_analysis(self, text):
        lowered = (text or "").lower()
        solution_type = "other"
        if any(keyword in lowered for keyword in ("wifi", "wi-fi", "lan", "network", "mạng", "mang")):
            solution_type = "network"
        elif any(keyword in lowered for keyword in ("camera", "cctv", "giám sát", "giam sat")):
            solution_type = "camera"
        elif any(keyword in lowered for keyword in ("server", "storage", "nas", "máy chủ", "may chu", "lưu trữ", "luu tru")):
            solution_type = "server"
        elif any(keyword in lowered for keyword in ("printer", "pc", "laptop", "device", "máy in", "may in", "máy tính", "may tinh")):
            solution_type = "device"
        elif any(keyword in lowered for keyword in ("maintenance", "support", "bao tri", "bảo trì", "hỗ trợ", "ho tro")):
            solution_type = "maintenance"

        return {
            "solution_type": solution_type,
            "requirements_summary": text,
            "site_survey_required": solution_type in ("network", "camera", "server"),
            "solution_summary": _(
                "<p>AI gợi ý: xác nhận mục tiêu kinh doanh, hiện trạng hạ tầng, "
                "số lượng người dùng/thiết bị, yêu cầu bảo mật và SLA mong muốn "
                "trước khi lập phương án kỹ thuật cuối cùng.</p>"
            ),
            "confidence": 0.55,
        }

    def _call_ai_analysis_api(self, text):
        endpoint = self._config_param("ai_endpoint")
        api_key = self._config_param("ai_api_key")
        model = self._config_param("ai_model") or "gpt-4o-mini"
        if not endpoint or not api_key:
            return self._fallback_ai_analysis(text), "fallback", False

        payload = {
            "model": model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Extract an IT solution CRM requirement as JSON with keys: "
                        "solution_type, requirements_summary, site_survey_required, "
                        "solution_summary, confidence. Write requirements_summary and "
                        "solution_summary in Vietnamese. solution_type must be one of "
                        "network,camera,server,device,maintenance,other."
                    ),
                },
                {"role": "user", "content": text},
            ],
        }
        response = requests.post(
            endpoint,
            headers={
                "Authorization": "Bearer %s" % api_key,
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        content = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "{}")
        )
        return json.loads(content), "success", data

    def action_ai_analyze_requirement(self):
        valid_types = dict(self._fields["solution_type"].selection)
        for lead in self:
            source_text = lead.ai_requirement_input or lead.requirements_summary
            if not source_text:
                raise UserError(_("Vui lòng nhập nội dung nhu cầu khách hàng để AI phân tích."))
            try:
                analysis, status, raw_response = lead._call_ai_analysis_api(source_text)
                solution_type = analysis.get("solution_type") or "other"
                if solution_type not in valid_types:
                    solution_type = "other"
                lead.write(
                    {
                        "solution_type": solution_type,
                        "requirements_summary": analysis.get("requirements_summary")
                        or source_text,
                        "site_survey_required": bool(
                            analysis.get("site_survey_required")
                        ),
                        "solution_summary": analysis.get("solution_summary")
                        or lead.solution_summary,
                        "ai_analysis_json": json.dumps(
                            analysis, ensure_ascii=False, indent=2
                        ),
                        "ai_provider_status": status,
                        "ai_confidence": float(analysis.get("confidence") or 0.0),
                        "ai_last_analyzed_at": fields.Datetime.now(),
                        "ai_error_message": False,
                    }
                )
                if raw_response:
                    lead.message_post(
                        body=_("AI đã phân tích nhu cầu và tự động cập nhật hồ sơ cơ hội này.")
                    )
            except Exception as error:
                fallback = lead._fallback_ai_analysis(source_text)
                lead.write(
                    {
                        "solution_type": fallback["solution_type"],
                        "requirements_summary": fallback["requirements_summary"],
                        "site_survey_required": fallback["site_survey_required"],
                        "solution_summary": fallback["solution_summary"],
                        "ai_analysis_json": json.dumps(
                            fallback, ensure_ascii=False, indent=2
                        ),
                        "ai_provider_status": "failed",
                        "ai_confidence": fallback["confidence"],
                        "ai_last_analyzed_at": fields.Datetime.now(),
                        "ai_error_message": str(error),
                    }
                )
        return True

    def action_sync_site_survey_calendar(self):
        calendar_id = self._config_param("google_calendar_id") or "primary"
        token = self._config_param("google_access_token")
        if not token:
            raise UserError(_("Chưa cấu hình mã truy cập Google Calendar."))
        for lead in self:
            if not lead.site_survey_at:
                raise UserError(_("Vui lòng thiết lập lịch khảo sát hiện trạng trước khi đồng bộ."))
            start = fields.Datetime.to_datetime(lead.site_survey_at)
            stop = start + timedelta(hours=1)
            payload = {
                "summary": _("Khảo sát hiện trạng CNTT - %s") % lead.name,
                "location": lead.site_address or "",
                "description": lead.requirements_summary or "",
                "start": {"dateTime": start.isoformat(), "timeZone": "Asia/Ho_Chi_Minh"},
                "end": {"dateTime": stop.isoformat(), "timeZone": "Asia/Ho_Chi_Minh"},
            }
            response = requests.post(
                "https://www.googleapis.com/calendar/v3/calendars/%s/events"
                % calendar_id,
                headers={
                    "Authorization": "Bearer %s" % token,
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=20,
            )
            response.raise_for_status()
            event = response.json()
            lead.write(
                {
                    "calendar_event_id": event.get("id"),
                    "calendar_event_url": event.get("htmlLink"),
                    "calendar_synced_at": fields.Datetime.now(),
                }
            )
            lead.message_post(body=_("Đã đồng bộ lịch khảo sát hiện trạng lên Google Calendar."))
        return True

    def _task_assignee(self, kind):
        self.ensure_one()
        if kind in ("site_survey", "solution_design"):
            return self.presales_user_id or self.user_id
        if kind == "approval":
            return self.manager_user_id or self.user_id
        return self.user_id

    @api.model
    def _ensure_pipeline_stages(self):
        """Normalize the 6 Vietnamese sales pipeline stages across languages."""
        stage_specs = [
            ("crm.stage_lead1", "Khách hàng tiềm năng", 10, False, False),
            ("it_solution_crm.stage_it_contacted", "Đã liên hệ", 20, False, False),
            ("crm.stage_lead2", "Đang tư vấn", 30, False, False),
            ("crm.stage_lead3", "Đang đàm phán", 40, False, False),
            ("crm.stage_lead4", "Thành công", 70, False, True),
            ("it_solution_crm.stage_it_lost", "Thất bại", 80, True, False),
        ]
        vi_active = bool(
            self.env["res.lang"].sudo().search(
                [("code", "=", "vi_VN"), ("active", "=", True)], limit=1
            )
        )
        Stage = self.env["crm.stage"].sudo()
        for xmlid, label, seq, fold_val, is_won_val in stage_specs:
            stage = self.env.ref(xmlid, raise_if_not_found=False)
            if not stage and xmlid == "it_solution_crm.stage_it_contacted":
                stage = Stage.create(
                    {
                        "name": label,
                        "sequence": seq,
                        "fold": fold_val,
                        "is_won": is_won_val,
                    }
                )
            if not stage:
                continue
            stage_vals = {}
            en_stage = stage.with_context(lang="en_US")
            if en_stage.name != label:
                stage_vals["name"] = label
            if stage.sequence != seq:
                stage_vals["sequence"] = seq
            if bool(stage.fold) != bool(fold_val):
                stage_vals["fold"] = fold_val
            if bool(stage.is_won) != bool(is_won_val):
                stage_vals["is_won"] = is_won_val
            if stage_vals:
                en_stage.write(stage_vals)
            if vi_active and stage.with_context(lang="vi_VN").name != label:
                stage.with_context(lang="vi_VN").write({"name": label})

        contacted_stage = self.env.ref(
            "it_solution_crm.stage_it_contacted", raise_if_not_found=False
        )
        if contacted_stage:
            qualified_leads = self.sudo().search(
                [
                    ("type", "=", "opportunity"),
                    ("solution_type", "!=", False),
                    ("consulting_state", "=", "qualified"),
                    ("stage_id", "!=", contacted_stage.id),
                ]
            )
            if qualified_leads:
                qualified_leads.with_context(
                    skip_stage_reverse_sync=True,
                    skip_it_task_triggers=True,
                    skip_operation_log=True,
                ).write({"stage_id": contacted_stage.id})
        return True

    def _stage_for_consulting_state(self, consulting_state):
        mapping = {
            "new": "crm.stage_lead1",
            "qualified": "it_solution_crm.stage_it_contacted",
            "survey": "crm.stage_lead2",
            "solution": "crm.stage_lead2",
            "approval": "crm.stage_lead3",
            "quotation": "crm.stage_lead3",
            "won": "crm.stage_lead4",
            "lost": "it_solution_crm.stage_it_lost",
        }
        xmlid = mapping.get(consulting_state)
        if not xmlid:
            return self.env["crm.stage"]
        return self.env.ref(xmlid, raise_if_not_found=False) or self.env["crm.stage"]

    def _consulting_state_for_stage(self, stage):
        self.ensure_one()
        stage_lead1 = self.env.ref("crm.stage_lead1", raise_if_not_found=False)
        stage_contacted = self.env.ref(
            "it_solution_crm.stage_it_contacted", raise_if_not_found=False
        )
        stage_lead2 = self.env.ref("crm.stage_lead2", raise_if_not_found=False)
        stage_lead3 = self.env.ref("crm.stage_lead3", raise_if_not_found=False)
        stage_lead4 = self.env.ref("crm.stage_lead4", raise_if_not_found=False)
        stage_lost = self.env.ref(
            "it_solution_crm.stage_it_lost", raise_if_not_found=False
        )

        if stage.is_won or (stage_lead4 and stage.id == stage_lead4.id):
            return "won"
        if stage.fold or (stage_lost and stage.id == stage_lost.id):
            return "lost"
        if stage_lead1 and stage.id == stage_lead1.id:
            return "new"
        if stage_contacted and stage.id == stage_contacted.id:
            return "qualified"
        if stage_lead2 and stage.id == stage_lead2.id:
            if self.consulting_state in ("survey", "solution"):
                return self.consulting_state
            return "survey" if self.site_survey_required else "solution"
        if stage_lead3 and stage.id == stage_lead3.id:
            if self.consulting_state in ("approval", "quotation"):
                return self.consulting_state
            return "quotation" if self.approval_state == "approved" else "approval"
        return False

    def _ensure_won_purchase_record(self):
        Purchase = self.env["it.customer.purchase"]
        if not Purchase.has_access("create"):
            return Purchase.browse()
        existing_lead_ids = set(
            Purchase.search(
                [("lead_id", "in", self.ids), ("state", "!=", "cancelled")]
            )
            .mapped("lead_id")
            .ids
        )
        created = Purchase.browse()
        for lead in self:
            if not lead.partner_id or lead.id in existing_lead_ids:
                continue
            sales_uid = (lead.user_id or self.env.user).id
            purchase_date = (
                fields.Datetime.context_timestamp(lead, lead.date_closed).date()
                if lead.date_closed
                else fields.Date.context_today(lead)
            )
            created |= Purchase.create(
                {
                    "partner_id": lead.partner_id.id,
                    "lead_id": lead.id,
                    "purchase_date": purchase_date,
                    "solution_type": lead.solution_type or "other",
                    "summary": lead.name,
                    "amount": lead.expected_revenue or 0.0,
                    "currency_id": (
                        lead.company_currency or self.env.company.currency_id
                    ).id,
                    "salesperson_id": sales_uid,
                    "state": "confirmed",
                }
            )
            existing_lead_ids.add(lead.id)
        return created

    def _create_it_task(self, kind, name, deadline=None):
        self.ensure_one()
        if deadline:
            deadline = fields.Datetime.to_datetime(deadline)
        existing = self.env["project.task"].with_context(active_test=False).search(
            [("crm_lead_id", "=", self.id), ("it_task_kind", "=", kind)], limit=1
        )
        if existing:
            updates = {"name": name, "partner_id": self.partner_id.id}
            if deadline:
                updates["date_deadline"] = deadline
            assignee = self._task_assignee(kind)
            if assignee:
                updates["user_ids"] = [(6, 0, assignee.ids)]
            existing.write(updates)
            return existing
        project = self.env["project.project"].search(
            [("crm_lead_id", "=", self.id), ("is_it_consulting_project", "=", True)],
            limit=1,
        )
        values = {
            "name": name,
            "crm_lead_id": self.id,
            "it_task_kind": kind,
            "partner_id": self.partner_id.id,
            "date_deadline": deadline,
        }
        if project:
            values["project_id"] = project.id
        assignee = self._task_assignee(kind)
        if assignee:
            values["user_ids"] = [(6, 0, assignee.ids)]
        return self.env["project.task"].create(values)

    def _complete_it_tasks(self, kind, status="done"):
        self.ensure_one()
        tasks = self.it_task_ids.filtered(
            lambda task: task.it_task_kind == kind
            and task.it_status not in ("done", "cancelled")
        )
        values = {"it_status": status}
        if status == "done":
            values["it_completed_at"] = fields.Datetime.now()
            values["state"] = "1_done"
        elif status == "cancelled":
            values["state"] = "1_canceled"
        tasks.write(values)
        return tasks

    @api.model_create_multi
    def create(self, values_list):
        prepared = []
        for values in values_list:
            item = dict(values)
            if item.get("consulting_state") and "stage_id" not in item:
                stage = self._stage_for_consulting_state(item["consulting_state"])
                if stage:
                    item["stage_id"] = stage.id
            prepared.append(item)
        leads = super().create(prepared)
        new_partners = leads.filtered(
            lambda l: l.partner_id and l.solution_type and not l.partner_id.is_it_customer
        ).mapped("partner_id")
        if new_partners:
            new_partners.write({"is_it_customer": True})
        if self.env.context.get("skip_initial_it_task"):
            return leads
        if not self.env.context.get("skip_auto_assign"):
            enable_sales = self._config_bool("auto_assign_leads", default=True)
            enable_presales = self._config_bool("auto_assign_presales", default=True)
            both_ids = []
            only_sales_ids = []
            only_presales_ids = []
            for lead, raw_vals in zip(leads, values_list):
                if lead.type != "opportunity" or not lead.solution_type:
                    continue
                need_sales = enable_sales and not raw_vals.get("user_id")
                need_presales = enable_presales and not raw_vals.get("presales_user_id")
                if need_sales and need_presales:
                    both_ids.append(lead.id)
                elif need_sales:
                    only_sales_ids.append(lead.id)
                elif need_presales:
                    only_presales_ids.append(lead.id)
            if both_ids:
                self.browse(both_ids)._assign_leads_balanced(
                    assign_sales=True,
                    assign_presales=True,
                    rebalance=True,
                    sync_projects=False,
                    log_action=False,
                )
            if only_sales_ids:
                self.browse(only_sales_ids)._assign_leads_balanced(
                    assign_sales=True,
                    assign_presales=False,
                    rebalance=True,
                    sync_projects=False,
                    log_action=False,
                )
            if only_presales_ids:
                self.browse(only_presales_ids)._assign_leads_balanced(
                    assign_sales=False,
                    assign_presales=True,
                    rebalance=True,
                    sync_projects=False,
                    log_action=False,
                )
        deadline = fields.Date.context_today(self) + timedelta(days=1)
        for lead in leads.filtered(lambda item: item.type == "opportunity"):
            self.env["it.operation.log"].log(lead, "create", {"consulting_state": lead.consulting_state})
            lead._create_it_task(
                "initial_contact",
                _("Liên hệ xác minh nhu cầu - %s") % lead.name,
                deadline,
            )
        return leads

    def write(self, values):
        if "consulting_state" in values and "stage_id" not in values:
            stage = self._stage_for_consulting_state(values["consulting_state"])
            if stage:
                values = {**values, "stage_id": stage.id}
        result = super().write(values)
        if (
            "stage_id" in values
            and "consulting_state" not in values
            and not self.env.context.get("skip_stage_reverse_sync")
        ):
            stage = self.env["crm.stage"].browse(values["stage_id"]).exists()
            if stage:
                for lead in self.filtered(lambda l: l.type == "opportunity" and l.solution_type):
                    target_cs = lead._consulting_state_for_stage(stage)
                    if target_cs and target_cs != lead.consulting_state:
                        sync_vals = {"consulting_state": target_cs}
                        if target_cs == "won":
                            sync_vals["probability"] = 100
                            if not lead.date_closed:
                                sync_vals["date_closed"] = fields.Datetime.now()
                        elif target_cs == "lost":
                            sync_vals["probability"] = 0
                            if not lead.date_closed:
                                sync_vals["date_closed"] = fields.Datetime.now()
                        lead.with_context(
                            skip_stage_reverse_sync=True,
                            skip_operation_log=True,
                            skip_it_task_triggers=True,
                        ).write(sync_vals)
                        if target_cs == "won" and not self.env.context.get("skip_initial_it_task"):
                            lead._ensure_won_purchase_record()
                        if not self.env.context.get("skip_operation_log"):
                            self.env["it.operation.log"].log(
                                lead,
                                "state",
                                {"stage_id": stage.id, "consulting_state": target_cs},
                            )
                    elif not self.env.context.get("skip_operation_log"):
                        self.env["it.operation.log"].log(lead, "state", {"stage_id": stage.id})
        for lead in self:
            if not self.env.context.get("skip_operation_log") and any(key in values for key in ("consulting_state", "approval_state", "user_id", "presales_user_id", "manager_user_id")):
                self.env["it.operation.log"].log(lead, "state" if "consulting_state" in values else "update", values)
            if not self.env.context.get("skip_it_task_triggers"):
                if values.get("site_survey_at"):
                    survey_date = fields.Datetime.to_datetime(lead.site_survey_at).date()
                    lead._create_it_task(
                        "site_survey",
                        _("Khảo sát hiện trạng - %s") % lead.name,
                        survey_date,
                    )
                if values.get("quotation_sent_at"):
                    sent_at = fields.Datetime.to_datetime(lead.quotation_sent_at)
                    lead._create_it_task(
                        "quotation_followup",
                        _("Theo dõi báo giá - %s") % lead.name,
                        sent_at.date() + timedelta(days=2),
                    )
        return result

    def message_post(self, **kwargs):
        message = super().message_post(**kwargs)
        if not self.env.context.get("skip_operation_log"):
            body = html2plaintext(kwargs.get("body") or "").strip()
            if body:
                for lead in self.filtered(lambda item: item.solution_type):
                    self.env["it.operation.log"].log(
                        lead,
                        "message",
                        {
                            "message": body[:500],
                            "message_type": kwargs.get("message_type"),
                            "subtype_xmlid": kwargs.get("subtype_xmlid"),
                        },
                    )
        return message

    def action_view_it_tasks(self):
        self.ensure_one()
        action = self.env.ref("project.action_view_task").read()[0]
        action["domain"] = [("crm_lead_id", "=", self.id)]
        action["context"] = {
            "default_crm_lead_id": self.id,
            "default_partner_id": self.partner_id.id,
        }
        return action

    def action_view_consultations(self):
        self.ensure_one()
        action = self.env.ref("it_solution_crm.action_it_consultation_session").read()[0]
        action["domain"] = [("lead_id", "=", self.id)]
        action["context"] = {"default_lead_id": self.id}
        return action

    def action_open_partner_360(self):
        self.ensure_one()
        if not self.partner_id:
            raise UserError(_("Cơ hội này chưa gắn khách hàng để mở Hồ sơ 360°."))
        return self.partner_id.action_open_customer_360()

    def action_confirm_requirements(self):
        for lead in self:
            if not lead.solution_type or not lead.requirements_summary:
                raise UserError(
                    _("Hãy nhập nhóm giải pháp và nhu cầu kỹ thuật trước khi xác minh.")
                )
            lead._complete_it_tasks("initial_contact")
            lead.consulting_state = "qualified"
            if lead.site_survey_required:
                if not lead.site_survey_at:
                    raise UserError(_("Hãy nhập lịch khảo sát hiện trạng."))
                lead.consulting_state = "survey"
                survey_date = fields.Datetime.to_datetime(lead.site_survey_at).date()
                lead._create_it_task(
                    "site_survey",
                    _("Khảo sát hiện trạng - %s") % lead.name,
                    survey_date,
                )
            else:
                lead.action_request_solution_design()
        return True

    @api.model
    def _apply_vietnamese_locale(self):
        lang = self.env["res.lang"].with_context(active_test=False).search(
            [("code", "=", "vi_VN")], limit=1
        )
        if lang and not lang.active:
            self.env["res.lang"]._activate_and_install_lang("vi_VN")

        vn_country = self.env.ref("base.vn", raise_if_not_found=False)
        vnd_currency = self.env.ref("base.VND", raise_if_not_found=False)
        usd_currency = self.env.ref("base.USD", raise_if_not_found=False)
        if vnd_currency and not vnd_currency.active:
            vnd_currency.active = True

        main_company = self.env.ref("base.main_company", raise_if_not_found=False)
        if main_company:
            company_vals = {}
            if main_company.name in ("YourCompany", "My Company (San Francisco)"):
                company_vals["name"] = "Công ty Giải pháp CNTT"
            if vn_country and not main_company.country_id:
                company_vals["country_id"] = vn_country.id
            if vnd_currency and main_company.currency_id == usd_currency:
                company_vals["currency_id"] = vnd_currency.id
            if company_vals:
                try:
                    main_company.write(company_vals)
                except UserError:
                    company_vals.pop("currency_id", None)
                    if company_vals:
                        main_company.write(company_vals)

        admin_user = self.env.ref("base.user_admin", raise_if_not_found=False)
        if admin_user:
            admin_vals = {"tz": "Asia/Ho_Chi_Minh"}
            if lang:
                admin_vals["lang"] = "vi_VN"
            if admin_user.name in ("Mitchell Admin", "Administrator"):
                admin_vals["name"] = "Quản trị hệ thống"
            admin_user.write(admin_vals)

        default_user = self.env.ref("base.default_user", raise_if_not_found=False)
        if default_user:
            default_vals = {"tz": "Asia/Ho_Chi_Minh"}
            if lang:
                default_vals["lang"] = "vi_VN"
            default_user.write(default_vals)
        return True

    @api.model
    def _ensure_demo_sources(self):
        source_names = [
            "Website doanh nghiệp",
            "Giới thiệu đối tác",
            "Hội thảo & Sự kiện CNTT",
            "Mạng xã hội (Facebook/LinkedIn)",
            "Hotline & Telesales",
        ]
        source_model = self.env["utm.source"].sudo()
        existing = source_model.search([("name", "in", source_names)])
        by_name = {rec.name: rec for rec in existing}
        missing_vals = [{"name": name} for name in source_names if name not in by_name]
        if missing_vals:
            for rec in source_model.create(missing_vals):
                by_name[rec.name] = rec
        return [by_name[name] for name in source_names]

    @staticmethod
    def _default_demo_consulting_hours(kind, status, idx=0):
        if status == "pending":
            return 0.0
        if status == "in_progress":
            return {
                "site_survey": 2.0,
                "solution_design": 3.5,
                "approval": 1.0,
                "handover": 1.5,
                "initial_contact": 0.75,
                "quotation": 1.5,
                "quotation_followup": 0.5,
            }.get(kind, 1.0)
        if kind == "initial_contact":
            return 1.5
        if kind == "site_survey":
            return 4.0 + (idx % 3) * 0.5
        if kind == "solution_design":
            return 6.0 + (idx % 4) * 1.0
        if kind == "approval":
            return 2.0 + (idx % 2) * 0.5
        if kind == "quotation":
            return 2.5 + (idx % 3) * 0.5
        if kind == "quotation_followup":
            return 1.5
        if kind == "handover":
            return 3.5
        return 1.5

    @api.model
    def _create_it_solution_demo_data(self):
        self._apply_vietnamese_locale()
        demo_sources = self._ensure_demo_sources()
        project = self.env["project.project"].search(
            [
                (
                    "name",
                    "in",
                    [
                        "Dự án mẫu - Tư vấn giải pháp CNTT",
                        "Demo - Tư vấn giải pháp CNTT",
                        "Demo - Tu van giai phap CNTT",
                    ],
                )
            ],
            limit=1,
        )
        if not project:
            project = self.env["project.project"].create(
                {"name": "Dự án mẫu - Tư vấn giải pháp CNTT", "privacy_visibility": "followers"}
            )
        else:
            project.write({"name": "Dự án mẫu - Tư vấn giải pháp CNTT", "privacy_visibility": "followers"})
        self.env["project.task"].search([("it_task_kind", "!=", False)]).mapped("project_id").write(
            {"privacy_visibility": "followers"}
        )

        vi_lang = self.env["res.lang"].search([("code", "=", "vi_VN")], limit=1)

        def user(login, name, groups):
            record = self.env["res.users"].search([("login", "=", login)], limit=1)
            group_ids = [self.env.ref(xmlid).id for xmlid in groups]
            values = {
                "name": name,
                "login": login,
                "email": login,
                "tz": "Asia/Ho_Chi_Minh",
                "group_ids": [(6, 0, group_ids)],
            }
            if vi_lang:
                values["lang"] = "vi_VN"
            if record:
                record.write(values)
                return record
            values["password"] = "123456"
            return self.env["res.users"].create(values)

        sales = user(
            "demo.sales.it@itsolution.local",
            "Nguyễn Minh Anh - Kinh doanh CNTT",
            ["it_solution_crm.group_it_solution_user"],
        )
        presales = user(
            "demo.presales@itsolution.local",
            "Trần Hoàng Nam - Kỹ sư giải pháp",
            ["it_solution_crm.group_it_solution_presales"],
        )
        manager = user(
            "demo.manager@itsolution.local",
            "Lê Thu Hà - Trưởng phòng",
            ["it_solution_crm.group_it_solution_manager"],
        )
        admin_user = self.env.ref("base.user_admin", raise_if_not_found=False)
        if admin_user:
            admin_user.write(
                {
                    "group_ids": [
                        (4, self.env.ref("it_solution_crm.group_it_solution_manager").id),
                    ]
                }
            )
        sales_2 = user(
            "demo.sales2.it@itsolution.local", "Phạm Quỳnh Trang - Tư vấn giải pháp",
            ["it_solution_crm.group_it_solution_user"],
        )
        sales_3 = user(
            "demo.sales3.it@itsolution.local", "Vũ Đức Huy - Tư vấn giải pháp",
            ["it_solution_crm.group_it_solution_user"],
        )
        presales_2 = user(
            "demo.presales2@itsolution.local", "Đặng Quốc Bảo - Kỹ sư giải pháp",
            ["it_solution_crm.group_it_solution_presales"],
        )
        coordinator = user(
            "demo.coordinator@itsolution.local", "Bùi Ngọc Linh - Điều phối kỹ thuật",
            ["it_solution_crm.group_it_solution_presales"],
        )
        native_project_groups = [
            "project.group_project_user",
            "project.group_project_manager",
            "project.group_project_recurring_tasks",
            "project.group_project_task_dependencies",
        ]
        native_project_group_ids = [
            self.env.ref(xmlid).id
            for xmlid in native_project_groups
            if self.env.ref(xmlid, raise_if_not_found=False)
        ]
        for demo_user in sales | presales | manager | sales_2 | sales_3 | presales_2 | coordinator:
            demo_user.write({"group_ids": [(3, group_id) for group_id in native_project_group_ids]})

        employee_specs = [
            (sales, "NV-SALES-01", "Nguyễn Minh", "Anh", "1994-04-12", "Hà Nội", "0901123456"),
            (presales, "NV-KT-01", "Trần Hoàng", "Nam", "1991-09-03", "Đà Nẵng", "0902234567"),
            (manager, "NV-TP-01", "Lê Thu", "Hà", "1988-02-20", "TP.HCM", "0903345678"),
            (sales_2, "NV-SALES-02", "Phạm Quỳnh", "Trang", "1996-07-18", "Hải Phòng", "0904456789"),
            (sales_3, "NV-SALES-03", "Vũ Đức", "Huy", "1993-11-09", "Bắc Ninh", "0905567890"),
            (presales_2, "NV-KT-02", "Đặng Quốc", "Bảo", "1992-05-24", "Huế", "0906678901"),
            (coordinator, "NV-DP-01", "Bùi Ngọc", "Linh", "1995-08-30", "Hà Nội", "0907789012"),
        ]
        don_vi_kinh_doanh = self.env["don_vi"].search([("ma_don_vi", "=", "KD-IT")], limit=1)
        if not don_vi_kinh_doanh:
            don_vi_kinh_doanh = self.env["don_vi"].create(
                {"ma_don_vi": "KD-IT", "ten_don_vi": "Phòng Kinh doanh giải pháp CNTT"}
            )
        else:
            don_vi_kinh_doanh.write({"ten_don_vi": "Phòng Kinh doanh giải pháp CNTT"})
        don_vi_ky_thuat = self.env["don_vi"].search([("ma_don_vi", "=", "KT-GP")], limit=1)
        if not don_vi_ky_thuat:
            don_vi_ky_thuat = self.env["don_vi"].create(
                {"ma_don_vi": "KT-GP", "ten_don_vi": "Phòng Kỹ thuật giải pháp"}
            )
        else:
            don_vi_ky_thuat.write({"ten_don_vi": "Phòng Kỹ thuật giải pháp"})
        chuc_vu_sales = self.env["chuc_vu"].search([("ma_chuc_vu", "=", "CV-SALES")], limit=1)
        if not chuc_vu_sales:
            chuc_vu_sales = self.env["chuc_vu"].create(
                {"ma_chuc_vu": "CV-SALES", "ten_chuc_vu": "Chuyên viên kinh doanh CNTT"}
            )
        else:
            chuc_vu_sales.write({"ten_chuc_vu": "Chuyên viên kinh doanh CNTT"})
        chuc_vu_presales = self.env["chuc_vu"].search([("ma_chuc_vu", "=", "CV-PRESALES")], limit=1)
        if not chuc_vu_presales:
            chuc_vu_presales = self.env["chuc_vu"].create(
                {"ma_chuc_vu": "CV-PRESALES", "ten_chuc_vu": "Kỹ sư tư vấn giải pháp"}
            )
        else:
            chuc_vu_presales.write({"ten_chuc_vu": "Kỹ sư tư vấn giải pháp"})
        chuc_vu_manager = self.env["chuc_vu"].search([("ma_chuc_vu", "=", "CV-TP")], limit=1)
        if not chuc_vu_manager:
            chuc_vu_manager = self.env["chuc_vu"].create(
                {"ma_chuc_vu": "CV-TP", "ten_chuc_vu": "Trưởng phòng giải pháp CNTT"}
            )
        else:
            chuc_vu_manager.write({"ten_chuc_vu": "Trưởng phòng giải pháp CNTT"})
        cert_sales = self.env["chung_chi_bang_cap"].search([("ma_chung_chi_bang_cap", "=", "CERT-CRM")], limit=1)
        if not cert_sales:
            cert_sales = self.env["chung_chi_bang_cap"].create(
                {"ma_chung_chi_bang_cap": "CERT-CRM", "ten_chung_chi_bang_cap": "Chứng chỉ tư vấn CRM và bán hàng B2B"}
            )
        cert_network = self.env["chung_chi_bang_cap"].search([("ma_chung_chi_bang_cap", "=", "CERT-NET")], limit=1)
        if not cert_network:
            cert_network = self.env["chung_chi_bang_cap"].create(
                {"ma_chung_chi_bang_cap": "CERT-NET", "ten_chung_chi_bang_cap": "Chứng chỉ mạng doanh nghiệp CCNA"}
            )

        employee_role_map = {
            "NV-SALES-01": (don_vi_kinh_doanh, chuc_vu_sales, cert_sales),
            "NV-KT-01": (don_vi_ky_thuat, chuc_vu_presales, cert_network),
            "NV-TP-01": (don_vi_kinh_doanh, chuc_vu_manager, cert_sales),
            "NV-SALES-02": (don_vi_kinh_doanh, chuc_vu_sales, cert_sales),
            "NV-SALES-03": (don_vi_kinh_doanh, chuc_vu_sales, cert_sales),
            "NV-KT-02": (don_vi_ky_thuat, chuc_vu_presales, cert_network),
            "NV-DP-01": (don_vi_ky_thuat, chuc_vu_presales, cert_network),
        }

        for user_record, code, last_name, first_name, birthday, hometown, phone in employee_specs:
            employee = self.env["nhan_vien"].search(
                ["|", ("ma_dinh_danh", "=", code), ("user_id", "=", user_record.id)], limit=1
            )
            values = {
                "ma_dinh_danh": code,
                "ho_ten_dem": last_name,
                "ten": first_name,
                "ngay_sinh": birthday,
                "que_quan": hometown,
                "email": user_record.email,
                "so_dien_thoai": phone,
                "user_id": user_record.id,
            }
            if employee:
                employee.write(values)
            else:
                employee = self.env["nhan_vien"].create(values)
            don_vi, chuc_vu, cert = employee_role_map[code]
            history = self.env["lich_su_cong_tac"].search(
                [("nhan_vien_id", "=", employee.id), ("chuc_vu_id", "=", chuc_vu.id)],
                limit=1,
            )
            history_values = {
                "nhan_vien_id": employee.id,
                "don_vi_id": don_vi.id,
                "chuc_vu_id": chuc_vu.id,
                "loai_chuc_vu": "Chính",
            }
            if history:
                history.write(history_values)
            else:
                self.env["lich_su_cong_tac"].create(history_values)
            cert_line = self.env["danh_sach_chung_chi_bang_cap"].search(
                [
                    ("nhan_vien_id", "=", employee.id),
                    ("chung_chi_bang_cap_id", "=", cert.id),
                ],
                limit=1,
            )
            cert_values = {
                "nhan_vien_id": employee.id,
                "chung_chi_bang_cap_id": cert.id,
                "ghi_chu": "Dữ liệu demo gắn với nghiệp vụ QLKH/QLCV IT",
            }
            if cert_line:
                cert_line.write(cert_values)
            else:
                self.env["danh_sach_chung_chi_bang_cap"].create(cert_values)

        today = fields.Date.context_today(self)
        now = fields.Datetime.now()

        def partner(name, phone, email=None):
            record = self.env["res.partner"].search([("phone", "=", phone)], limit=1)
            if not record:
                record = self.env["res.partner"].search([("name", "=", name)], limit=1)
            values = {"name": name, "phone": phone, "is_company": True}
            if email:
                values["email"] = email
            if record:
                record.write(values)
                return record
            return self.env["res.partner"].create(values)

        def lead(values):
            legacy_names = values.pop("_legacy_names", [])
            record = self.search([("name", "=", values["name"])], limit=1)
            if not record and legacy_names:
                record = self.search([("name", "in", legacy_names)], limit=1)
            fast_ctx = {
                "skip_initial_it_task": True,
                "skip_it_task_triggers": True,
                "skip_operation_log": True,
                "tracking_disable": True,
                "mail_create_nolog": True,
                "mail_notrack": True,
            }
            if record:
                record.with_context(**fast_ctx).write(values)
                return record
            return self.with_context(**fast_ctx).create(values)

        def task(lead_record, kind, name, user_record, deadline, status="pending", completed=False):
            record = self.env["project.task"].search(
                [("crm_lead_id", "=", lead_record.id), ("it_task_kind", "=", kind)],
                limit=1,
            )
            values = {
                "name": name,
                "project_id": project.id,
                "crm_lead_id": lead_record.id,
                "it_task_kind": kind,
                "partner_id": lead_record.partner_id.id,
                "date_deadline": fields.Datetime.to_datetime(deadline) if deadline else False,
                "user_ids": [(6, 0, user_record.ids)],
                "it_status": status,
                "state": (
                    "1_done"
                    if status == "done"
                    else ("1_canceled" if status == "cancelled" else "01_in_progress")
                ),
                "it_completed_at": completed or False,
                "consulting_hours": self._default_demo_consulting_hours(kind, status, 1),
            }
            fast_ctx = {
                "skip_operation_log": True,
                "tracking_disable": True,
                "mail_create_nolog": True,
                "mail_notrack": True,
            }
            if record:
                record.with_context(**fast_ctx).write(values)
                return record
            return self.env["project.task"].with_context(**fast_ctx).create(values)

        vietcare = partner("Công ty Cổ phần Phòng khám ViệtCare", "02873000001", "lienhe@vietcare.vn")
        lead_vietcare = lead(
            {
                "name": "Wi-Fi 6 cho chuỗi phòng khám ViệtCare",
                "_legacy_names": [
                    "Demo - Wi-Fi 6 cho chuỗi phòng khám ViệtCare",
                    "Demo - Wi-Fi 6 cho chuoi phong kham VietCare",
                ],
                "type": "opportunity",
                "expected_revenue": 185000000,
                "partner_id": vietcare.id,
                "email_from": "lienhe@vietcare.vn",
                "source_id": demo_sources[0].id,
                "user_id": sales.id,
                "presales_user_id": presales.id,
                "manager_user_id": manager.id,
                "solution_type": "network",
                "ai_requirement_input": "Hệ thống 4 phòng khám đa khoa ViệtCare có khoảng 120 nhân sự và bệnh nhân truy cập mỗi ngày, cần phủ sóng Wi-Fi 6 toàn bộ tầng và tách riêng mạng nội bộ với mạng khách.",
                "requirements_summary": "4 phòng khám, 120 người dùng, cần Wi-Fi khách riêng và chuyển vùng ổn định.",
                "site_address": "Quận 3, TP.HCM",
                "site_survey_required": True,
                "site_survey_at": now - timedelta(days=18),
                "solution_summary": "<p>Đề xuất bộ định tuyến cổng, bộ điều khiển đám mây và 12 bộ phát Wi-Fi 6 tách mạng nội bộ/khách.</p>",
                "approval_state": "approved",
                "consulting_state": "won",
                "probability": 100,
                "quotation_sent_at": now - timedelta(days=13),
                "date_closed": now - timedelta(days=10),
                "ai_provider_status": "success",
                "ai_confidence": 0.89,
                "ai_last_analyzed_at": now - timedelta(days=21),
            }
        )
        for kind, title, owner, due, done in [
            ("initial_contact", "Liên hệ xác minh nhu cầu - ViệtCare", sales, -21, -21),
            ("site_survey", "Khảo sát hiện trạng - ViệtCare", presales, -18, -18),
            ("solution_design", "Thiết kế giải pháp Wi-Fi 6 - ViệtCare", presales, -16, -16),
            ("approval", "Phê duyệt phương án - ViệtCare", manager, -14, -14),
            ("quotation", "Lập và gửi báo giá - ViệtCare", sales, -13, -13),
            ("quotation_followup", "Theo dõi báo giá - ViệtCare", sales, -11, -11),
            ("handover", "Bàn giao hồ sơ kỹ thuật - ViệtCare", presales, -10, -10),
        ]:
            task(lead_vietcare, kind, title, owner, today + timedelta(days=due), "done", now + timedelta(days=done))

        anphu = partner("Nhà máy Thực phẩm An Phú", "02743700002", "muahang@thucphamanphu.vn")
        lead_anphu = lead(
            {
                "name": "Camera giám sát nhà xưởng Thực phẩm An Phú",
                "_legacy_names": [
                    "Demo - Camera CCTV nhà xưởng An Phú Foods",
                    "Demo - Camera CCTV nha xuong An Phu Foods",
                ],
                "type": "opportunity",
                "expected_revenue": 140000000,
                "partner_id": anphu.id,
                "email_from": "muahang@thucphamanphu.vn",
                "source_id": demo_sources[1].id,
                "user_id": sales_2.id,
                "presales_user_id": presales_2.id,
                "manager_user_id": manager.id,
                "solution_type": "camera",
                "ai_requirement_input": "Nhà xưởng Thực phẩm An Phú 2 tầng tại KCN VSIP 2 cần lắp đặt khoảng 32 camera IP, lưu trữ dữ liệu tối thiểu 30 ngày và theo dõi tập trung về văn phòng điều hành.",
                "requirements_summary": "Nhà xưởng 2 tầng, 32 camera, lưu trữ 30 ngày, xem tập trung từ văn phòng.",
                "site_address": "KCN VSIP 2, Bình Dương",
                "site_survey_required": True,
                "site_survey_at": now - timedelta(days=8),
                "solution_summary": "<p>32 camera IP PoE, 2 đầu ghi hình NVR, bộ chuyển mạch PoE riêng và phân tách mạng camera.</p>",
                "approval_state": "approved",
                "consulting_state": "quotation",
                "quotation_sent_at": now - timedelta(days=1),
                "ai_provider_status": "fallback",
                "ai_confidence": 0.62,
                "ai_last_analyzed_at": now - timedelta(days=10),
            }
        )
        for kind, title, owner, due, status, done in [
            ("initial_contact", "Liên hệ xác minh nhu cầu - Thực phẩm An Phú", sales_2, -10, "done", -10),
            ("site_survey", "Khảo sát nhà xưởng - Thực phẩm An Phú", presales_2, -8, "done", -8),
            ("solution_design", "Thiết kế hệ thống camera - Thực phẩm An Phú", presales_2, -6, "done", -6),
            ("approval", "Phê duyệt phương án camera - Thực phẩm An Phú", manager, -4, "done", -4),
            ("quotation", "Gửi báo giá camera - Thực phẩm An Phú", sales_2, -1, "done", -1),
            ("quotation_followup", "Theo dõi báo giá camera - Thực phẩm An Phú", sales_2, 1, "pending", False),
        ]:
            task(lead_anphu, kind, title, owner, today + timedelta(days=due), status, now + timedelta(days=done) if done else False)

        logistics = partner("Công ty Vận tải Minh Long", "02873000003", "it@vantaiminhlong.vn")
        lead_logistics = lead(
            {
                "name": "Máy chủ và lưu trữ sao lưu NAS cho Logistics Minh Long",
                "_legacy_names": [
                    "Demo - Server và NAS backup cho Logistics Minh Long",
                    "Demo - Server va NAS backup cho Minh Long Logistics",
                ],
                "type": "opportunity",
                "expected_revenue": 220000000,
                "partner_id": logistics.id,
                "email_from": "it@vantaiminhlong.vn",
                "source_id": demo_sources[2].id,
                "user_id": sales_3.id,
                "presales_user_id": presales.id,
                "manager_user_id": manager.id,
                "solution_type": "server",
                "ai_requirement_input": "Công ty Vận tải Minh Long cần đầu tư máy chủ ứng dụng nội bộ kèm hệ thống NAS dung lượng 20TB, phân quyền thư mục theo từng phòng ban và sao lưu tự động hằng đêm.",
                "requirements_summary": "Cần máy chủ dữ liệu, thiết bị lưu trữ sao lưu 20TB, phân quyền theo phòng ban và lịch sao lưu hằng đêm.",
                "site_address": "Quận Bình Thạnh, TP.HCM",
                "site_survey_required": True,
                "site_survey_at": now - timedelta(days=3),
                "solution_summary": "<p>01 máy chủ dữ liệu, 01 thiết bị lưu trữ RAID6, chính sách sao lưu 3-2-1 và phân quyền thư mục tập trung.</p>",
                "approval_state": "pending",
                "consulting_state": "approval",
                "quotation_due_date": today,
                "ai_provider_status": "success",
                "ai_confidence": 0.93,
                "ai_last_analyzed_at": now - timedelta(days=5),
            }
        )
        for kind, title, owner, due, status, done in [
            ("initial_contact", "Liên hệ xác minh nhu cầu - Minh Long", sales_3, -5, "done", -5),
            ("site_survey", "Khảo sát hạ tầng máy chủ - Minh Long", presales, -3, "done", -3),
            ("solution_design", "Thiết kế máy chủ & lưu trữ - Minh Long", presales, -1, "done", -1),
            ("approval", "Chờ phê duyệt phương án máy chủ - Minh Long", manager, 0, "pending", False),
        ]:
            task(lead_logistics, kind, title, owner, today + timedelta(days=due), status, now + timedelta(days=done) if done else False)

        greenlake = partner("Khách sạn Hồ Xanh Nha Trang", "02583700004", "qlht@hoxanhnhatrang.vn")
        lead_greenlake = lead(
            {
                "name": "Nâng cấp Wi-Fi khách sạn Hồ Xanh",
                "_legacy_names": [
                    "Demo - Nâng cấp Wi-Fi khách sạn GreenLake",
                    "Demo - Nang cap Wi-Fi khach san GreenLake",
                ],
                "type": "opportunity",
                "expected_revenue": 165000000,
                "partner_id": greenlake.id,
                "email_from": "qlht@hoxanhnhatrang.vn",
                "source_id": demo_sources[3].id,
                "user_id": sales_2.id,
                "presales_user_id": presales_2.id,
                "manager_user_id": manager.id,
                "solution_type": "network",
                "ai_requirement_input": "Khách sạn Hồ Xanh quy mô 80 phòng phản ánh tình trạng sóng Wi-Fi yếu tại tầng 5-7, cần thiết kế lại vùng phủ sóng, bổ sung trang chào khách lưu trú và tách VLAN nội bộ.",
                "requirements_summary": "Khách sạn 80 phòng, Wi-Fi yếu ở tầng 5-7, cần trang chào khách và tách mạng nội bộ.",
                "site_address": "Nha Trang, Khánh Hòa",
                "site_survey_required": True,
                "site_survey_at": now - timedelta(days=2),
                "approval_state": "draft",
                "consulting_state": "survey",
                "quotation_due_date": today + timedelta(days=2),
                "ai_provider_status": "fallback",
                "ai_confidence": 0.58,
                "ai_last_analyzed_at": now - timedelta(days=4),
            }
        )
        task(lead_greenlake, "initial_contact", "Liên hệ xác minh nhu cầu - Hồ Xanh", sales_2, today - timedelta(days=4), "done", now - timedelta(days=4))
        task(lead_greenlake, "site_survey", "Khảo sát Wi-Fi khách sạn - Hồ Xanh", presales_2, today - timedelta(days=2), "pending", False)

        dainam = partner("Công ty Văn phòng Đại Nam", "02873000005", "vanhanh@vanphongdainam.vn")
        lead_dainam = lead(
            {
                "name": "Gói bảo trì CNTT định kỳ Văn phòng Đại Nam",
                "_legacy_names": [
                    "Demo - Gói bảo trì IT định kỳ Đại Nam Office",
                    "Demo - Goi bao tri IT dinh ky Dai Nam Office",
                ],
                "type": "opportunity",
                "expected_revenue": 96000000,
                "partner_id": dainam.id,
                "email_from": "vanhanh@vanphongdainam.vn",
                "source_id": demo_sources[4].id,
                "user_id": sales_3.id,
                "presales_user_id": presales.id,
                "manager_user_id": manager.id,
                "solution_type": "maintenance",
                "ai_requirement_input": "Văn phòng Đại Nam đang vận hành 50 máy tính làm việc, mong muốn thuê gói bảo trì CNTT định kỳ có đường dây nóng hỗ trợ từ xa và cam kết SLA xử lý sự cố.",
                "requirements_summary": "50 máy tính văn phòng, cần bảo trì định kỳ, đường dây nóng hỗ trợ và cam kết SLA xử lý sự cố.",
                "site_survey_required": False,
                "approval_state": "draft",
                "consulting_state": "solution",
                "quotation_due_date": today + timedelta(days=1),
                "solution_summary": "<p>Gói bảo trì 2 lần/tháng, hỗ trợ từ xa giờ hành chính, xử lý trực tiếp tại chỗ trong 8 giờ.</p>",
                "ai_provider_status": "fallback",
                "ai_confidence": 0.57,
                "ai_last_analyzed_at": now - timedelta(days=2),
            }
        )
        task(lead_dainam, "initial_contact", "Liên hệ xác minh nhu cầu - Đại Nam", sales_3, today - timedelta(days=2), "done", now - timedelta(days=2))
        task(lead_dainam, "solution_design", "Thiết kế gói bảo trì - Đại Nam", presales, today + timedelta(days=1), "in_progress", False)

        startup = partner("Công ty Công nghệ Sao Xanh", "02873000006", "muasam@congnghesaoxanh.vn")
        lead_startup = lead(
            {
                "name": "Thiết bị văn phòng Công ty Công nghệ Sao Xanh",
                "_legacy_names": [
                    "Demo - Thiết bị văn phòng BlueStart",
                    "Demo - Thiet bi van phong BlueStart",
                ],
                "type": "opportunity",
                "expected_revenue": 310000000,
                "partner_id": startup.id,
                "email_from": "muasam@congnghesaoxanh.vn",
                "source_id": demo_sources[0].id,
                "user_id": sales.id,
                "presales_user_id": presales.id,
                "manager_user_id": manager.id,
                "solution_type": "device",
                "requirements_summary": "Cần 20 máy tính xách tay, 2 máy in mạng và gói cài đặt ban đầu cho nhân viên mới.",
                "site_survey_required": False,
                "approval_state": "draft",
                "consulting_state": "new",
                "ai_provider_status": "none",
            }
        )
        task(lead_startup, "initial_contact", "Liên hệ lần đầu - Sao Xanh", sales, today - timedelta(days=3), "pending", False)

        def consultation(code, lead_record, consultant, days_ago, channel, outcome, purchase, rating, need, advice):
            record = self.env["it.consultation.session"].search([("name", "=", code)], limit=1)
            values = {
                "name": code,
                "lead_id": lead_record.id,
                "consultant_user_id": consultant.id,
                "consulted_at": now - timedelta(days=days_ago),
                "channel": channel,
                "duration_minutes": 45 if channel in ("online", "onsite") else 25,
                "customer_need": need,
                "advice_summary": advice,
                "outcome": outcome,
                "purchase_outcome": purchase,
                "customer_rating": rating or False,
                "feedback_note": "Dữ liệu phản hồi được ghi nhận sau phiên tư vấn.",
                "state": "done",
            }
            fast_ctx = {
                "skip_operation_log": True,
                "tracking_disable": True,
                "mail_create_nolog": True,
                "mail_notrack": True,
            }
            if record:
                record.with_context(**fast_ctx).write(values)
                return record
            return self.env["it.consultation.session"].with_context(**fast_ctx).create(values)

        consultation("TV-DEMO-001", lead_vietcare, sales, 24, "phone", "followup", "pending", False, "Mạng thường mất kết nối giờ cao điểm.", "Thu thập số người dùng, sơ đồ tầng và hẹn khảo sát.")
        consultation("TV-DEMO-002", lead_vietcare, sales, 20, "onsite", "successful", "ordered", "5", "Cần roaming và tách VLAN khách.", "Chốt kiến trúc Wi-Fi 6 và phạm vi 12 access point.")
        consultation("TV-DEMO-003", lead_anphu, sales_2, 12, "online", "successful", "not_ordered", "4", "Camera 32 điểm, lưu 30 ngày.", "Phương án phù hợp; khách đang chờ duyệt ngân sách quý.")
        consultation("TV-DEMO-004", lead_anphu, sales_2, 3, "phone", "followup", "pending", False, "Cần làm rõ tiến độ phê duyệt.", "Hẹn gọi lại sau cuộc họp ban giám đốc.")
        consultation("TV-DEMO-005", lead_logistics, sales_3, 7, "onsite", "successful", "not_ordered", "5", "NAS 20TB và backup đêm.", "Khách xác nhận giải pháp kỹ thuật, chờ so sánh báo giá.")
        consultation("TV-DEMO-006", lead_greenlake, sales_2, 6, "phone", "followup", "pending", False, "Wi-Fi yếu tầng 5-7.", "Hẹn khảo sát đo phủ sóng tại khách sạn.")
        consultation("TV-DEMO-007", lead_greenlake, presales_2, 2, "onsite", "successful", "pending", "4", "Xác nhận vùng chết sóng và tải đồng thời.", "Đề xuất bố trí lại AP và captive portal.")
        consultation("TV-DEMO-008", lead_dainam, sales_3, 4, "online", "successful", "not_ordered", "5", "Gói bảo trì 50 máy và SLA.", "Khách hài lòng phạm vi dịch vụ nhưng chưa chốt ngân sách.")
        consultation("TV-DEMO-009", lead_startup, sales, 3, "email", "unsuitable", "rejected", "2", "20 laptop cấu hình cao trong ngân sách thấp.", "Giải thích chênh lệch cấu hình và đề xuất phương án thuê thiết bị.")

        def consulting_project(lead_record, members):
            record = self.env["project.project"].search([("crm_lead_id", "=", lead_record.id), ("is_it_consulting_project", "=", True)], limit=1)
            values = {
                "name": "Dự án - %s" % lead_record.partner_id.name,
                "partner_id": lead_record.partner_id.id,
                "crm_lead_id": lead_record.id,
                "is_it_consulting_project": True,
                "privacy_visibility": "followers",
                "team_member_ids": [(6, 0, members.ids)],
            }
            if record:
                record.write(values)
            else:
                record = self.env["project.project"].create(values)
            lead_record.it_task_ids.write({"project_id": record.id})
            return record

        consulting_project(lead_vietcare, sales | presales | manager | coordinator)
        consulting_project(lead_anphu, sales_2 | presales_2 | manager)
        consulting_project(lead_logistics, sales_3 | presales | manager)
        consulting_project(lead_greenlake, sales_2 | presales_2 | coordinator)
        consulting_project(lead_dainam, sales_3 | presales | coordinator)
        consulting_project(lead_startup, sales | coordinator)

        roles_bundle = {
            "sales": [sales, sales_2, sales_3],
            "presales": [presales, presales_2, coordinator],
            "manager": manager,
            "don_vi": [don_vi_kinh_doanh, don_vi_ky_thuat],
            "chuc_vu": [chuc_vu_sales, chuc_vu_presales, chuc_vu_manager],
            "certs": [cert_sales, cert_network],
            "sources": demo_sources,
            "flagship_leads": [
                lead_vietcare,
                lead_anphu,
                lead_logistics,
                lead_greenlake,
                lead_dainam,
                lead_startup,
            ],
        }
        self._seed_scaled_it_solution_demo_data(roles_bundle, today, now)
        self._seed_demo_task_management_data(roles_bundle, today, now)
        self._ensure_pipeline_stages()
        self._seed_demo_customer_management_data(roles_bundle, today, now)

        demo_partner_ids = (sales | presales | manager | sales_2 | sales_3 | presales_2 | coordinator).mapped("partner_id").ids
        self.env["project.task"].search([("it_task_kind", "!=", False)]).mapped("project_id").write(
            {"privacy_visibility": "followers"}
        )
        for task_record in self.env["project.task"].search([("it_task_kind", "!=", False)]):
            assigned_partner_ids = set(task_record.user_ids.mapped("partner_id").ids)
            remove_partner_ids = [
                partner_id
                for partner_id in demo_partner_ids
                if partner_id not in assigned_partner_ids and partner_id in task_record.message_partner_ids.ids
            ]
            if remove_partner_ids:
                task_record.message_unsubscribe(partner_ids=remove_partner_ids)

        return True

    @api.model
    def _seed_demo_task_management_data(self, roles, today, now):
        fast_ctx = {
            "skip_operation_log": True,
            "tracking_disable": True,
            "mail_create_nolog": True,
            "mail_notrack": True,
        }
        sales_list = roles["sales"]
        presales_list = roles["presales"]
        manager = roles["manager"]
        sales, sales_2, sales_3 = sales_list[0], sales_list[1], sales_list[2]
        presales, presales_2, coordinator = presales_list[0], presales_list[1], presales_list[2]

        dept_by_code = {
            d.ma_don_vi: d
            for d in self.env["don_vi"].search([("ma_don_vi", "in", ["KD-IT", "KT-GP", "TK-HT", "BT-SLA"])])
        }
        Group = self.env["it.task.group"].with_context(**fast_ctx)
        group_specs = [
            ("GRP-NET", "Nhóm Hạ tầng Mạng & Wi-Fi", "TK-HT", presales, [presales.id, coordinator.id, sales.id], "Khảo sát và triển khai hạ tầng mạng LAN, Wi-Fi 6 doanh nghiệp."),
            ("GRP-SRV", "Nhóm Máy chủ & Lưu trữ", "KT-GP", presales, [presales.id, presales_2.id, manager.id], "Thiết kế kiến trúc máy chủ, ảo hóa và sao lưu dữ liệu NAS/SAN."),
            ("GRP-CAM", "Nhóm Camera & An ninh", "KT-GP", presales_2, [presales_2.id, coordinator.id, sales_2.id], "Khảo sát, thiết kế hệ thống Camera IP giám sát và kiểm soát ra vào."),
            ("GRP-SAL", "Nhóm Kinh doanh & Báo giá", "KD-IT", manager, [sales.id, sales_2.id, sales_3.id, manager.id], "Tiếp nhận yêu cầu, lập báo giá và phê duyệt phương án kinh doanh."),
            ("GRP-SLA", "Nhóm Vận hành & Bảo trì SLA", "BT-SLA", coordinator, [coordinator.id, presales.id, sales_3.id], "Vận hành bảo trì định kỳ, theo dõi hạn SLA và hỗ trợ sau bán hàng."),
        ]
        existing_groups = {
            g.code: g
            for g in Group.search([("code", "in", [spec[0] for spec in group_specs])])
        }
        groups_by_code = {}
        for code, name, dept_code, leader, member_ids, desc in group_specs:
            vals = {
                "code": code,
                "name": name,
                "department_id": dept_by_code.get(dept_code).id if dept_by_code.get(dept_code) else False,
                "leader_id": leader.id,
                "member_ids": [(6, 0, member_ids)],
                "description": desc,
            }
            if code in existing_groups:
                existing_groups[code].write(vals)
                groups_by_code[code] = existing_groups[code]
            else:
                groups_by_code[code] = Group.create(vals)

        Task = self.env["project.task"].with_context(**fast_ctx)
        top_tasks = Task.search(
            [("it_task_kind", "!=", False), ("parent_id", "=", False)],
            order="id asc",
        )
        all_collabs = sales_list + presales_list
        wait_approval_count = Task.search_count(
            [("it_task_kind", "!=", False), ("parent_id", "=", False), ("it_status", "=", "waiting_approval")]
        )
        due_soon_count = 0
        for t in top_tasks:
            if t.deadline_alert_level == "due_soon":
                due_soon_count += 1

        for idx, t in enumerate(top_tasks):
            updates = {}
            if not t.task_group_id:
                if t.it_task_kind in ("quotation", "quotation_followup", "approval"):
                    grp = groups_by_code["GRP-SAL"]
                elif t.crm_lead_id.solution_type == "network":
                    grp = groups_by_code["GRP-NET"]
                elif t.crm_lead_id.solution_type == "camera":
                    grp = groups_by_code["GRP-CAM"]
                elif t.crm_lead_id.solution_type == "server":
                    grp = groups_by_code["GRP-SRV"]
                else:
                    grp = groups_by_code["GRP-SLA"]
                updates["task_group_id"] = grp.id

            owner = t.responsible_user_id or t.user_ids[:1] or presales
            if not t.responsible_user_id:
                updates["responsible_user_id"] = owner.id
            if not t.collaborator_ids and idx % 2 == 0:
                candidate = next((u for u in all_collabs if u.id != owner.id and u.id in (all_collabs[(idx + 1) % len(all_collabs)].id,)), None)
                if candidate:
                    updates["collaborator_ids"] = [(6, 0, [candidate.id])]
            if not t.approver_id:
                updates["approver_id"] = (t.crm_lead_id.manager_user_id or manager).id
            if not t.planned_date_start:
                dl_dt = fields.Datetime.to_datetime(t.date_deadline) if t.date_deadline else now
                updates["planned_date_start"] = dl_dt - timedelta(days=3 + (idx % 3))

            if (
                wait_approval_count < 4
                and t.it_task_kind == "approval"
                and t.it_status in ("pending", "in_progress")
                and t.sla_status != "overdue"
            ):
                dl_dt = fields.Datetime.to_datetime(t.date_deadline) if t.date_deadline else now
                if dl_dt.date() <= today:
                    updates["date_deadline"] = fields.Datetime.to_datetime(today + timedelta(days=2))
                updates["it_status"] = "waiting_approval"
                updates["state"] = "04_waiting_normal"
                updates["progress_percent"] = 90
                wait_approval_count += 1
            elif (
                due_soon_count < 5
                and t.it_status in ("pending", "in_progress")
                and t.sla_status != "overdue"
                and t.deadline_alert_level != "due_soon"
                and t.it_task_kind != "approval"
            ):
                updates["date_deadline"] = fields.Datetime.to_datetime(today + timedelta(days=1))
                updates["planned_date_start"] = fields.Datetime.to_datetime(today - timedelta(days=3))
                due_soon_count += 1

            eff_status = updates.get("it_status", t.it_status)
            if t.progress_percent == 0 and "progress_percent" not in updates:
                if eff_status == "done":
                    updates["progress_percent"] = 100
                elif eff_status == "waiting_approval":
                    updates["progress_percent"] = 90
                elif eff_status == "in_progress":
                    updates["progress_percent"] = 35 + ((t.id * 15) % 40)

            if updates:
                t.write(updates)

        # Seed 15 realistic subtasks (it_task_kind=False so 100 top-level IT task count stays intact).
        flagship_leads = roles.get("flagship_leads", [])
        if flagship_leads:
            subtask_specs = {
                flagship_leads[0].id: ("site_survey", True),
                flagship_leads[1].id: ("quotation_followup", False),
                flagship_leads[2].id: ("approval", False),
                flagship_leads[3].id: ("site_survey", False),
                flagship_leads[4].id: ("solution_design", False),
            }
            subtask_details = {
                "site_survey": [
                    "Đo kiểm cường độ sóng Wi-Fi tại từng tầng",
                    "Chụp ảnh tủ rack & vị trí đi dây hiện trạng",
                    "Lập biên bản khảo sát gửi bộ phận thiết kế",
                ],
                "quotation_followup": [
                    "Xác nhận bộ phận mua hàng đã nhận báo giá",
                    "Thống nhất điều khoản bảo hành thiết bị",
                    "Chốt lịch phản hồi phê duyệt ngân sách",
                ],
                "approval": [
                    "Kiểm tra định mức phần cứng & thời gian giao hàng",
                    "Rà soát cam kết SLA xử lý sự cố 24/7",
                    "Phê duyệt phương án kỹ thuật chính thức",
                ],
                "solution_design": [
                    "Xây dựng danh mục bảo trì 50 máy trạm",
                    "Thiết lập quy trình tiếp nhận sự cố SLA 8h",
                    "Hoàn thiện tài liệu đề xuất gửi trưởng phòng",
                ],
            }
            for lead_rec in flagship_leads[:5]:
                if lead_rec.id not in subtask_specs:
                    continue
                target_kind, all_done = subtask_specs[lead_rec.id]
                parent = Task.search(
                    [("crm_lead_id", "=", lead_rec.id), ("it_task_kind", "=", target_kind), ("parent_id", "=", False)],
                    limit=1,
                )
                if not parent:
                    continue
                existing_sub_names = set(parent.child_ids.mapped("name"))
                sub_titles = subtask_details.get(target_kind, [])
                missing_subs = []
                for pos, sub_title in enumerate(sub_titles, 1):
                    if sub_title in existing_sub_names:
                        continue
                    is_sub_done = all_done or (not all_done and parent.it_status == "waiting_approval") or (parent.it_status == "in_progress" and pos <= 2)
                    owner = parent.responsible_user_id or parent.user_ids[:1] or presales
                    missing_subs.append(
                        {
                            "name": sub_title,
                            "parent_id": parent.id,
                            "project_id": parent.project_id.id,
                            "partner_id": parent.partner_id.id,
                            "date_deadline": parent.date_deadline,
                            "planned_date_start": parent.planned_date_start,
                            "sequence": pos * 10,
                            "it_status": "done" if is_sub_done else "in_progress",
                            "state": "1_done" if is_sub_done else "01_in_progress",
                            "progress_percent": 100 if is_sub_done else 40,
                            "responsible_user_id": owner.id,
                            "user_ids": [(6, 0, owner.ids)],
                        }
                    )
                if missing_subs:
                    Task.create(missing_subs)

    @api.model
    def _seed_demo_customer_management_data(self, roles, today, now):
        """Idempotently enrich 100 IT customers, purchases, care logs, meetings & tickets."""
        fast_ctx = {
            "skip_operation_log": True,
            "tracking_disable": True,
            "mail_create_nolog": True,
            "mail_notrack": True,
        }
        sales_list = roles["sales"]
        presales_list = roles["presales"]
        manager = roles["manager"]
        all_staff = sales_list + presales_list

        it_leads = self.with_context(**fast_ctx).search(
            [("type", "=", "opportunity"), ("solution_type", "!=", False)],
            order="id asc",
        )
        Partner = self.env["res.partner"].with_context(**fast_ctx)
        partners_seen = []
        seen_ids = set()
        lead_by_partner_id = {}
        for l_rec in it_leads:
            p = l_rec.partner_id
            if not p:
                continue
            if p.id not in seen_ids:
                seen_ids.add(p.id)
                partners_seen.append(p)
                lead_by_partner_id[p.id] = l_rec

        industries_cycle = [
            "healthcare", "manufacturing", "logistics", "hospitality",
            "retail", "education", "tech", "other",
        ]
        for idx, p in enumerate(partners_seen, 1):
            l_rec = lead_by_partner_id[p.id]
            pname = p.name or ""
            if any(k in pname for k in ("Phòng khám", "Bệnh viện")):
                ind = "healthcare"
            elif "Nhà máy" in pname or "Thực phẩm" in pname:
                ind = "manufacturing"
            elif "Vận tải" in pname or "Logistics" in pname:
                ind = "logistics"
            elif "Khách sạn" in pname:
                ind = "hospitality"
            elif "Cửa hàng" in pname:
                ind = "retail"
            elif "Đại học" in pname:
                ind = "education"
            elif any(k in pname for k in ("Văn phòng", "Công nghệ", "Sao Xanh")):
                ind = "tech"
            else:
                ind = industries_cycle[idx % len(industries_cycle)]

            if any(k in pname for k in ("Tập đoàn", "Bệnh viện", "Hệ thống")):
                c_size = "enterprise"
            elif any(k in pname for k in ("Cổ phần", "Nhà máy", "Trung tâm", "Đại học")):
                c_size = "medium"
            else:
                c_size = "small"

            owner_uid = (l_rec.user_id or sales_list[idx % len(sales_list)]).id
            if l_rec.consulting_state == "won":
                # Mix recent new buyers (<= 25d) and returning long-term buyers (75-220d)
                days_since = 18 if idx % 4 == 0 else (75 + (idx * 7) % 145)
                since_dt = today - timedelta(days=days_since)
            else:
                since_dt = today - timedelta(days=15 + (idx % 45))

            cycle_days = 14 if idx <= 6 or c_size == "enterprise" else 30
            next_care = (
                today - timedelta(days=5)
                if idx in (2, 3, 4, 5, 8, 11, 12, 16)
                else today + timedelta(days=2 + (idx % 20))
            )
            p_vals = {
                "is_it_customer": True,
                "customer_code": "KH-%03d" % idx,
                "customer_industry": p.customer_industry or ind,
                "company_size": p.company_size or c_size,
                "account_manager_id": p.account_manager_id.id or owner_uid,
                "customer_since": p.customer_since or since_dt,
                "care_cycle_days": p.care_cycle_days or cycle_days,
                "next_care_date": next_care if idx in (2, 3, 5, 11) else (p.next_care_date or next_care),
            }
            if idx == 1 and not p.is_vip_manual:
                p_vals["is_vip_manual"] = True
            p.write(p_vals)

        # Idempotent purchases: 1 per won lead + 8 repeat/upgrade contracts on flagship/returning VIPs
        Purchase = self.env["it.customer.purchase"].with_context(**fast_ctx)
        vnd = self.env.ref("base.VND", raise_if_not_found=False) or self.env.company.currency_id
        won_leads = it_leads.filtered(lambda l: l.consulting_state == "won" and l.partner_id)
        existing_purchases_by_name = {
            rec.name: rec
            for rec in Purchase.search([("name", "like", "HD-DEMO-%")])
        }
        existing_lead_purchases = set(
            Purchase.search([("lead_id", "in", won_leads.ids), ("state", "!=", "cancelled")])
            .mapped("lead_id")
            .ids
        )
        repeat_targets = won_leads[:8]
        repeat_partner_ids = set(repeat_targets.mapped("partner_id").ids)
        new_buyer_lead_ids = {
            w.id
            for w in won_leads[8:]
            if w.partner_id.id not in repeat_partner_ids
        }
        new_buyer_lead_ids = set(list(new_buyer_lead_ids)[:4])

        missing_purchases = []
        new_buyer_partners_dates = {}
        new_rank = 0
        for pos, w_lead in enumerate(won_leads, 1):
            is_new_showcase = w_lead.id in new_buyer_lead_ids
            if is_new_showcase:
                new_rank += 1
                p_date = today - timedelta(days=new_rank * 4)
                new_buyer_partners_dates[w_lead.partner_id.id] = p_date
            else:
                p_date = (
                    fields.Datetime.context_timestamp(w_lead, w_lead.date_closed).date()
                    if w_lead.date_closed
                    else today - timedelta(days=12 + (pos * 3) % 60)
                )
            p_code = "HD-DEMO-%03d" % pos
            if w_lead.id in existing_lead_purchases or p_code in existing_purchases_by_name:
                if is_new_showcase and p_code in existing_purchases_by_name:
                    ex_p = existing_purchases_by_name[p_code]
                    if ex_p.purchase_date and (today - ex_p.purchase_date).days > 30:
                        ex_p.write({"purchase_date": p_date})
                continue
            missing_purchases.append(
                {
                    "name": p_code,
                    "partner_id": w_lead.partner_id.id,
                    "lead_id": w_lead.id,
                    "purchase_date": p_date,
                    "solution_type": w_lead.solution_type or "network",
                    "summary": w_lead.name,
                    "amount": w_lead.expected_revenue or 160000000.0,
                    "currency_id": vnd.id,
                    "salesperson_id": (w_lead.user_id or sales_list[0]).id,
                    "state": "delivered" if pos % 3 != 0 else "confirmed",
                    "warranty_end_date": p_date + timedelta(days=365),
                    "notes": "Hợp đồng giải pháp CNTT đã ký kết từ phễu tư vấn.",
                }
            )
        for pos, r_lead in enumerate(repeat_targets, 1):
            r_code = "HD-DEMO-R%02d" % pos
            if r_code in existing_purchases_by_name:
                continue
            r_date = today - timedelta(days=5 + pos * 4)
            missing_purchases.append(
                {
                    "name": r_code,
                    "partner_id": r_lead.partner_id.id,
                    "lead_id": False,
                    "purchase_date": r_date,
                    "solution_type": "maintenance" if pos % 2 == 0 else "server",
                    "summary": "Hợp đồng mở rộng & bảo trì SLA bổ sung - %s" % r_lead.partner_id.name,
                    "amount": 175000000.0 + (pos * 25000000.0),
                    "currency_id": vnd.id,
                    "salesperson_id": (r_lead.user_id or sales_list[0]).id,
                    "state": "confirmed",
                    "warranty_end_date": r_date + timedelta(days=365),
                    "notes": "Khách hàng quay lại ký bổ sung gói mở rộng / SLA.",
                }
            )
        if missing_purchases:
            Purchase.create(missing_purchases)
        for pid, recent_date in new_buyer_partners_dates.items():
            Partner.browse(pid).write({"customer_since": recent_date})

        # Idempotent customer care logs (calls, callbacks, periodic care, emails, meetings)
        Care = self.env["it.customer.care"].with_context(**fast_ctx)
        existing_care_names = set(
            Care.search([("name", "like", "CS-DEMO-%")]).mapped("name")
        )
        CareEvent = self.env["calendar.event"].with_context(**fast_ctx)
        flagship_partners = [l.partner_id for l in roles.get("flagship_leads", []) if l.partner_id]
        care_pool = flagship_partners + [p for p in partners_seen[:24] if p not in flagship_partners]
        care_types_seq = [
            ("call", "done", -2, "connected", "positive", False, 0),
            ("callback", "planned", 1, "callback_requested", "neutral", False, 0),
            ("periodic_care", "planned", 3, False, "positive", True, 30),
            ("email", "done", -4, False, "positive", False, 0),
            ("meeting", "planned", 2, False, "positive", False, 0),
            ("call", "done", -110, "connected", "negative", False, 0),
            ("callback", "planned", -2, "no_answer", "negative", False, 0),
        ]
        missing_cares = []
        for idx in range(1, 29):
            c_code = "CS-DEMO-%03d" % idx
            if c_code in existing_care_names:
                continue
            target_partner = care_pool[(idx - 1) % len(care_pool)]
            c_type, c_state, day_off, call_res, sentiment, recurring, rec_days = care_types_seq[
                (idx - 1) % len(care_types_seq)
            ]
            # Keep the first flagship VIP customer untouched negatively so showcase looks clean
            if target_partner == flagship_partners[0] and sentiment == "negative":
                sentiment = "positive"
                day_off = -3
            sched_dt = now + timedelta(days=day_off)
            owner = target_partner.account_manager_id or all_staff[idx % len(all_staff)]
            linked_lead = lead_by_partner_id.get(target_partner.id)
            subj_map = {
                "call": "Gọi thăm hỏi vận hành hệ thống - %s",
                "callback": "Nhắc gọi lại trao đổi ngân sách & báo giá - %s",
                "periodic_care": "Chăm sóc định kỳ khách hàng - %s",
                "email": "Gửi email báo cáo & ưu đãi bảo trì SLA - %s",
                "meeting": "Hẹn gặp khảo sát & rà soát hạ tầng - %s",
            }
            subj = subj_map[c_type] % target_partner.name
            cal_event_id = False
            if c_type == "meeting":
                existing_ev = CareEvent.search([("name", "=", subj)], limit=1)
                if not existing_ev:
                    existing_ev = CareEvent.create(
                        {
                            "name": subj,
                            "start": sched_dt,
                            "stop": sched_dt + timedelta(hours=1),
                            "partner_ids": [(6, 0, [target_partner.id, owner.partner_id.id])],
                            "user_id": owner.id,
                            "opportunity_id": linked_lead.id if linked_lead else False,
                            "description": "Cuộc hẹn chăm sóc và rà soát giải pháp CNTT.",
                        }
                    )
                cal_event_id = existing_ev.id
            missing_cares.append(
                {
                    "name": c_code,
                    "subject": subj,
                    "partner_id": target_partner.id,
                    "lead_id": linked_lead.id if linked_lead else False,
                    "owner_id": owner.id,
                    "care_type": c_type,
                    "direction": "inbound" if idx % 5 == 0 else "outbound",
                    "scheduled_at": sched_dt,
                    "completed_at": sched_dt if c_state == "done" else False,
                    "duration_minutes": 30 if c_type == "meeting" else 15,
                    "call_result": call_res,
                    "callback_at": sched_dt if c_type == "callback" else False,
                    "is_recurring": recurring,
                    "recurrence_days": rec_days or 30,
                    "email_to": target_partner.email or "lienhe@khachhang.vn",
                    "email_subject": subj if c_type == "email" else False,
                    "email_body": "<p>Kính gửi Quý khách hàng, đội ngũ kỹ thuật xin gửi báo cáo vận hành định kỳ và ưu đãi gia hạn SLA.</p>"
                    if c_type == "email"
                    else False,
                    "email_sent_at": sched_dt if (c_type == "email" and c_state == "done") else False,
                    "calendar_event_id": cal_event_id,
                    "summary": "Ghi nhận trao đổi chi tiết cùng đầu mối phụ trách tại %s." % target_partner.name,
                    "customer_sentiment": sentiment,
                    "state": c_state,
                }
            )
        if missing_cares:
            Care.create(missing_cares)

        # Idempotent complaints & feedback tickets (KN-DEMO-001..012)
        Ticket = self.env["it.customer.ticket"].with_context(**fast_ctx)
        existing_ticket_names = set(
            Ticket.search([("name", "like", "KN-DEMO-%")]).mapped("name")
        )
        ticket_specs = [
            ("KN-DEMO-001", "Cần tối ưu lại roaming Wi-Fi tầng 3 giờ cao điểm", "technical_issue", "high", "in_progress", -1, False, "2"),
            ("KN-DEMO-002", "Phản ánh chậm phản hồi hỗ trợ từ xa cuối tuần", "complaint", "critical", "new", -4, False, "1"),
            ("KN-DEMO-003", "Đề nghị bổ sung chi tiết thiết bị dự phòng trong báo giá", "billing", "medium", "waiting_customer", 12, False, "3"),
            ("KN-DEMO-004", "Chậm tiến độ gửi biên bản nghiệm thu đợt 1", "complaint", "high", "new", -6, False, "2"),
            ("KN-DEMO-005", "Cấu hình cảnh báo dung lượng NAS đạt ngưỡng 80%", "technical_issue", "medium", "in_progress", 24, False, "4"),
            ("KN-DEMO-006", "Góp ý quy trình đào tạo bàn giao quản trị hệ thống", "feedback", "low", "resolved", -24, "Đã gửi tài liệu hướng dẫn và video chi tiết.", "5"),
            ("KN-DEMO-007", "Khen ngợi đội kỹ sư xử lý sự cố switch lõi trong 30 phút", "praise", "low", "closed", -48, "Ghi nhận đánh giá xuất sắc chuyển phòng Nhân sự.", "5"),
            ("KN-DEMO-008", "Yêu cầu kiểm tra nhiễu tín hiệu camera khu kho lạnh", "technical_issue", "high", "resolved", -12, "Đã thay nguồn PoE công nghiệp và cân chỉnh góc quay.", "4"),
            ("KN-DEMO-009", "Thắc mắc chênh lệch đơn giá vật tư cáp quang ngoài giờ", "billing", "medium", "closed", -72, "Đã giải trình khối lượng thực tế và điều chỉnh phụ lục.", "4"),
            ("KN-DEMO-010", "Kết nối VPN chi nhánh thỉnh thoảng bị ngắt quãng", "technical_issue", "critical", "in_progress", -2, False, "1"),
            ("KN-DEMO-011", "Mong muốn nâng cấp lịch kiểm tra bảo trì từ quý lên tháng", "feedback", "low", "waiting_customer", 36, False, "4"),
            ("KN-DEMO-012", "Hệ thống Wi-Fi ổn định sau nâng cấp controller", "praise", "low", "closed", -96, "Khách hàng hài lòng và giới thiệu thêm đối tác.", "5"),
        ]
        ticket_partners = partners_seen[1:13] if len(partners_seen) >= 13 else partners_seen
        missing_tickets = []
        for idx, (t_code, t_title, t_type, sev, t_state, sla_off_h, res_note, csat) in enumerate(
            ticket_specs
        ):
            if t_code in existing_ticket_names:
                continue
            p = ticket_partners[idx % len(ticket_partners)]
            linked_lead = lead_by_partner_id.get(p.id)
            owner = p.account_manager_id or manager
            missing_tickets.append(
                {
                    "name": t_code,
                    "title": t_title,
                    "partner_id": p.id,
                    "lead_id": linked_lead.id if linked_lead else False,
                    "ticket_type": t_type,
                    "severity": sev,
                    "priority": "3" if sev == "critical" else ("2" if sev == "high" else "1"),
                    "channel": "phone" if idx % 2 == 0 else "email",
                    "owner_id": owner.id,
                    "sla_deadline": now + timedelta(hours=sla_off_h),
                    "description": "Khách hàng %s phản hồi: %s." % (p.name, t_title),
                    "resolution_note": res_note,
                    "resolved_at": now - timedelta(hours=6)
                    if t_state in ("resolved", "closed")
                    else False,
                    "csat_score": csat,
                    "state": t_state,
                }
            )
        if missing_tickets:
            Ticket.create(missing_tickets)

        if partners_seen:
            self.env["res.partner"].browse([p.id for p in partners_seen])._compute_customer_360_metrics()
        return True

    @api.model
    def _ensure_catalog_records(self, model_name, code_field, specs):
        model = self.env[model_name]
        codes = [code for code, _label in specs]
        existing = model.search([(code_field, "in", codes)])
        by_code = {getattr(rec, code_field): rec for rec in existing}
        label_field = "ten_%s" % model_name
        missing_vals = [
            {code_field: code, label_field: label}
            for code, label in specs
            if code not in by_code
        ]
        if missing_vals:
            for rec in model.create(missing_vals):
                by_code[getattr(rec, code_field)] = rec
        for code, label in specs:
            rec = by_code[code]
            if getattr(rec, label_field) != label:
                rec.write({label_field: label})
        return [by_code[code] for code, _label in specs]

    @api.model
    def _seed_scaled_hr_employees(self, don_vi_list, chuc_vu_list, cert_list):
        """Seed 93 additional HRM employees (NV-IT-008..NV-IT-100) for 100 total."""
        ho_ten_dems = [
            "Nguyễn Văn", "Trần Thị", "Lê Minh", "Phạm Hoàng", "Hoàng Anh",
            "Vũ Đức", "Đặng Quốc", "Bùi Ngọc", "Đỗ Thu", "Hồ Quang",
        ]
        tens = [
            "An", "Bình", "Châu", "Dũng", "Giang",
            "Hải", "Khánh", "Lâm", "Long", "Trang",
        ]
        hometowns = [
            "Hà Nội", "TP.HCM", "Đà Nẵng", "Hải Phòng", "Bắc Ninh",
            "Huế", "Cần Thơ", "Bình Dương", "Đồng Nai", "Nghệ An",
        ]
        codes = ["NV-IT-%03d" % idx for idx in range(8, 101)]
        emp_model = self.env["nhan_vien"]
        by_code = {
            rec.ma_dinh_danh: rec
            for rec in emp_model.search([("ma_dinh_danh", "in", codes)])
        }
        missing_employees = []
        for offset, idx in enumerate(range(8, 101)):
            code = "NV-IT-%03d" % idx
            if code in by_code:
                continue
            birth_year = 1982 + (offset % 21)
            birth_month = 1 + (offset % 12)
            birth_day = 1 + (offset % 28)
            missing_employees.append(
                {
                    "ma_dinh_danh": code,
                    "ho_ten_dem": ho_ten_dems[offset % len(ho_ten_dems)],
                    "ten": tens[(offset // len(ho_ten_dems)) % len(tens)],
                    "ngay_sinh": "%04d-%02d-%02d" % (birth_year, birth_month, birth_day),
                    "que_quan": hometowns[offset % len(hometowns)],
                    "email": "nv%03d@itsolution.local" % idx,
                    "so_dien_thoai": "091%07d" % idx,
                    "user_id": False,
                }
            )
        if missing_employees:
            for rec in emp_model.create(missing_employees):
                by_code[rec.ma_dinh_danh] = rec

        employees = [by_code[code] for code in codes]
        emp_ids = [emp.id for emp in employees]

        history_model = self.env["lich_su_cong_tac"]
        existing_hist_emp_ids = set(
            history_model.search([("nhan_vien_id", "in", emp_ids)])
            .mapped("nhan_vien_id")
            .ids
        )
        missing_histories = [
            {
                "nhan_vien_id": emp.id,
                "don_vi_id": don_vi_list[pos % len(don_vi_list)].id,
                "chuc_vu_id": chuc_vu_list[pos % len(chuc_vu_list)].id,
                "loai_chuc_vu": "Chính",
            }
            for pos, emp in enumerate(employees)
            if emp.id not in existing_hist_emp_ids
        ]
        if missing_histories:
            history_model.create(missing_histories)

        cert_line_model = self.env["danh_sach_chung_chi_bang_cap"]
        existing_cert_emp_ids = set(
            cert_line_model.search([("nhan_vien_id", "in", emp_ids)])
            .mapped("nhan_vien_id")
            .ids
        )
        missing_cert_lines = [
            {
                "nhan_vien_id": emp.id,
                "chung_chi_bang_cap_id": cert_list[pos % len(cert_list)].id,
                "ghi_chu": "Nhân sự triển khai/hỗ trợ giải pháp IT",
            }
            for pos, emp in enumerate(employees)
            if emp.id not in existing_cert_emp_ids
        ]
        if missing_cert_lines:
            cert_line_model.create(missing_cert_lines)

    @api.model
    def _seed_scaled_crm_projects_tasks_consultations(self, roles, today, now):
        """Seed opportunities #007..#100 (94), consultations (91), projects (94), tasks (78)."""
        sales_users = roles["sales"]
        presales_users = roles["presales"]
        manager = roles["manager"]
        demo_sources = roles.get("sources") or self._ensure_demo_sources()
        stage_it_lost = self.env.ref("it_solution_crm.stage_it_lost", raise_if_not_found=False)

        prefixes = [
            "Công ty Cổ phần", "Công ty TNHH", "Tập đoàn", "Hệ thống",
            "Bệnh viện Đa khoa", "Nhà máy", "Trung tâm Thương mại",
            "Trường Đại học", "Chuỗi Cửa hàng", "Doanh nghiệp Vận tải",
        ]
        brands = [
            "Sao Mai", "Hoàng Long", "Ánh Dương", "Phương Nam", "Thiên Phú",
            "Quốc Bảo", "Đông Hải", "Việt Hưng", "Tín Phát", "Thành Công",
        ]
        brand_slugs = [
            "saomai", "hoanglong", "anhduong", "phuongnam", "thienphu",
            "quocbao", "donghai", "viethung", "tinphat", "thanhcong",
        ]
        cities = [
            "Hà Nội", "TP.HCM", "Đà Nẵng", "Bình Dương", "Đồng Nai",
            "Hải Phòng", "Bắc Ninh", "Cần Thơ", "Nghệ An", "Khánh Hòa",
        ]
        solution_specs = [
            ("network", "Hạ tầng mạng Wi-Fi 6", "Triển khai Wi-Fi doanh nghiệp, bộ chuyển mạch PoE và phân tách mạng.", 180000000, True, "Hạ tầng mạng Wi-Fi 6"),
            ("camera", "Hệ thống Camera giám sát", "Lắp đặt camera IP thông minh, đầu ghi NVR và lưu trữ 30 ngày.", 145000000, True, "Hệ thống Camera CCTV"),
            ("server", "Máy chủ & Lưu trữ sao lưu NAS", "Ảo hóa máy chủ nội bộ, thiết bị lưu trữ RAID và sao lưu tự động.", 260000000, True, "Máy chủ & NAS Backup"),
            ("device", "Thiết bị văn phòng & Máy tính", "Cung cấp máy tính xách tay doanh nghiệp, máy in mạng và bản quyền phần mềm.", 210000000, False, "Thiết bị văn phòng & PC"),
            ("maintenance", "Bảo trì hệ thống CNTT theo SLA", "Gói vận hành bảo trì định kỳ, giám sát và hỗ trợ tại chỗ.", 95000000, False, "Bảo trì hệ thống IT SLA"),
            ("other", "Tích hợp hạ tầng & Tổng đài", "Giải pháp tổng đài IP, kiểm soát ra vào và hội nghị trực tuyến.", 125000000, False, "Tích hợp hạ tầng & Tổng đài"),
        ]
        state_schedule = [
            ("won", "approved", 100),
            ("quotation", "approved", 80),
            ("approval", "pending", 65),
            ("solution", "draft", 45),
            ("survey", "draft", 30),
            ("qualified", "draft", 25),
        ]
        fast_ctx = {
            "skip_initial_it_task": True,
            "skip_it_task_triggers": True,
            "skip_operation_log": True,
            "tracking_disable": True,
            "mail_create_nolog": True,
            "mail_notrack": True,
        }

        partner_specs = []
        for offset, idx in enumerate(range(7, 101)):
            prefix = prefixes[offset % len(prefixes)]
            brand_idx = (offset // len(prefixes)) % len(brands)
            brand = brands[brand_idx]
            brand_slug = brand_slugs[brand_idx]
            city = cities[(offset * 3) % len(cities)]
            partner_name = "%s %s - %s (#%03d)" % (prefix, brand, city, idx)
            partner_phone = "0287300%04d" % idx
            partner_email = "lienhe@%s%03d.vn" % (brand_slug, idx)
            partner_specs.append((idx, offset, partner_name, partner_phone, partner_email, city))

        legacy_partner_specs = [
            (
                idx,
                offset,
                "%s %s - %s (#%03d)" % (
                    "Doanh nghiệp Logistics" if prefixes[offset % len(prefixes)] == "Doanh nghiệp Vận tải" else prefixes[offset % len(prefixes)],
                    brands[(offset // len(prefixes)) % len(brands)],
                    cities[(offset * 3) % len(cities)],
                    idx,
                ),
            )
            for idx, offset, _pn, _ph, _em, _c in partner_specs
        ]
        legacy_partner_by_idx = {idx: old_pn for idx, _o, old_pn in legacy_partner_specs}

        partner_model = self.env["res.partner"].with_context(**fast_ctx)
        phones = [item[3] for item in partner_specs]
        existing_partners = partner_model.search([("phone", "in", phones)])
        partner_by_phone = {p.phone: p for p in existing_partners}
        for _idx, _off, name, phone, email, _city in partner_specs:
            if phone in partner_by_phone:
                p_rec = partner_by_phone[phone]
                p_updates = {}
                if p_rec.name != name:
                    p_updates["name"] = name
                if not p_rec.email:
                    p_updates["email"] = email
                if p_updates:
                    p_rec.write(p_updates)
        missing_partner_vals = [
            {"name": name, "phone": phone, "email": email, "is_company": True}
            for _idx, _off, name, phone, email, _city in partner_specs
            if phone not in partner_by_phone
        ]
        if missing_partner_vals:
            for rec in partner_model.create(missing_partner_vals):
                partner_by_phone[rec.phone] = rec

        lead_specs = []
        legacy_lead_name_to_spec_name = {}
        for idx, offset, partner_name, partner_phone, partner_email, city in partner_specs:
            sol_type, sol_title, req_summary, base_rev, needs_survey, legacy_title = solution_specs[
                offset % len(solution_specs)
            ]
            if idx <= 84:
                c_state, a_state, prob = state_schedule[offset % len(state_schedule)]
            elif idx <= 92:
                c_state, a_state, prob = ("new", "draft", 15)
            else:
                c_state, a_state, prob = ("lost", "rejected", 0)
            sales_u = sales_users[offset % len(sales_users)]
            presales_u = presales_users[offset % len(presales_users)]
            is_starter_cold = 85 <= idx <= 92
            if is_starter_cold:
                revenue = 35000000 + ((idx - 85) % 4) * 10000000
                ai_status = "none"
                ai_conf = 0.0
            else:
                revenue = base_rev + ((offset % 7) * 18000000)
                ai_status = "none" if idx > 90 else ("success" if idx % 3 == 0 else "fallback")
                ai_conf = 0.9 if ai_status == "success" else (0.58 if ai_status == "fallback" else 0.0)
            ai_req_input = (
                "Khách hàng %s liên hệ trao đổi: %s Khu vực %s, ngân sách dự kiến khoảng %s triệu đồng."
                % (partner_name, req_summary, city, int(revenue / 1000000))
                if ai_status != "none"
                else False
            )
            if c_state in ("survey", "solution", "approval"):
                if idx == 9:
                    quote_due_dt = today - timedelta(days=1)
                elif idx in (10, 11):
                    quote_due_dt = today + timedelta(days=1)
                else:
                    quote_due_dt = today + timedelta(days=8 + (offset % 7))
            else:
                quote_due_dt = False

            if c_state == "won":
                closed_dt = (
                    now - timedelta(days=6 + (offset % 30))
                    if idx <= 66
                    else now - timedelta(days=105 + (offset % 20))
                )
            elif c_state == "lost":
                closed_dt = now - timedelta(days=8 + (idx - 93) * 14)
            else:
                closed_dt = False

            lead_name = "Cơ hội #%03d - %s (%s)" % (idx, sol_title, partner_name)
            old_pn = legacy_partner_by_idx[idx]
            for old_partner in {partner_name, old_pn}:
                for old_title in {sol_title, legacy_title}:
                    legacy_lead_name_to_spec_name["Demo #%03d - %s (%s)" % (idx, old_title, old_partner)] = lead_name
            spec_item = {
                "idx": idx,
                "offset": offset,
                "name": lead_name,
                "type": "opportunity",
                "expected_revenue": revenue,
                "partner_id": partner_by_phone[partner_phone].id,
                "email_from": partner_email,
                "source_id": demo_sources[offset % len(demo_sources)].id,
                "partner_name": partner_name,
                "user_id": sales_u.id,
                "presales_user_id": presales_u.id,
                "manager_user_id": manager.id,
                "solution_type": sol_type,
                "ai_requirement_input": ai_req_input,
                "requirements_summary": "%s Khu vực triển khai: %s." % (req_summary, city),
                "site_address": city,
                "site_survey_required": needs_survey,
                "site_survey_at": (now - timedelta(days=5 + (offset % 15)))
                if needs_survey and c_state not in ("new", "qualified")
                else False,
                "solution_summary": "<p>Phương án đề xuất #%03d: %s</p>" % (idx, req_summary)
                if c_state in ("solution", "approval", "quotation", "won")
                else False,
                "approval_state": a_state,
                "consulting_state": c_state,
                "probability": prob,
                "quotation_due_date": quote_due_dt,
                "quotation_sent_at": (now - timedelta(days=2 + (offset % 10)))
                if c_state in ("quotation", "won")
                else False,
                "date_closed": closed_dt,
                "ai_provider_status": ai_status,
                "ai_confidence": ai_conf,
                "ai_last_analyzed_at": (now - timedelta(days=3 + (offset % 12)))
                if ai_status != "none"
                else False,
            }
            if c_state == "lost" and stage_it_lost:
                spec_item["stage_id"] = stage_it_lost.id
            lead_specs.append(spec_item)

        lead_names = [spec["name"] for spec in lead_specs]
        legacy_names = list(legacy_lead_name_to_spec_name.keys())
        lead_model = self.with_context(**fast_ctx)
        lead_by_name = {}
        for rec in lead_model.search(["|", ("name", "in", lead_names), ("name", "in", legacy_names)]):
            canonical_name = legacy_lead_name_to_spec_name.get(rec.name, rec.name)
            lead_by_name[canonical_name] = rec
        for spec in lead_specs:
            existing_rec = lead_by_name.get(spec["name"])
            if not existing_rec:
                continue
            l_updates = {}
            if existing_rec.name != spec["name"]:
                l_updates["name"] = spec["name"]
                l_updates["requirements_summary"] = spec["requirements_summary"]
            if not existing_rec.email_from:
                l_updates["email_from"] = spec["email_from"]
            if not existing_rec.source_id:
                l_updates["source_id"] = spec["source_id"]
            if spec["ai_requirement_input"] and not existing_rec.ai_requirement_input:
                l_updates["ai_requirement_input"] = spec["ai_requirement_input"]
            if (
                spec["quotation_due_date"]
                and not existing_rec.quotation_due_date
                and existing_rec.consulting_state in ("survey", "solution", "approval")
            ):
                l_updates["quotation_due_date"] = spec["quotation_due_date"]
            if (
                (spec["date_closed"] or existing_rec.consulting_state in ("won", "lost"))
                and not existing_rec.date_closed
            ):
                l_updates["date_closed"] = spec["date_closed"] or (now - timedelta(days=12))
            if (
                existing_rec.consulting_state == "lost"
                and stage_it_lost
                and existing_rec.stage_id != stage_it_lost
            ):
                l_updates["stage_id"] = stage_it_lost.id
                l_updates["approval_state"] = "rejected"
                l_updates["probability"] = 0
            if 85 <= spec["idx"] <= 92 and existing_rec.consulting_state == "new":
                if existing_rec.expected_revenue != spec["expected_revenue"]:
                    l_updates["expected_revenue"] = spec["expected_revenue"]
                if existing_rec.ai_provider_status != "none":
                    l_updates["ai_provider_status"] = "none"
                    l_updates["ai_confidence"] = 0.0
                    l_updates["ai_last_analyzed_at"] = False
                    l_updates["ai_requirement_input"] = False
            if l_updates:
                existing_rec.write(l_updates)

        missing_lead_vals = []
        for spec in lead_specs:
            if spec["name"] not in lead_by_name:
                vals = dict(spec)
                vals.pop("idx")
                vals.pop("offset")
                vals.pop("partner_name")
                missing_lead_vals.append(vals)
        if missing_lead_vals:
            for rec in lead_model.create(missing_lead_vals):
                lead_by_name[rec.name] = rec

        lead_records = [lead_by_name[spec["name"]] for spec in lead_specs]
        lead_ids = [rec.id for rec in lead_records]

        # Seed 91 additional consultations: TV-DEMO-010..TV-DEMO-100 (on leads #7..#97)
        session_codes = ["TV-DEMO-%03d" % (idx + 3) for idx in range(7, 98)]
        sess_model = self.env["it.consultation.session"].with_context(**fast_ctx)
        sess_by_name = {
            s.name: s
            for s in sess_model.search([("name", "in", session_codes)])
        }
        channels = ["phone", "email", "online", "onsite", "chat"]
        durations = [20, 30, 45, 60]
        outcomes = ["successful", "followup", "successful", "unsuitable", "successful"]
        purchases = {
            "successful": ["ordered", "not_ordered", "pending"],
            "followup": ["pending"],
            "unsuitable": ["rejected"],
        }
        missing_session_vals = []
        for pos, (lead_rec, spec) in enumerate(zip(lead_records[:91], lead_specs[:91])):
            idx = spec["idx"]
            code = "TV-DEMO-%03d" % (idx + 3)
            channel = channels[pos % len(channels)]
            consultant_uid = (
                presales_users[pos % len(presales_users)].id
                if pos in (8, 18, 28, 38) and channel in ("onsite", "online")
                else spec["user_id"]
            )
            if 85 <= idx <= 92:
                outcome = "followup"
                purchase = "pending"
                rating = False
                if idx <= 90:
                    sess_state = "draft"
                    consulted_dt = now + timedelta(days=1 + (idx - 85))
                    next_dt = now + timedelta(days=2 + (idx - 85))
                else:
                    sess_state = "done"
                    consulted_dt = now - timedelta(days=1 + (pos % 25))
                    next_dt = False
            else:
                outcome = outcomes[pos % len(outcomes)]
                purchase_opts = purchases[outcome]
                purchase = purchase_opts[pos % len(purchase_opts)]
                rating = (
                    ("5" if pos % 2 == 0 else "4")
                    if outcome == "successful"
                    else ("3" if outcome == "followup" else "2")
                )
                sess_state = "done"
                consulted_dt = now - timedelta(days=1 + (pos % 25))
                next_dt = False

            sess_vals = {
                "name": code,
                "lead_id": lead_rec.id,
                "consultant_user_id": consultant_uid,
                "consulted_at": consulted_dt,
                "next_action_at": next_dt,
                "channel": channel,
                "duration_minutes": durations[pos % len(durations)],
                "customer_need": spec["requirements_summary"],
                "advice_summary": "Tư vấn phương án kỹ thuật, chi phí và lộ trình triển khai cho %s." % spec["partner_name"],
                "outcome": outcome,
                "purchase_outcome": purchase,
                "customer_rating": rating,
                "feedback_note": "Phản hồi phiên tư vấn %s." % code,
                "state": sess_state,
            }
            if code not in sess_by_name:
                missing_session_vals.append(sess_vals)
            elif 85 <= idx <= 92 or pos in (8, 18, 28, 38):
                existing_sess = sess_by_name[code]
                s_updates = {
                    key: sess_vals[key]
                    for key in (
                        "consultant_user_id",
                        "consulted_at",
                        "next_action_at",
                        "outcome",
                        "purchase_outcome",
                        "customer_rating",
                        "state",
                    )
                }
                existing_sess.write(s_updates)
        if missing_session_vals:
            sess_model.create(missing_session_vals)

        # Seed 94 IT consulting projects (1-to-1 with leads #7..#100)
        proj_model = self.env["project.project"].with_context(**fast_ctx)
        proj_by_lead_id = {
            proj.crm_lead_id.id: proj
            for proj in proj_model.search(
                [("crm_lead_id", "in", lead_ids), ("is_it_consulting_project", "=", True)]
            )
        }
        missing_proj_vals = []
        for lead_rec, spec in zip(lead_records, lead_specs):
            if lead_rec.id in proj_by_lead_id:
                continue
            member_ids = list({spec["user_id"], spec["presales_user_id"], spec["manager_user_id"]})
            missing_proj_vals.append(
                {
                    "name": "Dự án - %s" % spec["partner_name"],
                    "partner_id": spec["partner_id"],
                    "crm_lead_id": lead_rec.id,
                    "is_it_consulting_project": True,
                    "privacy_visibility": "followers",
                    "team_member_ids": [(6, 0, member_ids)],
                }
            )
        if missing_proj_vals:
            for rec in proj_model.create(missing_proj_vals):
                proj_by_lead_id[rec.crm_lead_id.id] = rec

        # Seed/upgrade 78 scaled IT tasks so lost deals and source hours stay realistic.
        task_model = self.env["project.task"].with_context(**fast_ctx)
        for old_task in task_model.search([("it_task_kind", "!=", False), ("name", "=ilike", "%Demo #%")]):
            cleaned_name = (old_task.name or "").replace(
                "Demo #062 - Hệ thống Camera CCTV",
                "Cơ hội #062 - Hệ thống Camera giám sát",
            ).replace("Demo #", "Cơ hội #")
            if cleaned_name != old_task.name:
                old_task.write({"name": cleaned_name})

        priority_states = ("won", "quotation", "approval", "solution", "survey")
        primary_specs = [s for s in lead_specs if s["idx"] <= 84 and s["consulting_state"] in priority_states]
        lost_specs = [s for s in lead_specs if s["consulting_state"] == "lost"]
        qualified_specs = [s for s in lead_specs if s["idx"] <= 84 and s["consulting_state"] == "qualified"]
        priority_specs = (primary_specs + lost_specs + qualified_specs)[:78]
        won_specs = [s for s in lead_specs if s["idx"] <= 84 and s["consulting_state"] == "won"]
        won_idx_pos = {s["idx"]: pos for pos, s in enumerate(won_specs)}
        non_priority_qualified_lead_ids = [lead_by_name[s["name"]].id for s in qualified_specs[5:]]

        task_kinds_by_state = {
            "quotation": ("quotation_followup", "Theo dõi báo giá"),
            "approval": ("approval", "Phê duyệt phương án"),
            "solution": ("solution_design", "Thiết kế giải pháp"),
            "survey": ("site_survey", "Khảo sát hiện trạng"),
            "qualified": ("initial_contact", "Liên hệ xác minh nhu cầu"),
        }
        lost_kind_rotation = [
            ("site_survey", "Khảo sát hiện trạng", "presales"),
            ("solution_design", "Thiết kế giải pháp", "presales"),
            ("initial_contact", "Liên hệ xác minh nhu cầu", "sales"),
        ]

        def build_task_vals(spec_item):
            t_idx = spec_item["idx"]
            c_st = spec_item["consulting_state"]
            if c_st == "won":
                w_pos = won_idx_pos[t_idx]
                if w_pos < 6:
                    t_kind, prefix_title, t_assignee = ("quotation", "Lập và gửi báo giá", spec_item["user_id"])
                elif w_pos < 10:
                    t_kind, prefix_title, t_assignee = ("solution_design", "Thiết kế giải pháp", spec_item["presales_user_id"])
                else:
                    t_kind, prefix_title, t_assignee = ("handover", "Bàn giao kỹ thuật", spec_item["presales_user_id"])
            elif c_st == "lost":
                t_kind, prefix_title, role_key = lost_kind_rotation[(t_idx - 93) % len(lost_kind_rotation)]
                t_assignee = spec_item["presales_user_id"] if role_key == "presales" else spec_item["user_id"]
            else:
                t_kind, prefix_title = task_kinds_by_state.get(c_st, ("initial_contact", "Liên hệ xác minh nhu cầu"))
                if t_kind in ("site_survey", "solution_design", "handover"):
                    t_assignee = spec_item["presales_user_id"]
                elif t_kind == "approval":
                    t_assignee = spec_item["manager_user_id"]
                else:
                    t_assignee = spec_item["user_id"]

            if c_st == "lost":
                it_st = "done"
                o_st = "1_done"
                dl_dt = fields.Datetime.to_datetime(today - timedelta(days=12 + (t_idx - 93) * 10))
                comp_dt = now - timedelta(days=13 + (t_idx - 93) * 10)
            elif t_idx == 7:
                it_st = "in_progress"
                o_st = "01_in_progress"
                dl_dt = fields.Datetime.to_datetime(today - timedelta(days=1))
                comp_dt = False
            elif 8 <= t_idx <= 19:
                it_st = "done"
                o_st = "1_done"
                dl_dt = fields.Datetime.to_datetime(today - timedelta(days=5))
                comp_dt = now - timedelta(days=3)
            elif 20 <= t_idx <= 64:
                it_st = "done"
                o_st = "1_done"
                dl_dt = fields.Datetime.to_datetime(today - timedelta(days=2))
                comp_dt = now - timedelta(days=4)
            else:
                it_st = "pending" if t_idx % 2 == 0 else "in_progress"
                o_st = "01_in_progress"
                dl_dt = fields.Datetime.to_datetime(today + timedelta(days=2 + (t_idx % 10)))
                comp_dt = False

            lead_id = lead_by_name[spec_item["name"]].id
            return {
                "name": "%s - %s" % (prefix_title, spec_item["partner_name"]),
                "project_id": proj_by_lead_id[lead_id].id,
                "crm_lead_id": lead_id,
                "it_task_kind": t_kind,
                "partner_id": spec_item["partner_id"],
                "date_deadline": dl_dt,
                "user_ids": [(6, 0, [t_assignee])],
                "it_status": it_st,
                "state": o_st,
                "it_completed_at": comp_dt,
                "consulting_hours": self._default_demo_consulting_hours(t_kind, it_st, t_idx),
            }

        existing_tasks_by_lead = {}
        for t_rec in task_model.search([("crm_lead_id", "in", lead_ids), ("it_task_kind", "!=", False)]):
            existing_tasks_by_lead.setdefault(t_rec.crm_lead_id.id, self.env["project.task"])
            existing_tasks_by_lead[t_rec.crm_lead_id.id] |= t_rec

        # Backfill non-handover kinds on first 10 won leads & consulting_hours on existing IT tasks.
        for won_spec in won_specs[:10]:
            won_lead = lead_by_name[won_spec["name"]]
            won_tasks = existing_tasks_by_lead.get(won_lead.id)
            if won_tasks and all(t.it_task_kind == "handover" for t in won_tasks):
                target_vals = build_task_vals(won_spec)
                won_tasks[0].write({
                    "it_task_kind": target_vals["it_task_kind"],
                    "name": target_vals["name"],
                    "user_ids": target_vals["user_ids"],
                    "consulting_hours": target_vals["consulting_hours"],
                })

        for t_rec in task_model.search([("it_task_kind", "!=", False), ("consulting_hours", "<=", 0.0)]):
            if t_rec.it_status != "pending":
                t_rec.write({
                    "consulting_hours": self._default_demo_consulting_hours(
                        t_rec.it_task_kind, t_rec.it_status, t_rec.id
                    )
                })

        existing_total_it_tasks = task_model.search_count([("it_task_kind", "!=", False)])
        reclaim_pool = []
        if existing_total_it_tasks >= 100 and non_priority_qualified_lead_ids:
            reclaim_pool = list(
                task_model.search([
                    ("crm_lead_id", "in", non_priority_qualified_lead_ids),
                    ("it_task_kind", "=", "initial_contact"),
                    ("name", "=like", "Liên hệ xác minh nhu cầu - %"),
                ], order="id asc")
            )

        missing_task_vals = []
        for spec_item in priority_specs:
            lead_rec = lead_by_name[spec_item["name"]]
            if lead_rec.id in existing_tasks_by_lead:
                continue
            t_vals = build_task_vals(spec_item)
            if spec_item["consulting_state"] == "lost" and existing_total_it_tasks >= 100 and reclaim_pool:
                reused_task = reclaim_pool.pop(0)
                reused_task.write(t_vals)
                existing_tasks_by_lead[lead_rec.id] = reused_task
            elif existing_total_it_tasks < 100:
                missing_task_vals.append(t_vals)
        if missing_task_vals:
            task_model.create(missing_task_vals)
        return lead_records

    @api.model
    def _seed_demo_customer_documents(self, flagship_leads, scaled_leads, today, now):
        Document = self.env["it.customer.document"].sudo()
        vnd = self.env.ref("base.VND", raise_if_not_found=False) or self.env.company.currency_id
        if not vnd:
            return
        fast_ctx = {
            "skip_operation_log": True,
            "tracking_disable": True,
            "mail_create_nolog": True,
            "mail_notrack": True,
        }
        flagship_by_type = {lead.partner_id.phone: lead for lead in flagship_leads}
        vietcare = flagship_by_type.get("02873000001")
        anphu = flagship_by_type.get("02743700002")
        logistics = flagship_by_type.get("02873000003")
        dainam = flagship_by_type.get("02873000005")

        scaled_won = [l for l in scaled_leads if l.consulting_state == "won"][:2]
        scaled_quote = [l for l in scaled_leads if l.consulting_state == "quotation"][:2]
        scaled_approval = [l for l in scaled_leads if l.consulting_state == "approval"][:1]

        doc_specs = []
        if vietcare:
            doc_specs.extend([
                (vietcare, "solution", 1, "Phương án triển khai 12 Access Point Wi-Fi 6 tách VLAN nội bộ & khách cho 4 phòng khám ViệtCare.", 0.0, now - timedelta(days=15), "confirmed", "Đã thống nhất kiến trúc và tiến độ thi công ngoài giờ.", now - timedelta(days=14)),
                (vietcare, "quote", 1, "Báo giá thiết bị mạng Wi-Fi 6, bộ điều khiển đám mây, vật tư và nhân công lắp đặt cho ViệtCare.", 185000000.0, now - timedelta(days=13), "confirmed", "Đồng ý báo giá theo 2 đợt thanh toán.", now - timedelta(days=12)),
                (vietcare, "acceptance", 1, "Biên bản nghiệm thu đo kiểm vùng phủ sóng và chuyển vùng Wi-Fi tại 4 chi nhánh ViệtCare.", 0.0, now - timedelta(days=10), "confirmed", "Hệ thống vận hành ổn định, đạt KPI kỹ thuật.", now - timedelta(days=9)),
            ])
        if anphu:
            doc_specs.extend([
                (anphu, "solution", 1, "Phương án lắp đặt 32 camera IP PoE, 2 đầu ghi hình NVR lưu trữ 30 ngày cho Nhà máy Thực phẩm An Phú.", 0.0, now - timedelta(days=5), "confirmed", "Khách hàng đồng ý vị trí đặt camera tại 2 tầng xưởng.", now - timedelta(days=4)),
                (anphu, "quote", 1, "Báo giá trọn gói 32 camera IP PoE, switch PoE công nghiệp và thi công cáp chống nhiễu.", 140000000.0, now - timedelta(days=3), False, False, False),
            ])
        if logistics:
            doc_specs.append(
                (logistics, "solution", 1, "Phương án 01 máy chủ dữ liệu và 01 thiết bị lưu trữ NAS RAID6 20TB cho Công ty Vận tải Minh Long.", 0.0, now - timedelta(days=1), "revision", "Đề nghị bổ sung ổ cứng dự phòng nóng (hot spare) và lịch sao lưu lên đám mây.", now - timedelta(hours=10)),
            )
        if dainam:
            doc_specs.append(
                (dainam, "solution", 1, "Đề xuất gói bảo trì CNTT định kỳ 50 máy trạm kèm SLA hỗ trợ từ xa và tại chỗ trong 8 giờ.", 0.0, now - timedelta(hours=12), False, False, False),
            )
        for w_lead in scaled_won:
            doc_specs.extend([
                (w_lead, "quote", 1, "Báo giá triển khai %s." % w_lead.name, w_lead.expected_revenue or 180000000.0, now - timedelta(days=12), "confirmed", "Xác nhận triển khai theo tiến độ cam kết.", now - timedelta(days=11)),
                (w_lead, "acceptance", 1, "Biên bản nghiệm thu bàn giao hệ thống kỹ thuật cho %s." % (w_lead.partner_id.name or w_lead.name), 0.0, now - timedelta(days=6), "confirmed", "Đã nghiệm thu đầy đủ hạng mục.", now - timedelta(days=5)),
            ])
        for q_idx, q_lead in enumerate(scaled_quote):
            if q_idx == 0:
                doc_specs.append(
                    (q_lead, "quote", 1, "Báo giá giải pháp kỹ thuật chi tiết cho %s." % q_lead.name, q_lead.expected_revenue or 190000000.0, now - timedelta(days=4), False, False, False),
                )
            else:
                doc_specs.append(
                    (q_lead, "quote", 1, "Báo giá triển khai hạ tầng cho %s." % q_lead.name, q_lead.expected_revenue or 210000000.0, now - timedelta(days=2), "revision", "Cần điều chỉnh tiến độ giao hàng theo 2 đợt.", now - timedelta(days=1)),
                )
        for ap_lead in scaled_approval:
            doc_specs.append(
                (ap_lead, "solution", 1, "Phương án kỹ thuật dự kiến trình duyệt cho %s." % ap_lead.name, 0.0, now - timedelta(days=2), "confirmed", "Đã xác nhận mặt bằng triển khai.", now - timedelta(days=1)),
            )

        portal_leads = self.browse({item[0].id for item in doc_specs})
        to_enable = portal_leads.filtered(lambda l: not l.customer_portal_enabled)
        if to_enable:
            to_enable.with_context(**fast_ctx).write({"customer_portal_enabled": True})

        missing_docs = []
        for l_rec, kind, ver, content, amount, viewed_at, resp, note, resp_at in doc_specs:
            if not l_rec.partner_id:
                continue
            existing_doc = Document.search(
                [("lead_id", "=", l_rec.id), ("kind", "=", kind), ("version", "=", ver)],
                limit=1,
            )
            if existing_doc:
                continue
            missing_docs.append({
                "lead_id": l_rec.id,
                "partner_id": l_rec.partner_id.id,
                "kind": kind,
                "version": ver,
                "content": content,
                "amount": amount if kind == "quote" else 0.0,
                "currency_id": (l_rec.company_currency or vnd).id,
                "viewed_at": viewed_at,
                "response": resp,
                "note": note,
                "responded_at": resp_at,
            })
        if missing_docs:
            Document.create(missing_docs)

    @api.model
    def _seed_scaled_it_solution_demo_data(self, base_data, today, now):
        don_vi_list = self._ensure_catalog_records(
            "don_vi",
            "ma_don_vi",
            [
                ("KD-IT", "Phòng Kinh doanh giải pháp CNTT"),
                ("KT-GP", "Phòng Kỹ thuật giải pháp"),
                ("TK-HT", "Phòng Thiết kế & Triển khai hạ tầng"),
                ("BT-SLA", "Phòng Vận hành & Bảo trì theo SLA"),
                ("HC-NS", "Phòng Hành chính - Nhân sự"),
            ],
        )
        chuc_vu_list = self._ensure_catalog_records(
            "chuc_vu",
            "ma_chuc_vu",
            [
                ("CV-SALES", "Chuyên viên kinh doanh CNTT"),
                ("CV-PRESALES", "Kỹ sư tư vấn giải pháp"),
                ("CV-TP", "Trưởng phòng giải pháp CNTT"),
                ("CV-TK", "Kỹ sư thiết kế hạ tầng"),
                ("CV-SLA", "Chuyên viên vận hành và bảo trì"),
            ],
        )
        cert_list = self._ensure_catalog_records(
            "chung_chi_bang_cap",
            "ma_chung_chi_bang_cap",
            [
                ("CERT-CRM", "Chứng chỉ tư vấn khách hàng và bán hàng doanh nghiệp"),
                ("CERT-NET", "Chứng chỉ mạng doanh nghiệp CCNA"),
                ("CERT-CLOUD", "Chứng chỉ kiến trúc Đám mây & Máy chủ"),
                ("CERT-SEC", "Chứng chỉ an toàn thông tin & Giám sát an ninh"),
                ("CERT-ITIL", "Chứng chỉ quản lý dịch vụ CNTT ITIL v4"),
            ],
        )
        self._seed_scaled_hr_employees(don_vi_list, chuc_vu_list, cert_list)
        scaled_leads = self._seed_scaled_crm_projects_tasks_consultations(base_data, today, now)
        self._seed_demo_customer_documents(base_data.get("flagship_leads", []), scaled_leads, today, now)

        return True

    def action_request_solution_design(self):
        deadline = fields.Date.context_today(self) + timedelta(days=2)
        for lead in self:
            if not lead.requirements_summary:
                raise UserError(
                    _("Hãy hoàn thiện nhu cầu kỹ thuật trước khi thiết kế giải pháp.")
                )
            lead.consulting_state = "solution"
            lead._create_it_task(
                "solution_design",
                _("Thiết kế giải pháp - %s") % lead.name,
                deadline,
            )
        return True

    def action_submit_for_approval(self):
        deadline = fields.Date.context_today(self) + timedelta(days=1)
        for lead in self:
            if not lead.solution_summary:
                raise UserError(_("Hãy nhập phương án kỹ thuật trước khi gửi phê duyệt."))
            if not lead.manager_user_id:
                raise UserError(_("Hãy chọn trưởng phòng phê duyệt."))
            lead.write({"consulting_state": "approval", "approval_state": "pending"})
            approval_task = lead._create_it_task(
                "approval",
                _("Phê duyệt phương án - %s") % lead.name,
                deadline,
            )
            approval_task.write({"it_status": "pending", "it_completed_at": False})
        return True

    def action_approve_solution(self):
        if not self.env.user.has_group("it_solution_crm.group_it_solution_manager"):
            raise UserError(_("Chỉ quản lý tư vấn giải pháp CNTT được phê duyệt."))
        for lead in self:
            if lead.approval_state != "pending":
                raise UserError(_("Phương án chưa ở trạng thái chờ phê duyệt."))
            if lead.manager_user_id != self.env.user:
                raise UserError(_("Bạn không phải trưởng phòng được chỉ định cho cơ hội này."))
            lead.write(
                {
                    "approval_state": "approved",
                    "approved_by_id": self.env.user.id,
                    "approved_at": fields.Datetime.now(),
                }
            )
            lead._complete_it_tasks("approval")
            lead._create_it_task(
                "quotation",
                _("Lập và gửi báo giá - %s") % lead.name,
                fields.Date.context_today(lead) + timedelta(days=1),
            )
        return True

    def action_reject_solution(self):
        if not self.env.user.has_group("it_solution_crm.group_it_solution_manager"):
            raise UserError(_("Chỉ quản lý tư vấn giải pháp CNTT được từ chối phương án."))
        for lead in self:
            if not lead.approval_note:
                raise UserError(_("Hãy nhập ý kiến trước khi từ chối phương án."))
            if lead.manager_user_id != self.env.user:
                raise UserError(_("Bạn không phải trưởng phòng được chỉ định cho cơ hội này."))
            lead.write({"approval_state": "rejected", "consulting_state": "solution"})
            lead._complete_it_tasks("approval", status="cancelled")
            revision_task = lead._create_it_task(
                "solution_design",
                _("Điều chỉnh phương án - %s") % lead.name,
                fields.Date.context_today(lead) + timedelta(days=1),
            )
            revision_task.write({"it_status": "pending", "it_completed_at": False})
        return True

    def action_mark_quotation_sent(self):
        for lead in self:
            if lead.approval_state != "approved":
                raise UserError(_("Phương án phải được phê duyệt trước khi gửi báo giá."))
            lead.write(
                {
                    "quotation_sent_at": fields.Datetime.now(),
                    "consulting_state": "quotation",
                }
            )
            lead._complete_it_tasks("quotation")
        return True

    def action_confirm_customer_acceptance(self):
        for lead in self:
            if not lead.quotation_sent_at:
                raise UserError(_("Chưa ghi nhận thời điểm gửi báo giá."))
            lead.write({"consulting_state": "won", "probability": 100})
            lead._complete_it_tasks("quotation_followup")
            lead._create_it_task(
                "handover",
                _("Bàn giao hồ sơ cho kỹ thuật - %s") % lead.name,
                fields.Date.context_today(lead) + timedelta(days=1),
            )
            lead._ensure_won_purchase_record()
        return True

    @api.model
    def _tally_role_workload(self, open_leads, user_field, users):
        """Aggregate open lead workload by user without bypassing RBAC."""
        buckets = {
            user.id: {
                "user_id": user.id,
                "name": user.name,
                "total": 0,
                "hot": 0,
                "warm": 0,
                "cold": 0,
                "score_sum": 0.0,
                "revenue": 0.0,
            }
            for user in users
        }
        unassigned_count = 0
        for lead in open_leads:
            assigned_user = getattr(lead, user_field)
            if not assigned_user:
                unassigned_count += 1
                continue
            bucket = buckets.get(assigned_user.id)
            if not bucket:
                bucket = {
                    "user_id": assigned_user.id,
                    "name": assigned_user.name,
                    "total": 0,
                    "hot": 0,
                    "warm": 0,
                    "cold": 0,
                    "score_sum": 0.0,
                    "revenue": 0.0,
                }
                buckets[assigned_user.id] = bucket
            bucket["total"] += 1
            grade = lead.lead_grade if lead.lead_grade in ("hot", "warm", "cold") else "cold"
            bucket[grade] += 1
            bucket["score_sum"] += lead.lead_score or 0.0
            bucket["revenue"] += lead.expected_revenue or 0.0

        rows = []
        max_total = max([row["total"] for row in buckets.values()] or [0])
        for row in buckets.values():
            total = row["total"]
            rows.append(
                {
                    "user_id": row["user_id"],
                    "name": row["name"],
                    "total": total,
                    "hot": row["hot"],
                    "warm": row["warm"],
                    "cold": row["cold"],
                    "avg_score": round(row["score_sum"] / total, 1) if total else 0.0,
                    "revenue": row["revenue"],
                    "bar_pct": round(100.0 * total / max_total, 1) if max_total else 0.0,
                }
            )
        rows.sort(key=lambda item: (-item["total"], -item["hot"], item["user_id"]))
        totals = [row["total"] for row in rows]
        gap = (max(totals) - min(totals)) if len(totals) > 1 else 0
        return rows, gap, unassigned_count

    def _quotation_alerts(self):
        today = fields.Date.context_today(self)
        leads = self.filtered(lambda lead: lead.active and lead.quotation_due_date
                              and not lead.quotation_sent_at and lead.won_status == "pending"
                              and lead.consulting_state not in ("quotation", "won", "lost"))
        Task = self.env["project.task"]
        tasks = Task.search([("crm_lead_id", "in", leads.ids)]) if leads and Task.has_access("read") else Task.browse()
        by_step = {(task.crm_lead_id.id, task.it_task_kind): task for task in tasks}
        alerts = []
        for lead in leads.sorted("quotation_due_date"):
            steps = []
            if lead.approval_state not in ("pending", "approved"):
                if lead.site_survey_required and lead.consulting_state in ("new", "qualified", "survey"):
                    steps.append(("site_survey", "Khảo sát"))
                steps.append(("solution_design", "Thiết kế"))
            if lead.approval_state != "approved":
                steps.append(("approval", "Phê duyệt"))
            steps.append(("quotation", "Lập và gửi báo giá"))
            remaining = []
            for kind, label in steps:
                task = by_step.get((lead.id, kind))
                if kind != "quotation" and task and task.it_status == "done":
                    continue
                remaining.append((label, task.id if task and task.it_status not in ("done", "cancelled") else False))
            # Count weekdays after today through the promised date, one working day per step.
            span = max(0, (lead.quotation_due_date - today).days)
            weeks, extra = divmod(span, 7)
            days = weeks * 5 + sum((today.weekday() + offset) % 7 < 5 for offset in range(1, extra + 1))
            if days < len(remaining):
                label, task_id = remaining[0]
                timing = _("Đã quá hẹn") if lead.quotation_due_date < today else _("Còn %s ngày làm việc") % days
                alerts.append({
                    "id": lead.id, "name": lead.name, "due": lead.quotation_due_date.isoformat(),
                    "reason": _("%s · bước cần xử lý: %s · ước tính còn %s ngày") % (timing, label, len(remaining)),
                    "task_id": task_id,
                })
        return alerts

    @api.model
    def _source_effort_summary(self):
        closed = self.with_context(active_test=False).search([
            ("type", "=", "opportunity"), ("solution_type", "!=", False),
            "|", ("consulting_state", "in", ("won", "lost")), ("won_status", "in", ("won", "lost")),
        ])
        hours = dict(self.env["project.task"].with_context(active_test=False)._read_group(
            [("crm_lead_id", "in", closed.ids), ("it_task_kind", "!=", "handover")],
            ["crm_lead_id"], ["consulting_hours:sum"],
        ))
        today = fields.Date.context_today(self)
        periods = {"all": {}, "quarter": {}}
        for lead in closed:
            keys = ["all"]
            if lead.date_closed:
                day = fields.Datetime.context_timestamp(lead, lead.date_closed).date()
                if day.year == today.year and (day.month - 1) // 3 == (today.month - 1) // 3:
                    keys.append("quarter")
            outcome = lead.won_status if lead.won_status != "pending" else lead.consulting_state
            for key in keys:
                row = periods[key].setdefault(lead.source_id.id, {
                    "id": lead.source_id.id or 0, "name": lead.source_id.name or _("Chưa ghi nguồn"),
                    "won": 0, "lost": 0, "hours": 0.0,
                })
                row[outcome] += 1
                row["hours"] += hours.get(lead, 0.0)
        for key, sources in periods.items():
            for row in sources.values():
                row["per_win"] = round(row["hours"] / row["won"], 2) if row["won"] else None
                row["hours"] = round(row["hours"], 2)
            periods[key] = sorted(sources.values(), key=lambda row: row["name"])
        return periods

    @api.model
    def _get_dashboard_summary(self):
        """Return RBAC-safe executive overview metrics for the QLKH dashboard."""
        user = self.env.user
        is_manager = (
            user.has_group("it_solution_crm.group_it_solution_manager")
            or user.has_group("base.group_system")
        )
        is_presales = user.has_group("it_solution_crm.group_it_solution_presales")

        stage_selection = list(self._fields["consulting_state"].selection)
        stage_labels = dict(stage_selection)
        grade_selection = list(self._fields["lead_grade"].selection)
        grade_labels = dict(grade_selection)

        can_read_lead = self.has_access("read")
        all_leads = (
            self.search([("type", "=", "opportunity"), ("solution_type", "!=", False)])
            if can_read_lead
            else self.browse()
        )
        open_leads = all_leads.filtered(
            lambda lead: lead.consulting_state not in ("won", "lost")
        )
        won_leads = all_leads.filtered(lambda lead: lead.consulting_state == "won")
        lost_leads = all_leads.filtered(lambda lead: lead.consulting_state == "lost")
        hot_open_leads = open_leads.filtered(lambda lead: lead.lead_grade == "hot")

        decided_count = len(won_leads) + len(lost_leads)
        win_rate = round(100.0 * len(won_leads) / decided_count, 1) if decided_count else 0.0
        open_revenue = sum((lead.expected_revenue or 0.0) for lead in open_leads)
        avg_score = (
            round(sum((lead.lead_score or 0.0) for lead in open_leads) / len(open_leads), 1)
            if open_leads
            else 0.0
        )

        # Pipeline counts per consulting stage
        stage_counts = {key: {"count": 0, "revenue": 0.0} for key, _label in stage_selection}
        for lead in all_leads:
            key = lead.consulting_state or "new"
            if key in stage_counts:
                stage_counts[key]["count"] += 1
                stage_counts[key]["revenue"] += lead.expected_revenue or 0.0
        max_stage_count = max([item["count"] for item in stage_counts.values()] or [0])
        pipeline_stages = [
            {
                "key": key,
                "label": label,
                "count": stage_counts[key]["count"],
                "revenue": stage_counts[key]["revenue"],
                "pct": (
                    round(100.0 * stage_counts[key]["count"] / max_stage_count, 1)
                    if max_stage_count
                    else 0.0
                ),
            }
            for key, label in stage_selection
        ]

        # Lead grade distribution among open leads
        grade_counts = {key: {"count": 0, "score_sum": 0.0} for key, _label in grade_selection}
        for lead in open_leads:
            gkey = lead.lead_grade if lead.lead_grade in grade_counts else "cold"
            grade_counts[gkey]["count"] += 1
            grade_counts[gkey]["score_sum"] += lead.lead_score or 0.0
        open_total = len(open_leads)
        grade_breakdown = [
            {
                "key": key,
                "label": label,
                "count": grade_counts[key]["count"],
                "avg_score": (
                    round(grade_counts[key]["score_sum"] / grade_counts[key]["count"], 1)
                    if grade_counts[key]["count"]
                    else 0.0
                ),
                "pct": (
                    round(100.0 * grade_counts[key]["count"] / open_total, 1)
                    if open_total
                    else 0.0
                ),
            }
            for key, label in grade_selection
        ]

        # Sales & Presales workload balance (team-wide only for managers)
        if is_manager:
            sales_pool = self._get_eligible_sales_users()
            presales_pool = self._get_eligible_presales_users()
        else:
            sales_pool = user if not is_presales else self.env["res.users"]
            presales_pool = user if is_presales else self.env["res.users"]

        sales_workload, sales_gap, unassigned_sales = self._tally_role_workload(
            open_leads, "user_id", sales_pool
        )
        presales_workload, presales_gap, unassigned_presales = self._tally_role_workload(
            open_leads, "presales_user_id", presales_pool
        )

        top_lead_records = open_leads.sorted(
            key=lambda item: (item.lead_score or 0.0, item.expected_revenue or 0.0, -item.id),
            reverse=True,
        )[:6]
        top_leads = [
            {
                "id": lead.id,
                "name": lead.name,
                "partner_name": lead.partner_id.name or lead.contact_name or _("Chưa gắn khách hàng"),
                "lead_score": round(lead.lead_score or 0.0, 0),
                "lead_grade": lead.lead_grade or "cold",
                "grade_label": grade_labels.get(lead.lead_grade, _("Cần nuôi dưỡng (C)")),
                "consulting_state": lead.consulting_state or "new",
                "stage_label": stage_labels.get(lead.consulting_state, ""),
                "expected_revenue": lead.expected_revenue or 0.0,
                "user_name": lead.user_id.name or _("Chưa gán"),
                "presales_name": lead.presales_user_id.name or _("Chưa gán"),
            }
            for lead in top_lead_records
        ]

        # Consultations (RBAC-filtered)
        Session = self.env["it.consultation.session"]
        can_read_session = Session.has_access("read")
        if can_read_session:
            consultation_total = Session.search_count([])
            consultation_done = Session.search_count([("state", "=", "done")])
            consultation_success = Session.search_count(
                [("state", "=", "done"), ("outcome", "=", "successful")]
            )
            consultation_success_rate = (
                round(100.0 * consultation_success / consultation_done, 1)
                if consultation_done
                else 0.0
            )
        else:
            consultation_total = 0
            consultation_done = 0
            consultation_success_rate = 0.0

        # Projects & Tasks (RBAC-filtered)
        Project = self.env["project.project"]
        Task = self.env["project.task"]
        can_read_project = Project.has_access("read")
        can_read_task = Task.has_access("read")
        project_total = (
            Project.search_count([("is_it_consulting_project", "=", True)])
            if can_read_project
            else 0
        )

        open_task_domain = [
            ("it_task_kind", "!=", False),
            ("it_status", "in", ("pending", "in_progress")),
        ]
        if can_read_task:
            open_task_total = Task.search_count(open_task_domain)
            overdue_domain = open_task_domain + [("sla_status", "in", ("overdue", "late"))]
            overdue_task_total = Task.search_count(overdue_domain)
            overdue_tasks = Task.search(
                overdue_domain, order="date_deadline asc, id asc", limit=6
            )
            remaining = 6 - len(overdue_tasks)
            other_tasks = (
                Task.search(
                    open_task_domain + [("sla_status", "not in", ("overdue", "late"))],
                    order="date_deadline asc, id asc",
                    limit=remaining,
                )
                if remaining > 0
                else Task.browse()
            )
            task_kind_labels = dict(Task._fields["it_task_kind"].selection)
            sla_labels = dict(Task._fields["sla_status"].selection)
            priority_tasks = [
                {
                    "id": task.id,
                    "name": task.name,
                    "project_name": task.project_id.name or "",
                    "lead_name": task.crm_lead_id.name or "",
                    "kind_label": task_kind_labels.get(task.it_task_kind, ""),
                    "sla_status": task.sla_status or "pending",
                    "sla_label": sla_labels.get(task.sla_status, _("Trong hạn")),
                    "deadline": fields.Date.to_string(task.date_deadline) if task.date_deadline else "",
                    "assignees": ", ".join(task.user_ids.mapped("name")) or _("Chưa phân công"),
                }
                for task in (overdue_tasks | other_tasks)
            ]
        else:
            open_task_total = 0
            overdue_task_total = 0
            priority_tasks = []

        Employee = self.env["nhan_vien"]
        can_read_employee = Employee.has_access("read")
        employee_total = Employee.search_count([]) if can_read_employee else 0

        return {
            "quotation_alerts": open_leads._quotation_alerts(),
            "source_effort": self._source_effort_summary() if is_manager and can_read_task and can_read_lead else {},
            "user": {
                "name": user.name,
                "is_manager": is_manager,
                "is_presales": is_presales,
                "can_distribute": is_manager,
                "can_read_lead": can_read_lead,
                "can_read_session": can_read_session,
                "can_read_project": can_read_project,
                "can_read_task": can_read_task,
                "can_read_employee": can_read_employee,
            },
            "kpis": {
                "total_leads": len(all_leads),
                "open_leads": len(open_leads),
                "hot_open_leads": len(hot_open_leads),
                "won_leads": len(won_leads),
                "win_rate": win_rate,
                "open_revenue": open_revenue,
                "avg_score": avg_score,
                "consultation_total": consultation_total,
                "consultation_done": consultation_done,
                "consultation_success_rate": consultation_success_rate,
                "project_total": project_total,
                "open_task_total": open_task_total,
                "overdue_task_total": overdue_task_total,
                "employee_total": employee_total,
            },
            "pipeline_stages": pipeline_stages,
            "grade_breakdown": grade_breakdown,
            "sales_workload": sales_workload,
            "presales_workload": presales_workload,
            "sales_gap": sales_gap,
            "presales_gap": presales_gap,
            "unassigned_sales": unassigned_sales,
            "unassigned_presales": unassigned_presales,
            "top_leads": top_leads,
            "priority_tasks": priority_tasks,
        }

    @api.model
    def _get_qlns_dashboard_summary(self):
        """Return RBAC-safe HR directory & competency summary for the QLNS workspace."""
        user = self.env.user
        Employee = self.env["nhan_vien"]
        Unit = self.env["don_vi"]
        Position = self.env["chuc_vu"]
        History = self.env["lich_su_cong_tac"]
        CertRecord = self.env["danh_sach_chung_chi_bang_cap"]
        CertType = self.env["chung_chi_bang_cap"]

        can_read_employee = Employee.has_access("read")
        can_read_unit = Unit.has_access("read")
        can_read_position = Position.has_access("read")
        can_read_history = History.has_access("read")
        can_read_cert = CertRecord.has_access("read")

        employees = Employee.search([]) if can_read_employee else Employee.browse()
        linked_employees_recs = employees.filtered(lambda emp: emp.user_id)
        emp_total = len(employees)
        linked_total = len(linked_employees_recs)
        linked_pct = round(100.0 * linked_total / emp_total, 1) if emp_total else 0.0

        unit_total = Unit.search_count([]) if can_read_unit else 0
        position_total = Position.search_count([]) if can_read_position else 0
        histories = History.search([]) if can_read_history else History.browse()
        cert_records = CertRecord.search([]) if can_read_cert else CertRecord.browse()
        cert_types_total = CertType.search_count([]) if CertType.has_access("read") else 0

        # Unit breakdown from work histories
        unit_counts = {}
        for rec in histories:
            if rec.don_vi_id:
                uid = rec.don_vi_id.id
                if uid not in unit_counts:
                    unit_counts[uid] = {
                        "id": uid,
                        "label": rec.don_vi_id.ten_don_vi or rec.don_vi_id.ma_don_vi or _("Khác"),
                        "count": 0,
                    }
                unit_counts[uid]["count"] += 1
        unit_sorted = sorted(unit_counts.values(), key=lambda x: (-x["count"], x["id"]))[:8]
        max_unit = max([x["count"] for x in unit_sorted] or [0])
        hist_total = len(histories)
        unit_breakdown = [
            {
                **row,
                "share_pct": round(100.0 * row["count"] / hist_total, 1) if hist_total else 0.0,
                "pct": round(100.0 * row["count"] / max_unit, 1) if max_unit else 0.0,
            }
            for row in unit_sorted
        ]

        # Certificate breakdown
        cert_counts = {}
        for rec in cert_records:
            if rec.chung_chi_bang_cap_id:
                cid = rec.chung_chi_bang_cap_id.id
                if cid not in cert_counts:
                    cert_counts[cid] = {
                        "id": cid,
                        "label": rec.chung_chi_bang_cap_id.ten_chung_chi_bang_cap or _("Khác"),
                        "count": 0,
                    }
                cert_counts[cid]["count"] += 1
        cert_sorted = sorted(cert_counts.values(), key=lambda x: (-x["count"], x["id"]))[:8]
        max_cert = max([x["count"] for x in cert_sorted] or [0])
        cert_total = len(cert_records)
        cert_breakdown = [
            {
                **row,
                "share_pct": round(100.0 * row["count"] / cert_total, 1) if cert_total else 0.0,
                "pct": round(100.0 * row["count"] / max_cert, 1) if max_cert else 0.0,
            }
            for row in cert_sorted
        ]

        # Hometown distribution
        hometown_counts = {}
        for emp in employees:
            town = (emp.que_quan or "").strip() or _("Chưa cập nhật")
            hometown_counts[town] = hometown_counts.get(town, 0) + 1
        hometown_sorted = sorted(
            [{"label": k, "count": v} for k, v in hometown_counts.items()],
            key=lambda x: (-x["count"], x["label"]),
        )[:8]
        max_town = max([x["count"] for x in hometown_sorted] or [0])
        hometown_breakdown = [
            {
                **row,
                "share_pct": round(100.0 * row["count"] / emp_total, 1) if emp_total else 0.0,
                "pct": round(100.0 * row["count"] / max_town, 1) if max_town else 0.0,
            }
            for row in hometown_sorted
        ]

        linked_employees = [
            {
                "id": emp.id,
                "name": emp.ho_va_ten,
                "code": emp.ma_dinh_danh,
                "user_name": emp.user_id.name or "",
                "email": emp.email or "",
                "hometown": emp.que_quan or _("Chưa cập nhật"),
            }
            for emp in linked_employees_recs[:8]
        ]

        recent_recs = employees.sorted(key=lambda e: -e.id)[:6]
        recent_employees = [
            {
                "id": emp.id,
                "name": emp.ho_va_ten,
                "code": emp.ma_dinh_danh,
                "email": emp.email or "",
                "phone": emp.so_dien_thoai or "",
                "hometown": emp.que_quan or _("Chưa cập nhật"),
                "has_user": bool(emp.user_id),
            }
            for emp in recent_recs
        ]

        return {
            "user": {
                "name": user.name,
                "can_read_employee": can_read_employee,
                "can_read_unit": can_read_unit,
                "can_read_position": can_read_position,
                "can_read_history": can_read_history,
                "can_read_cert": can_read_cert,
            },
            "kpis": {
                "employee_total": emp_total,
                "linked_account_total": linked_total,
                "linked_pct": linked_pct,
                "unit_total": unit_total,
                "position_total": position_total,
                "history_total": hist_total,
                "cert_record_total": cert_total,
                "cert_type_total": cert_types_total,
            },
            "unit_breakdown": unit_breakdown,
            "cert_breakdown": cert_breakdown,
            "hometown_breakdown": hometown_breakdown,
            "linked_employees": linked_employees,
            "recent_employees": recent_employees,
        }

import requests

from odoo import _, api, fields, models
from odoo.tools.mail import html2plaintext


class ProjectTask(models.Model):
    _inherit = "project.task"

    crm_lead_id = fields.Many2one(
        "crm.lead",
        string="Cơ hội QLKH",
        ondelete="set null",
        index=True,
        tracking=True,
    )
    it_task_kind = fields.Selection(
        [
            ("initial_contact", "Liên hệ ban đầu"),
            ("consultation_followup", "Tư vấn tiếp theo"),
            ("site_survey", "Khảo sát hiện trạng"),
            ("solution_design", "Thiết kế giải pháp"),
            ("quotation", "Lập báo giá"),
            ("quotation_followup", "Theo dõi báo giá"),
            ("approval", "Phê duyệt"),
            ("handover", "Bàn giao kỹ thuật"),
        ],
        string="Loại công việc IT",
        index=True,
        tracking=True,
    )
    crm_customer_id = fields.Many2one(
        related="crm_lead_id.partner_id",
        string="Khách hàng",
        store=True,
    )
    hr_employee_ids = fields.Many2many(
        "nhan_vien",
        compute="_compute_hr_employee_ids",
        string="Nhân sự phụ trách",
    )
    it_status = fields.Selection(
        [
            ("pending", "Chờ xử lý"),
            ("in_progress", "Đang xử lý"),
            ("done", "Hoàn thành"),
            ("cancelled", "Đã hủy"),
        ],
        string="Trạng thái nghiệp vụ",
        default="pending",
        required=True,
        tracking=True,
    )
    consulting_hours = fields.Float(
        "Giờ tư vấn thực tế", digits=(12, 2), copy=False,
        help="Tổng số giờ tư vấn thực tế của tất cả người tham gia công việc.",
    )
    _consulting_hours_nonnegative = models.Constraint(
        "CHECK(consulting_hours >= 0)", "Giờ tư vấn thực tế phải từ 0 trở lên."
    )
    it_completed_at = fields.Datetime("Hoàn thành lúc", readonly=True, tracking=True)
    sla_status = fields.Selection(
        [
            ("pending", "Trong hạn"),
            ("overdue", "Quá hạn"),
            ("on_time", "Đúng hạn"),
            ("late", "Hoàn thành trễ"),
        ],
        compute="_compute_sla_status",
        string="SLA",
        store=True,
    )
    sla_alerted = fields.Boolean("Đã cảnh báo SLA", copy=False)
    telegram_notified_at = fields.Datetime("Thời điểm báo Telegram", readonly=True, copy=False)
    telegram_last_error = fields.Text("Lỗi Telegram gần nhất", readonly=True, copy=False)

    _crm_lead_task_kind_unique = models.Constraint(
        "UNIQUE(crm_lead_id, it_task_kind)",
        "Mỗi cơ hội chỉ có một công việc cho từng loại nghiệp vụ IT.",
    )

    @api.depends("user_ids")
    def _compute_hr_employee_ids(self):
        for task in self:
            task.hr_employee_ids = self.env["nhan_vien"].search(
                [("user_id", "in", task.user_ids.ids)]
            )

    def _config_param(self, key):
        return (
            self.env["ir.config_parameter"]
            .sudo()
            .get_str("it_solution_crm.%s" % key)
        )

    def _send_telegram_message(self, message):
        token = self._config_param("telegram_bot_token")
        chat_id = self._config_param("telegram_chat_id")
        if not token or not chat_id:
            return False
        response = requests.post(
            "https://api.telegram.org/bot%s/sendMessage" % token,
            json={"chat_id": chat_id, "text": message},
            timeout=15,
        )
        response.raise_for_status()
        return True

    def _notify_telegram(self, message):
        for task in self:
            try:
                sent = task._send_telegram_message(message)
                if sent:
                    task.write(
                        {
                            "telegram_notified_at": fields.Datetime.now(),
                            "telegram_last_error": False,
                        }
                    )
            except Exception as error:
                task.telegram_last_error = str(error)

    @api.model_create_multi
    def create(self, values_list):
        tasks = super().create(values_list)
        if not self.env.context.get("skip_operation_log"):
            for task in tasks.filtered(lambda item: item.it_task_kind):
                self.env["it.operation.log"].log(task, "create", {"it_task_kind": task.it_task_kind})
                task._notify_telegram(_("Công việc tư vấn IT mới: %s") % task.display_name)
        return tasks

    def write(self, values):
        result = super().write(values)
        if not self.env.context.get("skip_operation_log"):
            for task in self.filtered(lambda item: item.it_task_kind):
                self.env["it.operation.log"].log(task, "state" if "it_status" in values else "update", values)
        return result

    def message_post(self, **kwargs):
        message = super().message_post(**kwargs)
        if not self.env.context.get("skip_operation_log"):
            body = html2plaintext(kwargs.get("body") or "").strip()
            if body:
                for task in self.filtered(lambda item: item.it_task_kind):
                    self.env["it.operation.log"].log(
                        task,
                        "message",
                        {
                            "message": body[:500],
                            "message_type": kwargs.get("message_type"),
                            "subtype_xmlid": kwargs.get("subtype_xmlid"),
                        },
                    )
        return message

    @api.depends("date_deadline", "it_status", "it_completed_at")
    def _compute_sla_status(self):
        today = fields.Date.context_today(self)
        for task in self:
            deadline_date = (
                fields.Datetime.to_datetime(task.date_deadline).date()
                if task.date_deadline
                else False
            )
            if task.it_status == "done":
                completed_date = (
                    fields.Datetime.to_datetime(task.it_completed_at).date()
                    if task.it_completed_at
                    else today
                )
                task.sla_status = (
                    "late"
                    if deadline_date and completed_date > deadline_date
                    else "on_time"
                )
            elif deadline_date and deadline_date < today:
                task.sla_status = "overdue"
            else:
                task.sla_status = "pending"

    def action_start_it_task(self):
        self.write({"it_status": "in_progress", "state": "01_in_progress"})
        return True

    def action_complete_it_task(self):
        for task in self:
            task.write(
                {
                    "it_status": "done",
                    "it_completed_at": fields.Datetime.now(),
                    "state": "1_done",
                }
            )
            if task.crm_lead_id and task.it_task_kind == "site_survey":
                task.crm_lead_id.action_request_solution_design()
        return True

    @api.model
    def _cron_schedule_overdue_alerts(self):
        today_start = fields.Datetime.to_datetime(fields.Date.context_today(self))
        overdue_tasks = self.search(
            [
                ("it_task_kind", "!=", False),
                ("it_status", "not in", ("done", "cancelled")),
                ("date_deadline", "<", today_start),
                ("user_ids", "!=", False),
                ("sla_alerted", "=", False),
            ]
        )
        activity_type = self.env.ref("mail.mail_activity_data_todo")
        for task in overdue_tasks:
            for user in task.user_ids:
                task.activity_schedule(
                    activity_type_id=activity_type.id,
                    user_id=user.id,
                    summary=_("Công việc tư vấn IT đã quá hạn"),
                    note=_("Công việc '%s' đã quá hạn và cần được xử lý.") % task.display_name,
                )
            task._notify_telegram(
                _("Công việc tư vấn IT quá hạn: %s") % task.display_name
            )
            task.sla_alerted = True

    @api.model
    def _get_qlcv_dashboard_summary(self):
        """Return RBAC-safe operational metrics for the QLCV workspace."""
        user = self.env.user
        is_manager = (
            user.has_group("it_solution_crm.group_it_solution_manager")
            or user.has_group("base.group_system")
        )
        Project = self.env["project.project"]
        can_read_project = Project.has_access("read")
        can_read_task = self.has_access("read")

        projects = (
            Project.search([("is_it_consulting_project", "=", True)])
            if can_read_project
            else Project.browse()
        )
        all_tasks = (
            self.search([("it_task_kind", "!=", False)])
            if can_read_task
            else self.browse()
        )
        open_tasks = all_tasks.filtered(
            lambda task: task.it_status in ("pending", "in_progress")
        )
        overdue_tasks = open_tasks.filtered(
            lambda task: task.sla_status in ("overdue", "late")
        )
        done_tasks = all_tasks.filtered(lambda task: task.it_status == "done")
        on_time_done = done_tasks.filtered(lambda task: task.sla_status == "on_time")

        avg_completion = (
            round(
                sum((proj.completion_rate or 0.0) for proj in projects) / len(projects),
                1,
            )
            if projects
            else 0.0
        )
        on_time_rate = (
            round(100.0 * len(on_time_done) / len(done_tasks), 1)
            if done_tasks
            else 100.0
        )

        sla_selection = list(self._fields["sla_status"].selection)
        sla_labels = dict(sla_selection)
        sla_counts = {key: 0 for key, _label in sla_selection}
        for task in all_tasks:
            key = task.sla_status or "pending"
            if key in sla_counts:
                sla_counts[key] += 1
        max_sla = max(list(sla_counts.values()) or [0])
        total_tasks = len(all_tasks)
        sla_breakdown = [
            {
                "key": key,
                "label": label,
                "count": sla_counts[key],
                "share_pct": (
                    round(100.0 * sla_counts[key] / total_tasks, 1)
                    if total_tasks
                    else 0.0
                ),
                "pct": (
                    round(100.0 * sla_counts[key] / max_sla, 1)
                    if max_sla
                    else 0.0
                ),
            }
            for key, label in sla_selection
        ]

        kind_selection = list(self._fields["it_task_kind"].selection)
        kind_labels = dict(kind_selection)
        kind_counts = {key: 0 for key, _label in kind_selection}
        for task in open_tasks:
            key = task.it_task_kind
            if key in kind_counts:
                kind_counts[key] += 1
        max_kind = max(list(kind_counts.values()) or [0])
        open_total = len(open_tasks)
        kind_breakdown = [
            {
                "key": key,
                "label": label,
                "count": kind_counts[key],
                "share_pct": (
                    round(100.0 * kind_counts[key] / open_total, 1)
                    if open_total
                    else 0.0
                ),
                "pct": (
                    round(100.0 * kind_counts[key] / max_kind, 1)
                    if max_kind
                    else 0.0
                ),
            }
            for key, label in kind_selection
        ]

        # Assignee workload: team-wide for managers, self-only for non-managers
        if is_manager:
            pool = self.env["crm.lead"]._get_eligible_presales_users()
            buckets = {
                u.id: {
                    "user_id": u.id,
                    "name": u.name,
                    "total": 0,
                    "overdue": 0,
                    "in_progress": 0,
                    "pending": 0,
                }
                for u in pool
            }
        else:
            buckets = {
                user.id: {
                    "user_id": user.id,
                    "name": user.name,
                    "total": 0,
                    "overdue": 0,
                    "in_progress": 0,
                    "pending": 0,
                }
            }

        for task in open_tasks:
            targets = task.user_ids if is_manager else task.user_ids.filtered(lambda u: u.id == user.id)
            for assignee in targets:
                bucket = buckets.get(assignee.id)
                if not bucket:
                    if not is_manager:
                        continue
                    bucket = {
                        "user_id": assignee.id,
                        "name": assignee.name,
                        "total": 0,
                        "overdue": 0,
                        "in_progress": 0,
                        "pending": 0,
                    }
                    buckets[assignee.id] = bucket
                bucket["total"] += 1
                if task.sla_status in ("overdue", "late"):
                    bucket["overdue"] += 1
                elif task.it_status == "in_progress":
                    bucket["in_progress"] += 1
                else:
                    bucket["pending"] += 1

        max_assignee = max([b["total"] for b in buckets.values()] or [0])
        assignee_workload = []
        for b in buckets.values():
            assignee_workload.append(
                {
                    **b,
                    "bar_pct": round(100.0 * b["total"] / max_assignee, 1) if max_assignee else 0.0,
                }
            )
        assignee_workload.sort(key=lambda row: (-row["total"], -row["overdue"], row["user_id"]))
        totals = [row["total"] for row in assignee_workload]
        workload_gap = (max(totals) - min(totals)) if len(totals) > 1 else 0

        ordered_overdue = overdue_tasks.sorted(key=lambda t: (t.date_deadline or fields.Datetime.now(), t.id))
        ordered_other = (open_tasks - overdue_tasks).sorted(
            key=lambda t: (t.date_deadline or fields.Datetime.now(), t.id)
        )
        priority_list = (ordered_overdue | ordered_other)[:6]
        priority_tasks = [
            {
                "id": task.id,
                "name": task.name,
                "project_name": task.project_id.name or "",
                "kind_label": kind_labels.get(task.it_task_kind, ""),
                "sla_status": task.sla_status or "pending",
                "sla_label": sla_labels.get(task.sla_status, _("Trong hạn")),
                "deadline": fields.Date.to_string(task.date_deadline) if task.date_deadline else "",
                "assignees": ", ".join(task.user_ids.mapped("name")) or _("Chưa phân công"),
            }
            for task in priority_list
        ]

        risk_projects_sorted = projects.sorted(
            key=lambda p: (-p.it_task_overdue, p.completion_rate or 0.0, p.id)
        )[:6]
        risk_projects = [
            {
                "id": proj.id,
                "name": proj.name,
                "lead_name": proj.crm_lead_id.name or _("Chưa gắn cơ hội"),
                "task_total": proj.it_task_total,
                "task_done": proj.it_task_done,
                "task_overdue": proj.it_task_overdue,
                "completion_rate": round(proj.completion_rate or 0.0, 0),
                "member_count": proj.member_count,
            }
            for proj in risk_projects_sorted
        ]

        return {
            "user": {
                "name": user.name,
                "is_manager": is_manager,
                "can_read_project": can_read_project,
                "can_read_task": can_read_task,
            },
            "kpis": {
                "project_total": len(projects),
                "avg_completion": avg_completion,
                "open_tasks": len(open_tasks),
                "overdue_tasks": len(overdue_tasks),
                "done_tasks": len(done_tasks),
                "total_tasks": total_tasks,
                "on_time_rate": on_time_rate,
            },
            "sla_breakdown": sla_breakdown,
            "kind_breakdown": kind_breakdown,
            "assignee_workload": assignee_workload,
            "workload_gap": workload_gap,
            "priority_tasks": priority_tasks,
            "risk_projects": risk_projects,
        }

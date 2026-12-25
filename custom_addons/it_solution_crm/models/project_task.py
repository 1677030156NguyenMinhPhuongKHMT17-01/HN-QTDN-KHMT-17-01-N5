from datetime import date, timedelta

import requests

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools.mail import html2plaintext

STANDARD_SUBTASKS_BY_KIND = {
    "initial_contact": [
        "Xác nhận thông tin liên hệ & người ra quyết định",
        "Ghi nhận quy mô hiện trạng & ngân sách sơ bộ",
        "Chốt lịch khảo sát hoặc họp tư vấn chi tiết",
    ],
    "consultation_followup": [
        "Tổng hợp điểm vướng của khách hàng",
        "Chuẩn bị tài liệu bổ sung theo góp ý",
        "Xác nhận phản hồi & bước tiếp theo",
    ],
    "site_survey": [
        "Đo kiểm hạ tầng & mặt bằng thực tế",
        "Chụp ảnh, lập sơ đồ đấu nối hiện trạng",
        "Tổng hợp biên bản khảo sát gửi thiết kế",
    ],
    "solution_design": [
        "Lập kiến trúc kỹ thuật & danh mục thiết bị",
        "Kiểm tra tính tương thích & phương án dự phòng",
        "Hoàn thiện thuyết minh phương án trình duyệt",
    ],
    "quotation": [
        "Tổng hợp đơn giá thiết bị, bản quyền & nhân công",
        "Kiểm tra điều khoản thanh toán, bảo hành SLA",
        "Phát hành báo giá chính thức cho khách hàng",
    ],
    "quotation_followup": [
        "Xác nhận khách hàng đã nhận & xem báo giá",
        "Giải đáp điều chỉnh phạm vi hoặc chiết khấu",
        "Chốt thời hạn phản hồi hợp đồng",
    ],
    "approval": [
        "Rà soát tính khả thi kỹ thuật & biên lợi nhuận",
        "Đối chiếu cam kết SLA vận hành",
        "Phê duyệt hoặc ghi nhận yêu cầu chỉnh sửa",
    ],
    "handover": [
        "Hoàn thiện hồ sơ kỹ thuật & hướng dẫn vận hành",
        "Bàn giao tài khoản, sơ đồ mạng & tài liệu cho đội triển khai",
        "Ký xác nhận biên bản bàn giao nội bộ",
    ],
}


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
            ("waiting_approval", "Chờ duyệt"),
            ("done", "Hoàn thành"),
            ("cancelled", "Đã hủy"),
        ],
        string="Trạng thái nghiệp vụ",
        default="pending",
        required=True,
        tracking=True,
    )
    kanban_board_status = fields.Selection(
        [
            ("todo", "Chưa thực hiện"),
            ("in_progress", "Đang thực hiện"),
            ("waiting_approval", "Chờ duyệt"),
            ("done", "Hoàn thành"),
            ("overdue", "Quá hạn"),
        ],
        string="Cột Kanban",
        compute="_compute_kanban_board_status",
        inverse="_inverse_kanban_board_status",
        store=True,
        readonly=False,
        group_expand="_expand_kanban_board_status",
        index=True,
        tracking=True,
    )
    task_group_id = fields.Many2one(
        "it.task.group",
        string="Nhóm thực hiện",
        ondelete="set null",
        index="btree_not_null",
        tracking=True,
    )
    responsible_user_id = fields.Many2one(
        "res.users",
        string="Người chịu trách nhiệm chính",
        ondelete="set null",
        index="btree_not_null",
        tracking=True,
    )
    collaborator_ids = fields.Many2many(
        "res.users",
        relation="project_task_collaborator_rel",
        column1="task_id",
        column2="user_id",
        string="Người phối hợp",
    )
    approver_id = fields.Many2one(
        "res.users",
        string="Người phê duyệt",
        ondelete="set null",
        tracking=True,
    )
    planned_date_start = fields.Datetime(
        "Ngày bắt đầu",
        tracking=True,
        index=True,
    )
    progress_percent = fields.Integer(
        "Tiến độ (%)",
        default=0,
        tracking=True,
    )
    deadline_alert_level = fields.Selection(
        [
            ("normal", "Bình thường"),
            ("due_soon", "Sắp đến hạn"),
            ("overdue", "Quá hạn"),
            ("completed", "Hoàn thành"),
        ],
        string="Cảnh báo thời hạn",
        compute="_compute_deadline_alert_level",
        store=True,
        index=True,
    )
    consulting_hours = fields.Float(
        "Giờ tư vấn thực tế", digits=(12, 2), copy=False,
        help="Tổng số giờ tư vấn thực tế của tất cả người tham gia công việc.",
    )
    _consulting_hours_nonnegative = models.Constraint(
        "CHECK(consulting_hours >= 0)", "Giờ tư vấn thực tế phải từ 0 trở lên."
    )
    _progress_percent_bounds = models.Constraint(
        "CHECK(progress_percent >= 0 AND progress_percent <= 100)",
        "Tiến độ hoàn thành phải nằm trong khoảng từ 0 đến 100%.",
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
    due_soon_alerted = fields.Boolean("Đã cảnh báo sắp đến hạn", copy=False)
    approval_note = fields.Text("Ý kiến phê duyệt / chỉnh sửa", tracking=True)
    task_attachment_ids = fields.Many2many(
        "ir.attachment",
        relation="project_task_extra_attachment_rel",
        column1="task_id",
        column2="attachment_id",
        string="Tài liệu đính kèm",
    )
    attachment_count = fields.Integer(
        "Số tài liệu đính kèm",
        compute="_compute_attachment_count",
    )
    operation_log_count = fields.Integer(
        "Số lịch sử thay đổi",
        compute="_compute_operation_log_count",
    )
    telegram_notified_at = fields.Datetime("Thời điểm báo Telegram", readonly=True, copy=False)
    telegram_last_error = fields.Text("Lỗi Telegram gần nhất", readonly=True, copy=False)

    _crm_lead_task_kind_unique = models.Constraint(
        "UNIQUE(crm_lead_id, it_task_kind)",
        "Mỗi cơ hội chỉ có một công việc cho từng loại nghiệp vụ IT.",
    )

    @api.model
    def _expand_kanban_board_status(self, states, domain):
        return ["todo", "in_progress", "waiting_approval", "done", "overdue"]

    @api.depends("it_status", "sla_status", "date_deadline")
    def _compute_kanban_board_status(self):
        for task in self:
            if task.it_status == "done":
                task.kanban_board_status = "done"
            elif task.it_status == "cancelled":
                task.kanban_board_status = "todo"
            elif task.sla_status == "overdue":
                task.kanban_board_status = "overdue"
            elif task.it_status == "waiting_approval":
                task.kanban_board_status = "waiting_approval"
            elif task.it_status == "in_progress":
                task.kanban_board_status = "in_progress"
            else:
                task.kanban_board_status = "todo"

    def _inverse_kanban_board_status(self):
        today = fields.Date.context_today(self)
        now = fields.Datetime.now()
        skip_notices = bool(
            self.env.context.get("skip_operation_log")
            or self.env.context.get("tracking_disable")
            or self.env.context.get("mail_notrack")
        )
        for task in self:
            target = task.kanban_board_status or "todo"
            deadline_date = (
                fields.Datetime.to_datetime(task.date_deadline).date()
                if task.date_deadline
                else False
            )
            is_past_deadline = bool(deadline_date and deadline_date < today)
            if target == "done":
                if task.it_status != "done":
                    task.action_complete_it_task()
                else:
                    task.write({"state": "1_done", "progress_percent": 100})
                continue
            if target == "overdue":
                updates = {
                    "it_status": "in_progress"
                    if task.it_status in ("done", "cancelled")
                    else (task.it_status or "in_progress"),
                    "state": "01_in_progress",
                    "it_completed_at": False,
                }
                if not is_past_deadline:
                    updates["date_deadline"] = fields.Datetime.to_datetime(
                        today - timedelta(days=1)
                    )
                task.write(updates)
                continue

            if target == "todo":
                updates = {
                    "it_status": "pending",
                    "state": "01_in_progress",
                    "it_completed_at": False,
                }
                if task.progress_percent == 100:
                    updates["progress_percent"] = 0
                if is_past_deadline:
                    updates["date_deadline"] = fields.Datetime.to_datetime(
                        today + timedelta(days=2)
                    )
                task.write(updates)
                if is_past_deadline and not skip_notices:
                    task.message_post(
                        body=_(
                            "Gia hạn hạn hoàn thành thêm 2 ngày khi chuyển việc về Chưa thực hiện."
                        ),
                        subtype_xmlid="mail.mt_note",
                    )
            elif target == "in_progress":
                updates = {
                    "it_status": "in_progress",
                    "state": "01_in_progress",
                    "it_completed_at": False,
                }
                if (task.progress_percent or 0) in (0, 100):
                    updates["progress_percent"] = 25
                if not task.planned_date_start:
                    updates["planned_date_start"] = now
                if is_past_deadline:
                    updates["date_deadline"] = fields.Datetime.to_datetime(
                        today + timedelta(days=2)
                    )
                task.write(updates)
            elif target == "waiting_approval":
                updates = {
                    "it_status": "waiting_approval",
                    "state": "04_waiting_normal",
                    "it_completed_at": False,
                    "progress_percent": max(task.progress_percent or 0, 90),
                }
                if is_past_deadline:
                    updates["date_deadline"] = fields.Datetime.to_datetime(
                        today + timedelta(days=2)
                    )
                if not task.approver_id:
                    approver = task._default_approver_user()
                    if approver:
                        updates["approver_id"] = approver.id
                task.write(updates)
                if not skip_notices:
                    task._schedule_approval_activity()

    @api.depends("date_deadline", "it_status", "sla_status")
    def _compute_deadline_alert_level(self):
        today = fields.Date.context_today(self)
        for task in self:
            if task.it_status == "done":
                task.deadline_alert_level = "completed"
                continue
            if task.it_status == "cancelled":
                task.deadline_alert_level = "normal"
                continue
            deadline_date = (
                fields.Datetime.to_datetime(task.date_deadline).date()
                if task.date_deadline
                else False
            )
            if task.sla_status == "overdue" or (deadline_date and deadline_date < today):
                task.deadline_alert_level = "overdue"
            elif deadline_date and 0 <= (deadline_date - today).days <= 2:
                task.deadline_alert_level = "due_soon"
            else:
                task.deadline_alert_level = "normal"

    def _compute_attachment_count(self):
        ir_att = self.env["ir.attachment"].sudo()
        for task in self:
            domain = [
                ("res_model", "=", "project.task"),
                ("res_id", "=", task.id),
            ]
            chatter_count = ir_att.search_count(domain) if task.id else 0
            task.attachment_count = chatter_count + len(task.task_attachment_ids)

    def _compute_operation_log_count(self):
        log_model = self.env["it.operation.log"]
        can_read = log_model.has_access("read")
        for task in self:
            if not can_read or not task.id:
                task.operation_log_count = 0
            else:
                task.operation_log_count = log_model.search_count(
                    [("model_name", "=", "project.task"), ("record_id", "=", task.id)]
                )

    @api.depends("user_ids")
    def _compute_hr_employee_ids(self):
        for task in self:
            task.hr_employee_ids = self.env["nhan_vien"].search(
                [("user_id", "in", task.user_ids.ids)]
            )

    def _default_approver_user(self):
        self.ensure_one()
        return (
            self.approver_id
            or self.crm_lead_id.manager_user_id
            or self.task_group_id.leader_id
            or self.env["res.users"]
        )

    def _can_approve_it_task(self):
        user = self.env.user
        is_mgr = (
            user.has_group("it_solution_crm.group_it_solution_manager")
            or user.has_group("base.group_system")
        )
        return is_mgr or any(
            task.approver_id and task.approver_id.id == user.id for task in self
        )

    def _schedule_approval_activity(self):
        activity_type = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        if not activity_type:
            return
        for task in self:
            approver = task._default_approver_user()
            if not approver:
                continue
            existing = task.activity_ids.filtered(
                lambda act: act.user_id == approver
                and "phê duyệt" in (act.summary or "").lower()
            )
            if not existing:
                task.activity_schedule(
                    activity_type_id=activity_type.id,
                    user_id=approver.id,
                    summary=_("Chờ phê duyệt công việc"),
                    note=_("Công việc '%s' đã được chuyển sang Chờ duyệt.") % task.display_name,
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

    def _post_assignment_notification(self, new_user_ids=None, is_create=False):
        if (
            self.env.context.get("skip_operation_log")
            or self.env.context.get("tracking_disable")
            or self.env.context.get("mail_notrack")
        ):
            return
        for task in self.filtered(lambda item: item.it_task_kind):
            partners = task.user_ids.mapped("partner_id")
            if partners:
                task.message_subscribe(partner_ids=partners.ids)
            if not (task.responsible_user_id or task.collaborator_ids or task.user_ids):
                continue
            if not is_create and not new_user_ids:
                continue
            owner_name = (
                task.responsible_user_id.name
                or (task.user_ids[:1].name if task.user_ids else _("Chưa gán"))
            )
            collab_names = ", ".join(task.collaborator_ids.mapped("name")) or _("Không có")
            dl_text = (
                fields.Date.to_string(task.date_deadline)
                if task.date_deadline
                else _("Chưa đặt hạn")
            )
            target_partner_ids = (
                self.env["res.users"].browse(new_user_ids).mapped("partner_id").ids
                if new_user_ids
                else partners.ids
            )
            task.message_post(
                body=_(
                    "%(actor)s đã giao việc '%(task)s'. Chủ trì: %(owner)s | Phối hợp: %(collabs)s | Hạn: %(deadline)s."
                )
                % {
                    "actor": self.env.user.name,
                    "task": task.name,
                    "owner": owner_name,
                    "collabs": collab_names,
                    "deadline": dl_text,
                },
                partner_ids=target_partner_ids,
                subtype_xmlid="mail.mt_note",
            )

    @api.model_create_multi
    def create(self, values_list):
        prepared = []
        now = fields.Datetime.now()
        group_ids = [
            v["task_group_id"] for v in values_list if v.get("task_group_id")
        ]
        groups_by_id = (
            {g.id: g for g in self.env["it.task.group"].browse(group_ids)}
            if group_ids
            else {}
        )
        for raw_vals in values_list:
            vals = dict(raw_vals)
            has_role_field = bool(
                vals.get("responsible_user_id") or vals.get("collaborator_ids")
            )
            if vals.get("task_group_id") and not has_role_field and not vals.get("user_ids"):
                grp = groups_by_id.get(vals["task_group_id"])
                if grp and grp.leader_id:
                    vals["responsible_user_id"] = grp.leader_id.id
                    collabs = (grp.member_ids - grp.leader_id).ids
                    if collabs:
                        vals["collaborator_ids"] = [(6, 0, collabs)]
                    has_role_field = True
            if has_role_field and "user_ids" not in vals:
                # Prevent Odoo's _default_user_ids from adding the creator unintentionally.
                vals["user_ids"] = [(6, 0, [])]
            if vals.get("it_task_kind") and not vals.get("planned_date_start"):
                if vals.get("date_deadline"):
                    dl = fields.Datetime.to_datetime(vals["date_deadline"])
                    vals["planned_date_start"] = dl - timedelta(days=3)
                else:
                    vals["planned_date_start"] = now
            prepared.append(vals)

        tasks = super().create(prepared)
        if not self.env.context.get("skip_assignment_sync"):
            for task, vals in zip(tasks, prepared):
                if vals.get("responsible_user_id") or vals.get("collaborator_ids"):
                    merged_users = task.responsible_user_id | task.collaborator_ids
                    if merged_users != task.user_ids:
                        task.with_context(
                            skip_assignment_sync=True,
                            skip_operation_log=True,
                            tracking_disable=True,
                        ).write({"user_ids": [(6, 0, merged_users.ids)]})
                elif task.user_ids and not task.responsible_user_id:
                    task.with_context(
                        skip_assignment_sync=True,
                        skip_operation_log=True,
                        tracking_disable=True,
                    ).write(
                        {
                            "responsible_user_id": task.user_ids[:1].id,
                            "collaborator_ids": [(6, 0, task.user_ids[1:].ids)],
                        }
                    )
        if not self.env.context.get("skip_operation_log"):
            for task in tasks.filtered(lambda item: item.it_task_kind):
                self.env["it.operation.log"].log(
                    task, "create", {"it_task_kind": task.it_task_kind}
                )
                task._notify_telegram(_("Công việc tư vấn IT mới: %s") % task.display_name)
                task._post_assignment_notification(is_create=True)
        return tasks

    def write(self, values):
        old_users_by_task = {t.id: set(t.user_ids.ids) for t in self}
        old_status_by_task = {t.id: t.it_status for t in self}
        result = super().write(values)

        if not self.env.context.get("skip_assignment_sync") and any(
            k in values
            for k in ("responsible_user_id", "collaborator_ids", "user_ids", "task_group_id")
        ):
            sync_ctx = {
                "skip_assignment_sync": True,
                "skip_operation_log": True,
                "tracking_disable": True,
            }
            for task in self:
                if "responsible_user_id" in values or "collaborator_ids" in values:
                    merged = task.responsible_user_id | task.collaborator_ids
                    if merged != task.user_ids:
                        task.with_context(**sync_ctx).write(
                            {"user_ids": [(6, 0, merged.ids)]}
                        )
                elif (
                    "task_group_id" in values
                    and task.task_group_id
                    and not task.responsible_user_id
                ):
                    grp = task.task_group_id
                    collabs = (grp.member_ids - grp.leader_id).ids
                    merged = grp.leader_id | grp.member_ids
                    task.with_context(**sync_ctx).write(
                        {
                            "responsible_user_id": grp.leader_id.id,
                            "collaborator_ids": [(6, 0, collabs)],
                            "user_ids": [(6, 0, merged.ids)],
                        }
                    )
                elif "user_ids" in values:
                    owner = (
                        task.responsible_user_id
                        if task.responsible_user_id in task.user_ids
                        else task.user_ids[:1]
                    )
                    collabs = task.user_ids - owner
                    updates = {}
                    if owner != task.responsible_user_id:
                        updates["responsible_user_id"] = owner.id if owner else False
                    if collabs != task.collaborator_ids:
                        updates["collaborator_ids"] = [(6, 0, collabs.ids)]
                    if updates:
                        task.with_context(**sync_ctx).write(updates)

        if any(k in values for k in ("state", "it_status", "parent_id")):
            parents = self.mapped("parent_id").filtered(lambda p: p.it_status != "done")
            for parent in parents:
                children = parent.child_ids.filtered(lambda c: c.active)
                if children:
                    done_cnt = len(
                        children.filtered(
                            lambda c: c.state == "1_done" or c.it_status == "done"
                        )
                    )
                    parent.with_context(skip_operation_log=True).write(
                        {"progress_percent": round(100.0 * done_cnt / len(children))}
                    )

        if not self.env.context.get("skip_operation_log"):
            for task in self.filtered(lambda item: item.it_task_kind):
                action_type = (
                    "state"
                    if "it_status" in values or "kanban_board_status" in values
                    else "update"
                )
                self.env["it.operation.log"].log(task, action_type, values)
                added_ids = list(set(task.user_ids.ids) - old_users_by_task.get(task.id, set()))
                if added_ids:
                    task._post_assignment_notification(new_user_ids=added_ids)
                elif (
                    "it_status" in values
                    and old_status_by_task.get(task.id) != task.it_status
                    and not (
                        self.env.context.get("tracking_disable")
                        or self.env.context.get("mail_notrack")
                    )
                ):
                    status_labels = dict(self._fields["it_status"].selection)
                    partners = task.user_ids.mapped("partner_id")
                    if partners:
                        task.message_post(
                            body=_(
                                "%(actor)s đã cập nhật trạng thái việc '%(task)s' sang: %(status)s."
                            )
                            % {
                                "actor": self.env.user.name,
                                "task": task.name,
                                "status": status_labels.get(task.it_status, task.it_status),
                            },
                            partner_ids=partners.ids,
                            subtype_xmlid="mail.mt_note",
                        )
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
            elif task.it_status == "cancelled":
                task.sla_status = "pending"
            elif deadline_date and deadline_date < today:
                task.sla_status = "overdue"
            else:
                task.sla_status = "pending"

    def action_start_it_task(self):
        now = fields.Datetime.now()
        for task in self:
            updates = {
                "it_status": "in_progress",
                "state": "01_in_progress",
                "it_completed_at": False,
                "progress_percent": max(task.progress_percent or 0, 20),
            }
            if not task.planned_date_start:
                updates["planned_date_start"] = now
            task.write(updates)
        return True

    def action_submit_task_approval(self):
        for task in self:
            approver = task._default_approver_user()
            updates = {
                "it_status": "waiting_approval",
                "state": "04_waiting_normal",
                "it_completed_at": False,
                "progress_percent": max(task.progress_percent or 0, 90),
            }
            if approver and not task.approver_id:
                updates["approver_id"] = approver.id
            task.write(updates)
            task._schedule_approval_activity()
        return True

    def action_approve_it_task(self):
        if not self._can_approve_it_task():
            raise UserError(
                _("Chỉ trưởng phòng/quản lý hoặc người phê duyệt được chỉ định mới có quyền duyệt hoàn thành công việc.")
            )
        for task in self:
            task.activity_ids.filtered(
                lambda act: "phê duyệt" in (act.summary or "").lower()
            ).action_feedback(feedback=_("Đã phê duyệt hoàn thành."))
            task.action_complete_it_task()
            if task.approval_note and not self.env.context.get("skip_operation_log"):
                task.message_post(
                    body=_("Đã phê duyệt: %s") % task.approval_note,
                    subtype_xmlid="mail.mt_note",
                )
        return True

    def action_request_task_revision(self):
        if not self._can_approve_it_task():
            raise UserError(
                _("Chỉ trưởng phòng/quản lý hoặc người phê duyệt được chỉ định mới có quyền yêu cầu làm lại.")
            )
        activity_type = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        for task in self:
            task.activity_ids.filtered(
                lambda act: "phê duyệt" in (act.summary or "").lower()
            ).action_done()
            task.write(
                {
                    "it_status": "in_progress",
                    "state": "01_in_progress",
                    "it_completed_at": False,
                    "progress_percent": min(task.progress_percent or 50, 75),
                }
            )
            owner = task.responsible_user_id or task.user_ids[:1]
            if activity_type and owner:
                task.activity_schedule(
                    activity_type_id=activity_type.id,
                    user_id=owner.id,
                    summary=_("Yêu cầu chỉnh sửa công việc"),
                    note=task.approval_note or _("Vui lòng cập nhật lại nội dung và gửi duyệt lại."),
                )
        return True

    def action_complete_it_task(self):
        for task in self:
            task.write(
                {
                    "it_status": "done",
                    "it_completed_at": fields.Datetime.now(),
                    "state": "1_done",
                    "progress_percent": 100,
                }
            )
            if task.crm_lead_id and task.it_task_kind == "site_survey":
                task.crm_lead_id.action_request_solution_design()
        return True

    def action_generate_standard_subtasks(self):
        created_total = 0
        task_model = self.env["project.task"].with_context(skip_operation_log=True)
        for task in self:
            if not task.it_task_kind:
                continue
            templates = STANDARD_SUBTASKS_BY_KIND.get(task.it_task_kind, [])
            existing_names = set(task.child_ids.mapped("name"))
            missing_vals = []
            for seq, title in enumerate(templates, 1):
                if title in existing_names:
                    continue
                owner = task.responsible_user_id or task.user_ids[:1]
                missing_vals.append(
                    {
                        "name": title,
                        "parent_id": task.id,
                        "project_id": task.project_id.id,
                        "partner_id": task.partner_id.id,
                        "date_deadline": task.date_deadline,
                        "planned_date_start": task.planned_date_start,
                        "sequence": seq * 10,
                        "it_status": "pending",
                        "state": "01_in_progress",
                        "user_ids": [(6, 0, owner.ids)] if owner else [(6, 0, [])],
                        "responsible_user_id": owner.id if owner else False,
                    }
                )
            if missing_vals:
                task_model.create(missing_vals)
                created_total += len(missing_vals)
        return True

    def action_view_operation_logs(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Lịch sử thay đổi: %s") % self.name,
            "res_model": "it.operation.log",
            "view_mode": "list,form",
            "domain": [("model_name", "=", "project.task"), ("record_id", "=", self.id)],
        }

    @api.model
    def _cron_schedule_overdue_alerts(self):
        open_tasks = self.search(
            [
                ("it_task_kind", "!=", False),
                ("it_status", "not in", ("done", "cancelled")),
            ]
        )
        if open_tasks:
            open_tasks._compute_sla_status()
            open_tasks._compute_deadline_alert_level()
            open_tasks._compute_kanban_board_status()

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
    def _cron_schedule_due_soon_alerts(self):
        today = fields.Date.context_today(self)
        today_start = fields.Datetime.to_datetime(today)
        soon_end = fields.Datetime.to_datetime(today + timedelta(days=2)) + timedelta(
            hours=23, minutes=59, seconds=59
        )
        open_tasks = self.search(
            [
                ("it_task_kind", "!=", False),
                ("it_status", "not in", ("done", "cancelled")),
            ]
        )
        if open_tasks:
            open_tasks._compute_deadline_alert_level()

        due_soon_tasks = self.search(
            [
                ("it_task_kind", "!=", False),
                ("it_status", "not in", ("done", "cancelled")),
                ("date_deadline", ">=", today_start),
                ("date_deadline", "<=", soon_end),
                ("user_ids", "!=", False),
                ("due_soon_alerted", "=", False),
            ]
        )
        activity_type = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        for task in due_soon_tasks:
            target = task.responsible_user_id or task.user_ids[:1]
            if activity_type and target:
                task.activity_schedule(
                    activity_type_id=activity_type.id,
                    user_id=target.id,
                    summary=_("Công việc sắp đến hạn xử lý"),
                    note=_("Công việc '%s' sắp đến hạn hoàn thành (%s).")
                    % (task.display_name, fields.Date.to_string(task.date_deadline)),
                )
            task._notify_telegram(
                _("Công việc sắp đến hạn (%s): %s")
                % (fields.Date.to_string(task.date_deadline), task.display_name)
            )
            task.due_soon_alerted = True

    @api.model
    def _get_gantt_timeline_data(self, filters=None):
        """Return RBAC-safe Gantt timeline rows, range metadata, and filters."""
        filters = filters or {}
        user = self.env.user
        is_manager = (
            user.has_group("it_solution_crm.group_it_solution_manager")
            or user.has_group("base.group_system")
        )
        can_read_task = self.has_access("read")
        today = fields.Date.context_today(self)
        scale = filters.get("scale") if filters.get("scale") in ("day", "week", "month") else "week"

        anchor = today
        anchor_raw = filters.get("anchor_date")
        if isinstance(anchor_raw, str) and anchor_raw.strip():
            try:
                anchor = date.fromisoformat(anchor_raw.strip()[:10])
            except ValueError:
                anchor = today

        if scale == "day":
            win_start = anchor - timedelta(days=3)
            span_days = 14
        elif scale == "month":
            win_start = anchor.replace(day=1)
            span_days = 60
        else:
            win_start = anchor - timedelta(days=10)
            span_days = 28
        win_end = win_start + timedelta(days=span_days - 1)

        if scale == "month":
            columns = []
            cursor = win_start
            while cursor <= win_end:
                next_cursor = min(win_end, cursor + timedelta(days=6))
                columns.append(
                    {
                        "key": cursor.isoformat(),
                        "label": cursor.strftime("%d/%m"),
                        "sub": next_cursor.strftime("%d/%m"),
                        "is_today": cursor <= today <= next_cursor,
                        "is_weekend": False,
                    }
                )
                cursor = next_cursor + timedelta(days=1)
        else:
            columns = [
                {
                    "key": (win_start + timedelta(days=offset)).isoformat(),
                    "label": (win_start + timedelta(days=offset)).strftime("%d/%m"),
                    "sub": ["T2", "T3", "T4", "T5", "T6", "T7", "CN"][
                        (win_start + timedelta(days=offset)).weekday()
                    ],
                    "is_today": (win_start + timedelta(days=offset)) == today,
                    "is_weekend": (win_start + timedelta(days=offset)).weekday() >= 5,
                }
                for offset in range(span_days)
            ]

        today_pct = None
        if win_start <= today <= win_end:
            today_pct = round(100.0 * ((today - win_start).days + 0.5) / span_days, 2)

        domain = Domain([("it_task_kind", "!=", False), ("parent_id", "=", False)])
        raw_group_id = filters.get("group_id")
        try:
            group_id = int(raw_group_id) if raw_group_id else 0
        except (TypeError, ValueError):
            group_id = 0
        if group_id > 0:
            domain &= Domain([("task_group_id", "=", group_id)])

        raw_user_id = filters.get("user_id")
        try:
            user_id = int(raw_user_id) if raw_user_id else 0
        except (TypeError, ValueError):
            user_id = 0
        if user_id > 0:
            domain &= Domain([("user_ids", "in", [user_id])])

        k_status = filters.get("kanban_status")
        valid_statuses = ("todo", "in_progress", "waiting_approval", "done", "overdue")
        if k_status in valid_statuses:
            domain &= Domain([("kanban_board_status", "=", k_status)])

        search_q = (filters.get("search") or "").strip()
        if search_q:
            domain &= Domain(["|", ("name", "ilike", search_q), ("partner_id.name", "ilike", search_q)])

        tasks = (
            self.search(domain, order="planned_date_start asc, date_deadline asc, id asc")
            if can_read_task
            else self.browse()
        )
        kanban_labels = dict(self._fields["kanban_board_status"].selection)
        alert_labels = dict(self._fields["deadline_alert_level"].selection)
        kind_labels = dict(self._fields["it_task_kind"].selection)

        kpis = {
            "total": len(tasks),
            "todo": 0,
            "in_progress": 0,
            "waiting_approval": 0,
            "done": 0,
            "overdue": 0,
            "due_soon": 0,
        }
        rows = []
        for task in tasks:
            ks = task.kanban_board_status or "todo"
            if ks in kpis:
                kpis[ks] += 1
            if task.deadline_alert_level == "due_soon":
                kpis["due_soon"] += 1

            dl_dt = (
                fields.Datetime.to_datetime(task.date_deadline).date()
                if task.date_deadline
                else today
            )
            st_dt = (
                fields.Datetime.to_datetime(task.planned_date_start).date()
                if task.planned_date_start
                else (dl_dt - timedelta(days=3))
            )
            if st_dt > dl_dt:
                st_dt = dl_dt

            overlaps = not (dl_dt < win_start or st_dt > win_end)
            if overlaps:
                vis_start = max(st_dt, win_start)
                vis_end = min(dl_dt, win_end)
                left_days = (vis_start - win_start).days
                dur_days = max(1, (vis_end - vis_start).days + 1)
                left_pct = round(100.0 * left_days / span_days, 2)
                width_pct = round(min(100.0 - left_pct, max(4.0, 100.0 * dur_days / span_days)), 2)
            else:
                left_pct = 0.0
                width_pct = 0.0

            owner = task.responsible_user_id or task.user_ids[:1]
            collabs = task.collaborator_ids or task.user_ids[1:]
            rows.append(
                {
                    "id": task.id,
                    "name": task.name,
                    "project_name": task.project_id.name or "",
                    "customer_name": task.partner_id.name or "",
                    "kind_label": kind_labels.get(task.it_task_kind, ""),
                    "group_name": task.task_group_id.name or _("Chưa gán nhóm"),
                    "responsible_name": owner.name if owner else _("Chưa gán"),
                    "collaborators": ", ".join(collabs.mapped("name")),
                    "start_date": st_dt.isoformat(),
                    "end_date": dl_dt.isoformat(),
                    "progress_percent": task.progress_percent or (100 if task.it_status == "done" else 0),
                    "kanban_status": ks,
                    "kanban_label": kanban_labels.get(ks, ""),
                    "deadline_alert": task.deadline_alert_level or "normal",
                    "deadline_alert_label": alert_labels.get(task.deadline_alert_level, ""),
                    "subtask_done": task.closed_subtask_count,
                    "subtask_total": task.subtask_count,
                    "left_pct": left_pct,
                    "width_pct": width_pct,
                    "in_range": overlaps,
                    "can_start": task.it_status == "pending",
                    "can_submit": task.it_status == "in_progress",
                    "can_approve": is_manager and task.it_status == "waiting_approval",
                }
            )

        Group = self.env["it.task.group"]
        groups_filter = (
            [{"id": g.id, "name": g.name} for g in Group.search([("active", "=", True)], order="name")]
            if Group.has_access("read")
            else []
        )
        if is_manager:
            pool_users = (
                self.env["crm.lead"]._get_eligible_presales_users()
                | self.env["crm.lead"]._get_eligible_sales_users()
                | user
            )
            users_filter = [
                {"id": u.id, "name": u.name}
                for u in pool_users.sorted(key=lambda r: r.name)
            ]
        else:
            users_filter = [{"id": user.id, "name": user.name}]

        return {
            "user": {"id": user.id, "name": user.name, "is_manager": is_manager},
            "range": {
                "scale": scale,
                "anchor": anchor.isoformat(),
                "start": win_start.isoformat(),
                "end": win_end.isoformat(),
                "today": today.isoformat(),
                "today_pct": today_pct,
                "columns": columns,
            },
            "kpis": kpis,
            "filters": {
                "groups": groups_filter,
                "users": users_filter,
                "statuses": [
                    {"key": key, "label": label}
                    for key, label in self._fields["kanban_board_status"].selection
                ],
            },
            "tasks": rows[:60],
        }

    @api.model
    def _get_employee_performance_summary(self, filters=None):
        """Return RBAC-safe employee and group task performance statistics."""
        filters = filters or {}
        user = self.env.user
        is_manager = (
            user.has_group("it_solution_crm.group_it_solution_manager")
            or user.has_group("base.group_system")
        )
        today = fields.Date.context_today(self)
        period = filters.get("period") if filters.get("period") in ("all", "month", "quarter") else "all"

        raw_group_id = filters.get("group_id")
        try:
            group_id = int(raw_group_id) if raw_group_id else 0
        except (TypeError, ValueError):
            group_id = 0

        domain = Domain([("it_task_kind", "!=", False), ("parent_id", "=", False)])
        if group_id > 0:
            domain &= Domain([("task_group_id", "=", group_id)])
        if period == "month":
            month_start = fields.Datetime.to_datetime(today.replace(day=1))
            domain &= Domain(["|", ("date_deadline", ">=", month_start), ("create_date", ">=", month_start)])
        elif period == "quarter":
            q_month = ((today.month - 1) // 3) * 3 + 1
            q_start = fields.Datetime.to_datetime(today.replace(month=q_month, day=1))
            domain &= Domain(["|", ("date_deadline", ">=", q_start), ("create_date", ">=", q_start)])

        can_read_task = self.has_access("read")
        tasks = self.search(domain) if can_read_task else self.browse()

        hr_meta_by_uid = {}
        if (
            self.env["nhan_vien"].has_access("read")
            and self.env["lich_su_cong_tac"].has_access("read")
        ):
            emps = self.env["nhan_vien"].search([("user_id", "!=", False)])
            for emp in emps:
                histories = emp.lich_su_cong_tac_ids
                primary = (
                    histories.filtered(lambda h: h.loai_chuc_vu == "Chính")[:1]
                    or histories[:1]
                )
                hr_meta_by_uid[emp.user_id.id] = {
                    "department": primary.don_vi_id.ten_don_vi or "",
                    "position": primary.chuc_vu_id.ten_chuc_vu or "",
                }

        buckets = {}

        def ensure_bucket(u_rec):
            if u_rec.id not in buckets:
                hr_info = hr_meta_by_uid.get(u_rec.id, {})
                buckets[u_rec.id] = {
                    "user_id": u_rec.id,
                    "name": u_rec.name,
                    "department": hr_info.get("department") or _("Phòng tư vấn giải pháp CNTT"),
                    "position": hr_info.get("position") or _("Nhân sự thực hiện"),
                    "assigned_total": 0,
                    "owner_count": 0,
                    "collaborator_count": 0,
                    "todo": 0,
                    "in_progress": 0,
                    "waiting_approval": 0,
                    "done": 0,
                    "on_time_done": 0,
                    "overdue": 0,
                    "due_soon": 0,
                    "consulting_hours": 0.0,
                }
            return buckets[u_rec.id]

        if is_manager:
            base_pool = (
                self.env["crm.lead"]._get_eligible_presales_users()
                | self.env["crm.lead"]._get_eligible_sales_users()
            )
            for u_rec in base_pool:
                ensure_bucket(u_rec)
        else:
            ensure_bucket(user)

        for task in tasks:
            owner = task.responsible_user_id or task.user_ids[:1]
            involved = task.user_ids | task.responsible_user_id | task.collaborator_ids
            if not is_manager:
                involved = involved.filtered(lambda u: u.id == user.id)
            for member in involved:
                b = ensure_bucket(member)
                b["assigned_total"] += 1
                if owner and member.id == owner.id:
                    b["owner_count"] += 1
                else:
                    b["collaborator_count"] += 1
                if task.it_status == "done":
                    b["done"] += 1
                    if task.sla_status == "on_time":
                        b["on_time_done"] += 1
                elif task.it_status == "cancelled":
                    pass
                else:
                    if task.sla_status == "overdue":
                        b["overdue"] += 1
                    elif task.it_status == "waiting_approval":
                        b["waiting_approval"] += 1
                    elif task.it_status == "in_progress":
                        b["in_progress"] += 1
                    else:
                        b["todo"] += 1
                    if task.deadline_alert_level == "due_soon":
                        b["due_soon"] += 1
                b["consulting_hours"] += task.consulting_hours or 0.0

        employee_rows = []
        for b in buckets.values():
            total = b["assigned_total"]
            done = b["done"]
            completion_rate = round(100.0 * done / total, 1) if total else 0.0
            on_time_rate = round(100.0 * b["on_time_done"] / done, 1) if done else 100.0
            overdue_penalty = min(1.0, b["overdue"] / max(1, total))
            kpi_score = (
                round(
                    max(
                        0.0,
                        min(
                            100.0,
                            0.5 * completion_rate
                            + 0.35 * on_time_rate
                            + 15.0 * (1.0 - overdue_penalty),
                        ),
                    ),
                    1,
                )
                if total
                else 0.0
            )
            if total == 0:
                tier, tier_label = ("neutral", _("Chưa giao việc"))
            elif kpi_score >= 80.0:
                tier, tier_label = ("excellent", _("Xuất sắc"))
            elif kpi_score >= 60.0:
                tier, tier_label = ("good", _("Đạt chuẩn"))
            else:
                tier, tier_label = ("needs_improvement", _("Cần cải thiện"))

            employee_rows.append(
                {
                    **b,
                    "consulting_hours": round(b["consulting_hours"], 1),
                    "completion_rate": completion_rate,
                    "on_time_rate": on_time_rate,
                    "kpi_score": kpi_score,
                    "tier": tier,
                    "tier_label": tier_label,
                }
            )
        employee_rows.sort(
            key=lambda row: (-row["kpi_score"], -row["done"], row["overdue"], row["user_id"])
        )

        Group = self.env["it.task.group"]
        group_rows = []
        groups_filter = []
        if Group.has_access("read"):
            all_groups = Group.search([("active", "=", True)], order="name, id")
            groups_filter = [{"id": g.id, "name": g.name} for g in all_groups]
            for g in all_groups:
                g_tasks = tasks.filtered(lambda t: t.task_group_id.id == g.id)
                if group_id and g.id != group_id:
                    continue
                g_total = len(g_tasks)
                g_done = len(g_tasks.filtered(lambda t: t.it_status == "done"))
                g_overdue = len(
                    g_tasks.filtered(
                        lambda t: t.it_status not in ("done", "cancelled")
                        and t.sla_status == "overdue"
                    )
                )
                group_rows.append(
                    {
                        "id": g.id,
                        "name": g.name,
                        "code": g.code,
                        "leader_name": g.leader_id.name,
                        "member_count": g.member_count,
                        "total": g_total,
                        "done": g_done,
                        "overdue": g_overdue,
                        "completion_rate": round(100.0 * g_done / g_total, 1) if g_total else 0.0,
                    }
                )

        overall_total = len(tasks)
        overall_done = len(tasks.filtered(lambda t: t.it_status == "done"))
        overall_on_time = len(
            tasks.filtered(lambda t: t.it_status == "done" and t.sla_status == "on_time")
        )
        overall_overdue = len(
            tasks.filtered(
                lambda t: t.it_status not in ("done", "cancelled") and t.sla_status == "overdue"
            )
        )
        overall_due_soon = len(
            tasks.filtered(lambda t: t.deadline_alert_level == "due_soon")
        )
        scored_emps = [r for r in employee_rows if r["assigned_total"] > 0]
        avg_kpi = (
            round(sum(r["kpi_score"] for r in scored_emps) / len(scored_emps), 1)
            if scored_emps
            else 0.0
        )

        return {
            "user": {"id": user.id, "name": user.name, "is_manager": is_manager},
            "filters": {"period": period, "group_id": group_id, "groups": groups_filter},
            "kpis": {
                "assigned_total": overall_total,
                "done_total": overall_done,
                "overdue_total": overall_overdue,
                "due_soon_total": overall_due_soon,
                "completion_rate": (
                    round(100.0 * overall_done / overall_total, 1) if overall_total else 0.0
                ),
                "on_time_rate": (
                    round(100.0 * overall_on_time / overall_done, 1) if overall_done else 100.0
                ),
                "avg_kpi_score": avg_kpi,
            },
            "employees": employee_rows,
            "groups": group_rows,
        }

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
            self.search([("it_task_kind", "!=", False), ("parent_id", "=", False)])
            if can_read_task
            else self.browse()
        )
        open_tasks = all_tasks.filtered(
            lambda task: task.it_status in ("pending", "in_progress", "waiting_approval")
        )
        overdue_tasks = open_tasks.filtered(
            lambda task: task.sla_status in ("overdue", "late")
        )
        waiting_approval_tasks = all_tasks.filtered(
            lambda task: task.it_status == "waiting_approval"
        )
        due_soon_tasks = open_tasks.filtered(
            lambda task: task.deadline_alert_level == "due_soon"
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
                elif task.it_status in ("in_progress", "waiting_approval"):
                    bucket["in_progress"] += 1
                else:
                    bucket["pending"] += 1

        max_assignee = max([b["total"] for b in buckets.values()] or [0])
        assignee_workload = [
            {
                **b,
                "bar_pct": round(100.0 * b["total"] / max_assignee, 1) if max_assignee else 0.0,
            }
            for b in buckets.values()
        ]
        assignee_workload.sort(key=lambda row: (-row["total"], -row["overdue"], row["user_id"]))
        totals = [row["total"] for row in assignee_workload]
        workload_gap = (max(totals) - min(totals)) if len(totals) > 1 else 0

        kind_labels = dict(kind_selection)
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
                "waiting_approval_tasks": len(waiting_approval_tasks),
                "due_soon_tasks": len(due_soon_tasks),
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

from odoo import _, api, fields, models


class ItTaskGroup(models.Model):
    _name = "it.task.group"
    _description = "Nhóm thực hiện công việc"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name, id"

    name = fields.Char("Tên nhóm", required=True, tracking=True)
    code = fields.Char("Mã nhóm", required=True, tracking=True)
    department_id = fields.Many2one(
        "don_vi",
        string="Đơn vị / Phòng ban",
        ondelete="set null",
        tracking=True,
    )
    leader_id = fields.Many2one(
        "res.users",
        string="Trưởng nhóm",
        required=True,
        tracking=True,
    )
    member_ids = fields.Many2many(
        "res.users",
        relation="it_task_group_user_rel",
        column1="group_id",
        column2="user_id",
        string="Thành viên nhóm",
    )
    description = fields.Text("Mô tả phạm vi phụ trách")
    active = fields.Boolean("Đang hoạt động", default=True)
    task_ids = fields.One2many(
        "project.task",
        "task_group_id",
        string="Công việc của nhóm",
    )
    member_count = fields.Integer(
        "Số thành viên",
        compute="_compute_group_metrics",
        store=True,
    )
    task_total = fields.Integer(
        "Tổng công việc",
        compute="_compute_group_metrics",
        store=True,
    )
    task_open = fields.Integer(
        "Việc đang mở",
        compute="_compute_group_metrics",
        store=True,
    )
    task_done = fields.Integer(
        "Đã hoàn thành",
        compute="_compute_group_metrics",
        store=True,
    )
    task_overdue = fields.Integer(
        "Quá hạn",
        compute="_compute_group_metrics",
        store=True,
    )
    completion_rate = fields.Float(
        "Tỷ lệ hoàn thành (%)",
        compute="_compute_group_metrics",
        store=True,
        aggregator="avg",
    )

    _code_unique = models.Constraint(
        "UNIQUE(code)",
        "Mã nhóm thực hiện công việc phải là duy nhất.",
    )

    @api.depends(
        "member_ids",
        "leader_id",
        "task_ids.it_status",
        "task_ids.sla_status",
        "task_ids.it_task_kind",
        "task_ids.parent_id",
    )
    def _compute_group_metrics(self):
        for group in self:
            members = group.leader_id | group.member_ids
            group.member_count = len(members)
            tasks = group.task_ids.filtered(
                lambda task: task.it_task_kind and not task.parent_id
            )
            group.task_total = len(tasks)
            group.task_done = len(
                tasks.filtered(lambda task: task.it_status == "done")
            )
            group.task_open = len(
                tasks.filtered(
                    lambda task: task.it_status
                    in ("pending", "in_progress", "waiting_approval")
                )
            )
            group.task_overdue = len(
                tasks.filtered(
                    lambda task: task.it_status not in ("done", "cancelled")
                    and task.sla_status == "overdue"
                )
            )
            group.completion_rate = (
                round(100.0 * group.task_done / group.task_total, 1)
                if group.task_total
                else 0.0
            )

    def _ensure_leader_in_members(self):
        for group in self:
            if group.leader_id and group.leader_id not in group.member_ids:
                group.with_context(skip_leader_sync=True).write(
                    {"member_ids": [(4, group.leader_id.id)]}
                )

    @api.model_create_multi
    def create(self, values_list):
        groups = super().create(values_list)
        groups._ensure_leader_in_members()
        return groups

    def write(self, values):
        result = super().write(values)
        if not self.env.context.get("skip_leader_sync") and (
            "leader_id" in values or "member_ids" in values
        ):
            self._ensure_leader_in_members()
        return result

    def action_view_group_tasks(self):
        self.ensure_one()
        kanban_view = self.env.ref(
            "it_solution_crm.view_it_solution_task_kanban",
            raise_if_not_found=False,
        )
        calendar_view = self.env.ref(
            "it_solution_crm.view_it_solution_task_calendar",
            raise_if_not_found=False,
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("Công việc nhóm: %s") % self.name,
            "res_model": "project.task",
            "view_mode": "kanban,list,calendar,form",
            "views": [
                (kanban_view.id if kanban_view else False, "kanban"),
                (False, "list"),
                (calendar_view.id if calendar_view else False, "calendar"),
                (False, "form"),
            ],
            "domain": [
                ("task_group_id", "=", self.id),
                ("it_task_kind", "!=", False),
                ("parent_id", "=", False),
            ],
            "context": {"default_task_group_id": self.id},
        }

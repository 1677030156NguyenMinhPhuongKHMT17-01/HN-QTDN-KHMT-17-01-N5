from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError


class ItLeadDistributionWizard(models.TransientModel):
    _name = "it.lead.distribution.wizard"
    _description = "Phân bổ khách hàng tiềm năng đồng đều"

    scope = fields.Selection(
        [
            ("unassigned", "Chỉ các cơ hội chưa đủ phụ trách"),
            ("open_rebalance", "Cân bằng lại toàn bộ cơ hội đang mở"),
        ],
        string="Phạm vi phân bổ",
        required=True,
        default="open_rebalance",
    )
    strategy = fields.Selection(
        [
            ("stratified", "Đồng đều theo Hạng tiềm năng (A/B/C) & tổng số lượng"),
            ("round_robin", "Xoay vòng đều theo tổng số cơ hội đang mở"),
        ],
        string="Chiến lược chia tải",
        required=True,
        default="stratified",
    )
    assign_sales = fields.Boolean("Phân bổ nhân viên kinh doanh", default=True)
    sales_user_ids = fields.Many2many(
        "res.users",
        "it_lead_dist_sales_rel",
        "wizard_id",
        "user_id",
        string="Danh sách nhân viên kinh doanh nhận khách hàng",
        default=lambda self: self.env["crm.lead"]._get_eligible_sales_users(),
    )
    assign_presales = fields.Boolean("Phân bổ kỹ sư giải pháp", default=True)
    presales_user_ids = fields.Many2many(
        "res.users",
        "it_lead_dist_presales_rel",
        "wizard_id",
        "user_id",
        string="Danh sách kỹ sư giải pháp nhận khách hàng",
        default=lambda self: self.env["crm.lead"]._get_eligible_presales_users(),
    )
    sync_projects_tasks = fields.Boolean(
        "Đồng bộ thành viên dự án & công việc đang mở",
        default=True,
    )
    candidate_count = fields.Integer(
        "Số cơ hội sẽ xử lý",
        compute="_compute_preview_metrics",
    )
    assigned_count = fields.Integer("Số cơ hội vừa phân bổ", default=0, readonly=True)
    distribution_html = fields.Html(
        "Hiện trạng phân bổ theo nhân sự",
        compute="_compute_preview_metrics",
        readonly=True,
    )
    result_summary = fields.Html("Kết quả thực hiện", readonly=True)

    def _compute_display_name(self):
        for wizard in self:
            wizard.display_name = _("Phân bổ & Chấm điểm khách hàng")

    def _get_open_opportunities(self):
        return self.env["crm.lead"].search(
            [
                ("type", "=", "opportunity"),
                ("solution_type", "!=", False),
                ("consulting_state", "not in", ("won", "lost")),
            ]
        )

    def _resolve_users(self, users):
        real_ids = []
        for user in users:
            uid = (
                user._origin.id
                if getattr(user, "_origin", False) and user._origin.id
                else user.id
            )
            if isinstance(uid, int):
                real_ids.append(uid)
        return self.env["res.users"].browse(real_ids)

    def _split_unassigned_leads(self, open_leads):
        self.ensure_one()
        sales_set = set(self._resolve_users(self.sales_user_ids).ids)
        presales_set = set(self._resolve_users(self.presales_user_ids).ids)
        need_sales = self.env["crm.lead"]
        need_presales = self.env["crm.lead"]
        if self.assign_sales and sales_set:
            need_sales = open_leads.filtered(
                lambda lead: not lead.user_id or lead.user_id.id not in sales_set
            )
        if self.assign_presales and presales_set:
            need_presales = open_leads.filtered(
                lambda lead: not lead.presales_user_id
                or lead.presales_user_id.id not in presales_set
            )
        return need_sales, need_presales

    @staticmethod
    def _format_money(amount):
        return ("{:,.0f}".format(amount or 0.0)).replace(",", ".")

    def _render_role_table(self, title, users, workload_map):
        if not users:
            return Markup(
                '<div class="alert alert-warning mb-3">%s: Chưa chọn nhân sự.</div>'
            ) % escape(title)

        totals = [workload_map[u.id]["total"] for u in users]
        hots = [workload_map[u.id]["hot"] for u in users]
        total_gap = (max(totals) - min(totals)) if totals else 0
        hot_gap = (max(hots) - min(hots)) if hots else 0
        max_total = max(totals) if totals else 0
        pill_cls = "o_it_dist_pill is-balanced" if total_gap <= 1 else "o_it_dist_pill is-skewed"
        pill_label = "Cân bằng tối ưu" if total_gap <= 1 else ("Cần cân bằng (%s)" % total_gap)

        rows_html = []
        for user in users:
            stats = workload_map[user.id]
            avg_score = (stats["score_sum"] / stats["total"]) if stats["total"] else 0.0
            bar_pct = round(100.0 * stats["total"] / max_total, 1) if max_total else 0.0
            rows_html.append(
                Markup(
                    "<tr>"
                    "<td>"
                    "<div class='fw-semibold'>%s</div>"
                    "<div class='o_it_dist_load_track'>"
                    "<div class='o_it_dist_load_fill' style='width: %.1f%%'></div>"
                    "</div>"
                    "</td>"
                    "<td class='text-center fw-bold'>%s</td>"
                    "<td class='text-center'><span class='badge bg-danger-subtle text-danger-emphasis border border-danger-subtle'>%s</span></td>"
                    "<td class='text-center'><span class='badge bg-warning-subtle text-warning-emphasis border border-warning-subtle'>%s</span></td>"
                    "<td class='text-center'><span class='badge bg-info-subtle text-info-emphasis border border-info-subtle'>%s</span></td>"
                    "<td class='text-end'>%.1f</td>"
                    "<td class='text-end'>%s</td>"
                    "</tr>"
                )
                % (
                    escape(user.name),
                    bar_pct,
                    stats["total"],
                    stats["hot"],
                    stats["warm"],
                    stats["cold"],
                    avg_score,
                    escape(self._format_money(stats["revenue"])),
                )
            )

        return Markup(
            '<div class="mb-4">'
            '<div class="o_it_dist_summary_bar">'
            '<h5 class="mb-0">%s</h5>'
            '<div class="d-flex flex-wrap align-items-center gap-2">'
            '<span class="%s">%s</span>'
            '<span class="text-muted small">Chênh lệch tổng (max-min): <b>%s</b> · Chênh lệch Hạng A: <b>%s</b></span>'
            "</div>"
            "</div>"
            '<div class="table-responsive">'
            '<table class="table table-sm table-bordered table-striped o_it_dist_table mb-0">'
            "<thead><tr>"
            "<th>Nhân sự</th>"
            "<th class='text-center'>Đang mở</th>"
            "<th class='text-center'>Hạng A</th>"
            "<th class='text-center'>Hạng B</th>"
            "<th class='text-center'>Hạng C</th>"
            "<th class='text-end'>Điểm TB</th>"
            "<th class='text-end'>Doanh thu kỳ vọng</th>"
            "</tr></thead>"
            "<tbody>%s</tbody>"
            "</table>"
            "</div>"
            "</div>"
        ) % (
            escape(title),
            pill_cls,
            escape(pill_label),
            total_gap,
            hot_gap,
            Markup("").join(rows_html),
        )

    @api.depends(
        "scope",
        "assign_sales",
        "sales_user_ids",
        "assign_presales",
        "presales_user_ids",
        "assigned_count",
    )
    def _compute_preview_metrics(self):
        lead_model = self.env["crm.lead"]
        open_leads = self._get_open_opportunities()
        for wizard in self:
            if wizard.scope == "open_rebalance":
                wizard.candidate_count = len(open_leads)
            else:
                need_sales, need_presales = wizard._split_unassigned_leads(open_leads)
                wizard.candidate_count = len(need_sales | need_presales)

            sections = []
            if wizard.assign_sales:
                sales_pool = wizard._resolve_users(wizard.sales_user_ids)
                sales_map = lead_model._build_workload_map("user_id", sales_pool)
                sections.append(
                    wizard._render_role_table(
                        "Phân bổ nhân viên kinh doanh",
                        sales_pool,
                        sales_map,
                    )
                )
            if wizard.assign_presales:
                presales_pool = wizard._resolve_users(wizard.presales_user_ids)
                presales_map = lead_model._build_workload_map(
                    "presales_user_id", presales_pool
                )
                sections.append(
                    wizard._render_role_table(
                        "Phân bổ kỹ sư giải pháp",
                        presales_pool,
                        presales_map,
                    )
                )
            wizard.distribution_html = (
                Markup("").join(sections)
                if sections
                else Markup(
                    '<div class="alert alert-info">Hãy chọn ít nhất một vai trò để xem thống kê tải công việc.</div>'
                )
            )

    def _check_manager_access(self):
        if not self.env.user.has_group("it_solution_crm.group_it_solution_manager"):
            raise AccessError(
                _("Chỉ quản lý tư vấn giải pháp IT được thực hiện phân bổ và chấm điểm hàng loạt.")
            )

    def action_recompute_all_scores(self):
        self._check_manager_access()
        self.ensure_one()
        all_leads = self.env["crm.lead"].search(
            [("type", "=", "opportunity"), ("solution_type", "!=", False)]
        )
        all_leads._compute_lead_score()
        self.write(
            {
                "result_summary": Markup(
                    '<div class="alert alert-info">Đã chấm điểm tự động lại cho <b>%s</b> cơ hội tư vấn IT.</div>'
                )
                % len(all_leads),
            }
        )
        return True

    def action_run_distribution(self):
        self._check_manager_access()
        self.ensure_one()
        if not (self.assign_sales and self.sales_user_ids) and not (
            self.assign_presales and self.presales_user_ids
        ):
            raise UserError(
                _("Hãy chọn ít nhất một vai trò và nhân sự nhận phân bổ.")
            )

        open_leads = self._get_open_opportunities()
        if self.scope == "open_rebalance":
            open_leads._assign_leads_balanced(
                sales_users=self.sales_user_ids,
                presales_users=self.presales_user_ids,
                assign_sales=self.assign_sales,
                assign_presales=self.assign_presales,
                strategy=self.strategy,
                rebalance=True,
                sync_projects=self.sync_projects_tasks,
            )
            processed_count = len(open_leads)
        else:
            need_sales, need_presales = self._split_unassigned_leads(open_leads)
            both = need_sales & need_presales
            only_sales = need_sales - both
            only_presales = need_presales - both
            if both:
                both._assign_leads_balanced(
                    sales_users=self.sales_user_ids,
                    presales_users=self.presales_user_ids,
                    assign_sales=True,
                    assign_presales=True,
                    strategy=self.strategy,
                    rebalance=True,
                    sync_projects=self.sync_projects_tasks,
                )
            if only_sales:
                only_sales._assign_leads_balanced(
                    sales_users=self.sales_user_ids,
                    assign_sales=True,
                    assign_presales=False,
                    strategy=self.strategy,
                    rebalance=True,
                    sync_projects=self.sync_projects_tasks,
                )
            if only_presales:
                only_presales._assign_leads_balanced(
                    presales_users=self.presales_user_ids,
                    assign_sales=False,
                    assign_presales=True,
                    strategy=self.strategy,
                    rebalance=True,
                    sync_projects=self.sync_projects_tasks,
                )
            processed_count = len(need_sales | need_presales)

        self.write(
            {
                "assigned_count": processed_count,
                "result_summary": Markup(
                    '<div class="alert alert-success">Đã chấm điểm và phân bổ đồng đều <b>%s</b> cơ hội đang mở cho đội ngũ phụ trách.</div>'
                )
                % processed_count,
            }
        )
        return True

from datetime import timedelta

from odoo import _, fields, http
from odoo.exceptions import UserError
from odoo.http import request


class ItSolutionDashboardController(http.Controller):
    @http.route(
        "/it_solution_crm/dashboard/summary",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def dashboard_summary(self):
        return request.env["crm.lead"]._get_dashboard_summary()

    @http.route(
        "/it_solution_crm/dashboard/qlcv",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def dashboard_qlcv(self):
        return request.env["project.task"]._get_qlcv_dashboard_summary()

    @http.route(
        "/it_solution_crm/dashboard/qlns",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def dashboard_qlns(self):
        return request.env["crm.lead"]._get_qlns_dashboard_summary()

    @http.route(
        "/it_solution_crm/qlcv/gantt",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def qlcv_gantt(self, filters=None):
        return request.env["project.task"]._get_gantt_timeline_data(
            filters if isinstance(filters, dict) else {}
        )

    @http.route(
        "/it_solution_crm/qlcv/performance",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def qlcv_performance(self, filters=None):
        return request.env["project.task"]._get_employee_performance_summary(
            filters if isinstance(filters, dict) else {}
        )

    @http.route(
        "/it_solution_crm/qlcv/task_action",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def qlcv_task_action(self, task_id=None, action=None):
        try:
            tid = int(task_id)
        except (TypeError, ValueError) as error:
            raise UserError(_("Mã công việc không hợp lệ.")) from error
        if tid <= 0:
            raise UserError(_("Mã công việc không hợp lệ."))
        method_map = {
            "start": "action_start_it_task",
            "submit_approval": "action_submit_task_approval",
            "approve": "action_approve_it_task",
            "complete": "action_complete_it_task",
        }
        method_name = method_map.get(action)
        if not method_name:
            raise UserError(_("Hành động không được hỗ trợ."))
        task = request.env["project.task"].browse(tid)
        if not task.exists():
            raise UserError(_("Không tìm thấy công việc."))
        task.check_access("write")
        getattr(task, method_name)()
        return {"ok": True}

    @http.route(
        "/it_solution_crm/qlkh/analytics",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def qlkh_analytics(self, filters=None):
        return request.env["res.partner"]._get_customer_analytics_summary(
            filters if isinstance(filters, dict) else {}
        )

    @http.route(
        "/it_solution_crm/qlkh/quick_care",
        type="jsonrpc",
        auth="user",
        methods=["POST"],
    )
    def qlkh_quick_care(self, partner_id=None, care_type="callback", subject=None):
        try:
            pid = int(partner_id)
        except (TypeError, ValueError) as error:
            raise UserError(_("Mã khách hàng không hợp lệ.")) from error
        if pid <= 0:
            raise UserError(_("Mã khách hàng không hợp lệ."))
        partner = request.env["res.partner"].browse(pid)
        if not partner.exists():
            raise UserError(_("Không tìm thấy khách hàng."))
        Care = request.env["it.customer.care"]
        Care.check_access("create")
        valid_types = ("call", "periodic_care", "callback", "email", "meeting")
        chosen_type = care_type if care_type in valid_types else "callback"
        now = fields.Datetime.now()
        due_at = now + timedelta(days=1)
        clean_subject = (
            (subject or "").strip()
            or _("Nhắc gọi lại & chăm sóc khách hàng - %s") % partner.name
        )
        owner = partner.account_manager_id or request.env.user
        if owner.id != request.env.user.id and not (
            request.env.user.has_group("it_solution_crm.group_it_solution_manager")
            or request.env.user.has_group("base.group_system")
        ):
            owner = request.env.user
        care = Care.create(
            {
                "subject": clean_subject,
                "partner_id": partner.id,
                "lead_id": partner._safe_default_lead_id(),
                "owner_id": owner.id,
                "care_type": chosen_type,
                "scheduled_at": due_at,
                "callback_at": due_at,
                "email_to": partner.email or False,
                "summary": _("Lịch nhắc chăm sóc được tạo nhanh từ màn hình Phân tích khách hàng."),
                "state": "planned",
            }
        )
        care._schedule_callback_activity(_("Nhắc lịch gọi lại khách hàng"))
        return {"ok": True, "care_id": care.id, "care_name": care.name}
